"""Single-job contracts and a pure trace oracle. No dispatch or provider dependencies."""
import re

from fac_plan import digest

KEY = "standalone-review"
TRIAGE = "standalone-triage"
JOBS = (KEY, TRIAGE)
ROLES = ["write", "maintain", "admin"]
STAGES = ("intake", "scope", "worker")


def stages(key):
    return {KEY: STAGES, TRIAGE: ("intake", "worker")}[key]


def resolve(spec, model, key=KEY):
    """Resolve one supported profile. Adding a job requires its own boundary tests."""
    if (set(model) != {"formatVersion", "jobs"} or type(model["formatVersion"]) is not int
            or model["formatVersion"] != 1 or set(model["jobs"]) != set(JOBS) or key not in JOBS):
        raise ValueError("Unsupported standalone contract")
    job = model["jobs"][key]
    review = key == KEY
    kind = "pr" if review else "issue"
    access = spec["access"][kind]
    operation = key.removeprefix("standalone-")
    entry_rule = dict(command="/" + operation, context="untrusted")
    if review:
        entry_rule["onOpen"] = "non-draft"
    elif (access["policy"] != "repository-writer" or access["alternativeEvidence"] != []
          or access["externalContributorRule"]["enabled"] is not False or access["trustedContributor"]["enabled"] is not False):
        raise ValueError("Unsupported issue authorization")
    if (set(job) != {"operation", "entry", "policy", *stages(key), "completion", "limits"}
            or job["operation"] != operation or job["completion"] != "stop-after-worker"
            or job["entry"] != entry_rule or job["policy"] != "repository-writer"
            or spec["access"]["standalone"]["policy"] != job["policy"]
            or access.get("human") is not True or access["effectiveRoles"] != ROLES):
        raise ValueError("Unsupported standalone entry, authority or completion")
    limits = job["limits"]
    if (set(limits) != {"maxSteps", "maxParallelSteps", "maxRepeatsPerWorkflow", "maxActiveInstances",
                        "maxIdleHours", "idleTimeoutHours"}
            or any(type(v) is not int or v < 1 for v in limits.values())
            or limits["maxSteps"] != len(stages(key)) or limits["maxParallelSteps"] != 1 or limits["maxRepeatsPerWorkflow"] != 1
            or limits["idleTimeoutHours"] > limits["maxIdleHours"]):
        raise ValueError("Invalid standalone execution limits")
    chain = [job[k] for k in stages(key)]
    parent = spec["orchestrations"][key]
    expected = (["github-issue-intake", "assess-repository-scope", "code-review"] if review
                else ["github-issue-intake", "automated-ticket-triage"])
    routes = [{"from": chain[0], "when": "authorized-" + operation, "to": chain[1]}]
    if review:
        routes.append({"from": job["scope"], "when": "in-scope", "to": job["worker"]})
    if (chain != expected or parent["workflows"] != chain or parent["routes"] != routes or parent["gates"]
            or parent["autoApproveThreshold"] != 0.95):
        raise ValueError("Unexpected standalone job boundary")
    worker = spec["workflows"][job["worker"]]
    if worker["triggers"] or worker["credentials"]:
        raise ValueError("Standalone worker gained a direct trigger or credential")
    params = [p for p in spec["parameters"] if p["key"] == "standalone_intake_route"]
    if len(params) != 1 or params[0]["default"] != "issue-to-pr" or params[0]["overrides"].get(key) != job["operation"]:
        raise ValueError("Ambiguous standalone intake route")

    def entry(event, field, operator, value):
        return {"event": event, "first": job["intake"], "filter": {"and": [
            dict(field="source", operator="equals", value="Github"),
            dict(field="actor.kind", operator="equals", value="User"),
            dict(field=field, operator=operator, value=value),
        ]}}

    pattern = r"^\s*" + re.escape(job["entry"]["command"]) + r"(?:\s+[\s\S]*)?$"
    event = "pull_request_commented" if review else "issue_commented"
    entries = [entry(event, "comment.body", "matches", pattern)]
    if review:
        entries.append(entry("pull_request_opened", "pr.draft", "equals", False))
    return dict(job=job, entries=entries, workflows=chain, roles=access["effectiveRoles"])


def matches(entries, event):
    def test(rule):
        value, expected = event.get(rule["field"]), rule["value"]
        if rule["operator"] == "equals":
            return type(value) is type(expected) and value == expected
        return rule["operator"] == "matches" and isinstance(value, str) and bool(re.fullmatch(expected, value))

    return any(e["event"] == event.get("event") and all(test(r) for r in e["filter"]["and"]) for e in entries)


def valid_identity(identity, *, review):
    revision = "head" if review else "revision"
    return (isinstance(identity, dict) and identity.get("kind") == ("pr" if review else "issue")
            and type(identity.get("number")) is int and identity["number"] > 0
            and all(isinstance(identity.get(k), str) and identity[k].strip() for k in
                    ("repository", "requester", "eventId", "requestId", "instance", "attempt", revision))
            and bool(re.fullmatch("[0-9a-f]{40}" if review else "[0-9a-f]{64}", identity[revision])))


