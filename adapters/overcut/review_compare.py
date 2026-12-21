"""Read-only pilot comparison against a caller-supplied MCP reader or fixture."""
from review import PATH, PROJECT, parse
from review_phase import ISSUE, READY, MERGE


def differences(left, right, path=""):
    """Exact JSON differences. Keep array order, missing fields, types and nulls distinct."""
    if type(left) is not type(right):
        return [path]
    if isinstance(left, dict):
        paths = []
        for key in sorted(left.keys() | right.keys()):
            child = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in left or key not in right:
                paths.append(child)
            else:
                paths.extend(differences(left[key], right[key], child))
        return paths
    if isinstance(left, list):
        if len(left) != len(right):
            return [path]
        return [p for i, (a, b) in enumerate(zip(left, right)) for p in differences(a, b, f"{path}/{i}")]
    return [] if left == right else [path]


def compare(reader, index, archives, candidates):
    """Compare complete exports after inventory selection. Never persist observed values."""
    if set(candidates) != {ISSUE, READY, MERGE} or archives.keys() != candidates.keys():
        raise ValueError("Incomplete parent set")

    def metadata(key):
        identity = index["orchestrations"][key]["sourceId"]
        row = reader("get_orchestration", PROJECT, orchestrationId=identity)
        if (row["projectId"] != PROJECT or row["id"] != identity or not row["currentVersionId"]
                or type(row["active"]) is not bool or type(row["hasUnpublishedChanges"]) is not bool):
            raise ValueError("Missing or mismatched version evidence")
        return row["currentVersionId"], row["active"], row["hasUnpublishedChanges"]

    states, report = {}, {}
    for key, candidate in candidates.items():
        row = index["orchestrations"][key]
        states[key] = metadata(key)
        export = reader("export_orchestration", PROJECT, orchestrationId=row["sourceId"], committed=True)
        if export.get("committed", True) is not True:
            raise ValueError("Draft export")
        observed = parse(export["json"])
        if states[key] != metadata(key):
            raise ValueError("Version moved during export")
        baseline = parse(archives[key])
        definition = observed["orchestration"]["definition"]
        required = baseline["orchestration"]["definition"].keys()
        if (observed["_formatVersion"] != baseline["_formatVersion"] or not required <= definition.keys()
                or not isinstance(definition["instructions"], str) or not definition["instructions"]
                or not observed["orchestration"].get("name")):
            raise ValueError("Incomplete or unsupported export")
        delta = differences(baseline, observed)
        if any(p.startswith(("/refs", "/orchestration/definition/allowedWorkflows",
                             "/orchestration/definition/entryTriggers")) for p in delta):
            raise ValueError("Unverified live references or entry")
        intended = differences(baseline, candidate)
        if intended not in ([], [PATH]):
            raise ValueError("Change outside the Review boundary")
        version, active, draft = states[key]
        report[key] = dict(baselineToCandidate=intended, baselineToLive=delta,
                           liveToCandidate=differences(observed, candidate),
                           versionChanged=version != row["publishedVersionId"], active=active, draft=draft)
    if any(metadata(k) != v for k, v in states.items()):
        raise ValueError("Version moved across the observation")
    return report
