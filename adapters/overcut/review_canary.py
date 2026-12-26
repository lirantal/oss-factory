"""Extract a reviewed reporting example. Never copy the parent definition into the canary."""
from fac_documents import REPORTS
from fac_plan import digest
from review_impact import impacts, observed_pins
from review_phase import READY
from review_reader import PARENTS

CONSUMERS = ["deliver-fork-fix", "verify-ci"]


def assess(args, baseline, change, parents):
    graph, spec, index, _, _ = args
    if (baseline["operations"] or baseline["blockers"] or baseline["source"] !=
            {k: v for k, v in change["source"].items() if k != "example"}):
        raise ValueError("Reconcile working inputs before preparing the canary")
    if (change["writable"] is not False or change["evidence"] != "offline"
            or change["mode"] != "compatibility" or change["scope"] != sorted(PARENTS)
            or change["dependencyChanges"] or change["blockers"] != ["review-version-pin/" + k for k in CONSUMERS]
            or change["operations"] != [dict(action="review-instructions", resource=READY,
                                              candidate=parents[READY]["candidate"])]):
        raise ValueError("Unexpected candidate scope or dependencies")
    assessment = {}
    for key in PARENTS:
        row = parents[key]
        impact = impacts(graph, index, spec, [key])
        triggers = spec["orchestrations"][key]["entries"]
        if (row["ownership"] != "shadow" or len(triggers) != 1 or triggers[0]["first"] not in ("assess-repository-scope", "collect-intake-security")
                or (key != READY and (row["edits"] or row["baseline"] != row["candidate"]))):
            raise ValueError("Unexpected ownership, entry or additional change")
        assessment[key] = dict(ownership=row["ownership"], event=triggers[0]["event"],
                               entryFingerprint=digest(triggers), reversePins=impact["pinnedConsumers"],
                               allowedJobs=len(spec["orchestrations"][key]["workflows"]),
                               affected=impact["affected"])
        if key == READY and (impact != change["impact"] or impact["pinnedConsumers"] != CONSUMERS
                             or impact["pins"] != observed_pins(index)
                             or any(impact["pins"][k].get(READY) is None for k in CONSUMERS)
                             or len({impact["pins"][k][READY] for k in CONSUMERS}) != 1):
            raise ValueError("Review the real pin graph before changing the drill")
    edits = parents[READY]["edits"]
    if (len(edits) != 1 or edits[0]["slot"] != "report"
            or (edits[0]["before"], edits[0]["after"]) != REPORTS):
        raise ValueError("Expected the reviewed report span only")
    # Build positive projections from the compiler. Never strip a production export down by deletion.
    pair = [{"report": edits[0][side]} for side in ("before", "after")]
    return dict(assessment=assessment, sourceSlot="report", parent=READY,
                sourceMap=parents[READY]["sourceMap"], blockers=change["blockers"],
                pins=change["impact"]["pins"], comparison=digest(change)), pair
