"""Synthetic deployment fixture. No vendor binding, executable payload or live trigger."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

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


def initial():
    def resource(config):
        return dict(version=1, activeVersion=1, draft=None, config=config,
                    permissions=[], triggers=False)
    resources = {key: resource({"accepts": [1]}) for key in CONSUMERS}
    resources[PARENT] = resource({"reviewPolicy": 1})
    return dict(target=TARGET, environment=uuid4().hex, resources=resources, inFlight=0,
                minimumPolicy=1, capabilities=dict.fromkeys(REQUIRED, True))


def check(state):
    capabilities = state.get("capabilities")
    if not isinstance(capabilities, dict) or any(capabilities.get(key) is not True for key in REQUIRED):
        raise Blocked("manual-only")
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


def transition(before, policy):
    """Construct every intermediate state. Publishing also activates in this fixture."""
    check(before)
    if type(policy) is not int or policy not in (1, 2) or policy < before["minimumPolicy"]:
        raise Blocked("unsupported-policy")
    states, operations = [before], []

    def update(key, config):
        if states[-1]["resources"][key]["config"] == config:
            return
        after = deepcopy(states[-1])
        row = after["resources"][key]
        row.update(version=row["version"] + 1, activeVersion=row["version"] + 1, config=config)
        check(after)
        operations.append(dict(action="simulate-publish", resource=key,
                               expectedVersion=row["version"] - 1, version=row["version"],
                               before=digest(states[-1]), after=digest(after)))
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
    operations, states = transition(before, policy)
    tools = ("fac_plan.py", "fac_simulation.py", "fac_writer.py")
    toolchain = digest({name: Path(__file__).with_name(name).read_text() for name in tools})
    content = dict(toolchain=toolchain, kind="simulation-v1", target=TARGET, environment=before["environment"],
                   source=revision, evidence="synthetic", writable=False, policy=policy,
                   baseline=digest(before), desired=digest(states[-1]), scope=list(KEYS),
                   operations=operations)
    return content, states


def propose(before, policy, revision, now):
    content, _ = build(before, policy, revision)
    return package(content, now, now.isoformat())


class LocalTarget:
    """One SQLite transaction per conditional publish, independent of the writer journal."""
    def __init__(self, directory):
        self.path = directory / "synthetic.sqlite"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS current (id INTEGER PRIMARY KEY, state TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS publications (
                token TEXT PRIMARY KEY, prior TEXT, result TEXT)""")
            db.execute("INSERT OR IGNORE INTO current VALUES (1, ?)", (json.dumps(initial()),))

    def observe(self):
        with closing(sqlite3.connect(self.path)) as db:
            return json.loads(db.execute("SELECT state FROM current WHERE id=1").fetchone()[0])

    def receipt(self, token):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT prior, result FROM publications WHERE token=?", (token,)).fetchone()
            if row:
                return tuple(digest(json.loads(value)) for value in row)

    def publish(self, token, before, after, authorize):
        check(after)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT state FROM current WHERE id=1").fetchone()[0]
            if digest(json.loads(current)) != digest(before):
                raise Blocked("conditional-update-rejected")
            authorize()
            result = json.dumps(after)
            db.execute("INSERT INTO publications VALUES (?, ?, ?)", (token, current, result))
            db.execute("UPDATE current SET state=? WHERE id=1", (result,))
