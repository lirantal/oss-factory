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
    READY: {
        ("verify-ci", "ci-green", REVIEW),
        (FIX, "confirmed-push", "verify-ci"),
        (FIX, "fork-permission-denied", "deliver-fork-fix"),
    },
    MERGE: {
        ("assess-repository-scope", "verified-in-scope", REVIEW),
        (FIX, "fix-pushed-or-contributor-applied-patch", REVIEW),
        (REVIEW, "fresh-approval-on-current-head-with-zero-actionable-findings",
         "verify-and-merge-pr-to-main"),
        ("verify-and-merge-pr-to-main", "head-changed", REVIEW),
    },
}


def check_phases(spec, model):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    definitions = model["definitions"]
    members = definitions["review"]["workflows"]
    require(members == [REVIEW, FIX], "Review must contain only review and its fixer")
    require(set(model["delivery"]) == set(BOUNDARIES), "Unexpected Review consumers")
    for key, binding in model["delivery"].items():
        parent = spec["orchestrations"][key]
        flat = [w for phase in binding["phases"] for w in definitions[phase]["workflows"]]
        require("review" in binding["phases"] and sorted(flat) == sorted(parent["workflows"]),
                f"{key}: phase membership drift")
        require(parent["limits"]["maxParallelSteps"] == 1, f"{key}: review requires serial execution")
        auth = binding["authorization"]
        expected = {ISSUE: "github-issue-intake", READY: "authorize-pr-to-ready", MERGE: "authorize-pr-to-merge"}
        require(auth == expected[key] and auth not in flat and spec["workflows"][auth]["triggers"],
                f"{key}: invalid upstream authorization")
        edges = [(r["from"], r["when"], r["to"]) for r in parent["routes"]
                 if r["from"] in members or r["to"] in members]
        require(sorted(edges) == sorted(BOUNDARIES[key] | {COMMON}), f"{key}: Review boundary drift")
        policy = binding["review"]
        require(policy["pushed"] == ("verify-ci" if key == READY else REVIEW),
                f"{key}: incorrect post-push route")
        require(policy["clean"] == {ISSUE: "check-issue-completion", READY: "check-ready-evidence",
                                    MERGE: "verify-and-merge-pr-to-main"}[key],
                f"{key}: incorrect completion authority")
        require(policy["fixBudget"] == {ISSUE: "remaining-instance-limits", READY: "five-combined-ci-and-review",
                                        MERGE: "two-review-fixes"}[key], f"{key}: fix budget drift")
        require(policy["patch"] == ("block-unless-eligible-for-fork-delivery" if key == READY
                                    else "await-application"), f"{key}: invalid patch policy")
