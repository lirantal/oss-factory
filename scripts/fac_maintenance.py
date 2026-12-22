"""Portable lifecycle model for detached, non-executable copies of the factory graph."""
from copy import deepcopy
import re
from uuid import uuid4

from fac_plan import closure, digest

KIND = "maintenance-fixture"
WORKER = "code-review"
NEXT = "replacement-copy"
READY = "pr-to-ready"
CI_PARENTS = ["pr-to-merge", READY]
JOB = "standalone-review"
OTHER = "standalone-triage"
CALLERS = ("issue-to-pr-implementation", "pr-to-merge", READY, JOB)
CHECKS = ("deliver-fork-fix", "verify-ci")
SCOPE = (WORKER, NEXT, *CALLERS, *CHECKS)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def catalog(spec, graph, pins, fingerprints):
    """Project only stable keys, settings, reference names and content fingerprints."""
    versions = {}
    for checks in pins.values():
        for key, version in checks.items():
            require(versions.setdefault(key, version) == version, "conflicting-version-pins")
    rows = {}
    for section, flags in graph["activation"].items():
        for key, enabled in flags.items():
            item = spec[section][key]
            require(key not in rows and enabled is True, "unexpected-maintenance-inventory")
            refs = item.get("workflows", item.get("agents", []))
            rows[key] = dict(kind=section, label=item["name"], object="fixture/" + key,
                             version=versions.get(key, 1), refs=["fixture/" + ref for ref in refs],
                             pins=pins.get(key, {}), definition=fingerprints[section][key],
                             settings=graph["effectiveParameters"].get(key, {}),
                             credentials=sorted(k for k, row in graph["credentials"].items() if key in row["workflows"]))
    require(set(pins) == set(CHECKS) and all(set(CI_PARENTS) <= pins[k].keys() for k in CHECKS)
            and all(k in pins[other] for k, other in zip(CHECKS, reversed(CHECKS)))
            and all(set(row["pins"]) <= rows.keys() for row in rows.values()), "incomplete-pin-closure")
    require(callers(rows, WORKER) == sorted(CALLERS) and all(callers(rows, k) == CI_PARENTS for k in CHECKS)
            and not callers(rows, JOB) and not rows[WORKER]["credentials"]
            and WORKER not in graph["directEntries"], "unexpected-dependencies")
    return rows


def callers(rows, key):
    return sorted(k for k, row in rows.items() if rows[key]["object"] in row["refs"])


def instance(state, parent):
    """Capture the exact dependency identities held for the life of a synthetic run."""
    rows = state["rows"]
    require(parent not in state["paused"] and rows[parent]["kind"] == "orchestrations", "entry-closed")
    by_id = {r["object"]: r for r in rows.values()}
    ids = closure([rows[parent]["object"]], {k: r["refs"] for k, r in by_id.items()})
    return dict(parent=parent, held={i: by_id[i]["version"] for i in ids})


def seed(rows, binding):
    state = dict(target=KIND, environment=uuid4().hex, binding=binding, rows=deepcopy(rows),
                 paused=[], retired=[], runs={}, completed={}, phase="managed", serial=0, revision=1)
    for key in (READY, JOB, OTHER):
        state["runs"][key] = instance(state, key)
    check(state)
    return state


def check(state):
    rows = state["rows"]
    ids = {r["object"]: r["version"] for r in rows.values()}
    require(state["target"] == KIND and len(ids) == len(rows) and not set(ids).intersection(state["retired"])
            and all(set(row["refs"]) <= ids.keys() for row in rows.values()), "orphan-or-retired-resource")
    require(set(state["paused"]) <= rows.keys() and len(set(state["paused"])) == len(state["paused"]),
            "invalid-admission-state")
    require({READY, JOB, OTHER} <= state["runs"].keys() | state["completed"].keys(), "missing-instance")
    for key, run in state["runs"].items():
        require(key not in state["completed"] and run["parent"] in rows
                and run == instance(dict(state, paused=[]), run["parent"]), "orphaned-instance")
    for key, row in rows.items():
        for dependency, version in row["pins"].items():
            require(dependency in rows, "unresolved-pin")
            if version != rows[dependency]["version"]:
                # A mutually pinned pair can pass through mismatched versions only while isolated.
                require(key in CHECKS and callers(rows, key) == CI_PARENTS
                        and set(CI_PARENTS) <= set(state["paused"])
                        and not any(run["parent"] in CI_PARENTS for run in state["runs"].values()), "unsafe-version-pin")


