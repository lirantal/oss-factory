"""Render the shared ticket triage workflow in shadow."""
from fac_ownership import read
from fac_workflow import WORKER, resolve
from workflow_shadow import BASE, assemble, bind_prompt, build_shadow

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


def render(graph, prompt, agents, baseline):
    if [p["key"] for p in baseline["refs"]["contextParameters"]] != [PARAMETER]:
        raise ValueError("Missing routing context")
    find, clone, triage = graph["steps"]
    text = bind_prompt(prompt["lines"], BINDINGS, [BINDINGS["parent-routes"], BINDINGS["original-comment"]])
    actions = {
        find["key"]: ("repo.identify", dict(maxResults=find["maxResults"],
            minConfidence=find["minConfidence"], identificationHints=find["hints"]), None),
        clone["key"]: ("git.clone", dict(branch="", cloneOptions=dict(
            depth=clone["depth"], singleBranch=clone["singleBranch"]),
            repoFullName="{{outputs." + clone["repositoryFrom"] + "}}"), None),
        triage["key"]: ("agent.run", dict(agentId=agents[0]["id"], agentEngine="overcut"), text),
    }
    return assemble(graph, baseline, agents, actions, "issue_labeled", "standalone-triage")


def build(root):
    spec, model, prompt = [read(root / "spec" / name) for name in
                           ("factory.json", "workflows.json", "triage-prompt.json")]
    graph = resolve(spec, model, prompt)
    params = [p for p in spec["parameters"] if p["key"] == PARAMETER]
    if len(params) != 1:
        raise ValueError("Ambiguous routing parameter")
    param = params[0]
    if param["default"] != "false" or param["overrides"] != {"issue-to-pr-implementation": "true"}:
        raise ValueError("Routing parameter drift")
    values = {}
    for key, binding in graph["callers"].items():
        value = param["overrides"].get(key, param["default"])
        if (value == "true") != (binding["routingLabels"] == "parent"):
            raise ValueError("Caller label ownership mismatch")
        values[key] = value
    adapter = root / "adapters/overcut"
    row = read(adapter / "index.json")["workflows"][WORKER]
    definition = read(adapter / row["file"])["workflow"]["definition"]
    sources = {key: value for key, value in SOURCES.items() if key != BASE + "flow" or "flow" in definition}
    return build_shadow(root, spec, graph, sources, "triage-workflow-baseline.json",
                        lambda g, agents, base: render(g, prompt, agents, base),
                        ["inherited-access", "repository-selection", "agent-label-effects", "runtime-provenance"],
                        parameters=values)
