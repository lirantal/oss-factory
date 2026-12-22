"""Validate the hosted preview against a synthetic Ready instance and a second temporary Git ref."""
from contextlib import closing
from copy import deepcopy
import sqlite3

from compile_review import ROOT
from fac_ownership import read
from fac_severity import ready_route
from review_cycle import completed, confirm, read_review, read_step
from review_cycle_fixture import FIXED
from review_handoff import claim_application, fix_batch, issue_fix, receive_fix
from review_phase import READY, REVIEW, FIX
from review_worker import build


def fixture(target, receiver, pr):
    """Mock only the unavailable GitHub posting records, lineage and release for this known fixture."""
    producer, head = target["attempt"], pr.original
    policy = read(ROOT / "spec/review-severity.json")
    graph = build(ROOT)[2]
    index = dict(orchestrations={READY: dict(sourceId="synthetic-ready")},
                 workflows={REVIEW: dict(sourceId=target["producer"]), FIX: dict(sourceId=target["workflow"])},
                 identities=dict(reviewBot=dict(kind="Bot", login="calendar[bot]")))
    release = {READY: 1, REVIEW: 1, FIX: 1}
    identity = dict(kind="pr", repository="example/calendar", number=26, requester="maintainer",
                    eventId="event", requestId="request", instance="ready", attempt=producer, head=head)
    worker = dict(producer=REVIEW, success=True, final=True, identity=identity, checkout=head, beforePost=head)
    review = "fixture-review-" + producer
    findings = [
        dict(threadId="week", importance="MAJOR", scenario="Print a full week", userImpact="Monday is missing",
             likelihood="ordinary"),
        dict(threadId="name", importance="NIT", scenario="Read row_count", userImpact="Unclear name",
             likelihood="ordinary"),
    ]
    receipt = dict(caller=READY, step="submit-review", identity=identity, success=True,
                   reviewId=review, findings=findings, event="COMMENT")
    state = dict(identity=deepcopy(identity), authorized=True, inScope=True, openNonDraft=True, freshAttempt=True,
                 liveHead=head, greenHead=head, combinedAttempts=0, reviewId=review, threads={})
    bot = dict(id="fixture-bot", kind="Bot", login="calendar")
    item = [identity["repository"], identity["number"]]
    posted, live = [], []
    for row in findings:
        key = row["threadId"]
        state["threads"][key] = dict(finding=deepcopy(row), current=True, unresolved=True, scoped=True,
                                     actionable=key == "week", reviewId=review, head=head)
        body = "[" + row["importance"] + "] " + row["scenario"] + ". " + row["userImpact"]
        posted.append(dict(id=key, runStepId="submit", tool="add_pull_request_review_thread",
                           target=item, success=True, body=body))
        live.append(dict(id=key, reviewId=review, author=bot, originalCommit=head, isResolved=False,
                         isOutdated=False, body=body))
    steps = [dict(id="review", runId=producer, workflowId=target["producer"], version="1",
                  runStatus="Completed", causedByStepIds=["green"]),
             dict(id="fix", runId=receiver, workflowId=target["workflow"], version="1", causedByStepIds=["review"])]
    proof = dict(scope="ready-high", fixRun=receiver, allThreadPages=True, allToolPages=True,
                 instance=dict(id="ready", orchestrationVersionNumber=1, orchestrationId="synthetic-ready",
                               itemKey="Github:pr:example/calendar#26", steps=steps),
                 submitStep=dict(runId=producer, stepId="submit-review", status="Completed", id="submit"),
                 submissions=[dict(runStepId="submit", tool="submit_review", success=True, id=review,
                                   target=item, state="COMMENTED")], postedThreads=posted,
                 githubReview=dict(id=review, target=item, author=bot, commit=head, state="COMMENTED", threads=live))
    return policy, graph, index, release, identity, worker, receipt, state, proof


def rehearse(pr, ledger, private, public, target, receiver, token_hash, run, steps,
             review_run, review_step, recheck):
    """The caller pins both connector run IDs and the transmitted receipt digest independently."""
    read_review(target, pr, review_run, review_step)
    new = confirm(target, receiver, token_hash, run, steps)
    if new != pr.commit(FIXED, "Include Monday in the printed week", pr.original):
        raise ValueError("Unexpected synthetic patch or old head")
    args = fixture(target, receiver, pr)
    policy, graph, index, _, identity, worker, receipt, state, _ = args
    key = target["project"]
    token = issue_fix(private, key, *args)
    planned = receive_fix(public, key, index, receiver, token, fix_batch(*args))
    state["liveHead"] = pr.head()
    with closing(sqlite3.connect(ledger)) as db:
        if not claim_application(db, public, key, index, receiver, token, fix_batch(*args), planned,
                                 steps[1]["output"]["output"]["threads"]):
            raise ValueError("Unverified or already claimed")
    fixed = pr.apply()
    if fixed != new or pr.check(pr.original, False) or not pr.check(fixed):
        raise ValueError("Reconcile claimed change before any retry")
    # Re-enter Review with fresh identity and CI. Only the unchanged naming suggestion remains.
    workflow, attempt, checked_head, second_run, second_step = recheck
    meta, = completed(second_run, workflow, attempt, ["recheck"])
    message = read_step(attempt, meta, second_step, "agent.run")["message"]
    if (attempt in (target["attempt"], receiver) or checked_head != fixed
            or message.strip().splitlines() != ["week CLEAR", "name NIT"]):
        raise ValueError("Reconcile changed review on fixed head")
    identity = dict(identity, head=fixed, attempt=attempt)
    worker = dict(worker, identity=identity, checkout=fixed, beforePost=fixed)
    receipt = dict(receipt, identity=identity, reviewId="second", findings=receipt["findings"][1:])
    state = dict(state, identity=identity, greenHead=fixed, liveHead=fixed, combinedAttempts=1, reviewId="second",
                 verifiedBot=True, directReview=True, complete=True,
                 threads={"name": dict(state["threads"]["name"], head=fixed, reviewId="second")})
    decision = ready_route(policy, graph, identity, worker, [receipt], state)
    if decision != dict(next="check-ready-evidence", threads=[], attemptsUsed=0):
        raise ValueError("Unexpected second fix")
    return dict(original=pr.original, fixed=fixed, attempts=1, next=decision["next"])