def admit(state, key, parent):
    require(key not in state["runs"] and key not in state["completed"], "duplicate-run")
    result = deepcopy(state)
    result["runs"][key] = instance(state, parent)
    check(result)
    return result


def completion(state, key):
    return dict(environment=state["environment"], run=key, result="completed", snapshot=digest(state["runs"][key]))


def finish(state, evidence):
    """Independent simulated runner event. The writer has no operation that cancels work."""
    key = evidence["run"]
    require(key in state["runs"] and digest(evidence) == digest(completion(state, key)), "wrong-completion")
    result = deepcopy(state)
    result["completed"][key] = digest(evidence)
    del result["runs"][key]
    check(result)
    return result


def drained(state, parents):
    require(set(parents) <= set(state["paused"]), "admission-open")
    require(not any(r["parent"] in parents for r in state["runs"].values()), "awaiting-terminal-evidence")
    for key in set(parents).intersection((READY, JOB)):
        require(key in state["completed"], "missing-terminal-evidence")


# Every step has a distinct conditional effect and receipt. No operation is inferred from absence.
STAGES = {
    "managed": ("draining", [("rename", WORKER), *(("pause", k) for k in CALLERS)]),
    "draining": ("replaced", [("create", NEXT), ("enable-worker", NEXT),
                              *(("rebind", k) for k in CALLERS), *(("repin", k) for k in CHECKS),
                              ("retire", WORKER), *(("resume", k) for k in CALLERS)]),
    "replaced": ("retiring", [("pause", JOB)]),
    "retiring": ("decommissioned", [("decommission", JOB)]),
    "decommissioned": ("frozen", [("freeze", WORKER)]),
    "frozen": ("observed", [("handback", WORKER)]),
}


def effect(before, action, key):
    check(before)
    state = deepcopy(before)
    rows = state["rows"]
    stage = STAGES.get(state["phase"])
    require(stage and (action, key) == stage[1][state["serial"]], "unexpected-maintenance-action")
    if action == "rename":
        require(all(r["label"] != "Review fixture" for r in rows.values()), "duplicate-label")
        rows[key]["label"] = "Review fixture"
    elif action == "pause":
        state["paused"].append(key)
    elif action == "create":
        drained(state, CALLERS)
        require(key not in rows and callers(rows, WORKER) == sorted(CALLERS), "changed-replacement-closure")
        rows[key] = dict(rows[WORKER], object="fixture/" + NEXT, version=1)
        state["paused"].append(key)
    elif action == "enable-worker":
        state["paused"].remove(key)
    elif action == "rebind":
        drained(state, CALLERS)
        refs = rows[key]["refs"]
        require(NEXT not in state["paused"] and refs.count(rows[WORKER]["object"]) == 1, "missing-worker")
        refs[refs.index(rows[WORKER]["object"])] = rows[NEXT]["object"]
        rows[key]["version"] += 1
    elif action == "repin":
        drained(state, CALLERS)
        pending = STAGES["draining"][1][state["serial"]:]
        unpublished = {k for op, k in pending if op == "repin"}
        rows[key]["pins"] = {k: rows[k]["version"] + int(k in unpublished) for k in rows[key]["pins"]}
        rows[key]["version"] += 1
    elif action == "retire":
        drained(state, CALLERS)
        require(not callers(rows, WORKER) and callers(rows, NEXT) == sorted(CALLERS), "remaining-consumers")
        state["retired"].append(rows[WORKER]["object"])
        rows[WORKER] = rows.pop(NEXT)
    elif action == "resume":
        require(NEXT not in rows and not any(rows[d]["version"] != v for c in CHECKS
                for d, v in rows[c]["pins"].items()), "incomplete-cutover")
        state["paused"].remove(key)
    elif action == "decommission":
        drained(state, [JOB])
        require(not callers(rows, key) and not any(key in r["pins"] for r in rows.values()), "remaining-consumers")
        state["retired"].append(rows.pop(key)["object"])
        state["paused"].remove(key)
    elif action in ("freeze", "handback"):
        require(not set(CALLERS).intersection(r["parent"] for r in state["runs"].values()), "busy-scope")
    else:
        raise ValueError("unsupported-maintenance-action")
    state["revision"] += 1
    state["serial"] += 1
    if state["serial"] == len(stage[1]):
        state.update(phase=stage[0], serial=0)
    check(state)
    return state


