"""Application policy for a trusted collector. It cannot restrict the underlying credential."""
from fac_plan import digest
from review import PROJECT
from review_phase import INTAKE_STEPS, ISSUE, READY, MERGE

PARENTS = (ISSUE, READY, MERGE)
STATE = ("id", "currentVersionId", "active", "hasUnpublishedChanges")
# Reviewed project and stable key -> detail ID bindings. Independent of received inventory.
APPROVED = "049ba3bb8acd7e56dbd5e157bc22305628f6483c8d098b311eb5e80c0261b7f2"
ADVISORY_INTAKE_IDS = {
    "collect-advisory-intake-security": "cmy5kz3lt00d2140rbgqpuyip",
    "assess-advisory-intake-security": "cmy5kz45g00c16ort3fp4ufa2",
    "validate-advisory-intake-security": "cmy5kz4o300d8ikhen1w8722c",
}


def bindings(index):
    scope = dict(project=PROJECT, workflows={k: v["sourceId"] for k, v in index["workflows"].items()},
                 parents={k: index["orchestrations"][k]["sourceId"] for k in PARENTS})
    intake_ids = {
        INTAKE_STEPS[0]: "cmy3bd5oy002yhx2kqe3fmj8i",
        INTAKE_STEPS[1]: "cmy3ark93003413tigj1doy7b",
        INTAKE_STEPS[2]: "cmy3bd7kn00327czety6ovnim",
    }
    workflows = scope["workflows"]
    for approved in (intake_ids, ADVISORY_INTAKE_IDS):
        registered = {key: workflows[key] for key in approved if key in workflows}
        if registered and registered != approved:
            raise ValueError("Unreviewed intake reader scope")
    baseline = dict(scope, workflows={key: value for key, value in workflows.items()
                                     if key not in intake_ids and key not in ADVISORY_INTAKE_IDS})
    if digest(baseline) != APPROVED:
        raise ValueError("Unreviewed reader scope")
    return scope


def restricted_reader(transport, index):
    scope = bindings(index)
    workflows = set(scope["workflows"].values())
    parents = set(scope["parents"].values())

    def allowed(method, args):
        if method in ("list_workflows", "list_orchestrations"):
            skip = args.get("skip")
            return (type(skip) is int and 0 <= skip < 1000 and type(args.get("take")) is int
                    and args == dict(skip=skip, take=10, orderBy=[{"id": "Asc"}]))
        if method == "get_workflow":
            return set(args) == {"workflowId"} and args["workflowId"] in workflows
        if method == "get_orchestration":
            return set(args) == {"orchestrationId"} and args["orchestrationId"] in parents
        if method == "export_orchestration":
            return (set(args) == {"orchestrationId", "committed"} and args["committed"] is True
                    and args["orchestrationId"] in parents)
        return False

    def project_row(row, fields):
        if row["projectId"] != PROJECT:
            raise ValueError("Unexpected project")
        return dict(projectId=PROJECT, **{key: row[key] for key in fields})

    def read(method, project, **args):
        if project != PROJECT or not allowed(method, args):
            raise ValueError("Outside reader scope")
        try:
            result = transport(method, PROJECT, **args)
            if method == "export_orchestration":
                data = result["json"]
                if (result.get("committed", True) is not True or not isinstance(data, (str, bytes))
                        or len(data) > 1024 * 1024):
                    raise ValueError("Invalid committed export")
                return {"json": data}
            if method in ("list_workflows", "list_orchestrations"):
                key, fields = ("result", ("id",)) if method == "list_workflows" else ("orchestrations", STATE)
                rows = result[key]
                if not isinstance(rows, list) or len(rows) > args["take"]:
                    raise ValueError("Invalid page")
                return {key: [project_row(row, fields) for row in rows]}
            return project_row(result, STATE)
        except Exception:
            # A connector exception can include request headers or a response body.
            raise ValueError("Reader request failed") from None

    return read
