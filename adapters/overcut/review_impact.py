"""Explicit reverse pins supplement ordinary parent -> workflow membership."""
from pathlib import Path

from fac_plan import closure
from fac_ownership import read
from review_phase import MERGE, READY

# These script-level dependencies are absent from the native allowed-workflow lists.
PINS = {
    "verify-ci": {READY: 10, MERGE: 5, "assess-repository-scope": 6, "verify-ci": 8, "deliver-fork-fix": 11,
                  "fix-review-comments": 10, "fix-ci-failures": 2},
    "deliver-fork-fix": {READY: 10, MERGE: 5, "fix-review-comments": 10, "fix-ci-failures": 2, "verify-ci": 8},
}


def observed_pins(index):
    receipt = read(Path(__file__).with_name("review-severity-observation.json"))["versions"]
    pins = {}
    for consumer, producers in PINS.items():
        pins[consumer] = {}
        for key in producers:
            row = index["orchestrations" if key in (READY, MERGE) else "workflows"][key]
            observed = receipt[key]
            pins[consumer][key] = observed["number"] if observed["publishedVersionId"] == row["publishedVersionId"] else None
    return pins


def impacts(graph, index, spec, changed):
    dependencies = {k: [] for k in graph["parents"]}
    reverse = {}
    for worker, parents in graph["consumers"].items():
        reverse[worker] = list(parents)
        for parent in parents:
            dependencies[parent].append(worker)
    for consumer, pins in PINS.items():
        for producer in pins:
            reverse.setdefault(producer, []).append(consumer)
    for worker, row in index["workflows"].items():
        for agent in row["agents"]:
            reverse.setdefault("agent/" + agent, []).append(worker)
        for credential in row["secrets"]:
            reverse.setdefault("credential/" + credential, []).append(worker)
    for key, row in spec["orchestrations"].items():
        if key.startswith("standalone-"):
            for worker in row["workflows"]:
                reverse.setdefault(worker, []).append(key)
    affected = closure(changed, reverse)
    return dict(dependencies={k: sorted(v) for k, v in dependencies.items()},
                affected=affected, pins=observed_pins(index),
                pinnedConsumers=sorted(k for k, pins in PINS.items() if set(pins).intersection(changed)))


def risks(paths):
    labels = set()
    for path in paths:
        field = path.removeprefix("/orchestration/definition/").split("/")[0]
        labels.update({
            "instructions": ["prompt", "branch-selection", "checks"],
            "goal": ["prompt", "checks"],
            "entryTriggers": ["trigger-breadth", "target-repositories", "branch-selection"],
            "allowedWorkflows": ["permissions", "checks"],
            "defaultModelKey": ["model", "provider-defaults"],
            "limits": ["checks"], "autoApprove": ["permissions", "checks"], "gates": ["checks"],
            "permissions": ["permissions"], "repositories": ["target-repositories"],
        }.get(field, ["unknown-field"]))
    return sorted(labels)


def dependency_fingerprints(graph, index, spec, adapter):
    """Reviewed dependencies are read as data only. Reassess opaque script pins on any edit."""
    from fac_plan import digest
    from review import parse

    result = {}
    for key in graph["consumers"]:
        row = index["workflows"][key]
        if row["file"] != f"workflows/{key}.json":
            raise ValueError("Unexpected workflow path")
        result[key] = digest([row, spec["workflows"][key], parse((adapter / row["file"]).read_bytes())])
    for agent in sorted({a for k in graph["consumers"] for a in index["workflows"][k]["agents"]}):
        row = index["agents"][agent]
        if row["file"] != f"agents/{agent}.json":
            raise ValueError("Unexpected agent path")
        result["agent/" + agent] = digest([row, parse((adapter / row["file"]).read_bytes())])
    for key in ("credentials", "access", "merge", "repositories", "parameters"):
        result["policy/" + key] = digest(spec[key])
    for key in ("model", "projectRepositoryMode", "parameters"):
        result["binding/" + key] = digest(index[key])
    return result


def dependency_changes(current, locked):
    if locked["formatVersion"] != 1:
        raise ValueError("Unsupported dependency register")
    expected = locked["fingerprints"]
    result = {}
    for key in sorted(current.keys() | expected.keys()):
        if current.get(key) == expected.get(key):
            continue
        if key.startswith("agent/"):
            flags = ["model", "permissions", "prompt"]
        elif key.startswith(("policy/", "binding/")):
            flags = ["provider-defaults", "model", "target-repositories", "permissions", "checks", "branch-selection"]
        else:
            flags = ["checks", "trigger-breadth", "prompt", "permissions", "branch-selection"]
        result[key] = flags
    return result
