"""Review worker intent. Resolve caller policy separately from the worker's effects."""
from fac_plan import digest
from fac_standalone import KEY, resolve as standalone, valid_identity
from fac_workflow import REVIEW, literal, profile, prompt_slots
from review_phase import ISSUE, MERGE, READY, resolve as delivery

ORDER = [("git-clone", "clone-repository"), ("checkout-pr-head", "script"),
         ("prepare-review-plan", "agent"), (REVIEW, "agent-session"),
         ("optimize-review-item", "agent"), ("submit-review", "agent-session")]
CALLERS = {KEY: "standalone", ISSUE: "delivery", READY: "delivery", MERGE: "delivery"}
ROLES = ["senior-developer", "code-reviewer", "technical-writer"]
INPUTS = {"prepare-review-plan": ["reviewed-head", "original-comment"], REVIEW: ["reviewed-head"],
          "optimize-review-item": ["review-findings"], "submit-review": ["reviewed-head", "optimized-findings", "review-receipt"]}
# These are mentions in the historical prompt (including prohibitions), never tool grants.
MENTIONS = {
    "prepare-review-plan": {"get-pull-request-diff"},
    REVIEW: {"append-scratchpad", "submit-review", "task-completed", "update-status"},
    "optimize-review-item": {"code-search", "list-scratchpads", "read-file", "read-scratchpad",
                             "runner", "task-completed", "update-status", "write-scratchpad"},
    "submit-review": {"add-comment-to-pull-request", "add-pull-request-review-thread", "code-search",
                      "delegate-to-sub-agent", "get-pull-request-diff", "get-pull-request-diff-line-numbers",
                      "list-dir", "list-scratchpads", "read-file", "read-scratchpad", "run-terminal-cmd",
                      "submit-review", "task-completed", "update-status"},
}


def resolve(spec, model, bundle, phases, jobs):
    worker = profile(spec, model, REVIEW, CALLERS, ROLES, ORDER)
    parents = delivery(spec, phases)["parents"]
    single = standalone(spec, jobs)["job"]
    policies = {key: row["policy"] for key, row in parents.items()}
    policies[KEY] = dict(entry="authorized-in-scope", completion=single["completion"])
    if set(policies) != set(CALLERS) or single["worker"] != REVIEW:
        raise ValueError("Unresolved Review callers")
    clone, checkout, *agents = worker["steps"]
    if (digest(clone) != digest(dict(key="git-clone", name=clone["name"], kind="clone-repository",
                                   repositoryFrom="event.repository", depth=1, singleBranch=True, filter="blob:none"))
            or digest(checkout) != digest(dict(key="checkout-pr-head", name=checkout["name"], kind="script",
                                              script="checkout-pr-head", workingDirectory="repository",
                                              inputs=["event.repository", "event.pr.number"], outputs=["head", "review-receipt"],
                                              timeoutSeconds=100))):
        raise ValueError("Unexpected review repository or checkout binding")
    if (set(bundle) != {"formatVersion", "prompts"} or type(bundle["formatVersion"]) is not int
            or bundle["formatVersion"] != 1 or set(bundle["prompts"]) != {"head-policy", *INPUTS}):
        raise ValueError("Unsupported review prompts")
    prompts = bundle["prompts"]
    shared = prompt_slots(prompts["head-policy"], "head-policy")
    if shared != ["reviewed-head"] or len(prompts["head-policy"]["lines"]) != 1:
        raise ValueError("Expected a single head policy")
    for step in agents:
        key = step["key"]
        submit = key == "submit-review"
        fields = {"key", "name", "kind", "prompt", "inputs"}
        if submit:
            fields.add("effects")
            if step["effects"] != ["post-review-threads", "submit-review"]:
                raise ValueError("Unexpected review effects")
        if step["kind"] == "agent-session":
            fields.update(("goal", "roles", "maxMinutes", "stopSignals", "listenToComments", "keepOpen"))
            if (step["roles"] != ([ROLES[1], ROLES[0], ROLES[2]] if submit else [ROLES[1]])
                    or type(step["maxMinutes"]) is not int or step["maxMinutes"] != (30 if submit else 10)
                    or not literal(step["goal"]) or not step["goal"].strip()
                    or step["stopSignals"] != ["/done", "thanks"] or step["listenToComments"] is not submit
                    or step["keepOpen"] is not False):
                raise ValueError("Unexpected review session settings")
        else:
            fields.add("role")
            if step["role"] != (ROLES[0] if key == "prepare-review-plan" else ROLES[1]):
                raise ValueError("Unexpected review role")
        slots = prompt_slots(prompts[key], key)
        inputs = (shared if "reviewed-head" in INPUTS[key] else []) + [s for s in slots if s not in MENTIONS[key]]
        if (set(step) != fields or step["prompt"] != key or step["inputs"] != INPUTS[key] or inputs != INPUTS[key]
                or not MENTIONS[key] <= set(slots)):
            raise ValueError("Unexpected review prompt or data flow")
    return dict(key=REVIEW, **worker, policies=policies, promptDigest=digest(bundle))


def completed_review(graph, caller, identity, worker, submissions):
    """Reference check for normalized evidence only. This never issues or authorizes a review."""
    if (caller not in graph["callers"] or not valid_identity(identity, review=True) or not isinstance(worker, dict)
            or not isinstance(submissions, list) or len(submissions) != 1
            or not isinstance(submissions[0], dict)):
        return False
    receipt = submissions[0]
    head = identity.get("head")
    return (worker.get("producer") == REVIEW and worker.get("success") is True and worker.get("final") is True
            and digest(worker.get("identity")) == digest(identity) == digest(receipt.get("identity"))
            and worker.get("checkout") == head == worker.get("beforePost")
            and receipt.get("caller") == caller and receipt.get("success") is True
            and receipt.get("step") == graph["steps"][-1]["key"]
            and receipt.get("event") in ("COMMENT", "REQUEST_CHANGES", "APPROVE"))
