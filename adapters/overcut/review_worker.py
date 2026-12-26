"""Render the six-step review worker. Never execute its checkout or call an agent."""
from hashlib import sha256
import subprocess

from fac_ownership import read
from fac_review_worker import MENTIONS, ROLES, resolve
from fac_workflow import REVIEW
from workflow_shadow import BASE, assemble, bind_prompt, build_shadow

MODEL = "spec/workflows.json#/workflows/code-review"
SCRIPT = "scripts/checkout-pr-head.sh"
SOURCES = {
    BASE + "steps": [MODEL + "/steps", "spec/review-prompts.json#/prompts", "adapters/overcut/" + SCRIPT],
    BASE + "flow": [MODEL + "/steps"],
    BASE + "triggers": [MODEL + "/invocation"],
    "/refs/agents": [MODEL + "/steps/" + path for path in ("2/role", "3/roles", "4/role", "5/roles")],
}
BINDINGS = {name: name.replace("-", "_") for mentions in MENTIONS.values() for name in mentions}
BINDINGS.update({
    "runner": "Overcut",
    "review-receipt": "{{outputs.checkout-pr-head.output.receipt}}",
    "reviewed-head": "{{outputs.checkout-pr-head.output.head}}",
    "original-comment": "{{trigger.trigger.commentBody}}",
    "review-findings": "{{outputs.code-review.message}}",
    "optimized-findings": "{{outputs.optimize-review-item.message}}",
})


def render(graph, prompts, script, agents, baseline):
    clone, checkout, *tasks = graph["steps"]
    actions = {
        clone["key"]: ("git.clone", dict(cloneOptions=dict(depth=clone["depth"], filter=dict(type=clone["filter"]),
            singleBranch=clone["singleBranch"]), repoFullName="{{trigger.repository.fullName}}"), None),
        checkout["key"]: ("script.run", dict(cwd="{{trigger.repository.name}}",
            env=dict(PR_REPO="{{trigger.repository.fullName}}", PR_NUMBER="{{trigger.pullRequest.number}}"),
            script=script, timeoutSeconds=checkout["timeoutSeconds"]), None),
    }
    ids = {role: row["id"] for role, row in zip(ROLES, agents)}
    for step in tasks:
        lines = prompts[step["prompt"]]["lines"]
        if "reviewed-head" in step["inputs"]:
            lines = prompts["head-policy"]["lines"] + lines
        text = bind_prompt(lines, BINDINGS, [BINDINGS[k] for k in step["inputs"]])
        if step["kind"] == "agent":
            action = "agent.run"
            params = dict(agentId=ids[step["role"]], agentEngine="overcut")
        else:
            action = "agent.session"
            params = dict(goal=step["goal"], agentIds=[ids[r] for r in step["roles"]], agentEngine="overcut",
                          exitCriteria=dict(timeLimit=dict(maxDurationMinutes=step["maxMinutes"]),
                                            userSignals=dict(explicit=step["stopSignals"])),
                          listenToComments=step["listenToComments"], keepSessionOpenForComments=step["keepOpen"])
        actions[step["key"]] = (action, params, text)
    rendered = assemble(graph, baseline, agents, actions, "pull_request_labeled", "standalone-review")
    checkout_baseline = next(item for item in baseline["workflow"]["definition"]["steps"]
                             if item["id"] == "checkout-pr-head")
    if "SOURCE_ISSUE" in checkout_baseline["params"]["env"]:
        from compile_issue_pr_handoff import bind_review
        bind_review(rendered, "code-review")
        definition = rendered["workflow"]["definition"]
        trigger, = definition["triggers"]
        saved, = baseline["workflow"]["definition"]["triggers"]
        # Overcut includes these null fields in the published export.
        for key in ("schedule", "slashCommand"):
            if key in saved and saved[key] is None:
                trigger[key] = None
        definition["triggers"] = [{key: trigger[key] for key in (*saved, *trigger) if key in trigger}]
    return rendered


def build(root):
    inputs = [read(root / "spec" / name) for name in
              ("factory.json", "workflows.json", "review-prompts.json", "phases.json", "standalone.json")]
    from fac_severity_prompts import compose
    from review_severity import compiled_skill
    policy = read(root / "spec/review-severity.json")
    compose(inputs[2], policy, compiled_skill(root, policy))
    graph = resolve(*inputs)
    source = root / "adapters/overcut" / SCRIPT
    if source.is_symlink():
        raise ValueError("Unexpected checkout script link")
    raw = source.read_bytes()
    if (not raw or b"{{" in raw or b"\x00" in raw or
            subprocess.run(["bash", "-n"], input=raw, env={}, capture_output=True).returncode):
        raise ValueError("Invalid review checkout script")
    candidate, plan, graph = build_shadow(
        root, inputs[0], graph, SOURCES, "review-workflow-baseline.json",
        lambda g, agents, base: render(g, inputs[2]["prompts"], raw.decode("utf-8"), agents, base),
        ["inherited-access", "caller-head-comparison", "head-at-submission", "review-effects", "runtime-provenance"])
    plan["scriptSha256"] = sha256(raw).hexdigest()
    plan["policySources"] = {key: ("spec/standalone.json#/jobs/" + key if mode == "standalone"
                                  else "spec/phases.json#/delivery/" + key + "/review")
                             for key, mode in graph["callers"].items()}
    return candidate, plan, graph
