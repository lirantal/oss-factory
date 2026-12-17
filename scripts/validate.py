"""Validate the portable factory manifest against the published adapter snapshot."""

import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters" / "overcut"
SECRET_PATTERN = re.compile(
    r"github_pat_[A-Za-z0-9_]{25,}|gh[pousr]_[A-Za-z0-9]{25,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|https://[^/\s]+:[^/\s]+@"
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ordered_steps(definition):
    steps = {step["id"]: step for step in definition["steps"]}
    outgoing = {}
    for edge in definition["flow"]:
        require(edge["from"] not in outgoing, "Unexpected workflow branch")
        outgoing[edge["from"]] = edge["to"]
    current = ""
    result = []
    while current in outgoing:
        current = outgoing[current]
        require(current in steps, f"Missing or cyclic step {current}")
        result.append(steps.pop(current))
    require(not steps, f"Unreachable steps: {', '.join(steps)}")
    return result


def check():
    spec = read(ROOT / "spec" / "factory.json")
    index = read(ADAPTER / "index.json")
    for section in ("workflows", "orchestrations", "agents"):
        require(spec[section].keys() == index[section].keys(), f"{section} inventory drift")
        paths = {row["file"] for row in index[section].values()}
        actual = {str(path.relative_to(ADAPTER)) for path in (ADAPTER / section).glob("*.json")}
        require(paths == actual, f"Unexpected or missing {section} export")
    require(spec["parameters"] == index["parameters"], "Context parameter drift")
    workflow_keys = {row["sourceId"]: key for key, row in index["workflows"].items()}
    agent_keys = {row["sourceId"]: key for key, row in index["agents"].items()}
    credentials = {row["key"] for row in spec["credentials"]}

    for key, item in spec["workflows"].items():
        meta = index["workflows"][key]
        archive = read(ADAPTER / meta["file"])
        native = archive["workflow"]["definition"]
        require(archive["workflow"]["name"].strip() == item["name"], f"{key}: name mismatch")
        refs = {agent_keys[ref["id"]] for ref in archive["refs"]["agents"]}
        require(refs == set(item["agents"]) == set(meta["agents"]), f"{key}: agent mismatch")
        require(set(item["credentials"]) == set(meta["secrets"]) <= credentials, f"{key}: secret mismatch")
        steps = ordered_steps(native)
        require([step["id"] for step in steps] == [step["key"] for step in item["executionOrder"]],
                f"{key}: execution order mismatch")
        if meta.get("standaloneFilterIntentionallyImpossible"):
            rules = native["triggers"][0]["conditions"]["rules"]
            require(not item["triggers"] and len(rules) == 2 and
                    rules[0]["field"] == rules[1]["field"] and rules[0]["value"] == rules[1]["value"] and
                    {rule["operator"] for rule in rules} == {"equals", "notEquals"},
                    f"{key}: merge worker must be orchestration-only")
        else:
            require([t["event"] for t in native["triggers"]] == [t["event"] for t in item["triggers"]],
                    f"{key}: trigger event mismatch")
        for step in steps:
            if step["action"] == "script.run":
                subprocess.run(["bash", "-n"], input=step["params"]["script"], text=True, check=True)

    for key, item in spec["orchestrations"].items():
        archive = read(ADAPTER / index["orchestrations"][key]["file"])
        native = archive["orchestration"]["definition"]
        used = {workflow_keys[ref["id"]] for ref in native["allowedWorkflows"]}
        require(used == set(item["workflows"]), f"{key}: allowed workflows mismatch")
        for route in item["routes"]:
            require(route["from"] in used and route["to"] in used, f"{key}: invalid route reference")
        require(len(native["entryTriggers"]) == len(item["entries"]), f"{key}: entry count mismatch")
        for event, portable in zip(native["entryTriggers"], item["entries"]):
            require(workflow_keys[event["firstWorkflowId"]] == portable["first"] in used,
                    f"{key}: first workflow mismatch")
            require(event["event"] == portable["event"], f"{key}: entry event mismatch")

    for key, item in spec["agents"].items():
        meta = index["agents"][key]
        profile = read(ADAPTER / meta["file"])
        require(profile["name"] == item["name"], f"{key}: agent name mismatch")
        used_by = {flow for flow, row in spec["workflows"].items() if key in row["agents"]}
        require(used_by == set(item["usedBy"]) == set(meta["usedBy"]), f"{key}: usage mismatch")

    for entry in ROOT.rglob("*"):
        if entry.is_file() and entry.suffix in {".md", ".json"} and ".git" not in entry.parts:
            require(not SECRET_PATTERN.search(entry.read_text(encoding="utf-8")),
                    f"Potential credential in {entry.relative_to(ROOT)}")
    print(f"Validated {len(spec['workflows'])} workflows, {len(spec['orchestrations'])} orchestrations, "
          f"{len(spec['agents'])} agents, shell syntax and credential patterns.")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
