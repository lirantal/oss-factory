"""Check the design against the portable graph. Never dispatch work from this module."""

REVIEW = "code-review"
FIX = "fix-review-comments"
ISSUE = "issue-to-pr-implementation"
READY = "pr-to-ready"
MERGE = "pr-to-merge"

# Only one review-to-fix transition is universal. Re-entry belongs to the caller.
COMMON = (REVIEW, "actionable-findings", FIX)
BOUNDARIES = {
    ISSUE: {
        ("create-pr-from-design", "implementation-pr-created", REVIEW),
        (FIX, "head-changed", REVIEW),
        (REVIEW, "marked-paperlens-remediation", "snyk-evo-verify-security-fix"),
    },
    READY: set(),
    MERGE: {
        (REVIEW, "fresh-approval-on-current-head-with-zero-actionable-findings",
         "verify-and-merge-pr-to-main"),
    },
}


# Safety assertions are deliberately independent of the authored graph.
CALLER = {
    ISSUE: {"entry": "linked-implementation-pr", "security": "verify-marked-current-head"},
    READY: {"entry": "green-current-head"},
    MERGE: {"entry": "green-current-main", "extraWaitWindows": 1},
}
EVIDENCE = "event actor authorization repository item scope head instance attempt producer".split()
INTAKE_STEPS = ("collect-intake-security", "assess-intake-security", "validate-intake-security")
INTAKE_EDGES = {
    (INTAKE_STEPS[0], "ready", INTAKE_STEPS[1]),
    (INTAKE_STEPS[1], "sealed", INTAKE_STEPS[2]),
    (INTAKE_STEPS[2], "clear-current-assessment", "assess-repository-scope"),
}
PROGRESS = "check-issue-progress"
BOUNDED_TRIAGE = "assess-preclassified-issue"
CHECKPOINT_INTAKE = (INTAKE_STEPS[2], "clear-current-assessment", PROGRESS)
INTAKE_TO_SCOPE = (INTAKE_STEPS[2], "clear-current-assessment", "assess-repository-scope")
LIMITS = {ISSUE: (16, 3), READY: (29, 12), MERGE: (31, 12)}
ADJACENT = {
    ISSUE: {("assess-repository-scope", "verified-in-scope", "automated-ticket-triage")},
    READY: set(),
    MERGE: {("verify-and-merge-pr-to-main", "checks-still-pending-and-additional-window-available",
             "verify-and-merge-pr-to-main")},
}


for caller in (READY, MERGE):
    BOUNDARIES[caller].update({
        ("verify-ci", "ci-green", REVIEW),
        (FIX, "confirmed-push", "verify-ci"),
        (FIX, "fork-permission-denied", "deliver-fork-fix"),
    })
    ADJACENT[caller].update({
        ("assess-repository-scope", "verified-in-scope", "verify-ci"),
        ("verify-ci", "failed-ci-jobs", "fix-ci-failures"),
        ("fix-ci-failures", "fork-permission-denied", "deliver-fork-fix"),
        ("fix-ci-failures", "confirmed-push", "verify-ci"),
        ("deliver-fork-fix", "verified-fork-push", "verify-ci"),
    })


