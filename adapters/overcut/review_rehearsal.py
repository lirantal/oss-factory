"""Project a locally rebuilt Review comparison into a maintainer packet and inert documents."""
from copy import deepcopy

from fac_plan import digest
from review import PATH, parse, render
from review_compare import differences
from review_phase import READY
from review_reader import PARENTS


def example(model, scenario):
    """Only change a supported authored value in memory. Never edit the working tree."""
    model = deepcopy(model)
    if scenario == "current":
        return model, None
    if scenario == "shared":
        node = model["definitions"]["review"]["pass"]
        path, field, value = "/definitions/review/pass", "eligibility", "reproduced-clear-scoped-current"
    elif scenario == "ready-report":
        node = model["delivery"][READY]["review"]
        path, field, value = f"/delivery/{READY}/review", "report", "include-check-links"
    else:
        raise ValueError("Unknown example")
    edit = dict(path=f"spec/phases.json#{path}/{field}", before=node[field], after=value)
    node[field] = value
    return model, edit


def project(args, content):
    """Reconstruct complete exports from only the changed, owned instruction spans."""
    graph, _, _, _, archives = args
    candidates, sources = render(*args, content["mode"])
    if (content["writable"] is not False or content["evidence"] != "offline"
            or set(content["resources"]) != set(PARENTS)):
        raise ValueError("Expected a shadow comparison")
    parents, documents, expected = {}, {}, []
    for key in sorted(PARENTS):
        row = content["resources"][key]
        baseline, candidate = parse(archives[key]), candidates[key]
        if (row["ownership"] != "shadow" or digest(baseline) != row["baseline"]
                or digest(candidate) != row["desired"] or digest(sources[key]) != row["sourceMap"]
                or differences(baseline, candidate) not in ([], [PATH])):
            raise ValueError("Review scope or fingerprint mismatch")
        reconstructed = deepcopy(baseline)
        old, new = [doc["orchestration"]["definition"]["instructions"] for doc in (baseline, candidate)]
        spans = []
        for span in sources[key][PATH]:
            before, after = old[slice(*span["baseline"])], new[slice(*span["candidate"])]
            if before != after:
                if span["slot"] not in row["slots"]:
                    raise ValueError("Unexpected change in a preserved span")
                spans.append(dict(span, before=before, after=after))
        text = old
        for span in reversed(spans):
            a, b = span["baseline"]
            text = text[:a] + span["after"] + text[b:]
        reconstructed["orchestration"]["definition"]["instructions"] = text
        if digest(reconstructed) != row["desired"]:
            raise ValueError("Instruction reconstruction differs from complete export")
        if spans:
            expected.append(dict(action="review-instructions", resource=key, candidate=row["desired"]))
        documents[key] = (baseline, reconstructed)
        parents[key] = dict(baseline=row["baseline"], candidate=row["desired"], sourceMap=row["sourceMap"],
                            ownership=row["ownership"], classification=row["classification"],
                            risks=row["baselineToDesired"]["risks"], checks=graph["parents"][key]["checks"],
                            fixBudget=graph["parents"][key]["policy"]["fixBudget"], edits=spans)
    if expected != content["operations"]:
        raise ValueError("Review operations disagree with compiled changes")
    return parents, documents