def transition(before, goal):
    check(before)
    require(before["serial"] == 0, "resume-original-plan")
    actions = []
    if goal != before["phase"]:
        stage = STAGES.get(before["phase"])
        require(stage and goal == stage[0], "unsupported-or-released")
        actions = stage[1]
    states, ops = [before], []
    for action, key in actions:
        prior = states[-1]
        after = effect(prior, action, key)
        ops.append(dict(action=action, resource=key, executor="writer", before=digest(prior),
                        after=digest(after), expectedVersion=prior["revision"], version=after["revision"]))
        states.append(after)
    return ops, states


def configuration(rows, binding, *, phase="baseline", revision=0, retired=()):
    """Project reviewed configuration. Exclude physical IDs, execution data and authority."""
    names = {v["object"]: k for k, v in rows.items()}
    result = {}
    for key, row in rows.items():
        result[key] = {k: deepcopy(row[k]) for k in ("kind", "definition", "label", "version", "settings",
                                                      "credentials", "pins")}
        result[key]["dependencies"] = [names[i] for i in row["refs"]]
    return dict(formatVersion=1, kind="offline-maintenance", binding=binding, revision=revision,
                phase=phase, resources=result, retired=list(retired))


def backup(state, baseline):
    """Configuration only. Reconstruct the allowed projection independently of mutable runtime data."""
    check(state)
    require(type(state["revision"]) is int and re.fullmatch("[0-9a-f]{64}", state["binding"]),
            "invalid-checkpoint")
    require(state["phase"] in ("frozen", "observed") and state["serial"] == 0 and not state["runs"],
            "backup-requires-quiescent-checkpoint")
    require(state["retired"] == ["fixture/" + WORKER, "fixture/" + JOB]
            and state["rows"].keys() == baseline.keys() - {JOB} and not state["paused"], "retirement-mismatch")
    rows = state["rows"]
    for key, row in rows.items():
        source = baseline[key]
        expected = deepcopy(source)
        if key == WORKER:
            expected.update(object="fixture/" + NEXT, label="Review fixture", version=1)
        if key in CALLERS:
            expected["refs"] = [rows[WORKER]["object"] if i == baseline[WORKER]["object"] else i
                                for i in expected["refs"]]
        if key in (*CALLERS, *CHECKS):
            expected["version"] += 1
        if key in CHECKS:
            expected["pins"] = {k: v + int(k in (*CHECKS, *CI_PARENTS)) for k, v in source["pins"].items()}
        require(digest(expected) == digest(row), "unreviewed-backup-content")
    return configuration(rows, state["binding"], phase=state["phase"], revision=state["revision"],
                         retired=state["retired"])


def validate_backup(snapshot, checkpoint, baseline, binding):
    """The caller supplies a trusted checkpoint separately from the archive being read."""
    require(digest(snapshot) == checkpoint and snapshot["binding"] == binding, "untrusted-or-stale-backup")
    if snapshot["phase"] == "baseline":
        require(digest(configuration(baseline, binding)) == checkpoint, "unreviewed-baseline")
        return
    # Even an approved receipt cannot expand the projection or restore a retired identity.
    expected = seed(baseline, binding)
    for key in list(expected["runs"]):
        expected = finish(expected, completion(expected, key))
    for goal, _ in STAGES.values():
        expected = transition(expected, goal)[1][-1]
        if goal == snapshot["phase"]:
            break
    require(digest(backup(expected, baseline)) == checkpoint, "unreviewed-restore-content")
