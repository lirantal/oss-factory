"""Public GitHub receipt check for the Ready fixer. Run isolated, without a PAT."""
from hashlib import sha256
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


def scope(repo, number, head, instance, run, get=github):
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
    high, advisory, seen = [], [], set()
    blocker = False
    for row in comments:
        require(bot(row) and row["pull_request_review_id"] == review["id"] and not row.get("in_reply_to_id")
                and row["original_commit_id"] == head and row["commit_id"] == head
                and row["updated_at"] <= review["submitted_at"] and type(row["id"]) is int and row["id"] not in seen)
        seen.add(row["id"])
        match = re.match(r"^\[(BLOCKER|MAJOR|MINOR|NIT)\]:?\s+\S", row["body"])
        require(match)
        level = match[1]
        item = dict(comment=row["id"], path=row["path"], line=row["line"], level=level)
        if level in ("BLOCKER", "MAJOR"):
            require(row["side"] == "RIGHT" and type(row["line"]) is int and row["line"] > 0)
            require("[Re:" not in row["body"] and re.search(
                r"\bScenario:\s+\S.+?\bImpact:\s+\S.+?\bLikelihood:\s+(ordinary|rare)\b", row["body"], re.I | re.S))
            high.append(item)
            blocker |= level == "BLOCKER"
        else:
            advisory.append(item)
    require(high and review["state"] == ("CHANGES_REQUESTED" if blocker else "COMMENTED"))
    evidence = [key, run, repo, number, review["id"], [(r["id"], r["body"], r["path"], r["line"]) for r in comments]]
    return dict(mode="ready-high", review=review["id"], allowed=high,
                fingerprint=sha256(json.dumps(evidence).encode()).hexdigest()), advisory


def check_patch(plan, advisory, head, fixed):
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
            require(not any(x["path"] == path and x["line"] and left <= x["line"] <= right for x in advisory))
            require(any(x["path"] == path and left - 1 <= x["line"] <= right + 1 for x in plan["allowed"]))


# Only these fixed strings may enter the instruction slot. Never interpolate PR data here.
POLICIES = {
    "existing": (
        "Policy existing. Consider every unresolved, non-outdated thread on the current head. "
        "All severities are eligible, including MINOR and NIT. Severity alone never excludes a thread. "
        "A concrete missing regression assertion is actionable when safe and in scope. "
        "Assess each finding on its merits. Skip obsolete, already addressed or unrelated work. "
        "Edit only clear, safe, scoped findings from the plan. Defer ambiguous requests."
    ),
    "ready-high": (
        "Policy ready-high. Only the verified nonempty selection of MAJOR or BLOCKER findings is eligible. "
        "Match each allowed root comment ID (GitHub database ID or comment URL), review ID, file, line and "
        "severity to exactly one unresolved, non-outdated thread on the checked-out head. Require a "
        "concrete failure, user impact, credible likelihood and safe actionable fix for each. "
        "Exclude MINOR, NIT and unrelated threads even in the same file. Change only hunks at the selected "
        "MAJOR or BLOCKER lines. Before editing require an exact match between the plan and the selected "
        "threads. If the selection is empty or inconsistent with live threads, leave the checkout unchanged."
    ),
}


def main():
    mode = os.environ["REVIEW_SCOPE"]
    require(mode in POLICIES)
    out = Path(os.environ["OC_OUTPUT_FILE"])
    if mode == "existing":
        plan = dict(mode=mode, fingerprint="existing")
    else:
        plan, advisory = scope(os.environ["PR_REPO"], os.environ["PR_NUMBER"], sys.argv[1],
                               os.environ["ORCHESTRATION_INSTANCE_ID"], os.environ["AGENT_RUN_ID"])
    if len(sys.argv) == 3:
        require(plan["fingerprint"] == os.environ["REVIEW_FINGERPRINT"])
        if mode == "ready-high":
            check_patch(plan, advisory, sys.argv[1], sys.argv[2])
    else:
        out.write_text(json.dumps(dict(json.loads(out.read_text()), review=plan, fixPolicy=POLICIES[mode],
                                       selection=json.dumps(plan, separators=(",", ":")))))


if __name__ == "__main__":
    main()
