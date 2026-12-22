"""Offline severity contract. Callers supply independently verified evidence, never raw PR text."""
from fac_plan import digest
from fac_review_worker import completed_review
from review_phase import READY, MERGE

LEVELS = ("BLOCKER", "MAJOR", "MINOR", "NIT")


def validate(policy):
    if (set(policy) != {"formatVersion", "skill", "severity", "legacy", "events", "autoFix"}
            or type(policy["formatVersion"]) is not int or policy["formatVersion"] != 1
            or tuple(policy["severity"]) != LEVELS
            or not all(text(v) and "{" not in v and "}" not in v for v in policy["severity"].values())
            or policy["legacy"] != {"CRITICAL": "BLOCKER", "SUGGESTION": "NIT", "PRAISE": None}
            or policy["events"] != dict(BLOCKER="REQUEST_CHANGES", MAJOR="COMMENT", MINOR="COMMENT",
                                        NIT="COMMENT", empty="APPROVE")
            or type(policy["autoFix"]["combinedAttempts"]) is not int
            or policy["autoFix"] != dict(callers=[READY, MERGE], eligible=list(LEVELS),
                                         combinedAttempts=5)):
        raise ValueError("Unsupported severity or Ready policy")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def canonical(policy, label):
    if not text(label):
        raise ValueError("Missing severity")
    level = label.strip().upper()
    if level in policy["legacy"]:
        return policy["legacy"][level]
    if level not in LEVELS:
        raise ValueError("Unknown severity")
    return level


def calibrate(finding):
    """Apply the rubric to human-labeled consequences, without pretending to evaluate an LLM."""
    if (finding.get("likelihood") not in ("ordinary", "rare")
            or not all(text(finding.get(k)) for k in ("scenario", "userImpact"))):
        raise ValueError("Unsupported finding")
    return {"serious": "BLOCKER", "significant": "MAJOR", "limited": "MINOR",
            "optional": "NIT"}[finding["impact"]]


def ready_route(policy, graph, identity, worker, submissions, evidence):
    """One pass. A clean result returns to the parent's checks and never authorizes a write."""
    validate(policy)
    stop = dict(next="hold", threads=[], attemptsUsed=0)
    if not isinstance(evidence, dict) or not completed_review(graph, READY, identity, worker, submissions):
        return stop
    receipt = submissions[0]
    attempts = evidence.get("combinedAttempts")
    findings = receipt.get("findings")
    if (digest(evidence.get("identity")) != digest(identity)
            or not all(evidence.get(k) is True for k in ("authorized", "inScope", "openNonDraft",
                                                  "freshAttempt", "directReview", "verifiedBot", "complete"))
            or identity["head"] != evidence.get("liveHead") or identity["head"] != evidence.get("greenHead")
            or type(attempts) is not int or not 0 <= attempts <= policy["autoFix"]["combinedAttempts"]
            or not isinstance(findings, list) or not isinstance(evidence.get("threads"), dict)
            or not text(receipt.get("reviewId")) or receipt["reviewId"] != evidence.get("reviewId")):
        return stop
    seen, levels, targets = set(), set(), []
    for row in findings:
        if not isinstance(row, dict):
            return stop
        key = row.get("threadId")
        if not text(key) or key in seen:
            return stop
        seen.add(key)
        # The trusted view covers this exact submission, not unrelated threads or quoted labels.
        current = evidence["threads"].get(key)
        if (not isinstance(current, dict) or current.get("current") is not True
                or current.get("head") != identity["head"] or current.get("reviewId") != receipt["reviewId"]
                or digest(current.get("finding")) != digest(row)):
            return stop
        try:
            level = canonical(policy, row.get("importance"))
        except ValueError:
            return stop
        if level is None:
            continue
        levels.add(level)
        if level in policy["autoFix"]["eligible"]:
            if current.get("actionable") is False and level in ("MINOR", "NIT"):
                continue
            if (row.get("likelihood") not in ("ordinary", "rare")
                    or not all(text(row.get(k)) for k in ("scenario", "userImpact"))
                    or current.get("actionable") is not True or current.get("scoped") is not True
                    or current.get("unresolved") is not True):
                return stop
            targets.append(key)
    highest = next((v for v in LEVELS if v in levels), "empty")
    if seen != evidence["threads"].keys() or receipt["event"] != policy["events"][highest]:
        return stop
    if targets:
        if attempts == policy["autoFix"]["combinedAttempts"]:
            return stop
        return dict(next="fix-review-comments", threads=targets, attemptsUsed=1)
    return dict(next="check-ready-evidence", threads=[], attemptsUsed=0)
