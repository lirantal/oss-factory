"""Resolve portable workflow profiles and their callers. No runner calls."""
from fac_plan import digest

WORKER = "automated-ticket-triage"
REVIEW = "code-review"
ROLE = "product-manager"
CALLERS = {"standalone-triage": {"routingLabels": "worker"},
           "issue-to-pr-implementation": {"routingLabels": "parent"}}
ORDER = [("identify-repos", "identify-repository"), ("git-clone", "clone-repository"),
         ("triage-ticket", "agent")]
SLOTS = ["read-issue", "update-issue", "parent-routes"] + ["complete-task"] * 4 + ["original-comment"]


def literal(value):
    return isinstance(value, str) and "{{" not in value and "}}" not in value


def profile(spec, model, worker, bindings, roles, order):
    if (set(model) != {"formatVersion", "workflows"} or type(model["formatVersion"]) is not int
            or model["formatVersion"] != 1 or set(model["workflows"]) != {WORKER, REVIEW}):
        raise ValueError("Unsupported workflow model")
    workflow = model["workflows"][worker]
    recorded = spec["workflows"][worker]
    callers = {k for k, parent in spec["orchestrations"].items() if worker in parent["workflows"]}
    if (set(workflow) != {"invocation", "credentials", "callers", "steps"}
            or workflow["invocation"] != "orchestration-only" or workflow["credentials"] != []
            or workflow["callers"] != bindings or callers != set(bindings)
            or recorded["triggers"] != [] or recorded["credentials"] != [] or recorded["agents"] != roles):
        raise ValueError(f"{worker} invocation, caller or access drift")
    steps = workflow["steps"]
    if (not isinstance(steps, list) or [(s["key"], s["kind"]) for s in steps] != order
            or recorded["executionOrder"] != [dict(key=k, kind=v) for k, v in order]
            or not all(literal(s["name"]) and s["name"].strip() for s in steps)):
        raise ValueError(f"Unexpected {worker} step order, action or name")
    return workflow


def resolve(spec, model, prompt):
    workflow = profile(spec, model, WORKER, CALLERS, [ROLE], ORDER)
    steps = workflow["steps"]
    find, clone, agent = steps
    base = {"key", "kind", "name"}
    if (set(find) != base | {"maxResults", "minConfidence", "hints"}
            or type(find["maxResults"]) is not int or not 1 <= find["maxResults"] <= 3
            or type(find["minConfidence"]) not in (int, float) or not 0 <= find["minConfidence"] <= 1
            or not literal(find["hints"])):
        raise ValueError("Unsupported repository selection")
    if (set(clone) != base | {"repositoryFrom", "branch", "depth", "singleBranch"}
            or clone["repositoryFrom"] != find["key"] or clone["branch"] != "default"
            or type(clone["depth"]) is not int or clone["depth"] != 1 or clone["singleBranch"] is not True):
        raise ValueError("Unsupported repository source or clone policy")
    if (set(agent) != base | {"role", "prompt", "effects"} or agent["role"] != ROLE
            or agent["prompt"] != "ticket-triage"
            or agent["effects"] != ["read-issues", "update-labels", "report-outcome"]):
        raise ValueError("Unsupported triage role, prompt or effects")
    slots = prompt_slots(prompt, agent["prompt"])
    if slots != SLOTS or prompt["lines"][-1] != [{"slot": "original-comment"}]:
        raise ValueError("Missing, misplaced or unknown prompt input")
    return dict(key=WORKER, **workflow, promptDigest=digest(prompt))


def prompt_slots(prompt, key):
    if (set(prompt) != {"formatVersion", "key", "lines"} or type(prompt["formatVersion"]) is not int
            or prompt["formatVersion"] != 1 or prompt["key"] != key
            or not isinstance(prompt["lines"], list)):
        raise ValueError("Unsupported prompt format")
    slots = []
    for line in prompt["lines"]:
        if literal(line):
            continue
        if not isinstance(line, list) or not line:
            raise ValueError("Invalid prompt line")
        for part in line:
            if literal(part):
                continue
            if not isinstance(part, dict) or set(part) != {"slot"}:
                raise ValueError("Invalid prompt fragment")
            slots.append(part["slot"])
    return slots
