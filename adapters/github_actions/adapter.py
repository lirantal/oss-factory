"""Closed GitHub Actions profile. The reader treats YAML as data and never runs observed code."""
import inspect
import json
from pathlib import Path
import subprocess

from . import programs

KEYS = ("standalone-review", "standalone-triage")
PROFILES = {
    KEYS[0]: {"intake": "github-issue-intake", "scope": "assess-repository-scope", "worker": "code-review"},
    KEYS[1]: {"intake": "github-issue-intake", "worker": "automated-ticket-triage"},
}
FIXTURE = "demo/project"
ROOT = Path(__file__).resolve().parent
SHELL = "python3 -I -S {0}"
SOURCE = {"entry": programs.select, "intake": programs.intake, "scope": programs.scope, "worker": programs.worker}
INPUT = {"fixture": {"type": "string", "required": True}}
OUTPUT = {"result": {"value": "${{ jobs.check.outputs.result }}"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def code(stage):
    decision = SOURCE[stage]
    helpers = [] if stage == "entry" else [programs.final]
    return ("\n\n".join(inspect.getsource(f).rstrip() for f in [*helpers, decision, programs.execute])
            + "\n\nexecute(" + decision.__name__ + ")\n")


def compact(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False)


def workflow(key, graph):
    job = graph["job"]
    require(key in PROFILES and job["operation"] == key.removeprefix("standalone-")
            and job["completion"] == "stop-after-worker" and job["policy"] == "repository-writer"
            and job["limits"]["maxSteps"] == len(PROFILES[key]) and job["limits"]["maxParallelSteps"] == 1
            and job["limits"]["maxRepeatsPerWorkflow"] == 1 and graph["roles"] == ["write", "maintain", "admin"]
            and graph["workflows"] == list(PROFILES[key].values())
            and all(job[stage] == name for stage, name in PROFILES[key].items()),
            "Unsupported execution chain. Resolve a serial, standalone job with no extra workers.")
    steps = []
    for stage in ["entry", *PROFILES[key]]:
        policy = {"entries": graph["entries"]} if stage == "entry" else dict(producer=job[stage])
        if stage in ("intake", "worker"):
            policy["operation"] = job["operation"]
        if stage == "intake":
            policy.update(repository=FIXTURE, policy=job["policy"], roles=graph["roles"])
        require("${{" not in compact(policy), "Expressions are forbidden in policy data")
        step = dict(id=stage, name=job.get(stage) if stage != "entry" else "Select synthetic event")
        if steps:
            step["if"] = f"steps.{steps[-1]['id']}.outputs.result == 'continue'"
        step.update(env={"FAC_POLICY": compact(policy)}, shell=SHELL, run=code(stage))
        steps.append(step)
    # The first non-empty result, in reverse order, belongs to the final step that ran.
    result = " || ".join("steps." + s["id"] + ".outputs.result" for s in reversed(steps))
    check = {"runs-on": "ubuntu-latest", "timeout-minutes": 5, "env": {"FAC_CASE": "${{ inputs.fixture }}"},
             "outputs": {"result": "${{ " + result + " }}"}, "steps": steps}
    return {"name": "FaC synthetic " + key, "on": {"workflow_call": {"inputs": INPUT, "outputs": OUTPUT}},
            "permissions": {}, "jobs": {"check": check}}


def encode(doc):
    """Emit a small YAML subset with quoted keys and inert literal program blocks."""
    def emit(mapping, indent=""):
        for key, v in mapping.items():
            header = indent + json.dumps(key) + ":"
            if key == "run":
                yield header + " |"
                for line in v.splitlines():
                    yield indent + "  " + line if line else ""
            elif key == "steps":
                yield header
                for step in v:
                    yield indent + "  -"
                    yield from emit(step, indent + "    ")
            elif isinstance(v, dict) and v:
                yield header
                yield from emit(v, indent + "  ")
            else:
                yield header + " " + json.dumps(v, ensure_ascii=True, allow_nan=False)
    return "\n".join(emit(doc)) + "\n"


def parse(raw):
    # Psych is included with Ruby. Canonical round trip also rejects aliases, repeated keys and extra documents.
    require(type(raw) is str and len(raw) < 100000, "Missing or oversized workflow")
    result = subprocess.run(["ruby", "--disable-gems", "-rjson", "-rpsych", "-e",
                             "print JSON.generate(Psych.safe_load(STDIN.read))"],
                            input=raw, capture_output=True, text=True, timeout=10, env={"PATH": "/usr/bin:/bin"})
    require(result.returncode == 0, "Unreadable workflow YAML")
    doc = json.loads(result.stdout)
    require(isinstance(doc, dict) and encode(doc) == raw, "Noncanonical or ambiguous workflow YAML")
    return doc


def project(key, doc):
    """Recover the portable gates and step order from a saved workflow, without evaluating expressions."""
    require(key in PROFILES and set(doc) == {"name", "on", "permissions", "jobs"}
            and doc["permissions"] == {} and doc["on"] == {"workflow_call": {"inputs": INPUT, "outputs": OUTPUT}}
            and set(doc["jobs"]) == {"check"}, "Unexpected trigger, permissions or job")
    job = doc["jobs"]["check"]
    steps = job["steps"]
    require([s["id"] for s in steps] == ["entry", *PROFILES[key]], "Unsupported gate or worker order")
    rules = {}
    for i, step in enumerate(steps):
        stage = step["id"]
        require(step["run"] == code(stage) and step["shell"] == SHELL, "Unreviewed step program or shell")
        if i:
            require(step.get("if") == f"steps.{steps[i-1]['id']}.outputs.result == 'continue'",
                    "Missing or changed predecessor gate")
        rules[stage] = json.loads(step["env"]["FAC_POLICY"])
    names = [s["name"] for s in steps[1:]]
    require(names == list(PROFILES[key].values()) and rules["intake"]["repository"] == FIXTURE,
            "Unexpected repository or workflow reference")
    return dict(entries=rules["entry"]["entries"], roles=rules["intake"]["roles"], workflows=names,
                policy=rules["intake"]["policy"], operation=rules["worker"]["operation"])


def readback(key, raw, graph):
    doc = parse(raw)
    projected = project(key, doc)
    require(compact(doc) == compact(workflow(key, graph)), "Workflow differs from the reviewed profile")
    return projected
