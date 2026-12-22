"""Private calendar canary only. Pure evidence checks and a repository-free repair script."""
from hashlib import sha256
from pathlib import Path

from fac_severity import ready_route
from review_phase import READY
from review_receipt import encode
from review_cycle_fixture import SOURCE, FIXED

MAJOR = "[MAJOR] Printing a normal week drops Monday and hides its appointments. Include the first day in the returned list."
NIT = "[NIT] The local n obscures the row count. Consider a descriptive name or returning len(rows) directly."


def rows(connection, count):
    if connection["totalCount"] != count or len(connection["nodes"]) != count:
        raise ValueError("Incomplete or unexpected connection")
    return connection["nodes"]


def batch(policy, graph, target, repo, receipt, ci):
    """Join an independently pinned dispatch, Actions submission receipt and fresh GitHub reads."""
    pr = repo["pullRequest"]
    head = target["head"]
    if (repo["databaseId"] != target["repoId"] or repo["nameWithOwner"] != target["repo"]
            or repo["isPrivate"] is not True or repo["isArchived"] is not False
            or pr["headRepository"]["databaseId"] != target["repoId"] or pr["author"]["login"] != target["owner"]
            or pr["state"] != "OPEN" or pr["isDraft"] is not False or pr["number"] != target["pr"]
            or pr["headRefName"] != "work/calendar" or pr["baseRefName"] != "main"
            or pr["baseRefOid"] != target["base"] or pr["headRefOid"] != head or pr["changedFiles"] != 1
            or ci != dict(id=target["ci"], head=head, status="completed", conclusion="success",
                          name="Calendar CI", branch="work/calendar", repoId=target["repoId"])):
        raise ValueError("Target or CI changed")
    review, = rows(pr["reviews"], 1)
    bot = dict(login="github-actions", __typename="Bot", id=target["bot"])
    if (review["author"] != bot or review["state"] != "COMMENTED" or review["commit"]["oid"] != head
            or receipt["head"] != head or receipt["review"] != review["id"]
            or receipt["databaseId"] != review["databaseId"] or len(set(receipt["comments"])) != 2
            or len(receipt["comments"]) != 2):
        raise ValueError("Unmatched submission")
    identity = dict(kind="pr", repository=target["repo"], number=target["pr"], head=head,
                    requester=target["owner"], eventId=str(target["ci"]), requestId=str(target["submission"]),
                    instance="calendar-canary", attempt=target["attempt"])
    worker = dict(producer="code-review", success=True, final=True, identity=identity, checkout=head, beforePost=head)
    findings, threads, seen = [], {}, set()
    for thread in rows(pr["reviewThreads"], 2):
        comment, = rows(thread["comments"], 1)
        line = thread["line"]
        if (thread["path"] != "calendar_view.py" or line not in (3, 7) or line in seen
                or thread["id"] in threads or thread["isResolved"] is not False or thread["isOutdated"] is not False
                or comment["author"] != bot or comment["pullRequestReview"]["id"] != review["id"]
                or comment["originalCommit"]["oid"] != head or comment["body"] != (MAJOR if line == 3 else NIT)
                or comment["id"] != receipt["comments"][0 if line == 3 else 1]):
            raise ValueError("Review thread drift")
        seen.add(line)
        finding = dict(threadId=thread["id"], importance="MAJOR" if line == 3 else "NIT",
                       scenario="Print a full week" if line == 3 else "Read row_count",
                       userImpact="Monday is missing" if line == 3 else "Unclear name", likelihood="ordinary")
        findings.append(finding)
        threads[thread["id"]] = dict(current=True, unresolved=True, scoped=True, actionable=line == 3, head=head,
                                     reviewId=review["id"], finding=finding)
    submission = dict(caller=READY, step="submit-review", identity=identity, success=True,
                      reviewId=review["id"], findings=findings, event="COMMENT")
    evidence = dict(identity=identity, authorized=True, inScope=True, openNonDraft=True, freshAttempt=True,
                    directReview=True, verifiedBot=True, complete=True, liveHead=head, greenHead=head,
                    combinedAttempts=0, reviewId=review["id"], threads=threads)
    decision = ready_route(policy, graph, identity, worker, [submission], evidence)
    if decision["next"] != "fix-review-comments" or decision["attemptsUsed"] != 1 or len(decision["threads"]) != 1:
        raise ValueError("Unexpected Ready decision")
    return dict(review=review["id"], threads=decision["threads"], blob=sha256(SOURCE.encode()).hexdigest())


def repair_script(public, target, expected):
    """No checkout, service token or writer. Return the one allowed fixture edit for external checks."""
    if (target["purpose"] != "github-calendar-v1" or not public.startswith(b"-----BEGIN PUBLIC KEY-----")
            or b"PRIVATE" in public):
        raise ValueError("Canary only")
    verifier = Path(__file__).with_name("review_receipt.py").read_text()
    return f"""set -eu
python3 -I - <<'PY'
{verifier}
from hashlib import sha256
import os
raw = os.getenv("RECEIPT", "")
run = os.environ["AGENT_RUN_ID"]
result = dict(accepted=False, run=sha256(run.encode()).hexdigest())
with tempfile.TemporaryDirectory() as folder:
    key = Path(folder) / "relay.pub"
    key.write_bytes({public!r})
    if run and 0 < len(raw) <= LIMIT * 2 and len(raw) % 2 == 0 and all(c in "0123456789abcdef" for c in raw):
        token = bytes.fromhex(raw).decode("ascii", errors="replace")
        plan = verify(key, {target!r}, token)
        source = {SOURCE!r}
        if plan == {expected!r} and sha256(source.encode()).hexdigest() == plan["blob"]:
            fixed = source.replace("days[1:]", "days[:]", 1)
            if verify(key, {target!r}, token) == plan:
                result.update(accepted=True, batch=plan, head={target["head"]!r}, file=fixed.encode().hex())
Path(os.environ["OC_OUTPUT_FILE"]).write_bytes(encode(result))
PY
"""


def verified_patch(target, run, expected, result):
    required = dict(accepted=True, run=sha256(run.encode()).hexdigest(), batch=expected,
                    head=target["head"], file=FIXED.encode().hex())
    if not run or encode(result) != encode(required):
        raise ValueError("Unverified repair")
    return bytes.fromhex(result["file"])
