"""Single-job contracts and a pure trace oracle. No dispatch or provider dependencies."""
import re

from fac_plan import digest

KEY = "standalone-review"
ROLES = ["write", "maintain", "admin"]
STAGES = ("intake", "scope", "worker")


def resolve(spec, model):
    """Resolve the first supported profile. Adding a job requires its own boundary tests."""
    if (set(model) != {"formatVersion", "jobs"} or type(model["formatVersion"]) is not int
            or model["formatVersion"] != 1 or set(model["jobs"]) != {KEY}):
        raise ValueError("Unsupported standalone contract")
    job = model["jobs"][KEY]
    if (set(job) != {"operation", "entry", "policy", *STAGES, "completion", "limits"}
            or job["operation"] != "review" or job["completion"] != "stop-after-worker"
            or job["entry"] != dict(command="/review", onOpen="non-draft", context="untrusted")
            or job["policy"] != "repository-writer" or spec["access"]["standalone"]["policy"] != job["policy"]
            or spec["access"]["pr"].get("human") is not True or spec["access"]["pr"]["effectiveRoles"] != ROLES):
        raise ValueError("Unsupported standalone review entry, authority or completion")
    limits = job["limits"]
    if (set(limits) != {"maxSteps", "maxParallelSteps", "maxRepeatsPerWorkflow", "maxActiveInstances",
                        "maxIdleHours", "idleTimeoutHours"}
            or any(type(v) is not int or v < 1 for v in limits.values())
            or limits["maxSteps"] != 3 or limits["maxParallelSteps"] != 1 or limits["maxRepeatsPerWorkflow"] != 1
            or limits["idleTimeoutHours"] > limits["maxIdleHours"]):
        raise ValueError("Invalid standalone execution limits")
    chain = [job[k] for k in STAGES]
    parent = spec["orchestrations"][KEY]
    routes = [{"from": job["intake"], "when": "authorized-review", "to": job["scope"]},
              {"from": job["scope"], "when": "in-scope", "to": job["worker"]}]
    if (chain != ["github-issue-intake", "assess-repository-scope", "code-review"]
            or parent["workflows"] != chain or parent["routes"] != routes or parent["gates"]
            or parent["autoApproveThreshold"] != 0.95):
        raise ValueError("Expected only intake, scope and one review")
    worker = spec["workflows"][job["worker"]]
    if worker["triggers"] or worker["credentials"]:
        raise ValueError("Review worker gained a direct trigger or credential")
    params = [p for p in spec["parameters"] if p["key"] == "standalone_intake_route"]
    if len(params) != 1 or params[0]["default"] != "issue-to-pr" or params[0]["overrides"].get(KEY) != job["operation"]:
        raise ValueError("Ambiguous standalone intake route")

    def entry(event, field, operator, value):
        return {"event": event, "first": job["intake"], "filter": {"and": [
            dict(field="source", operator="equals", value="Github"),
            dict(field="actor.kind", operator="equals", value="User"),
            dict(field=field, operator=operator, value=value),
        ]}}

    pattern = r"^\s*" + re.escape(job["entry"]["command"]) + r"(?:\s+[\s\S]*)?$"
    entries = [entry("pull_request_commented", "comment.body", "matches", pattern),
               entry("pull_request_opened", "pr.draft", "equals", False)]
    return dict(job=job, entries=entries, workflows=chain, roles=spec["access"]["pr"]["effectiveRoles"])


def matches(entries, event):
    def test(rule):
        value, expected = event.get(rule["field"]), rule["value"]
        if rule["operator"] == "equals":
            return type(value) is type(expected) and value == expected
        return rule["operator"] == "matches" and isinstance(value, str) and bool(re.fullmatch(expected, value))

    return any(e["event"] == event.get("event") and all(test(r) for r in e["filter"]["and"]) for e in entries)


def trace(graph, request, intake, scope, worker):
    """Evaluate normalized synthetic observations. Matching evidence is required at every handoff."""
    job, visited = graph["job"], []

    def stop(outcome):
        return dict(outcome=outcome, visited=visited)

    if not matches(graph["entries"], request):
        return stop("skip")
    identity = request["identity"]

    def final(stage, result):
        return (isinstance(result, dict) and result.get("success") is True and result.get("final") is True
                and result.get("producer") == job[stage] and digest(result.get("identity")) == digest(identity))

    visited.append(job["intake"])
    if (not final("intake", intake) or intake.get("authorized") is not True
            or intake.get("role") not in graph["roles"] or intake.get("policy") != job["policy"]
            or intake.get("operation") != job["operation"] or intake.get("dispatch") != "standalone"
            or intake.get("route") != job["operation"] or intake.get("unchanged") is not True
            or request.get("open") is not True or request.get("sender") != identity.get("requester")
            or not all(isinstance(identity.get(k), str) and identity[k].strip() for k in
                       ("repository", "requester", "eventId", "requestId", "instance", "attempt", "head"))
            or identity.get("kind") != "pr" or type(identity.get("number")) is not int or identity["number"] < 1
            or not re.fullmatch("[0-9a-f]{40}", identity["head"])):
        return stop("denied")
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
    if suite["job"] != KEY or type(suite["formatVersion"]) is not int or suite["formatVersion"] != 1:
        raise ValueError("Unsupported trace suite")
    names = set()
    for case in suite["cases"]:
        name = case["name"]
        if name in names or set(case) - {"name", "request", "identity", "expect", *STAGES}:
            raise ValueError("Ambiguous standalone case")
        names.add(name)
        identity = suite["identity"] | case.get("identity", {})
        inputs = {"request": suite["request"] | case.get("request", {}) | {"identity": identity}}
        for stage in STAGES:
            overrides = case.get(stage, {})
            inputs[stage] = (dict(success=True, final=True) | suite["evidence"][stage] | overrides
                             | {"identity": identity | overrides.get("identity", {})})
        outcome = case["expect"]
        yield name, inputs, dict(outcome=outcome, visited=suite["paths"][outcome])


# A matching archive or a simulated trace cannot establish a runtime guarantee.
REQUIRED = ("entry-selection", "requester-authorization", "scope-decision",
            "final-result-provenance", "same-head-through-post", "single-worker-stop")


def gaps(evidence):
    """Common coverage report for adapters. Omitted and partial checks stay open."""
    return {key: evidence.get(key, "missing") for key in REQUIRED if evidence.get(key) != "verified"}


def contract(graph, suite):
    """Expand defaults so other adapters need only JSON, without this implementation."""
    return dict(formatVersion=1, job=KEY, graph=graph, required=list(REQUIRED),
                cases={name: dict(inputs=inputs, expected=expected) for name, inputs, expected in cases(suite)})


def compare(vectors, results, evidence):
    """Compare normalized adapter traces, including refusals, separately from runtime evidence."""
    if (type(vectors["formatVersion"]) is not int or vectors["formatVersion"] != 1
            or vectors["job"] != KEY or vectors["required"] != list(REQUIRED) or not vectors["cases"]):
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
    return dict(mismatches=mismatches, capabilityGaps=gaps(evidence))
