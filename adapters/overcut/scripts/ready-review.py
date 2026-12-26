"""Public GitHub receipt check for the Ready fixer. Run isolated, without a PAT."""
from hashlib import sha256
from functools import lru_cache
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def require(ok):
    if not ok:
        raise ValueError("Missing, stale or ambiguous Ready review")


def github(path):
    conn = http.client.HTTPSConnection("api.github.com", timeout=12)
    try:
        conn.request("GET", path, headers={"User-Agent": "oss-factory-review", "Accept": "application/vnd.github+json"})
        r = conn.getresponse()
        require(r.status == 200 and 'rel="next"' not in r.getheader("Link", ""))
        return json.loads(r.read(4000000))
    finally:
        conn.close()


def bot(row):
    user = row["user"]
    return user["type"] == "Bot" and user["login"] == "overcut-ai[bot]" and user["id"] == 214991067


def trusted_delivery_comment(row):
    user = row.get("user") or {}
    return (user.get("id") == 316371 and user.get("login") == "lirantal" and user.get("type") == "User"
            and row.get("created_at") and row.get("created_at") == row.get("updated_at"))


def prior_review_marker(get, repo, number, old, head):
    prefix = f"<!-- fac-verified-review-fix v1 {old} {head} "
    receipt = re.compile(re.escape(prefix) + r"([0-9a-f]{64}) -->\nVerified earlier factory fix for this PR head\.")
    items = get(f"/repos/{repo}/issues/{number}/comments?per_page=100")
    markers = {match[1] for row in items if trusted_delivery_comment(row)
               if (match := receipt.fullmatch(row.get("body") or ""))}
    require(len(markers) == 1)
    return "<!-- fac-review " + markers.pop() + " -->"


def fork_candidates(repo, number, head, instance, label, get=github):
    """Bound inspection after fork delivery. No write token, edits or resolution here."""
    require(instance and re.fullmatch("[a-f0-9]{40}", head))
    require(label in ("pr-to-merge-authorized", "pr-to-ready-authorized"))
    path = "/repos/" + repo + "/pulls/" + number
    pr = get(path)
    require(pr["base"]["repo"]["full_name"] == repo and str(pr["number"]) == number
            and pr["head"]["sha"] == head
            and pr["state"] == "open" and pr["draft"] is False
            and label in [x["name"] for x in pr["labels"]])
    commit = get("/repos/" + repo + "/commits/" + head)
    parent, = commit["parents"]
    old = parent["sha"]
    require(commit["sha"] == head and re.fullmatch("[a-f0-9]{40}", old) and old != head)
    changed = {f["filename"] for f in commit["files"] if f["status"] == "modified" and f.get("patch")}
    reviews = [r for r in get(path + "/reviews?per_page=100") if bot(r)]

    def receipt(sha, marker):
        matches = [r for r in reviews if r["commit_id"] == sha]
        row, = [r for r in matches if marker in (r.get("body") or "").splitlines()]
        require(row == matches[-1] and row["submitted_at"])
        return row

    def current_marker(commit_sha):
        return "<!-- fac-review " + sha256((instance + "/" + commit_sha).encode()).hexdigest() + " -->"

    approval = receipt(head, current_marker(head))
    current_old = current_marker(old)
    if pr["head"]["repo"]["full_name"] != repo and any(
            r["commit_id"] == old and current_old in (r.get("body") or "").splitlines() for r in reviews):
        before = receipt(old, current_old)
    else:
        before = receipt(old, prior_review_marker(get, repo, number, old, head))
    require(approval == reviews[-1] and approval["state"] == "APPROVED"
            and before["state"] in ("APPROVED", "COMMENTED", "CHANGES_REQUESTED")
            and before["submitted_at"] < approval["submitted_at"])
    roots = {r["id"]: r for r in reviews if r["commit_id"] == old
             and r["state"] in ("COMMENTED", "CHANGES_REQUESTED") and r["submitted_at"] <= before["submitted_at"]
             and re.search(r"(?m)^<!-- fac-review [a-f0-9]{64} -->$", r.get("body") or "")}
    rows = get(path + "/comments?per_page=100")
    replies = {r.get("in_reply_to_id") for r in rows}
    candidates = []
    for row in rows:
        origin = roots.get(row["pull_request_review_id"])
        if (origin and bot(row) and row["original_commit_id"] == old and row["path"] in changed
                and row["updated_at"] <= origin["submitted_at"] and row.get("side") == "RIGHT"
                and type(row.get("line")) is int and row["line"] > 0 and not row.get("in_reply_to_id")
                and type(row["id"]) is int and row["id"] not in replies
                and re.match(r"^\[(BLOCKER|MAJOR|MINOR|NIT)\]:?\s+\S", row["body"])):
            candidates.append(row["id"])
    require(len(candidates) == len(set(candidates)))
    return candidates


