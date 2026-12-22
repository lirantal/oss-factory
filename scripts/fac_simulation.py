"""Synthetic deployment fixture. No vendor binding, executable payload or live trigger."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

import fac_documents
import fac_maintenance
from fac_plan import digest, package

TARGET = "local-simulation"
PARENT = "ready"
CONSUMERS = ("verify-ci", "deliver-fork-fix")
KEYS = (*CONSUMERS, PARENT)
# Properties of this fixture only. A real adapter must establish its own evidence.
REQUIRED = ("conditionalPublish", "atomicActivation", "attemptReceipts",
            "predictableVersions", "overlappingPins")


class Blocked(ValueError):
    """Only fixed diagnostic codes cross the simulation boundary."""


CONDITIONS = {"draft": "conditionalDraft", "publish": "conditionalPublish", "activate": "conditionalActivation"}


def initial(profile="atomic"):
    capabilities = dict.fromkeys(REQUIRED, True)
    if profile in ("staged", "assisted"):
        capabilities.update(atomicActivation=False, separateActivation=True,
                            conditionalDraft=profile == "staged", conditionalPublish=profile == "staged",
                            conditionalActivation=True, operatorAudit=True)
    elif profile != "atomic":
        raise Blocked("unknown-profile")

    def resource(config):
        return dict(version=1, activeVersion=1, draft=None, config=config,
                    permissions=[], triggers=False)
    resources = {key: resource({"accepts": [1]}) for key in CONSUMERS}
    resources[PARENT] = resource({"reviewPolicy": 1})
    return dict(target=TARGET, environment=uuid4().hex, resources=resources, inFlight=0,
                minimumPolicy=1, capabilities=capabilities)


def staged(state):
    caps = state.get("capabilities")
    if not isinstance(caps, dict):
        raise Blocked("manual-only")
    if caps.get("separateActivation") is True and caps.get("atomicActivation") is False:
        if caps.get("predictableVersions") is True and caps.get("overlappingPins") is True:
            return True
    elif "separateActivation" not in caps and all(caps.get(key) is True for key in REQUIRED):
        return False
    raise Blocked("manual-only")


def executor(state, action):
    caps = state["capabilities"]
    return ("writer" if caps.get(CONDITIONS[action]) is True and caps.get("attemptReceipts") is True
            else "operator")


def check(state):
    """Only a settled baseline can start a new plan. Pending states belong to their original attempt."""
    staged(state)
    if (set(state) != {"environment", "target", "resources", "minimumPolicy", "inFlight", "capabilities"}
            or not state["environment"] or state["target"] != TARGET or set(state["resources"]) != set(KEYS)
            or type(state["inFlight"]) is not int or state["inFlight"] != 0
            or type(state["minimumPolicy"]) is not int or state["minimumPolicy"] not in (1, 2)):
        raise Blocked("wrong-target-scope-or-active-instances")
    rows = state["resources"]
    for row in rows.values():
        if (set(row) != {"version", "activeVersion", "draft", "config", "permissions", "triggers"}
                or type(row["version"]) is not int or row["version"] < 1
                or row["draft"] is not None or type(row["activeVersion"]) is not int
                or row["activeVersion"] != row["version"] or row["permissions"] != []
                or row["triggers"] is not False):
            raise Blocked("draft-activation-or-settings")
    config = rows[PARENT]["config"]
    if (set(config) != {"reviewPolicy"} or type(config["reviewPolicy"]) is not int
            or config["reviewPolicy"] not in (1, 2)):
        raise Blocked("unknown-parent")
    version = rows[PARENT]["version"]
    for key in CONSUMERS:
        config = rows[key]["config"]
        pins = config.get("accepts")
        if (set(config) != {"accepts"} or not isinstance(pins, list)
                or any(type(pin) is not int or pin < 1 for pin in pins)
                or pins not in ([version], [version - 1, version], [version, version + 1])):
            raise Blocked("incompatible-pin")


def effect(before, action, key, config):
    """Validate both the provisioned and running graph at each boundary."""
    if before["target"] == fac_documents.KIND:
        return fac_documents.effect(before, action, key, config)
    after = deepcopy(before)
    row = after["resources"][key]
    if action != "publish" and not staged(before):
        raise Blocked("unknown-action")
    if action == "draft":
        check(before)
        row["draft"] = dict(baseVersion=row["version"], config=config,
                            revision=digest([before["environment"], key, row["version"], config]))
        # Prove the proposed configuration would still satisfy the dependency graph.
        candidate = deepcopy(before)
        candidate["resources"][key].update(config=config, version=row["version"] + 1,
                                           activeVersion=row["version"] + 1)
        check(candidate)
    elif action == "publish":
        if staged(before):
            revision = digest([before["environment"], key, row["version"], config])
            if row["draft"] != dict(baseVersion=row["version"], config=config, revision=revision):
                raise Blocked("draft-mismatch")
            row["activeConfig"] = row["config"]
        else:
            check(before)
            row["activeVersion"] += 1
        row.update(config=config, version=row["version"] + 1, draft=None)
        published = deepcopy(after)
        current = published["resources"][key]
        current.pop("activeConfig", None)
        current["activeVersion"] = current["version"]
        check(published)
        if staged(before):
            running = deepcopy(after)
            active = running["resources"][key]
            active.update(config=active.pop("activeConfig"), version=active["activeVersion"])
            check(running)
    elif action == "activate":
        if row["activeVersion"] + 1 != row["version"] or row["config"] != config:
            raise Blocked("activation-mismatch")
        row.pop("activeConfig")
        row["activeVersion"] = row["version"]
        check(after)
    else:
        raise Blocked("unknown-action")
    return after


def transition(before, policy):
    """Expand one compatible pin sequence using the fixture's publication lifecycle."""
    check(before)
    if type(policy) is not int or policy not in (1, 2) or policy < before["minimumPolicy"]:
        raise Blocked("unsupported-policy")
    states, operations = [before], []
    actions = ("draft", "publish", "activate") if staged(before) else ("publish",)

    def update(key, config):
        if states[-1]["resources"][key]["config"] == config:
            return
        for action in actions:
            previous = states[-1]
            after = effect(previous, action, key, config)
            operations.append(dict(action=action, executor=executor(previous, action), resource=key,
                                   expectedVersion=previous["resources"][key]["version"],
                                   version=after["resources"][key]["version"],
                                   before=digest(previous), after=digest(after)))
            states.append(after)

    parent = before["resources"][PARENT]
    version = parent["version"]
    if parent["config"] != {"reviewPolicy": policy}:
        # Both consumers must tolerate the current and next version during the switch.
        for key in CONSUMERS:
            update(key, {"accepts": [version, version + 1]})
        update(PARENT, {"reviewPolicy": policy})
        version += 1
    for key in CONSUMERS:
        update(key, {"accepts": [version]})
    return operations, states


