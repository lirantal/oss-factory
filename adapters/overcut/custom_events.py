"""Direct repository hooks. Keep destination tokens out of arguments and diagnostics."""
import re


def candidate(plan, repo_id, repo):
    trigger = plan["trigger"]
    return {
        "mode": "shadow", "orchestration": plan["key"], "event": trigger["slug"],
        "conditions": [{"field": "payload." + field, "operator": "equals", "value": value}
                       for field, value in (("action", trigger["action"]),
                                            ("repository.id", repo_id), ("repository.full_name", repo))],
        "resourceFields": ["payload.repository.id", "payload." + trigger["resource"]],
        "steps": plan["steps"],
    }


def provision(request, pages, trigger, url, apply):
    if not re.fullmatch(r"https://workflow-dispatcher\.overcut\.ai/trigger-event/[A-Za-z0-9_.~-]{16,}", url):
        raise ValueError("Expected a dedicated Overcut Cloud event URL in FAC_ADVISORY_URL")
    if request("/private-vulnerability-reporting").get("enabled") is not True:
        print("Pending owner enablement of private vulnerability reporting")
        return False
    hooks = [h for h in pages("/hooks") if h["config"].get("url") == url]
    if len(hooks) > 1:
        raise ValueError("Duplicate webhook destination")
    if not hooks:
        print("Missing direct webhook. Apply creates an inactive subscription.")
        if not apply:
            return False
        request("/hooks", dict(name="web", active=False, events=[trigger["event"]],
                               config=dict(url=url, content_type="json", insecure_ssl="0")))
        return provision(request, pages, trigger, url, False)
    hook = hooks[0]
    if (hook["events"] != [trigger["event"]] or hook["config"].get("content_type") != "json"
            or str(hook["config"].get("insecure_ssl")) != "0" or hook["name"] != "web"):
        raise ValueError("Webhook configuration conflict. No hook was changed.")
    print("Direct subscription", hook["id"], "active" if hook["active"] else "inactive")
    return hook["active"] is True


def advisory_request(stage, repo, ghsa, *, metadata=None, pr=None):
    """Render a candidate GitHub operation from trusted case data. Never send it."""
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*", repo, re.ASCII) or not re.fullmatch(
            r"GHSA-(?:[a-z0-9]{4}-){2}[a-z0-9]{4}", ghsa):
        raise ValueError("Invalid case binding")
    path = f"/repos/{repo}/security-advisories/{ghsa}"
    if stage == "request-cve":
        return "POST", path + "/cve", {}
    if stage in {"accept", "publish", "close"}:
        return "PATCH", path, {"state": {"accept": "draft", "publish": "published", "close": "closed"}[stage]}
    if stage in {"metadata", "fixed-version"}:
        allowed = {"vulnerabilities"}
        if stage == "metadata":
            allowed.update({"cvss_vector_string", "cwe_ids"})
        if not metadata or not set(metadata) <= allowed:
            raise ValueError("Unexpected advisory edits")
        if stage == "fixed-version" and not any(
                row.get("patched_versions") for row in metadata["vulnerabilities"]):
            raise ValueError("Missing patched version")
        return "PATCH", path, metadata
    comments = {
        "scope-comment": "Thank you for reporting this. This report falls outside the project's security scope.",
        "invalid-comment": "Thank you for reporting this. Our review did not confirm the reported behavior.",
    }
    if stage == "thank" and type(pr) is int and pr > 0:
        comments["thank"] = f"Thank you for reporting this vulnerability. Fixed in https://github.com/{repo}/pull/{pr}."
    if stage not in comments:
        raise ValueError("No advisory operation for this stage")
    return "POST", path + "/comments", {"body": comments[stage]}
