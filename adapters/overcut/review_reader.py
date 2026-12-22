"""Separate read-only collection boundary. No credentials, scheduler or network client."""
import re

from fac_plan import digest, instant, timestamp
from review import PROJECT, parse
from review_access import PARENTS, STATE, bindings, restricted_reader


def state(row):
    return {name: row[name] for name in STATE}


def collect(call, index):
    """Inject a protected MCP transport returning unwrapped results. Treat output as private."""
    call = restricted_reader(call, index)
    started = timestamp().isoformat()

    def inventory(kind):
        seen = {}
        for _ in range(100):
            page = call("list_" + kind, PROJECT, skip=len(seen), take=10, orderBy=[{"id": "Asc"}])
            rows = page["orchestrations" if kind == "orchestrations" else "result"]
            if not rows:
                return seen
            for row in rows:
                if row["id"] in seen:
                    raise ValueError("Repeated page")
                seen[row["id"]] = row
        raise ValueError("Inventory did not terminate")

    def sweep():
        flows = inventory("workflows")
        parents = inventory("orchestrations")
        checks = {}
        for key, row in index["workflows"].items():
            identity = row["sourceId"]
            if identity not in flows:
                raise ValueError("Missing workflow")
            detail = call("get_workflow", PROJECT, workflowId=identity)
            if detail["id"] != identity or detail["projectId"] != PROJECT:
                raise ValueError("Workflow binding mismatch")
            checks[key] = state(detail)
        return checks, {k: state(v) for k, v in parents.items()}, sorted(flows)

    def detail(identity):
        row = call("get_orchestration", PROJECT, orchestrationId=identity)
        if row["projectId"] != PROJECT or row["id"] != identity:
            raise ValueError("Parent binding mismatch")
        return state(row)

    workers, parents, workflow_ids = sweep()
    exports = {}
    for key in PARENTS:
        identity = index["orchestrations"][key]["sourceId"]
        before = detail(identity)
        result = call("export_orchestration", PROJECT, orchestrationId=identity, committed=True)
        if not before["currentVersionId"]:
            raise ValueError("Committed export required")
        payload = parse(result["json"])
        if before != parents[identity] or before != detail(identity):
            raise ValueError("Parent moved during export")
        exports[key] = dict(**before, payload=payload)
    if (workers, parents, workflow_ids) != sweep():
        raise ValueError("Inventory moved during capture")
    capture = dict(formatVersion=1, projectId=PROJECT, observedAt=started, parents=exports, workflows=workers,
                   inventory={"orchestrations": sorted(parents), "workflows": workflow_ids})
    validate_capture(capture, index)
    return capture


def validate_capture(data, index):
    """Only accept a complete, correctly bound inventory. Never log untrusted field values."""
    if (type(data["formatVersion"]) is not int or data["formatVersion"] != 1
            or data["projectId"] != PROJECT or set(data["parents"]) != set(PARENTS)
            or set(data["workflows"]) != set(index["workflows"])):
        raise ValueError("Wrong target or incomplete capture")
    excluded = {}
    for kind in ("workflows", "orchestrations"):
        expected = {row["sourceId"] for row in index[kind].values()}
        ids = data["inventory"][kind]
        if not isinstance(ids, list) or len(set(ids)) != len(ids) or not expected <= set(ids):
            raise ValueError("Incomplete inventory")
        excluded[kind] = len(set(ids) - expected)
        for key, row in data["parents" if kind == "orchestrations" else kind].items():
            if (row["id"] != index[kind][key]["sourceId"]
                    or not isinstance(row["currentVersionId"], str) or not row["currentVersionId"]
                    or any(type(row[k]) is not bool for k in ("active", "hasUnpublishedChanges"))):
                raise ValueError("Invalid metadata")
            if kind == "orchestrations":
                doc = row["payload"]
                if (not isinstance(doc["orchestration"]["definition"]["instructions"], str)
                        or not doc["orchestration"]["definition"]["instructions"]
                        or not doc["refs"]["workflows"] or not doc["orchestration"]["name"]):
                    raise ValueError("Missing payload evidence")
    return excluded


