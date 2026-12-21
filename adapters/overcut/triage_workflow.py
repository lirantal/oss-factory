"""Translate one portable workflow profile into a complete, offline native export."""
from copy import deepcopy
from hashlib import sha256
import re

from fac_ownership import read
from fac_plan import digest
from fac_workflow import ROLE, WORKER, resolve
from overcut_projection import id_map, project_workflow
from review import PROJECT
from review_compare import differences
from review_impact import dependency_changes, dependency_fingerprints
from review_ownership import load as load_ownership
from review_standalone import encode

BASE = "/workflow/definition/"
MODEL = "spec/workflows.json#/workflows/" + WORKER
SOURCES = {
    BASE + "steps": [MODEL + "/steps", "spec/triage-prompt.json#/lines"],
    BASE + "flow": [MODEL + "/steps"],
    BASE + "triggers": [MODEL + "/invocation"],
    "/refs/agents": [MODEL + "/steps/2/role"],
}
PARAMETER = "issue_to_pr_manages_routing_labels"
BINDINGS = {"read-issue": "read_ticket", "update-issue": "update_ticket", "complete-task": "task_completed",
            "parent-routes": "{{params." + PARAMETER + "}}", "original-comment": "{{trigger.trigger.commentBody}}"}


def instruction(prompt):
    lines = []
    for line in prompt["lines"]:
        lines.append(line if isinstance(line, str) else "".join(
            part if isinstance(part, str) else BINDINGS[part["slot"]] for part in line))
    text = "\n".join(lines)
    # Adjacent literal fragments must not form an additional native expression.
    if (re.findall(r"{{.*?}}", text, re.DOTALL) != [BINDINGS["parent-routes"], BINDINGS["original-comment"]]
            or text.count("{{") != 2 or text.count("}}") != 2):
        raise ValueError("Unexpected native prompt binding")
    return text


def render(graph, prompt, agent, baseline):
    find, clone, triage = graph["steps"]
    actions = {
        "identify-repository": ("repo.identify", dict(maxResults=find["maxResults"],
            minConfidence=find["minConfidence"], identificationHints=find["hints"])),
        "clone-repository": ("git.clone", dict(branch="", cloneOptions=dict(
            depth=clone["depth"], singleBranch=clone["singleBranch"]),
            repoFullName="{{outputs." + clone["repositoryFrom"] + "}}")),
        "agent": ("agent.run", dict(agentId=agent["id"], agentEngine="overcut")),
    }
    steps, edges = {}, {}
    previous = ""
    for step in graph["steps"]:
        key = step["key"]
        action, params = actions[step["kind"]]
        steps[key] = dict(id=key, name=step["name"], action=action, params=params)
        edges[key] = {"to": key, "from": previous}
        previous = key
    steps[triage["key"]]["instruction"] = instruction(prompt)
    candidate = deepcopy(baseline)
    definition = candidate["workflow"]["definition"]
    # Native arrays have a different storage order from execution order. Preserve both.
    definition["steps"] = [steps[s["id"]] for s in definition["steps"]]
    definition["flow"] = [edges[e["to"]] for e in definition["flow"]]
    rules = [dict(field="context.trigger.label", value="standalone-triage", operator=op)
             for op in ("equals", "notEquals")]
    definition["triggers"] = [dict(event="issue_labeled", conditions=dict(rules=rules, combinator="and"))]
    candidate["refs"]["agents"] = [agent]
    return candidate


def callers(graph, spec, index, adapter):
    params = [p for p in spec["parameters"] if p["key"] == PARAMETER]
    if len(params) != 1 or spec["parameters"] != index["parameters"]:
        raise ValueError("Ambiguous routing parameter")
    param = params[0]
    if param["default"] != "false" or param["overrides"] != {"issue-to-pr-implementation": "true"}:
        raise ValueError("Routing parameter drift")
    result = {}
    for key, binding in graph["callers"].items():
        row = index["orchestrations"][key]
        archive = adapter / row["file"]
        refs = read(archive)["orchestration"]["definition"]["allowedWorkflows"]
        if sum(ref["id"] == index["workflows"][WORKER]["sourceId"] for ref in refs) != 1:
            raise ValueError("Missing or ambiguous triage caller")
        value = param["overrides"].get(key, param["default"])
        if (value == "true") != (binding["routingLabels"] == "parent"):
            raise ValueError("Caller label ownership mismatch")
        result[key] = dict(binding=row, sha256=sha256(archive.read_bytes()).hexdigest(), parameter=value)
    return result


def build(root):
    adapter = root / "adapters/overcut"
    spec, model, prompt = [read(root / "spec" / name) for name in
                           ("factory.json", "workflows.json", "triage-prompt.json")]
    graph = resolve(spec, model, prompt)
    index = read(adapter / "index.json")
    load_ownership(adapter, spec, index)
    rules = read(adapter / "field-ownership.json")["fields"]
    claims = {r["path"]: r.get("mode") for r in rules if r["key"] == WORKER and r["surface"] == "export"
              and r["section"] == "workflows"}
    if claims != dict.fromkeys(SOURCES, "shadow"):
        raise ValueError("Unexpected triage workflow ownership")
    lock = read(adapter / "triage-workflow-baseline.json")
    row = index["workflows"][WORKER]
    path = adapter / row["file"]
    parents = callers(graph, spec, index, adapter)
    if (type(lock["formatVersion"]) is not int or lock["projectId"] != PROJECT
            or lock["project"] != index["project"] or lock["workflow"] != row or lock["callers"] != parents
            or lock["sha256"] != sha256(path.read_bytes()).hexdigest()):
        raise ValueError("Workflow or caller snapshot changed. Review before rebinding")
    dependencies = dependency_fingerprints({"consumers": [WORKER]}, index, spec, adapter)
    changed = dependency_changes(dependencies, lock)
    if changed:
        raise ValueError("Reassess workflow dependencies: " + ", ".join(changed))
    baseline = read(path)
    if ([p["key"] for p in baseline["refs"]["contextParameters"]] != [PARAMETER]
            or row.get("standaloneFilterIntentionallyImpossible") is not True):
        raise ValueError("Missing context or protected trigger binding")
    agent = dict(id=index["agents"][ROLE]["sourceId"], name=spec["agents"][ROLE]["name"])
    if agent["name"] != read(adapter / index["agents"][ROLE]["file"])["name"]:
        raise ValueError("Agent name drift")
    candidate = render(graph, prompt, agent, baseline)
    for document in (baseline, candidate):
        projection = project_workflow(document, row, id_map(index["agents"]))
        if differences(projection, spec["workflows"][WORKER]):
            raise ValueError("Workflow projection changed")
    paths = differences(baseline, candidate)
    if any(not any(p == field or p.startswith(field + "/") for field in claims) for p in paths):
        raise ValueError("Unexpected change outside the workflow shadow fields")
    plan = dict(formatVersion=1, workflow=WORKER, mode="shadow", evidence="offline", deployable=False,
                baselineDate=index["captured"], binding=row, baselineSha256=lock["sha256"],
                candidateSha256=sha256(encode(candidate).encode()).hexdigest(), graphDigest=digest(graph),
                sources=SOURCES, paths=paths, callers=parents, affected=sorted(parents) if paths else [],
                dependencies=dependencies, credentials=graph["credentials"],
                risks=sorted({"prompt" if p.endswith("/instruction") else "repository-selection"
                              if p.endswith(("/maxResults", "/minConfidence", "/identificationHints"))
                              else "workflow-definition" for p in paths}),
                unverified=["inherited-access", "repository-selection", "agent-label-effects", "runtime-provenance"])
    return candidate, plan, graph
