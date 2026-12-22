"""Offline join of independently collected lineage, posting receipts and GitHub state.

The caller supplies normalized trusted observations, never supervisor text or model JSON
as provenance. This module neither fetches logs nor grants authority to write.
"""
import sqlite3

from fac_plan import digest
from fac_severity import ready_route, text
from review_phase import READY, REVIEW, FIX
from review_receipt import issue, verify

EVENTS = {"COMMENT": "COMMENTED", "REQUEST_CHANGES": "CHANGES_REQUESTED", "APPROVE": "APPROVED"}


def unique(rows, key):
    if not isinstance(rows, list):
        raise ValueError("Missing collection")
    result = {}
    for row in rows:
        name = row[key]
        if not text(name) or name in result:
            raise ValueError("Ambiguous identifier")
        result[name] = row
    return result


def fix_batch(policy, graph, index, release, identity, worker, receipt, state, proof):
    """Recompute before planning and again before application. None means no fix."""
    try:
        return _join(policy, graph, index, release, identity, worker, receipt, state, proof)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def _join(policy, graph, index, release, identity, worker, receipt, state, proof):
    run = proof["instance"]
    previous, current = run["steps"][-2:]
    target = [identity["repository"], identity["number"]]
    if (any(type(release[k]) is not int or release[k] < 1 for k in (READY, REVIEW, FIX))
            or type(run["orchestrationVersionNumber"]) is not int
            or run["orchestrationVersionNumber"] != release[READY]
            or previous["version"] != str(release[REVIEW]) or current["version"] != str(release[FIX])
            or proof["scope"] != "ready-high" or run["id"] != identity["instance"]
            or run["orchestrationId"] != index["orchestrations"][READY]["sourceId"]
            or run["itemKey"] != f"Github:pr:{target[0]}#{target[1]}"
            or previous["workflowId"] != index["workflows"][REVIEW]["sourceId"]
            or previous["runStatus"] != "Completed" or previous["runId"] != identity["attempt"]
            or current["workflowId"] != index["workflows"][FIX]["sourceId"]
            or current["runId"] != proof["fixRun"] or not text(proof["fixRun"])
            or current["causedByStepIds"] != [previous["id"]]):
        return None
    unique(run["steps"], "id")
    unique(run["steps"], "runId")
    # A second dispatch for the same producer cannot reuse the first repair's authority.
    if any(not isinstance(s["causedByStepIds"], list) for s in run["steps"]):
        return None
    if sum(previous["id"] in s["causedByStepIds"] for s in run["steps"]) != 1:
        return None
    submit = proof["submitStep"]
    if (submit["runId"] != previous["runId"] or submit["stepId"] != "submit-review"
            or not text(submit["id"]) or submit["status"] != "Completed"
            or proof["allToolPages"] is not True or proof["allThreadPages"] is not True):
        return None
    # Normalization must distinguish actual posting tool results from read results,
    # quoted JSON, session logs and the free-form orchestration completion record.
    submission, = proof["submissions"]
    review = proof["githubReview"]
    expected = index["identities"]["reviewBot"]
    bot = review["author"]
    if (submission["runStepId"] != submit["id"] or submission["tool"] != "submit_review"
            or submission["success"] is not True or submission["id"] != receipt["reviewId"]
            or submission["id"] != review["id"] or not text(bot["id"]) or bot["kind"] != "Bot"
            or expected != dict(kind="Bot", login=bot["login"] + "[bot]")
            or review["commit"] != identity["head"] or review["state"] != EVENTS[receipt["event"]]
            or submission["state"] != review["state"]
            or any(digest(row["target"]) != digest(target) for row in (submission, review))):
        return None
    posted = unique(proof["postedThreads"], "id")
    live = unique(review["threads"], "id")
    findings = unique(receipt["findings"], "threadId")
    if posted.keys() != live.keys() or live.keys() != findings.keys():
        return None
    for key, thread in live.items():
        call = posted[key]
        if (call["runStepId"] != submit["id"] or call["tool"] != "add_pull_request_review_thread"
                or call["success"] is not True or digest(call["target"]) != digest(target)
                or thread["reviewId"] != review["id"] or thread["author"] != bot
                or thread["originalCommit"] != identity["head"] or thread["isOutdated"] is not False
                or thread["isResolved"] is not False or thread["body"] != call["body"]
                or not thread["body"].startswith("[" + findings[key]["importance"] + "] ")):
            return None
    # Keep independent validation of the actual finding, scope and actionability.
    if any(k in state and state[k] is not True for k in ("verifiedBot", "directReview", "complete")):
        return None
    evidence = dict(state, verifiedBot=True, directReview=True, complete=True)
    decision = ready_route(policy, graph, identity, worker, [receipt], evidence)
    if decision["next"] != FIX:
        return None
    return dict(reviewId=review["id"], fixRun=current["runId"], threads=sorted(decision["threads"]),
                fingerprint=digest([release, identity, current["runId"], review["id"], bot, findings, posted]))


def same_batch(planned, fresh, plan_threads):
    """The stored batch comes from the verifier, never from the planner's response."""
    return (isinstance(planned, dict) and isinstance(fresh, dict) and bool(fresh.get("threads"))
            and digest(planned) == digest(fresh) and isinstance(plan_threads, list)
            and all(text(key) for key in plan_threads) and sorted(plan_threads) == fresh["threads"])


def fix_audience(project, index, fix_run):
    """Pin project and actual consumer run from the trusted dispatcher."""
    if not text(project) or not text(fix_run):
        raise ValueError("Missing receiver identity")
    return dict(purpose="ready-high-v1", project=project,
                workflow=index["workflows"][FIX]["sourceId"], run=fix_run)


def issue_fix(private_key, project, policy, graph, index, release, identity, worker, receipt, state, proof):
    batch = fix_batch(policy, graph, index, release, identity, worker, receipt, state, proof)
    if batch is None:
        return None
    # The fingerprint binds all release versions, target, request, head, producer run and posting evidence.
    return issue(private_key, fix_audience(project, index, batch["fixRun"]), batch)


def receive_fix(public_key, project, index, fix_run, token, fresh):
    """At planning and application, fresh must be an independent fix_batch result."""
    batch = verify(public_key, fix_audience(project, index, fix_run), token)
    if (batch is None or batch.get("fixRun") != fix_run
            or not same_batch(batch, fresh, batch.get("threads"))):
        return None
    return batch


def claim_application(ledger, public_key, project, index, fix_run, token, fresh, planned, plan_threads):
    """Shadow one-use gate. Use a separate trusted SQLite connection and persist across retries."""
    verified = receive_fix(public_key, project, index, fix_run, token, fresh)
    if not same_batch(planned, verified, plan_threads):
        return False
    try:
        with ledger:
            ledger.execute("CREATE TABLE IF NOT EXISTS applied (fix_run TEXT PRIMARY KEY, review TEXT UNIQUE)")
            ledger.execute("INSERT INTO applied VALUES (?, ?)", (verified["fixRun"], verified["reviewId"]))
        return True
    except sqlite3.Error:
        return False
