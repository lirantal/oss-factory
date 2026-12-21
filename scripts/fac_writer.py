"""Offline recovery protocol for the fixed simulated target. No remote apply interface."""
from contextlib import closing, contextmanager
import fcntl
import sqlite3

from fac_plan import digest, verify, timestamp
from fac_simulation import Blocked, LocalTarget, build


@contextmanager
def exclusive(directory):
    with (directory / "writer.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Blocked("writer-busy") from None
        yield


class Journal:
    """Commit each event separately so process loss cannot hide an attempted operation."""
    def __init__(self, directory):
        self.path = directory / "journal.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, plan TEXT, step INTEGER, token TEXT,
                resource TEXT, version INTEGER, expected TEXT, desired TEXT, status TEXT, at TEXT)""")

    def record(self, plan, step, token, op, status):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO events VALUES (NULL,?,?,?,?,?,?,?,?,?)",
                       (plan, step, token, op["resource"], op["expectedVersion"], op["before"],
                        op["after"], status, timestamp().isoformat()))

    def history(self, token):
        with closing(sqlite3.connect(self.path)) as db:
            return [row[0] for row in db.execute(
                "SELECT status FROM events WHERE token=? ORDER BY seq", (token,))]


def identity(plan, step):
    return digest([plan, step])


def run(directory, artifact, approval, baseline, revision, *, clock=timestamp, interrupt=None):
    """Approval is a separate test input. Never consume a Review plan or an observation file."""
    with exclusive(directory):
        if artifact.get("content", {}).get("kind") != "simulation-v1":
            raise Blocked("simulation-only")
        expected, states = build(baseline, artifact["content"]["policy"], revision)
        plan = artifact["artifactDigest"]
        if approval != plan:
            raise Blocked("approval-mismatch")

        def authorize():
            try:
                verify(artifact, expected, artifact["createdAt"], clock())
            except ValueError:
                raise Blocked("changed-or-expired-plan") from None

        authorize()
        ops = expected["operations"]
        target, journal = LocalTarget(directory), Journal(directory)
        tokens = [identity(plan, i) for i in range(len(ops))]

        def record(i, status):
            journal.record(plan, i, tokens[i], ops[i], status)

        def checkpoint(stage, i):
            if interrupt:
                interrupt(stage, i)

        def expected_receipt(i):
            return ops[i]["before"], ops[i]["after"]

        # Rebuild the longest contiguous prefix from durable target evidence, including
        # intermediate versions since superseded by later steps on the same resource.
        done = 0
        for i, token in enumerate(tokens):
            history = journal.history(token)
            receipt = target.receipt(token)
            if receipt is not None:
                if i != done or "attempted" not in history or receipt != expected_receipt(i):
                    raise Blocked("unattributed-result")
                done += 1
            elif "verified" in history:
                raise Blocked("missing-publication-evidence")
        if digest(target.observe()) != digest(states[done]):
            raise Blocked("stale-or-ambiguous-state")
        for i in range(done):
            if "verified" not in journal.history(tokens[i]):
                record(i, "verified")

        for i in range(done, len(ops)):
            try:
                authorize()
                record(i, "planned")
                record(i, "attempted")
                checkpoint("before-publish", i)
                target.publish(tokens[i], states[i], states[i + 1], authorize)
                checkpoint("after-publish", i)
                observed = target.observe()
                checkpoint("during-verification", i)
                if digest(observed) != ops[i]["after"] or target.receipt(tokens[i]) != expected_receipt(i):
                    raise Blocked("readback-mismatch")
                record(i, "verified")
            except (Blocked, TimeoutError, ConnectionError) as exc:
                record(i, "failed" if isinstance(exc, Blocked) else "unknown")
                for skipped in range(i + 1, len(ops)):
                    record(skipped, "skipped")
                raise
        if digest(target.observe()) != expected["desired"]:
            raise Blocked("final-state-mismatch")
        return dict(simulation=True, plan=plan, revision=revision, verified=len(ops),
                    recovered=done, publications=len(ops) - done, final=expected["desired"])
