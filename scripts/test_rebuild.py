"""Stage an in-memory rebuild with different platform IDs. No vendor calls."""

import json
from copy import deepcopy
from pathlib import Path

from review_phase import check_phases
from overcut_projection import id_map, project_orchestration, project_workflow

root = Path(__file__).resolve().parents[1]
adapter = root / "adapters/overcut"
index = json.loads((adapter / "index.json").read_text())
spec = json.loads((root / "spec/factory.json").read_text())


def staged(kind):
    return {key: f"staging-{kind}-{i}" for i, key in enumerate(index[kind])}


agents, workflows, routes = map(staged, ("agents", "workflows", "orchestrations"))
old_agents = id_map(index["agents"])
old_workflows = id_map(index["workflows"])
new_agents = {v: k for k, v in agents.items()}
new_workflows = {v: k for k, v in workflows.items()}

for key, settings in index["workflows"].items():
    archive = json.loads((adapter / settings["file"]).read_text())
    for ref in archive["refs"]["agents"]:
        ref["id"] = agents[old_agents[ref["id"]]]
    for step in archive["workflow"]["definition"]["steps"]:
        params = step["params"]
        if params.get("agentId"):
            params["agentId"] = agents[old_agents[params["agentId"]]]
        if params.get("agentIds"):
            params["agentIds"] = [agents[old_agents[v]] for v in params["agentIds"]]
    result = project_workflow(archive, settings, new_agents)
    assert all(spec["workflows"][key][k] == v for k, v in result.items()), key

for key, settings in index["orchestrations"].items():
    archive = json.loads((adapter / settings["file"]).read_text())
    definition = archive["orchestration"]["definition"]
    if "assess-repository-scope" in spec["orchestrations"][key]["workflows"]:
        instructions = definition["instructions"]
        assert "immediately choose Complete for this instance" in instructions, key
        assert "Do not wait for a maintainer, retry" in instructions, key
    for entry in definition["entryTriggers"]:
        entry["firstWorkflowId"] = workflows[old_workflows[entry["firstWorkflowId"]]]
    for ref in definition["allowedWorkflows"]:
        ref["id"] = workflows[old_workflows[ref["id"]]]
    result = project_orchestration(archive, new_workflows)
    assert all(spec["orchestrations"][key][k] == v for k, v in result.items()), key

for parameter in spec["parameters"]:
    overrides = {routes[k]: v for k, v in parameter["overrides"].items()}
    for key, route in routes.items():
        actual = overrides.get(route, parameter["default"])
        if parameter["key"] == "standalone_intake_route":
            assert (
                actual == key.removeprefix("standalone-")
                if key.startswith("standalone-")
                else actual == "issue-to-pr"
            )
        elif parameter["key"] == "issue_to_pr_manages_routing_labels":
            assert actual == (
                "true" if key == "issue-to-pr-implementation" else "false"
            )
        elif parameter["key"] == "review_fix_scope":
            callers = ("standalone-fix-review", "pr-to-merge", "issue-to-pr-implementation")
            expected = "ready-high" if key == "pr-to-ready" else "existing" if key in callers else "unbound"
            assert actual == expected, key
        else:
            raise AssertionError(
                "Add expected override behavior for " + parameter["key"]
            )
print(
    f"Rebuilt references for {len(agents)} agent profiles, {len(workflows)} workflows and {len(routes)} orchestrations in memory."
)

# Reusing workers must never grant a standalone request the delivery loop.

phases = json.loads((root / "spec/phases.json").read_text())
check_phases(spec, phases)
for path, field, invalid in [
    ("pr-to-ready", "pushed", "code-review"),
    ("pr-to-ready", "clean", "verify-and-merge-pr-to-main"),
    ("pr-to-merge", "fixBudget", "five-combined-ci-and-review"),
    ("issue-to-pr-implementation", "patch", "complete"),
]:
    changed = deepcopy(phases)
    changed["delivery"][path]["review"][field] = invalid
    try:
        check_phases(spec, changed)
    except ValueError:
        continue
    raise AssertionError((path, field, invalid))

for key in phases["delivery"]:
    changed = deepcopy(spec)
    changed["orchestrations"][key]["routes"].append(
        {"from": "code-review", "when": "always", "to": "fix-review-comments"})
    try:
        check_phases(changed, phases)
    except ValueError:
        continue
    raise AssertionError(key + ": unexpected review route accepted")
print("Review consumer policy and route drift rejected.")