def scope(repo, number, head, instance, run, get=github, inspection=False):
    require(instance and run and re.fullmatch("[a-f0-9]{40}", head))
    key = sha256((instance + "/" + head).encode()).hexdigest()
    path = "/repos/" + repo + "/pulls/" + number
    pr = get(path)
    require(pr["base"]["repo"]["full_name"] == repo and str(pr["number"]) == number
            and pr["head"]["sha"] == head and pr["state"] == "open" and pr["draft"] is False
            and "pr-to-ready-authorized" in [x["name"] for x in pr["labels"]])
    rows = [r for r in get(path + "/reviews?per_page=100") if bot(r) and r["commit_id"] == head]
    marker = "<!-- fac-review " + key + " -->"
    review, = [r for r in rows if marker in (r.get("body") or "").splitlines()]
    require(review == rows[-1] and review["submitted_at"] and type(review["id"]) is int)
    comments = get(path + "/reviews/" + str(review["id"]) + "/comments?per_page=100")
    # An empty review authenticates this pass. It does not erase prior bot threads.
    prior = {r["id"]: r for r in rows[:-1] if r["state"] in ("COMMENTED", "CHANGES_REQUESTED")
             and re.search(r"(?m)^<!-- fac-review [a-f0-9]{64} -->$", r.get("body") or "")}
    earlier = [r for r in get(path + "/comments?per_page=100")
               if r["pull_request_review_id"] in prior and not r.get("in_reply_to_id")
               and r.get("line") is not None] if prior else []
    allowed, seen = [], set()
    blocker = False
    for row in comments + earlier:
        source = review if row in comments else prior[row["pull_request_review_id"]]
        require(bot(row) and row["pull_request_review_id"] == source["id"] and not row.get("in_reply_to_id")
                and row["original_commit_id"] == head and row["commit_id"] == head
                and row["updated_at"] <= source["submitted_at"] and type(row["id"]) is int and row["id"] not in seen)
        seen.add(row["id"])
        match = re.match(r"^\[(BLOCKER|MAJOR|MINOR|NIT)\]:?\s+\S", row["body"])
        require(match)
        level = match[1]
        require(row["side"] == "RIGHT" and type(row["line"]) is int and row["line"] > 0)
        if level in ("BLOCKER", "MAJOR"):
            require("[Re:" not in row["body"] and re.search(
                r"\bScenario:\s+\S.+?\bImpact:\s+\S.+?\bLikelihood:\s+(ordinary|rare)\b", row["body"], re.I | re.S))
        allowed.append(dict(comment=row["id"], review=source["id"], path=row["path"], line=row["line"], level=level))
        blocker |= source is review and level == "BLOCKER"
    event = "CHANGES_REQUESTED" if blocker else "COMMENTED" if comments else "APPROVED"
    require((allowed or (inspection and event == "APPROVED")) and review["state"] == event)
    evidence = [key, run, repo, number, review["id"], allowed, [r["body"] for r in comments + earlier]]
    return dict(mode="ready-high", review=review["id"], allowed=allowed,
                fingerprint=sha256(json.dumps(evidence).encode()).hexdigest())


