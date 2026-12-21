"""Project the Review exports into a bounded, read-only planning contract."""
from fac_plan import classify, digest, instant
from review import PATH, PROJECT, parse, render
from review_compare import differences
from review_impact import impacts, risks
from review_reader import PARENTS, validate_capture, validate_receipt


def changes(before, after):
    # Unknown key names can themselves contain private information.
    paths = differences(before, after)
    return {"count": len(paths), "risks": risks(paths),
            "fields": sorted({p if p == PATH else "outside-review" for p in paths})}


def metadata(row, expected):
    issues = []
    if not row["active"]:
        issues.append("inactive")
    if row["hasUnpublishedChanges"]:
        issues.append("draft")
    if row["currentVersionId"] != expected:
        issues.append("version")
    return dict(version=row["currentVersionId"], active=row["active"],
                draft=row["hasUnpublishedChanges"], issues=issues)


def plan(args, mode, selection, observation, *, offline=False, historical=False, local_changes=None):
    graph, spec, index, register, archives = args
    candidates, sources = render(*args, mode)
    if not selection or not set(selection) <= set(PARENTS):
        raise ValueError("Unknown scope")
    if offline and observation is not None:
        raise ValueError("Mixed evidence")
    excluded = None
    reduced = observation is not None and observation.get("formatVersion") == 2
    if observation is not None:
        excluded = validate_receipt(observation, index) if reduced else validate_capture(observation, index)
        if not historical:
            instant(observation["observedAt"])
    blockers, operations, changed = set(), [], set()
    local_changes = local_changes or {}
    if local_changes:
        blockers.add("unreviewed-dependencies")
        changed.update(local_changes)
        if any(k.startswith(("policy/", "binding/")) for k in local_changes):
            changed.update(PARENTS)
    if reduced:
        blockers.add("operator-receipt-unverified")
    if historical:
        blockers.add("historical-only")
    if observation is None and not offline:
        blockers.add("missing-observation")
    parents, workers = {}, {}
    for key in sorted(graph["consumers"]):
        expected = index["workflows"][key]["publishedVersionId"]
        observed = metadata(observation["workflows"][key], expected) if observation else None
        workers[key] = dict(baseline=expected, observed=observed)
        if observed and observed["issues"]:
            changed.add(key)
            for issue in observed["issues"]:
                blockers.add(f"dependency-{issue}/{key}")
    for key in sorted(PARENTS):
        baseline, candidate = parse(archives[key]), candidates[key]
        expected = register["parents"][key]["publishedVersionId"]
        actual = observation["parents"][key] if observation else None
        observed = metadata(actual, expected) if actual else None
        b, d = digest(baseline), digest(candidate)
        if reduced:
            o = actual["payloadDigest"]
            supported = actual["exportFormat"] == baseline["_formatVersion"]
            # Only compute field-level diffs when a local document matches the entire observed hash.
            payload = baseline if o == b else candidate if o == d else None
            if payload is not None and not supported:
                raise ValueError("Inconsistent receipt")
        else:
            payload = actual["payload"] if actual else None
            supported = not actual or payload.get("_formatVersion") == baseline["_formatVersion"]
            o = digest(payload) if actual else None
        status = classify(b, d, o, supported=supported)
        if offline:
            status = "baseline-match" if b == d else "baseline-difference"
        if status in ("conflict", "drift", "unsupported", "converged-externally"):
            blockers.add(f"{status}/{key}")
        if observed:
            for issue in observed["issues"]:
                blockers.add(f"parent-{issue}/{key}")
            if observed["issues"] or b != o:
                changed.add(key)
        if b != d:
            changed.add(key)
            if status in ("intended", "baseline-difference"):
                operations.append(dict(action="review-instructions", resource=key, candidate=d))
        slot_modes = graph["reviewOwnership"][key]
        modes = set(slot_modes.values())
        ownership = next(iter(modes)) if len(modes) == 1 else "mixed"
        if ownership != "shadow":
            blockers.add(f"ownership-review/{key}")
        parents[key] = dict(
            baselineVersion=expected, baseline=b, desired=d, observedPayload=o, observed=observed,
            classification=status, baselineToDesired=changes(baseline, candidate),
            baselineToObserved=changes(baseline, payload) if payload else None,
            observedToDesired=changes(payload, candidate) if payload else None,
            ownership=ownership, slotOwnership=slot_modes, sourceMap=digest(sources[key]),
            slots=[s["slot"] for s in register["parents"][key]["slots"]])
    impact = impacts(graph, index, spec, changed)
    if (set(impact["affected"]) & set(PARENTS)) - set(selection):
        blockers.add("partial-selection")
    for consumer in impact["pinnedConsumers"]:
        blockers.add("review-version-pin/" + consumer)
    evidence = "offline" if offline else "capture" if observation else "unknown"
    if historical or reduced:
        evidence = "historical" if historical else "operator-receipt"
    return dict(
        target=PROJECT, sourceFormat=1, scope=sorted(set(selection)), mode=mode,
        evidence=evidence,
        baselineDate=index["captured"], resources=parents, workflows=workers, impact=impact,
        dependencyChanges=local_changes, unmanagedCounts=excluded, blockers=sorted(blockers), operations=operations, writable=False,
        externalSettings="unknown", candidateFormat="native-export",
        verify=["Repeat committed reads and dependency checks", "Compare active version and full payload"],
        rollback="Replan the previous compatible set. Preserve drafts and reconcile runtime effects separately.")
