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
                resource TEXT, action TEXT, actor TEXT, version INTEGER, expected TEXT,
                desired TEXT, status TEXT, at TEXT)""")

    def record(self, plan, step, token, op, status):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO events VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?)",
                       (plan, step, token, op["resource"], op["action"], op["executor"], op["expectedVersion"], op["before"],
                        op["after"], status, timestamp().isoformat()))

    def last_verified(self, plan):
        """Historical checkpoint only. Never used to authorize a retry."""
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("""SELECT step, resource, action, desired FROM events
                                WHERE plan=? AND status='verified' ORDER BY step DESC LIMIT 1""",
                             (plan,)).fetchone()
            if row:
                return dict(step=row[0] + 1, resource=row[1], action=row[2], state=row[3])

    def history(self, token):
        with closing(sqlite3.connect(self.path)) as db:
            return [row[0] for row in db.execute(
                "SELECT status FROM events WHERE token=? ORDER BY seq", (token,))]


def identity(plan, step):
    return digest([plan, step])


def approved(artifact, approval, baseline, revision, clock):
    if artifact.get("content", {}).get("kind") != "simulation-v1":
        raise Blocked("simulation-only")
    expected, states = build(baseline, artifact["content"]["policy"], revision)
    if approval != artifact["artifactDigest"]:
        raise Blocked("approval-mismatch")

    def authorize():
        try:
            verify(artifact, expected, artifact["createdAt"], clock())
        except ValueError:
            raise Blocked("changed-or-expired-plan") from None

    authorize()
    return expected["operations"], states, authorize


def receipt(op):
    return op["action"], op["executor"], op["before"], op["after"]


def reconcile(plan, ops, states, target, journal):
    """Use independently recorded effects, including intermediate versions since superseded."""
    def stop(reason):
        error = Blocked(reason)
        error.last_verified = journal.last_verified(plan)
        raise error

    done = 0
    for i, op in enumerate(ops):
        token = identity(plan, i)
        history = journal.history(token)
        evidence = target.receipt(token)
        if evidence is not None:
            if op["executor"] == "operator" and states[i]["capabilities"].get("operatorAudit") is not True:
                stop("operator-evidence-unavailable")
            intent = "requested" if op["executor"] == "operator" else "attempted"
            if i != done or intent not in history or evidence != receipt(op):
                stop("unattributed-result")
            done += 1
        elif "verified" in history:
            stop("missing-publication-evidence")
    if digest(target.observe()) != digest(states[done]):
        stop("stale-or-ambiguous-state")
    return done


def handoff(plan, i, op, states, expires):
    """Describe exactly one manual action. Only closed fixture fields leave the simulation."""
    key = op["resource"]
    prior, result = (state["resources"][key] for state in states[i:i + 2])
    config = result["draft"]["config"] if op["action"] == "draft" else result["config"]
    return dict(plan=plan, step=i + 1, token=identity(plan, i), environment=states[i]["environment"],
                expiresAt=expires, resource=key, action=op["action"], before=op["before"], after=op["after"],
                current=prior.get("activeConfig", prior["config"]), desired=config,
                draftRevision=(prior["draft"] or result["draft"] or {}).get("revision"),
                published=[prior["version"], result["version"]],
                active=[prior["activeVersion"], result["activeVersion"]])


def simulate_operator(directory, artifact, approval, baseline, revision, request, *, clock=timestamp):
    """Test double for one independently audited console action. Never invoked by run()."""
    with exclusive(directory):
        ops, states, authorize = approved(artifact, approval, baseline, revision, clock)
        target, journal = LocalTarget(directory), Journal(directory)
        i = reconcile(approval, ops, states, target, journal)
        token = identity(approval, i)
        if (i == len(ops) or ops[i]["executor"] != "operator" or "requested" not in journal.history(token)
                or digest(request) != digest(handoff(approval, i, ops[i], states, artifact["expiresAt"]))):
            raise Blocked("invalid-operator-request")
        target.perform(token, ops[i], states[i], states[i + 1], authorize, actor="operator")


def run(directory, artifact, approval, baseline, revision, *, clock=timestamp, interrupt=None):
    """Approval is a separate test input. Never consume a Review plan or an observation file."""
    with exclusive(directory):
        ops, states, authorize = approved(artifact, approval, baseline, revision, clock)
        plan = approval
        target, journal = LocalTarget(directory), Journal(directory)

        def record(i, status):
            journal.record(plan, i, identity(plan, i), ops[i], status)

        def checkpoint(stage, i):
            if interrupt:
                interrupt(stage, i)

        done = reconcile(plan, ops, states, target, journal)
        for i in range(done):
            if "verified" not in journal.history(identity(plan, i)):
                record(i, "verified")

        def result(end):
            return dict(simulation=True, plan=plan, revision=revision, verified=end, recovered=done,
                        effects=end - done, publications=sum(op["action"] == "publish" for op in ops[done:end]),
                        final=digest(states[end]))

        for i in range(done, len(ops)):
            op = ops[i]
            token = identity(plan, i)
            try:
                authorize()
                if op["executor"] == "operator":
                    if "requested" not in journal.history(token):
                        record(i, "requested")
                    return dict(result(i), status="awaiting-operator",
                                request=handoff(plan, i, op, states, artifact["expiresAt"]))
                record(i, "planned")
                record(i, "attempted")
                checkpoint("before-" + op["action"], i)
                target.perform(token, op, states[i], states[i + 1], authorize)
                checkpoint("after-" + op["action"], i)
                observed = target.observe()
                checkpoint("during-verification", i)
                if digest(observed) != op["after"] or target.receipt(token) != receipt(op):
                    raise Blocked("readback-mismatch")
                record(i, "verified")
            except (Blocked, TimeoutError, ConnectionError) as exc:
                exc.last_verified = journal.last_verified(plan)
                record(i, "failed" if isinstance(exc, Blocked) else "unknown")
                for skipped in range(i + 1, len(ops)):
                    record(skipped, "skipped")
                raise
        if digest(target.observe()) != digest(states[-1]):
            raise Blocked("final-state-mismatch")
        return dict(result(len(ops)), status="verified")
