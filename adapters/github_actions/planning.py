"""Read detached files and report compatibility without granting runtime authority."""
from hashlib import sha256
import subprocess

from fac_ownership import read
from fac_plan import classify, digest
from fac_standalone import compare, required

from .adapter import KEYS, ROOT, encode, parse, project, require, workflow
from .replay import exercise

REMEDY = {
    "unsupported-gate": "Keep this job on its existing target until a deterministic gate has a tested mapping.",
    "entry-selection": "Bind original event IDs and distinguish PR comments from issue comments and openings.",
    "requester-authorization": "Verify the original sender and current repository permission independently.",
    "scope-decision": "Require a current final scope verdict from the bound producer.",
    "final-result-provenance": "Bind producer, instance, attempt, event, request and item to trusted run records.",
    "same-head-through-post": "Check the requested head at checkout and immediately before submission.",
    "same-issue-revision": "Recheck the original issue revision at the worker boundary.",
    "single-worker-stop": "Allow exactly one worker with no follow-up routing.",
    "target-limits": "Prove project concurrency and idle behavior separately before enabling traffic.",
    "missing-observation": "Capture the exact target version, activation, draft state and definition.",
    "binding-drift": "Reconcile version, activation or draft drift before accepting a new baseline.",
    "definition-drift": "Inspect the full native difference without executing the observed program.",
    "unsupported-intent": "Review changed portable settings even if the rendered file did not change.",
}


def incompatibilities(key, features, gates=()):
    missing = [k for k in required(key) if features.get(k) is not True]
    if gates:
        missing.append("unsupported-gate")
    return {k: REMEDY[k] for k in missing}


def diagnose(key, raw, expected):
    """A changed program loses its proof. Never run it to determine whether it is safe."""
    features = dict.fromkeys(required(key), True)
    try:
        observed = parse(raw.decode("utf-8"))
        steps = observed["jobs"]["check"]["steps"]
        wanted = expected["jobs"]["check"]["steps"]
        if ([s["id"] for s in steps] != [s["id"] for s in wanted]
                or [s.get("if") for s in steps] != [s.get("if") for s in wanted]
                or set(observed["jobs"]) != {"check"}):
            features["single-worker-stop"] = False
            return incompatibilities(key, features, ["unknown"])
        for step, reference in zip(steps, wanted):
            if step == reference:
                continue
            name = step["id"]
            if name == "entry":
                features["entry-selection"] = False
            else:
                features["final-result-provenance"] = False
                if name == "worker":
                    features["same-head-through-post" if key == KEYS[0] else "same-issue-revision"] = False
                else:
                    features["requester-authorization" if name == "intake" else "scope-decision"] = False
        if observed.get("permissions") != {} or observed.get("on") != expected["on"]:
            features["entry-selection"] = False
    except (ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        return {"definition-drift": REMEDY["definition-drift"]}
    return incompatibilities(key, features)


def load_register(path):
    require(not path.is_symlink(), "Unsafe inventory path")
    data = read(path)
    require(set(data) == {"formatVersion", "kind", "jobs"} and type(data["formatVersion"]) is int
            and data["formatVersion"] == 1 and data["kind"] == "detached-actions"
            and set(data["jobs"]) == set(KEYS), "Unexpected Actions inventory")
    return data["jobs"]


def observe(folder, key):
    """Only named fixture files may enter the read boundary. Never accept a path from a register."""
    require(key in KEYS and not folder.is_symlink(), "Unbound observation")
    path = folder / (key + ".yml")
    require(not path.is_symlink(), "Unsafe workflow path")
    if not path.exists() or not (folder / "state.json").exists():
        return None, None
    state = load_register(folder / "state.json")[key]
    require(set(state) == {"version", "active", "draft"} and type(state["version"]) is int
            and state["version"] > 0 and type(state["active"]) is bool and type(state["draft"]) is bool,
            "Incomplete version or activation evidence")
    require(path.is_file() and path.stat().st_size <= 100000, "Invalid observation")
    raw = path.read_bytes()
    return dict(state, sha256=sha256(raw).hexdigest()), raw


def plan(vectors, folder=None):
    key, graph = vectors["job"], vectors["graph"]
    require(key in KEYS, "Unknown Actions job")
    lock = load_register(ROOT / "baseline.json")[key]
    baseline = dict(version=lock["version"], sha256=lock["sha256"], active=False, draft=False)
    candidate = encode(workflow(key, graph))
    desired = dict(baseline, sha256=sha256(candidate.encode()).hexdigest())
    native = parse(candidate)
    projected = project(key, native)
    require(projected == {k: graph[k] for k in ("entries", "roles", "workflows")}
            | {k: graph["job"][k] for k in ("operation", "policy")}, "Candidate projection mismatch")
    observed, raw = observe(folder or ROOT / "snapshots", key)
    issues = []
    if observed is None:
        issues.append("missing-observation")
    else:
        if any(baseline[k] != observed[k] for k in ("version", "active", "draft")):
            issues.append("binding-drift")
        if observed["sha256"] != baseline["sha256"]:
            issues.append("definition-drift")
            issues.extend(diagnose(key, raw, native))
        else:
            require(project(key, parse(raw.decode("utf-8"))) == projected, "Observation projection mismatch")
    if digest(graph) != lock["graph"]:
        issues.append("unsupported-intent")
    comparison = classify(digest(baseline), digest(desired), digest(observed) if observed else None)
    observations = exercise(key, graph, native, {name: v["inputs"] for name, v in vectors["cases"].items()})
    checked = compare(vectors, observations, {k: "local synthetic step" for k in vectors["required"]})
    require(not checked["mismatches"], "Independent Actions traces differ from the shared cases")
    job = graph["job"]
    unsupported = {k: job["limits"][k] for k in ("maxActiveInstances", "idleTimeoutHours", "maxIdleHours")}
    gaps = {k: REMEDY[k] for k in [*checked["capabilityGaps"], "target-limits"]}
    return candidate, dict(formatVersion=1, target="detached-actions", job=key, deployable=False,
                           evidence="local-step-execution", contractDigest=digest(vectors),
                           baseline=baseline, desired=desired, observed=observed, comparison=comparison,
                           issues={k: REMEDY[k] for k in issues}, unsupportedLimits=unsupported,
                           projection=projected, cases=observations, capabilityGaps=gaps)
