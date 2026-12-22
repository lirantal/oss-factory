"""Trusted step sources. These run on synthetic data only, independently of the portable oracle."""


def select(case, policy):
    import re
    request = case.get("request")
    if not isinstance(request, dict):
        return "skip"
    for entry in policy["entries"]:
        if request.get("event") != entry["event"]:
            continue
        for rule in entry["filter"]["and"]:
            actual = request.get(rule["field"])
            value = rule["value"]
            if rule["operator"] == "equals":
                if type(actual) is not type(value) or actual != value:
                    break
            elif not isinstance(actual, str) or not re.fullmatch(value, actual):
                break
        else:
            return "continue"
    return "skip"


def final(result, producer, identity):
    import json
    return (isinstance(result, dict) and result.get("producer") == producer
            and result.get("success") is True and result.get("final") is True
            and json.dumps(identity, sort_keys=True) == json.dumps(result.get("identity"), sort_keys=True))


def intake(case, policy):
    import re
    request, result = case["request"], case.get("intake")
    identity = request.get("identity")
    review = policy["operation"] == "review"
    revision = "head" if review else "revision"
    required = ("requester", "eventId", "requestId", "instance", "attempt", revision)
    if (not isinstance(identity, dict) or identity.get("repository") != policy["repository"]
            or identity.get("kind") != ("pr" if review else "issue")
            or type(identity.get("number")) is not int or identity["number"] < 1
            or any(not isinstance(identity.get(k), str) or not identity[k].strip() for k in required)
            or not re.fullmatch("[0-9a-f]{40}" if review else "[0-9a-f]{64}", identity[revision])
            or request.get("sender") != identity["requester"] or request.get("open") is not True
            or not final(result, policy["producer"], identity)
            or result.get("role") not in policy["roles"] or result.get("policy") != policy["policy"]
            or result.get("authorized") is not True or result.get("unchanged") is not True
            or result.get("dispatch") != "standalone" or result.get("route") != policy["operation"]
            or result.get("operation") != policy["operation"]):
        return "denied"
    return "continue"


def scope(case, policy):
    result = case.get("scope")
    if final(result, policy["producer"], case["request"]["identity"]) and result.get("current") is True:
        if result.get("verdict") == "out_of_scope" and result.get("closed") is True and result.get("proceed") is False:
            return "closed"
        if result.get("verdict") == "in_scope" and result.get("closed") is False and result.get("proceed") is True:
            return "continue"
    return "scope-blocked"


def worker(case, policy):
    identity = case["request"]["identity"]
    result = case.get("worker")
    verified = final(result, policy["producer"], identity)
    if policy["operation"] == "triage":
        return "triaged" if verified else "triage-blocked"
    if verified and result.get("checkout") == identity["head"] and result.get("beforePost") == identity["head"]:
        return "reviewed"
    return "review-blocked"


def execute(decide):
    import json
    import os

    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate input")
        return dict(pairs)

    try:
        data = json.loads(os.environ["FAC_CASE"], object_pairs_hook=unique)
        policy = json.loads(os.environ["FAC_POLICY"])
        outcome = decide(data, policy)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise SystemExit("Invalid synthetic input") from None
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write("result=" + outcome + "\n")