def check_phases(spec, model):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    require(set(model) == {"formatVersion", "definitions", "delivery"}
            and type(model["formatVersion"]) is int and model["formatVersion"] == 1,
            "Unsupported phase format")
    definitions = model["definitions"]
    require(set(definitions) == {"scope", "triage", "plan", "implement", "review", "security", "ci", "fork", "merge"},
            "Unexpected phase keys")
    for phase, definition in definitions.items():
        fields = {"name", "workflows"} | ({"pass"} if phase == "review" else set())
        require(set(definition) == fields and isinstance(definition["workflows"], list) and definition["workflows"]
                and all(w in spec["workflows"] for w in definition["workflows"]),
                "Invalid phase or workflow reference")
    rule = definitions["review"]["pass"]
    require(set(rule) == {"when", "maxFixes", "blocked", "eligibility", "evidence"}
            and rule["when"] == COMMON[1] and rule["blocked"] == "stop-and-explain"
            and type(rule["maxFixes"]) is int and rule["maxFixes"] == 1
            and rule["eligibility"] in ("clear-scoped-current", "reproduced-clear-scoped-current")
            and rule["evidence"] == EVIDENCE, "Invalid Review contract")
    standalone = spec["orchestrations"]["standalone-review"]
    require(standalone["workflows"] == ["github-issue-intake", "assess-repository-scope", REVIEW]
            and all(FIX not in (r["from"], r["to"]) for r in standalone["routes"]),
            "Standalone review must remain review-only")
    require(spec["merge"]["maxFixPasses"] == 5 and spec["merge"]["additionalWaitWindows"] == 1,
            "Merge repair or wait policy drift")
    members = definitions["review"]["workflows"]
    require(members == [REVIEW, FIX], "Review must contain only review and its fixer")
    require(set(model["delivery"]) == set(BOUNDARIES), "Unexpected Review consumers")
    for key, binding in model["delivery"].items():
        reassess = key == MERGE and spec["merge"].get("reassessVerifiedFixes", False)
        parent = spec["orchestrations"][key]
        require(set(binding) == {"authorization", "phases", "review"}
                and len(set(binding["phases"])) == len(binding["phases"])
                and all(p in definitions for p in binding["phases"]), f"{key}: invalid phase binding")
        flat = [w for phase in binding["phases"] for w in definitions[phase]["workflows"]]
        require(len(flat) == len(set(flat)) and "review" in binding["phases"] and sorted(flat) == sorted(parent["workflows"]),
                f"{key}: phase membership drift")
        require(parent["limits"]["maxParallelSteps"] == 1, f"{key}: review requires serial execution")
        auth = binding["authorization"]
        expected = {ISSUE: "github-issue-intake", READY: "authorize-pr-to-ready", MERGE: "authorize-pr-to-merge"}
        require(auth == expected[key] and auth not in flat and spec["workflows"][auth]["triggers"],
                f"{key}: invalid upstream authorization")
        routes = [(r["from"], r["when"], r["to"]) for r in parent["routes"]]
        edges = [edge for edge in routes if edge[0] in members or edge[2] in members]
        boundaries = BOUNDARIES[key] | {COMMON}
        if reassess:
            boundaries = (boundaries - {(FIX, "confirmed-push", "verify-ci")}) | {
                (FIX, "verified-fix-delivery", INTAKE_STEPS[0]),
                (FIX, "no-changes", "verify-and-merge-pr-to-main"),
            }
        require(sorted(edges) == sorted(boundaries), f"{key}: Review boundary drift")
        split = tuple(parent["workflows"][:3]) == INTAKE_STEPS
        checkpoint = key == ISSUE and PROGRESS in flat
        require(not checkpoint or (split and BOUNDED_TRIAGE in flat), f"{key}: incomplete checkpoint route")
        adjacent = ADJACENT[key] | (INTAKE_EDGES if split else set())
        if checkpoint:
            adjacent = (adjacent - {INTAKE_TO_SCOPE}) | {
                CHECKPOINT_INTAKE,
                (PROGRESS, "scope", "assess-repository-scope"),
                (PROGRESS, "triage", BOUNDED_TRIAGE),
                (PROGRESS, "full-triage", "automated-ticket-triage"),
                (BOUNDED_TRIAGE, "full-triage", "automated-ticket-triage"),
            }
        expected_steps, expected_repeats = LIMITS[key]
        if reassess:
            require(split, "Merge fix reassessment requires split intake workflows")
            adjacent -= {("fix-ci-failures", "confirmed-push", "verify-ci"),
                         ("deliver-fork-fix", "verified-fork-push", "verify-ci")}
            adjacent |= {
                (worker, "verified-fix-delivery", INTAKE_STEPS[0])
                for worker in ("fix-ci-failures", "deliver-fork-fix")
            }
            adjacent |= {
                (INTAKE_STEPS[2], "verified-fix-intake-clear", "verify-ci"),
                (INTAKE_STEPS[2], "verified-fix-intake-blocked", "verify-and-merge-pr-to-main"),
            }
            expected_steps += len(INTAKE_STEPS) * spec["merge"]["maxFixPasses"] + 1
        require(len(set(routes)) == len(routes) and adjacent <= set(routes)
                and all(a in flat and b in flat for a, _, b in routes)
                and (key == ISSUE or len(routes) == len(edges) + len(adjacent)),
                f"{key}: invalid adjacent routes")
        limits = parent["limits"]
        require((limits["maxSteps"], limits["maxRepeatsPerWorkflow"]) ==
                (expected_steps + (3 if split else 0) + (2 if checkpoint else 0), expected_repeats)
                and len(parent["entries"]) == 1
                and parent["entries"][0]["first"] == (INTAKE_STEPS[0] if split else "assess-repository-scope"),
                f"{key}: entry or limits drift")
        policy = binding["review"]
        fields = {"pushed", "patch", "fixBudget", "clean"} | set(CALLER[key])
        if key == READY:
            fields.add("report")
            require(policy.get("report") in ("evidence-and-outstanding-checks", "include-check-links"),
                    "Missing Ready evidence")
        require(set(policy) == fields and all(type(policy[k]) is type(v) and policy[k] == v
                                              for k, v in CALLER[key].items()), f"{key}: caller drift")
        pushed = INTAKE_STEPS[0] if reassess else "verify-ci" if key in (READY, MERGE) else REVIEW
        require(policy["pushed"] == pushed,
                f"{key}: incorrect post-push route")
        require(policy["clean"] == {ISSUE: "check-issue-completion", READY: "check-ready-evidence",
                                    MERGE: "verify-and-merge-pr-to-main"}[key],
                f"{key}: incorrect completion authority")
        require(policy["fixBudget"] == {ISSUE: "remaining-instance-limits", READY: "five-combined-ci-and-review",
                                        MERGE: "five-combined-ci-and-review"}[key], f"{key}: fix budget drift")
        require(policy["patch"] == ("block-unless-eligible-for-fork-delivery" if key in (READY, MERGE)
                                    else "await-application"), f"{key}: invalid patch policy")


