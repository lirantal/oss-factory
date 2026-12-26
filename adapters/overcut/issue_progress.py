"""Deterministic checks for Issue to PR progress receipts."""
import json
import re
from urllib.parse import urlencode
import urllib.request

TERMINAL = {"Completed", "Failed", "Cancelled"}
BLOCKED_LABELS = {
    "out-of-scope", "duplicate", "needs-info", "intake-needs-review",
    "no-action-needed", "security-advisory-tracking", "needs-cve-remediation",
    "needs-rca", "needs-requirements", "needs-design", "needs-breakdown",
}
CATEGORIES = {"bug", "feature", "question", "chore", "duplicate", "developer-experience", "cve"}
CACHEABLE_CATEGORIES = {"bug", "feature", "chore", "developer-experience"}
BUG_ROUTE = "bug-verification"
TRIAGE_ROUTES = {BUG_ROUTE, "design", "requirements", "breakdown"}


class InvalidIntake(ValueError):
    """The current execution did not prove a clear intake decision."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def github_get(path):
    with urllib.request.build_opener(NoRedirect()).open(
        urllib.request.Request("https://api.github.com" + path, headers={
            "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10",
        }), timeout=12,
    ) as response:
        data = response.read(2_000_001)
    require(len(data) <= 2_000_000)
    return json.loads(data)


def api(path):
    return github_get("/repos/" + repo + path)


def target():
    bind()
    require(kind == "issue" and repo in PROGRESS_REPOSITORIES and label == "issue-to-pr-authorized")
    require(E["REVIEW_EVENT"] == "issue_labeled" and not E["COMMAND"] and not E["COMMENT_ID"])
    authorize()
    require(re.fullmatch(r"label-[1-9][0-9]*", request_key) is not None)
    issue, labels = current()
    require("pull_request" not in issue)
    return issue, labels


INITIALIZING_NOTICE = re.compile(
    r'<!-- overcut:workflow-status-comment -->\n'
    r'### <img src="https://raw\.githubusercontent\.com/overcut-ai/awesome-overcut/main/'
    r'overcut-loading\.gif" width="16px" height="16px" '
    r'style="vertical-align: middle; margin-top: 0px;" /> Working on "([^"\n]+)"\n\n'
    r'Progress: 🟩⬜⬜⬜⬜⬜⬜⬜⬜⬜ 0%\n\n⏳ Initializing\.\.\.\n\n---\n'
    r'👉 \[View live progress & logs\]\(https://app\.overcut\.ai/r/[0-9a-f-]{36}\)\n\n'
    r"<sub>I'll update this comment with progress and post final results when complete\.</sub>"
)


def progress_notice(row, body):
    if intake_status_comment(row):
        return True
    match = INITIALIZING_NOTICE.fullmatch(body)
    author, app = row.get("user") or {}, row.get("performed_via_github_app") or {}
    return (match is not None and match[1] in PROGRESS_NOTICE_NAMES
            and author.get("id") == 214991067 and author.get("type") == "Bot"
            and app.get("id") == 1367736)


def triage_inputs(issue, labels):
    categories = labels & CATEGORIES
    if (len(categories) != 1 or not categories <= CACHEABLE_CATEGORIES or labels & BLOCKED_LABELS
            or "<!-- security-finding" in (issue["body"] or "").lower()):
        return None
    timeline = api(path + "/timeline?per_page=100")
    require(isinstance(timeline, list) and len(timeline) < 100)
    if any(row["event"] in {"cross-referenced", "connected"} for row in timeline):
        return None
    rows = api(path + "/comments?per_page=100")
    require(isinstance(rows, list) and len(rows) < 100)
    comments = []
    for row in rows:
        body = row["body"] or ""
        if progress_notice(row, body) or (
            row["user"]["type"] == "User" and re.fullmatch(r"\s*/issue-to-pr\s*", body)
        ):
            continue
        comments.append({"id": row["id"], "author": row["user"]["login"], "body": body})
    if re.search(r"https?://|(?:^|\s)#[1-9][0-9]*\b", issue["body"] or "", re.M):
        return None
    title = issue["title"]
    terms = list(dict.fromkeys(re.findall(r"[a-zA-Z0-9]{3,}", title.lower())))[:5]
    if not terms:
        return None
    # This is the complete duplicate input supplied to the bounded assessor.
    query = urlencode({"q": f"repo:{repo} is:issue " + " ".join(terms), "per_page": 10})
    search = github_get("/search/issues?" + query)
    require(search["incomplete_results"] is False and len(search["items"]) <= 10)
    candidates = [
        {k: row[k] for k in ("id", "number", "title", "body", "state", "html_url", "updated_at")}
        for row in search["items"] if row["id"] != issue["id"] and "pull_request" not in row
    ]
    require(all(row["html_url"] == f"https://github.com/{repo}/issues/{row['number']}"
                for row in candidates))
    data = dict(issue=issue["id"], repository=repo, number=int(num), title=title,
                category=next(iter(categories)),
                body=issue["body"], labels=sorted(labels), comments=comments, candidates=candidates)
    require(len(json.dumps(data, ensure_ascii=True)) <= 45_000)
    return data


def matching_steps(rows, chain):
    require(len(rows) >= len(chain))
    for index, key in enumerate(chain):
        step = rows[index]
        require(step["workflowId"] == PROGRESS_WORKFLOWS[key][0])
        require(step["causedByStepIds"] == ([rows[index - 1]["id"]] if index else []))


def receipt(reader, step, key, output_key):
    version = PROGRESS_WORKFLOWS[key][1]
    versions = tuple(map(str, version)) if isinstance(version, tuple) else str(version)
    return output(reader, step, versions, output_key)


def clear_intake(reader, steps):
    matching_steps(steps, ("collect", "assess", "validate"))
    require(all(step["runStatus"] == "Completed" for step in steps[:3]))
    result = receipt(reader, steps[2], "validate", "inspect")
    require(result["status"] == "clear" and result["assessment"] == "semantic"
            and result["repository"] == repo and result["number"] == int(num)
            and result["kind"] == "issue")
    return result


def scope_receipt(reader, step, intake, issue, policy):
    decision = receipt(reader, step, "scope", "decide")
    snapshot = receipt(reader, step, "scope", "snapshot")
    return (decision["verdict"] == "in_scope" and decision["proceed"] is True
            and decision.get("closed") is not True and decision["repository"] == repo
            and decision["kind"] == "issue" and str(decision["number"]) == num
            and decision["revision"] == intake["revision"] == snapshot["revision"]
            and decision["event"] == intake["event"]
            and snapshot["complete"] == "yes" and snapshot["policy"] == policy
            and len(snapshot["cases"]) == 1 and snapshot["cases"][0]["id"] == decision["revision"]
            and snapshot["cases"][0]["proposal"] == [issue["title"], issue["body"] or ""])


def bound_result(result, intake):
    return (result["repository"] == repo and result["number"] == int(num)
            and result["revision"] == intake["revision"] and result["event"] == intake["event"])


def scope_fingerprint(issue, policy):
    return digest([repo, issue["id"], issue["title"], issue["body"], policy])


def select_resume(reader, old, issue, policy, fingerprint):
    prior_intake = clear_intake(reader, old["steps"])
    steps = old["steps"]
    matching_steps(steps, ("collect", "assess", "validate", "progress"))
    old_plan = receipt(reader, steps[3], "progress", "progress")
    require(bound_result(old_plan, prior_intake))
    expected_scope = scope_fingerprint(issue, policy)
    # Once delivery was attempted, run fresh full triage before another write.
    delivery_started = any(step["workflowId"] == PROGRESS_CREATE_PR for step in steps)
    old_route = old_plan["route"]
    prefix = ("collect", "assess", "validate", "progress")
    if old_route == "scope":
        if len(steps) == len(prefix):
            return "scope"
        matching_steps(steps, (*prefix, "scope"))
        if not scope_receipt(reader, steps[4], prior_intake, issue, policy):
            return "scope"
        prefix += ("scope",)
    elif old_route in {"triage", *TRIAGE_ROUTES}:
        if old_plan["scopeFingerprint"] != expected_scope:
            return "scope"
        if old_route in TRIAGE_ROUTES:
            if delivery_started:
                return "full-triage"
            return (old_route if fingerprint is not None
                    and fingerprint == old_plan["triageFingerprint"] else "triage")
    else:
        return "scope"
    if delivery_started:
        return "full-triage"
    if len(steps) <= len(prefix) or fingerprint is None:
        return "triage"
    try:
        matching_steps(steps, (*prefix, "triage"))
        decision = receipt(reader, steps[len(prefix)], "triage", "verify")
        if (decision["route"] in TRIAGE_ROUTES and decision["fingerprint"] == fingerprint
                and bound_result(decision, prior_intake)):
            return decision["route"]
    except (RuntimeError, ValueError, KeyError, TypeError, IndexError):
        pass
    return "triage"


def plan_resume(reader, issue, labels):
    instance_id = E["ORCHESTRATION_INSTANCE_ID"]
    current_run = E["AGENT_RUN_ID"]
    active = reader.read("get_orchestration_instance", instance_id)
    item_key = f"Github:issue:{repo}#{num}"
    require(active["id"] == instance_id and active["itemKey"] == item_key
            and active["orchestrationId"] == PROGRESS_PARENT[0]
            and active["orchestrationVersionNumber"] in PROGRESS_PARENT_VERSIONS)
    matching_steps(active["steps"], ("collect", "assess", "validate", "progress"))
    require(len(active["steps"]) == 4 and active["steps"][3]["runId"] == current_run)
    try:
        assessment = clear_intake(reader, active["steps"])
        require(assessment["revision"] == revision(issue)
                and assessment["event"] == (E["EVENT"] or request_key))
    except (ValueError, KeyError, TypeError, IndexError):
        raise InvalidIntake("Current intake receipt was rejected") from None
    result = dict(repository=repo, number=int(num), revision=assessment["revision"],
                  event=assessment["event"], route="scope", boundedTriage=False)
    if ("out-of-scope" in labels or not any(a["login"] == E["ACTOR"] for a in issue["assignees"])
            or public_evidence(api, kind, num, issue)["status"] != "clear"):
        return result
    policy = digest(docs())
    try:
        evidence = triage_inputs(issue, labels)
    except (OSError, ValueError, KeyError, TypeError):
        evidence = None
    fingerprint = digest(evidence) if evidence is not None else None
    require(all(row["id"] == instance_id for row in reader.list_issue_instances(item_key, live_only=True)))
    rows = reader.list_issue_instances(item_key)
    require(all(x["id"] == instance_id or x["status"] in TERMINAL for x in rows))
    lifecycle = api(path + "/events?per_page=100")
    require(isinstance(lifecycle, list) and len(lifecycle) < 100)
    reopened = max((row["created_at"] for row in lifecycle if row["event"] == "reopened"), default="")
    for row in rows:
        if row["id"] == instance_id or row["stepCount"] < 4:
            continue
        old = reader.read("get_orchestration_instance", row["id"])
        require(old["id"] == row["id"] and old["itemKey"] == item_key
                and old["orchestrationId"] == PROGRESS_PARENT[0] and old["status"] in TERMINAL)
        # Only compatible scope and triage receipts can satisfy the checkpoint contract.
        if old["orchestrationVersionNumber"] not in PROGRESS_PARENT_VERSIONS or (old["startedAt"] or "") <= reopened:
            continue
        delivery_started = any(step["workflowId"] == PROGRESS_CREATE_PR for step in old["steps"])
        route = select_resume(reader, old, issue, policy, fingerprint)
        latest, latest_labels = target()
        require(revision(latest) == assessment["revision"] and latest_labels == labels
                and any(a["login"] == E["ACTOR"] for a in latest["assignees"])
                and digest(docs()) == policy)
        if route in TRIAGE_ROUTES and digest(triage_inputs(latest, latest_labels)) != fingerprint:
            route = "triage"
        return result | dict(route=route, scopeFingerprint=scope_fingerprint(latest, policy),
                             triageFingerprint=fingerprint if route in TRIAGE_ROUTES else None,
                             boundedTriage=not delivery_started)
    return result | dict(boundedTriage=True)


def bounded_triage():
    issue, labels = target()
    evidence = triage_inputs(issue, labels)
    if evidence is None:
        return dict(status="fallback")
    guard = Evidence()
    guard.add_text((evidence["title"], evidence["body"] or ""), "issue proposal")
    for comment in evidence["comments"]:
        guard.add_text((comment["body"],), "issue discussion")
    for candidate in evidence["candidates"]:
        guard.add_text((candidate["title"], candidate["body"] or ""), "duplicate candidate")
    if guard.result()["status"] != "clear":
        return dict(status="fallback")
    return dict(status="ready", category=evidence["category"], packet=json.dumps(evidence, ensure_ascii=True),
                fingerprint=digest(evidence),
                revision=revision(issue), event=E["EVENT"] or request_key)


def verify_triage():
    current_input = bounded_triage()
    route = E["TRIAGE_DECISION"]
    if (current_input["status"] != "ready" or route not in TRIAGE_ROUTES
            or (route == BUG_ROUTE) != (current_input["category"] == "bug")
            or E["TRIAGE_CASE"] != E["TRIAGE_FINGERPRINT"]
            or E["TRIAGE_FINGERPRINT"] != current_input["fingerprint"]
            or E["TRIAGE_REVISION"] != current_input["revision"]):
        return dict(route="full-triage")
    return dict(route=route, repository=repo, number=int(num),
                fingerprint=current_input["fingerprint"], revision=current_input["revision"],
                event=current_input["event"])