def replay_pilot(ledger, index, archives):
    """Replay only the pilot's committed, zero-delta receipt. This is historical evidence."""
    if (ledger["base"] != "577363176e45a82143c72097a44b7ce0faf72abd"
            or ledger["projectId"] != PROJECT or ledger["collectedOn"] != "2026-12-21"
            or ledger["orchestrations"] != ledger["final"]["o"]):
        raise ValueError("Unrecognized receipt")

    def rows(items):
        result = {item["id"]: item for item in items}
        if len(result) != len(items):
            raise ValueError("Ambiguous receipt")
        return result

    first = rows(ledger["workflows"])
    final = rows(ledger["final"]["w"])
    last = rows(ledger["final"]["last"])
    inventory = rows(ledger["orchestrations"])
    workers, parents = {}, {}
    for key, row in index["workflows"].items():
        identity = row["sourceId"]
        if first[identity] != final[identity]:
            raise ValueError("Dependency moved")
        workers[key] = first[identity]
    for key in PARENTS:
        row = index["orchestrations"][key]
        check = ledger["beforeAfter"][key]
        before = check["before"]
        if (check["committed"] is not True or check["baselineToLive"] != []
                or not before == check["after"] == last[row["sourceId"]]
                or state(before) != inventory[row["sourceId"]]
                or before["currentVersionId"] != row["publishedVersionId"]):
            raise ValueError("Missing committed equality evidence")
        parents[key] = dict(**state(before), payload=parse(archives[key]))
    return dict(formatVersion=1, projectId=PROJECT, observedAt=ledger["collectedOn"],
                parents=parents, workflows=workers,
                inventory={"orchestrations": sorted(inventory), "workflows": sorted(first)})


def receipt(data, index):
    """Reduce a complete private capture inside the trusted process, without saving raw bodies."""
    excluded = validate_capture(data, index)
    parents = {}
    for key, row in data["parents"].items():
        payload = row["payload"]
        parents[key] = dict(**state(row), payloadDigest=digest(payload), exportFormat=payload["_formatVersion"])
    result = dict(formatVersion=2, projectId=PROJECT, observedAt=instant(data["observedAt"]).isoformat(),
                  parents=parents, workflows={k: state(v) for k, v in data["workflows"].items()},
                  unmanagedCounts=excluded)
    validate_receipt(result, index)
    return result


def validate_receipt(data, index):
    """Closed, metadata-only schema. Shape and freshness cannot authenticate a submitter."""
    scope = bindings(index)
    if (set(data) != {"formatVersion", "projectId", "observedAt", "parents", "workflows", "unmanagedCounts"}
            or type(data["formatVersion"]) is not int or data["formatVersion"] != 2
            or data["projectId"] != PROJECT or instant(data["observedAt"]).isoformat() != data["observedAt"]):
        raise ValueError("Invalid receipt")
    counts = data["unmanagedCounts"]
    if (set(counts) != {"workflows", "orchestrations"}
            or any(type(n) is not int or not 0 <= n < 1000 for n in counts.values())):
        raise ValueError("Invalid unmanaged counts")
    for kind in ("parents", "workflows"):
        if set(data[kind]) != set(scope[kind]):
            raise ValueError("Incomplete receipt")
        fields = set(STATE)
        if kind == "parents":
            fields.update(("payloadDigest", "exportFormat"))
        for key, row in data[kind].items():
            if (set(row) != fields or row["id"] != scope[kind][key]
                    or not re.fullmatch(r"c[a-z0-9]{24}", row["currentVersionId"])
                    or any(type(row[k]) is not bool for k in ("active", "hasUnpublishedChanges"))):
                raise ValueError("Invalid receipt metadata")
            if kind == "parents" and (not re.fullmatch(r"[0-9a-f]{64}", row["payloadDigest"])
                                     or not re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,4}){2}", row["exportFormat"])):
                raise ValueError("Invalid export fingerprint or format")
    return counts


def collect_receipt(call, index):
    """The only output intended to cross from a collector to a separate planner."""
    try:
        return receipt(collect(call, index), index)
    except Exception:
        raise ValueError("Incomplete Review observation") from None