def check_patch(plan, head, fixed):
    def diff(*args):
        return subprocess.check_output(["git", "diff", "--no-ext-diff", "--no-textconv", *args])
    files = {x["path"] for x in plan["allowed"]}
    changed = diff("--name-only", "-z", head, fixed).decode().split("\0")[:-1]
    require(changed and set(changed) <= files and not diff("--summary", head, fixed))
    for path in changed:
        patch = diff("--unified=0", head, fixed, "--", ":(literal)" + path).decode()
        ranges = re.findall(r"^@@ -(\d+)(?:,(\d+))? \+", patch, re.M)
        require(ranges)
        for offset, count in ranges:
            left = int(offset)
            right = left + max(1, int(count or 1)) - 1
            require(any(x["path"] == path and left - 1 <= x["line"] <= right + 1 for x in plan["allowed"]))


# Only these fixed strings may enter the instruction slot. Never interpolate PR data here.
COMMON = (
    "Consider every unresolved, non-outdated thread on the current head including prior reviews. "
    "All severities are eligible, including MINOR and NIT. Severity alone never excludes a thread. "
    "A concrete missing regression assertion is actionable when safe and in scope. "
    "Read all pages. Deduplicate by thread ID and group overlapping fixes. "
    "Assess each finding on its merits. Skip obsolete, already addressed or unrelated work. "
    "Edit only clear, safe, scoped findings from the plan. Defer ambiguous requests."
)
POLICIES = {
    "existing": "Policy existing. " + COMMON,
    # Keep the deployed binding name to avoid an unrelated parameter migration.
    "ready-high": "Policy ready-high (legacy binding name). " + COMMON + (
        " Intersect the verified candidate list with live open threads. Match each selected root comment ID "
        "(GitHub database ID or comment URL), its own review ID, file, line and severity. "
        "Skip resolved or outdated candidates. Change only hunks at selected lines. "
        "If no selected thread is still open, leave the checkout unchanged."
    ),
}


def main():
    mode = os.environ["REVIEW_SCOPE"]
    require(mode in POLICIES)
    out = Path(os.environ["OC_OUTPUT_FILE"])
    get = lru_cache(maxsize=8)(github)
    candidates = []
    label = os.environ.get("REVIEW_LABEL")
    if len(sys.argv) == 2 and label == ("pr-to-ready-authorized" if mode == "ready-high" else "pr-to-merge-authorized"):
        try:
            candidates = fork_candidates(os.environ["PR_REPO"], os.environ["PR_NUMBER"], sys.argv[1],
                                         os.environ["ORCHESTRATION_INSTANCE_ID"], label, get)
        except (ValueError, KeyError, TypeError, IndexError, OSError, http.client.HTTPException):
            # Missing evidence never grants resolution or expands the edit selection.
            candidates = []
    if mode == "existing":
        plan = dict(mode=mode, fingerprint="existing")
    else:
        plan = scope(os.environ["PR_REPO"], os.environ["PR_NUMBER"], sys.argv[1],
                     os.environ["ORCHESTRATION_INSTANCE_ID"], os.environ["AGENT_RUN_ID"], get, bool(candidates))
    if len(sys.argv) == 3:
        require(plan["fingerprint"] == os.environ["REVIEW_FINGERPRINT"])
        if mode == "ready-high":
            check_patch(plan, sys.argv[1], sys.argv[2])
    else:
        out.write_text(json.dumps(dict(json.loads(out.read_text()), review=plan, fixPolicy=POLICIES[mode],
                                       forkInspection=json.dumps(candidates),
                                       selection=json.dumps(plan, separators=(",", ":")))))


if __name__ == "__main__":
    main()