def build(before, policy, revision):
    documents = before["target"] == fac_documents.KIND
    maintenance = before["target"] == fac_maintenance.KIND
    expand = fac_documents.transition if documents else transition
    if maintenance:
        expand = fac_maintenance.transition
    operations, states = expand(before, policy)
    tools = ("fac_plan.py", "fac_simulation.py", "fac_writer.py", "fac_documents.py")
    if maintenance:
        tools += ("fac_maintenance.py",)
    scope = fac_maintenance.SCOPE if maintenance else (fac_documents.scope(before) if documents else KEYS)
    toolchain = digest({name: Path(__file__).with_name(name).read_text() for name in tools})
    content = dict(toolchain=toolchain, kind="simulation-v1", target=before["target"], environment=before["environment"],
                   source=revision, evidence="synthetic", writable=False, policy=policy,
                   baseline=digest(before), desired=digest(states[-1]), scope=list(scope),
                   operations=operations)
    return content, states


def propose(before, policy, revision, now):
    content, _ = build(before, policy, revision)
    return package(content, now, now.isoformat())


class LocalTarget:
    """Independent synthetic console. Each draft, publish or activation commits separately."""
    def __init__(self, directory, profile="atomic", *, documents=None, binding=None, maintenance=None):
        self.path = directory / "synthetic.sqlite"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS current (id INTEGER PRIMARY KEY, state TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS effects (
                token TEXT PRIMARY KEY, action TEXT, actor TEXT, prior TEXT, result TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS transfers (
                approval TEXT PRIMARY KEY, action TEXT, prior TEXT, result TEXT)""")
            if maintenance is not None:
                if documents is not None or not binding:
                    raise Blocked("invalid-maintenance-fixture")
                state = fac_maintenance.seed(maintenance, binding)
                db.execute("CREATE TABLE instances (id TEXT PRIMARY KEY, held TEXT, terminal TEXT)")
                db.executemany("INSERT INTO instances VALUES (?,?,NULL)",
                               [(k, digest(r)) for k, r in state["runs"].items()])
                db.execute("INSERT INTO current VALUES (1, ?)", (json.dumps(state),))
            elif documents is not None:
                state = fac_documents.seed(directory, documents, binding)
                fac_documents.check(state)
                db.execute("INSERT INTO current VALUES (1, ?)", (json.dumps(state),))
            else:
                db.execute("INSERT OR IGNORE INTO current VALUES (1, ?)", (json.dumps(initial(profile)),))

    @staticmethod
    def verify_instances(db, state):
        """Check the independent runner ledger before accepting any drain or write."""
        if state["target"] != fac_maintenance.KIND:
            return
        active, completed = {}, {}
        for key, held, terminal in db.execute("SELECT * FROM instances"):
            if terminal is None:
                active[key] = held
            else:
                completed[key] = terminal
        if active != {k: digest(r) for k, r in state["runs"].items()} or completed != state["completed"]:
            raise Blocked("missing-runner-evidence")

    def observe(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN")
            state = json.loads(db.execute("SELECT state FROM current WHERE id=1").fetchone()[0])
            self.verify_instances(db, state)
        if state["target"] == fac_documents.KIND:
            for row in state["resources"].values():
                fac_documents.read(self.path.parent, row["config"])
                if row["draft"]:
                    fac_documents.read(self.path.parent, row["draft"]["config"])
        return state

    def runner_event(self, before, *, admission=None, completion=None):
        """Only the independent fixture runner may start or finish a synthetic instance."""
        if before["target"] != fac_maintenance.KIND or (admission is None) == (completion is None):
            raise Blocked("invalid-runner-event")
        if admission is not None:
            after = fac_maintenance.admit(before, *admission)
        else:
            after = fac_maintenance.finish(before, completion)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if digest(self.observe()) != digest(before):
                raise Blocked("stale-runner-event")
            if admission is not None:
                key = admission[0]
                db.execute("INSERT INTO instances VALUES (?,?,NULL)", (key, digest(after["runs"][key])))
            else:
                db.execute("UPDATE instances SET terminal=? WHERE id=?", (digest(completion), completion["run"]))
            self.verify_instances(db, after)
            db.execute("UPDATE current SET state=? WHERE id=1", (json.dumps(after),))

    def decide_transfer(self, action, approval, resolution=None):
        """Change fixture authority under the same conditional lock as simulated edits."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = self.observe()
            decision = fac_documents.decision(current, action, resolution)
            if digest(decision) != approval:
                raise Blocked("transfer-approval-mismatch")
            if resolution is not None:
                for i, op in enumerate(fac_documents.resolution_operations(current)):
                    if self.receipt(digest([resolution, i])) != (op["action"], "operator", op["before"], op["after"]):
                        raise Blocked("missing-resolution-receipt")
            current["phase"] = decision["next"]
            db.execute("INSERT INTO transfers VALUES (?, ?, ?, ?)",
                       (approval, action, decision["before"], digest(current)))
            db.execute("UPDATE current SET state=? WHERE id=1", (json.dumps(current),))

    def transfer_receipt(self, approval):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT action, prior, result FROM transfers WHERE approval=?",
                              (approval,)).fetchone()

    def counts(self):
        with closing(sqlite3.connect(self.path)) as db:
            return dict(db.execute("SELECT action, COUNT(*) FROM effects GROUP BY action"))

    def receipt(self, token):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT action, actor, prior, result FROM effects WHERE token=?", (token,)).fetchone()
            if row:
                return row[0], row[1], digest(json.loads(row[2])), digest(json.loads(row[3]))

    def perform(self, token, op, before, after, authorize, *, actor="writer"):
        action, key = op["action"], op["resource"]
        if before["target"] == fac_maintenance.KIND:
            if actor != "writer" or op["executor"] != actor:
                raise Blocked("wrong-executor")
            expected = fac_maintenance.effect(before, action, key)
        else:
            if actor == "operator" and before["capabilities"].get("operatorAudit") is not True:
                raise Blocked("operator-evidence-unavailable")
            if actor != executor(before, action) or op["executor"] != actor:
                raise Blocked("wrong-executor")
            row = after["resources"][key]
            config = row["draft"]["config"] if action == "draft" else row["config"]
            if before["target"] == fac_documents.KIND:
                fac_documents.read(self.path.parent, config)
            expected = effect(before, action, key, config)
        if digest(expected) != digest(after):
            raise Blocked("unexpected-effect")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT state FROM current WHERE id=1").fetchone()[0]
            if digest(json.loads(current)) != digest(before):
                raise Blocked("conditional-update-rejected")
            self.verify_instances(db, after)
            authorize()
            result = json.dumps(after)
            db.execute("INSERT INTO effects VALUES (?, ?, ?, ?, ?)", (token, action, actor, current, result))
            db.execute("UPDATE current SET state=? WHERE id=1", (result,))