def resolve(spec, model):
    """Expand only delivery consumers. Runtime back edges never expand another phase."""
    check_phases(spec, model)
    shared = model["definitions"]["review"]
    parents = {}
    consumers = {}
    for key in BOUNDARIES:
        binding = model["delivery"][key]
        parent = spec["orchestrations"][key]
        for worker in [binding["authorization"], *parent["workflows"]]:
            consumers.setdefault(worker, []).append(key)
        parents[key] = {
            "source": f"spec/phases.json#/delivery/{key}",
            "manifest": f"spec/factory.json#/orchestrations/{key}",
            "authorization": binding["authorization"], "entry": parent["entries"],
            "policy": binding["review"], "limits": parent["limits"],
            "fixers": [FIX, "fix-ci-failures"] if key in (READY, MERGE) else [FIX],
            "fixLimit": {"five-combined-ci-and-review": 5,
                         "remaining-instance-limits": None}[binding["review"]["fixBudget"]],
            "transitions": parent["routes"], "routing": "supervisor guidance",
            "constraints": ["first workflow", "allowed workflows", "instance limits"],
            "checks": ["authorization", "scope"] + {
                ISSUE: ["security verification for marked issues"],
                READY: ["CI on exact head", "direct producer for fork delivery"],
                MERGE: ["CI on exact head", "direct producer for fork delivery",
                        "approval, checks, branch rules and expected-SHA merge"],
            }[key],
        }
    return {
        "source": "spec/phases.json#/definitions/review", "review": shared,
        "effects": {REVIEW: ["post review"], FIX: ["push existing branch or post patch"]},
        "parents": parents, "consumers": consumers,
        "credentials": {w: spec["workflows"][w]["credentials"] for w in consumers},
    }