def trace(graph, request, intake, scope=None, worker=None):
    """Evaluate normalized synthetic observations. Matching evidence is required at every handoff."""
    job, visited = graph["job"], []

    def stop(outcome):
        return dict(outcome=outcome, visited=visited)

    if not matches(graph["entries"], request):
        return stop("skip")
    identity = request.get("identity")

    def final(stage, result):
        return (isinstance(result, dict) and result.get("success") is True and result.get("final") is True
                and result.get("producer") == job[stage] and digest(result.get("identity")) == digest(identity))

    review = job["operation"] == "review"
    visited.append(job["intake"])
    if (not final("intake", intake) or intake.get("authorized") is not True
            or intake.get("role") not in graph["roles"] or intake.get("policy") != job["policy"]
            or intake.get("operation") != job["operation"] or intake.get("dispatch") != "standalone"
            or intake.get("route") != job["operation"] or intake.get("unchanged") is not True
            or request.get("open") is not True or not valid_identity(identity, review=review)
            or request.get("sender") != identity["requester"]):
        return stop("denied")
    if not review:
        visited.append(job["worker"])
        return stop("triaged" if final("worker", worker) else "triage-blocked")
    visited.append(job["scope"])
    if not final("scope", scope) or scope.get("current") is not True:
        return stop("scope-blocked")
    if scope.get("verdict") == "out_of_scope" and scope.get("closed") is True and scope.get("proceed") is False:
        return stop("closed")
    if scope.get("verdict") != "in_scope" or scope.get("proceed") is not True or scope.get("closed") is not False:
        return stop("scope-blocked")
    visited.append(job["worker"])
    if (not final("worker", worker) or worker.get("checkout") != identity["head"]
            or worker.get("beforePost") != identity["head"]):
        return stop("review-blocked")
    return stop("reviewed")


def cases(suite):
    """Expand the same named requests and expected traces for any renderer or reader."""
    if suite["job"] not in JOBS or type(suite["formatVersion"]) is not int or suite["formatVersion"] != 1:
        raise ValueError("Unsupported trace suite")
    roles = stages(suite["job"])
    if set(suite["evidence"]) != set(roles):
        raise ValueError("Unexpected job evidence")
    names = set()
    for case in suite["cases"]:
        name = case["name"]
        if name in names or set(case) - {"name", "request", "identity", "expect", *roles}:
            raise ValueError("Ambiguous standalone case")
        names.add(name)
        identity = suite["identity"] | case.get("identity", {})
        inputs = {"request": suite["request"] | case.get("request", {}) | {"identity": identity}}
        for stage in roles:
            overrides = case.get(stage, {})
            inputs[stage] = (dict(success=True, final=True) | suite["evidence"][stage] | overrides
                             | {"identity": identity | overrides.get("identity", {})})
        outcome = case["expect"]
        yield name, inputs, dict(outcome=outcome, visited=suite["paths"][outcome])


# A matching archive or a simulated trace cannot establish a runtime guarantee.
REQUIRED = ("entry-selection", "requester-authorization", "scope-decision",
            "final-result-provenance", "same-head-through-post", "single-worker-stop")


def required(key):
    if key == TRIAGE:
        return ("entry-selection", "requester-authorization", "final-result-provenance",
                "same-issue-revision", "single-worker-stop")
    return REQUIRED


def gaps(evidence, job=KEY):
    """Common coverage report for adapters. Omitted and partial checks stay open."""
    return {key: evidence.get(key, "missing") for key in required(job) if evidence.get(key) != "verified"}


def contract(graph, suite):
    """Expand defaults so other adapters need only JSON, without this implementation."""
    key = suite["job"]
    if key != "standalone-" + graph["job"]["operation"]:
        raise ValueError("Cases for another job")
    return dict(formatVersion=1, job=key, graph=graph, required=list(required(key)),
                cases={name: dict(inputs=inputs, expected=expected) for name, inputs, expected in cases(suite)})


def compare(vectors, results, evidence):
    """Compare normalized adapter traces, including refusals, separately from runtime evidence."""
    if (type(vectors["formatVersion"]) is not int or vectors["formatVersion"] != 1
            or vectors["job"] not in JOBS or vectors["required"] != list(required(vectors["job"])) or not vectors["cases"]):
        raise ValueError("Unsupported or empty standalone suite")
    expected = vectors["cases"]
    mismatches = {}
    for name in sorted(expected.keys() | results.keys()):
        if name not in expected:
            mismatches[name] = "unexpected case"
        elif name not in results:
            mismatches[name] = "missing case"
        elif results[name] != expected[name]["expected"]:
            mismatches[name] = "outcome or workflow order differs"
    return dict(mismatches=mismatches, capabilityGaps=gaps(evidence, vectors["job"]))
