"""Single-stage GitHub operations. Parent routing belongs to the native supervisor."""
import base64
from datetime import datetime, timezone
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote


WAITS = {"merge": "advisory-wait-ci", "release": "advisory-wait-release",
         "publish": "advisory-wait-cve"}


class Hold(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Hold(reason)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api(path, method="GET", body=None):
    if method != "GET":
        operations = {"verification":"POST", "scope-comment":"POST", "invalid-comment":"POST", "close":"PATCH",
                      "metadata":"PATCH", "accept":"PATCH", "request-cve":"POST",
                      "public-fix":"POST", "merge":"PUT", "fixed-version":"PATCH",
                      "publish":"PATCH", "thank":"POST"}
        label_write = re.fullmatch(r"/issues/[0-9]+/labels(?:/(advisory-wait-[a-z]+))?", path)
        if STAGE == "wake":
            require(label_write and ((method == "DELETE" and label_write[1] in WAITS.values()) or
                    (method == "POST" and not label_write[1] and body == {"labels": [WAITS["publish"]]})),
                    "unexpected-write")
        elif STAGE == "thank" and method == "PATCH":
            closing = path == "/issues/" + os.environ["ISSUE"] and body == {"state": "closed"}
            acknowledgment = (re.fullmatch(r"/security-advisories/GHSA-[a-z0-9-]+", path)
                              and set(body) == {"description"})
            require(closing or acknowledgment, "unexpected-completion-write")
        elif STAGE == "publish" and method == "POST":
            require(re.fullmatch(r"/security-advisories/GHSA-[a-z0-9-]+/comments", path)
                    and set(body) == {"body"} and body["body"].startswith("Thank you for reporting this vulnerability."),
                    "unexpected-comment")
        elif STAGE in WAITS and method == "POST":
            require((label_write and body == {"labels": [WAITS[STAGE]]}) or
                    (path == "/labels" and body["name"] == WAITS[STAGE]), "unexpected-label")
        else:
            require(operations.get(STAGE) == method, "unexpected-write")
    req = urllib.request.Request("https://api.github.com/repos/" + TARGET["repo"] + path,
        data=None if body is None else json.dumps(body).encode(), method=method,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_ISSUE_AUTOMATION_TOKEN"],
                 "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "X-GitHub-Api-Version": "2026-03-10"})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=12) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as err:
        # Public checks may be unavailable to a fine-grained PAT.
        if err.code != 403 or method != "GET" or not re.match(r"^/commits/[a-f0-9]{40}/check-runs[?]", path):
            raise
        with urllib.request.build_opener(NoRedirect).open(req.full_url, timeout=12) as response:
            return json.load(response)


def pages(get, path):
    for page in range(1, 11):
        rows = get(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        yield from rows
        if len(rows) < 100:
            return
    raise Hold("pagination-limit")


def owner(comment, target):
    return (comment["user"]["id"] == target["owner"] and comment["user"]["type"] == "User"
            and comment["created_at"] == comment["updated_at"])


def bind(env, target, get):
    require(target and env["REPO"] == target["repo"] and env["ACTOR"] == target["repo"].split("/")[0]
            and env["ISSUE"].isdigit() and env["COMMENT"].isdigit(), "wrong-target")
    repo = get("")
    require(repo["id"] == target["id"] and repo["full_name"] == target["repo"]
            and repo["default_branch"] == target["base"] and not repo["archived"] and not repo["private"] and repo["owner"]["id"] == target["owner"], "repository-drift")
    issue = get("/issues/" + env["ISSUE"])
    require("pull_request" not in issue and issue["state"] == "open", "expected-open-issue")
    require(any(row["name"].casefold() == "security-advisory-tracking" for row in issue["labels"]),
            "tracking-label-required")
    c = get("/issues/comments/" + env["COMMENT"])
    require(owner(c, target) and c["issue_url"] == issue["url"] and c["id"] == int(env["COMMENT"])
            and c["body"] == env["BODY"], "unverified-command")
    match = re.fullmatch(r"/advisory-intake (GHSA-(?:[23456789cfghjmpqrvwx]{4}-){2}[23456789cfghjmpqrvwx]{4})", c["body"].strip())
    require(match, "missing-advisory-id")
    ghsa = match[1]
    references = set(re.findall(r"GHSA-(?:[a-z0-9]{4}-){2}[a-z0-9]{4}",
                                (issue.get("title") or "") + " " + (issue.get("body") or "")))
    require(not references or references == {ghsa}, "conflicting-advisory")
    path = "/security-advisories/" + ghsa
    item = get(path)
    require(item["ghsa_id"] == ghsa and item["state"] in ("triage", "draft", "published", "closed")
            and not item.get("withdrawn_at"), "invalid-record")
    return path, item


def evidence(comments, target, command):
    records = []
    for c in comments:
        if owner(c, target) and c["body"].startswith("/advisory-evidence "):
            record = json.loads(c["body"].split(" ", 1)[1])
            if record.get("command") == int(command):
                records.append((c["id"], record))
    return max(records, default=(0, {}))[1]


def policies(get, target):
    sha = get("/commits/" + target["base"])["sha"]
    files = {}
    for name in ("SECURITY.md", "THREAT_MODEL.md"):
        for prefix in ("", ".github/", "docs/"):
            try:
                item = get("/contents/" + prefix + name + "?ref=" + sha)
            except urllib.error.HTTPError as err:
                if err.code == 404:
                    continue
                raise
            require(item["type"] == "file" and item["encoding"] == "base64", "unsafe-policy")
            files[prefix + name] = base64.b64decode(item["content"]).decode()
    return sha, files


def scope(get, target, proof):
    sha, files = policies(get, target)
    decision = proof.get("scope")
    if decision == "excluded":
        cites = proof.get("citations", {})
        supported = {p.split("/")[-1] for p, text in files.items()
                     if cites.get(p, "").strip() and cites[p] in text}
        if proof.get("policy_sha") == sha and supported == {"SECURITY.md", "THREAT_MODEL.md"}:
            return "excluded"
    return "in_scope" if decision == "in_scope" else "unclear"


def metadata_matches(item, edits):
    for k, value in edits.items():
        if k == "cvss_vector_string":
            actual = (item.get("cvss") or {}).get("vector_string")
        else:
            actual = item.get(k)
        if actual != value:
            return False
    return True


def has_design(body):
    return bool(re.search(r"(?ms)^## Remediation\s+\S.+?^## Acceptance criteria\s+\S", body or ""))


def linked(get, target, issue):
    url = "https://github.com/" + target["repo"] + "/issues/" + issue
    hits = []
    for row in pages(get, "/pulls?state=all&base=" + target["base"]):
        if row["head"]["ref"] != "prbuilder/advisory-" + issue:
            continue
        body = row.get("body") or ""
        require(url in body.splitlines() and set(re.findall(re.escape(url.rsplit("/", 1)[0]) +
                r"/[0-9]+", body)) == {url}, "conflicting-pr-tracker")
        hits.append(row)
    return hits


def task_marker(item, env, target, sha):
    return (f"Starting point for {item['ghsa_id']} on {target['repo']} issue #{env['ISSUE']} "
            f"(command {env['COMMENT']}). Base revision of {target['base']} before remediation: "
            f"`{sha}`. This records the checkout only. A fix will be linked separately.")


def fix(get, target, issue, stage, posted):
    base = target["base"]
    hits = linked(get, target, issue)
    require(len(hits) == 1, "missing-or-ambiguous-pr")
    path = "/pulls/" + str(int(hits[0]["number"]))
    pr = get(path)
    branch, head = hits[0]["head"]["ref"], hits[0]["head"]["sha"]
    require(pr["body"] == hits[0]["body"] and not pr["draft"], "await-ready-pr")
    files = [f["filename"] for f in pages(get, path + "/files") if f["additions"]]
    tests = [f for f in files if re.search(r"(^|[/_.-])(tests?|specs?|__tests__)([/_.-]|$)|Test[.]", f)]
    require(tests and len(files) > len(tests), "missing-fix-or-tests")
    require(pr["head"]["repo"]["id"] == target["id"] and pr["base"]["repo"]["id"] == target["id"]
            and pr["head"]["ref"] == branch and pr["base"]["ref"] == base and pr["head"]["sha"] == head,
            "pr-binding-drift")
    if stage == "public-fix":
        require(pr["state"] == "open" or pr["merged"], "closed-pr")
        return pr
    require(posted(receipt(pr)), "unverified-head")
    if not pr["merged"] and stage == "merge":
        require(green(get, pr), "pending-ci")
        path = "/pulls/" + str(pr["number"])
        get(path + "/merge", "PUT", {"sha": head, "merge_method": "squash"})
        pr = get(path)
    require(pr["merged"] and pr["head"]["sha"] == head, "await-merge")
    # The 2026-03-10 pull response omits merge_commit_sha. Never substitute
    # the PR head or the current base tip for the commit that landed.
    if not pr.get("merge_commit_sha"):
        events = pages(get, "/issues/" + str(int(pr["number"])) + "/events")
        commits = {e.get("commit_id") for e in events if e["event"] == "merged"}
        require(len(commits) == 1, "ambiguous-merge-event")
        pr = dict(pr, merge_commit_sha=commits.pop())
    require(re.fullmatch("[a-f0-9]{40}", pr["merge_commit_sha"] or ""), "invalid-merge-commit")
    return pr


def green(get, pr):
    head = pr["head"]["sha"]
    require(re.fullmatch("[0-9a-f]{40}", head), "invalid-head")
    if pr.get("mergeable_state") not in ("clean", "unstable") or pr.get("mergeable") is not True:
        return False
    prefix = "/commits/" + head
    statuses = get(prefix + "/status?per_page=100")
    checks = get(prefix + "/check-runs?filter=latest&per_page=100")
    require(statuses["sha"] == head and statuses["total_count"] == len(statuses["statuses"])
            and checks["total_count"] == len(checks["check_runs"]), "incomplete-ci")
    return (pr["mergeable_state"] == "clean"
            and all(x["state"] == "success" for x in statuses["statuses"])
            and all(x["head_sha"] == head and x["status"] == "completed"
                    and x["conclusion"] in ("success", "neutral", "skipped") for x in checks["check_runs"]))


def restore(env, target, get):
    require(target and env["ISSUE"].isdigit() and env["ACTOR"] == target["repo"].split("/")[0],
            "invalid-resume")
    commands = [c for c in pages(get, "/issues/" + env["ISSUE"] + "/comments")
                if owner(c, target) and c["body"].startswith("/advisory-intake ")]
    require(commands, "missing-original-command")
    latest = max(commands, key=lambda c: c["id"])
    return dict(env, COMMENT=str(latest["id"]), BODY=latest["body"])


def wait_stage(env):
    return next((k for k, v in WAITS.items() if env.get("LABEL") == v), None)


def ready(stage, env, target, get):
    path, item = bind(env, target, get)
    require(item["state"] in ("draft", "published"), "inactive")
    comments = list(pages(get, path + "/comments"))
    posted = lambda msg: any(c["body"] == msg and owner(c, target) for c in comments)
    # Release readiness needs the landed commit. CI polling must never execute a merge.
    mode = "public-fix" if stage == "merge" and item["state"] == "draft" else "release"
    pr = fix(get, target, env["ISSUE"], mode, posted)
    require(posted(receipt(pr)) and posted(queue_key(env, pr)), "unbound-wait")
    if item["state"] == "published":
        return "published"
    if stage == "merge":
        return pr["merged"] or green(get, pr)
    require(pr["merged"], "await-merge")
    # Old publication labels resume only after the original fix and version
    # still match. The publication worker repeats the checks before writing.
    if stage == "publish" and not target["release"]:
        return True
    version = released(get, pr, evidence(comments, target, env["COMMENT"]))
    if stage == "publish":
        rows = item["vulnerabilities"]
        return len(rows) == 1 and rows[0].get("patched_versions") == version
    return bool(version)


def queue_key(env, pr):
    return "Advisory run " + env["COMMENT"] + " on issue #" + env["ISSUE"] + " at " + pr["head"]["sha"]


def wake(target, get):
    count = 0
    # Snapshot before removing labels so pagination cannot skip cases.
    issues = list(pages(get, "/issues?state=open&labels=security-advisory-tracking"))
    for issue in issues:
        if "pull_request" in issue:
            continue
        labels = {row["name"] for row in issue["labels"]}
        waits = [stage for stage, label in WAITS.items() if label in labels]
        if len(waits) > 1:
            continue  # Never dispatch concurrent resumes for ambiguous waits.
        stage = waits[0] if waits else "publish"
        label = WAITS[stage]
        try:
            number = str(int(issue["number"]))
            env = restore(dict(REPO=target["repo"], ACTOR=target["repo"].split("/")[0],
                               ISSUE=number, LABEL=label), target, get)
            if not waits:
                # Give an active thank worker time to finish. Recover lost events
                # through the same native entry, never publish an unqueued draft.
                _, item = bind(env, target, get)
                if item["state"] != "published":
                    continue
                last = max(datetime.fromisoformat(x.replace("Z", "+00:00"))
                           for x in (issue["updated_at"], item["published_at"]))
                if (datetime.now(timezone.utc) - last).total_seconds() < 600:
                    continue
                # Bound missed-event recovery even if a permanent error persists.
                removals = [e for e in pages(get, "/issues/" + number + "/events")
                            if e["event"] == "unlabeled" and e.get("label", {}).get("name") == label
                            and e["created_at"] >= item["published_at"]]
                if len(removals) >= 3:
                    continue
            result = ready(stage, env, target, get)
            if not result or (not waits and result != "published"):
                continue
            path = "/issues/" + number + "/labels"
            if not waits:
                get(path, "POST", {"labels": [label]})
            get(path + "/" + label, "DELETE")
            count += 1
        except (Hold, urllib.error.HTTPError):
            continue
    return count


def receipt(pr):
    return "Regression PR #" + str(pr["number"]) + " at " + pr["head"]["sha"]


def released(get, pr, proof):
    tag = proof.get("tag") or get("/releases/latest")["tag_name"]
    require(re.fullmatch(r"v?\d+(?:\.\d+){1,3}", tag), "invalid-tag")
    rel = get("/releases/tags/" + quote(tag, safe=""))
    require(not rel["draft"] and not rel["prerelease"] and rel["tag_name"] == tag
            and get("/compare/" + pr["merge_commit_sha"] + "..." + tag)["status"] in ("identical", "ahead"),
            "await-containing-release")
    return tag.removeprefix("v")


def remediation_task(item, target, issue, get):
    # Omit report prose, comments, links, snippets and reporter identity.
    summary = " ".join((item.get("summary") or "").split())
    require(8 <= len(summary) <= 240 and not re.search(r"https?://|[<>`]|[@]", summary),
            "insufficient-task")
    paths = sorted(set(re.findall(
        r"(?<![\w./-])(?:[a-zA-Z0-9_-]+/){0,8}[a-zA-Z0-9_-]+[.](?:php|js|ts|py|go|rb|java|rs|tsx|jsx)\b",
        item.get("description") or "")))
    sha = get("/commits/" + target["base"])["sha"]
    require(re.fullmatch("[0-9a-f]{40}", sha), "invalid-base")
    return dict(repository=target["repo"], issue=issue, base=target["base"], sha=sha,
                summary=summary, files=[v for v in paths if len(v) <= 160][:6])


def run(stage, target, env, get, output=None):
    try:
        return operate(stage, target, env, get, output)
    except Hold as err:
        if (stage, str(err)) not in (("merge", "pending-ci"), ("release", "await-containing-release")):
            raise
    except urllib.error.HTTPError as err:
        if stage != "release" or err.code != 404 or not err.url.endswith("/releases/latest"):
            raise
    label = WAITS[stage]
    try:
        get("/labels/" + label)
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
        try:
            get("/labels", "POST", {"name": label, "color": "d4c5f9"})
        except urllib.error.HTTPError as conflict:
            if conflict.code != 422:
                raise
    labels = get("/issues/" + env["ISSUE"] + "/labels", "POST", {"labels": [label]})
    require(any(x["name"] == label for x in labels), "wait-label-unavailable")
    return "queued"


def operate(stage, target, env, get, output=None):
    resume = wait_stage(env)
    if resume:
        env = restore(env, target, get)
        if stage == "bind":
            status = ready(resume, env, target, get)
            require(status, "not-ready")
            if status == "published":
                return "resume-publish"
            return "resume-" + resume
    path, item = bind(env, target, get)
    state = item["state"]
    if stage == "bind":
        require(state in ("triage", "draft"), "already-terminal")
        return "bound"
    comments = list(pages(get, path + "/comments"))
    proof = evidence(comments, target, env["COMMENT"])
    def posted(message):
        return any(c["body"] == message and owner(c, target) for c in comments)
    def post(message):
        if not posted(message):
            c = get(path + "/comments", "POST", {"body": message})
            require(c["body"] == message and owner(c, target), "comment-unconfirmed")
        return "posted"
    def acknowledgment(pr):
        return ("Thank you for reporting this vulnerability. Fixed in https://github.com/" +
                target["repo"] + "/pull/" + str(pr["number"]) + ".")
    if stage == "thank":
        require(state == "published", "await-publication")
        pr = fix(get, target, env["ISSUE"], stage, posted)
        require(posted(queue_key(env, pr)), "unbound-wait")
        message = acknowledgment(pr)
        original = item.get("description") or ""
        if message not in original.splitlines():
            try:
                post(message)
            except urllib.error.HTTPError as error:
                if error.code != 422:
                    raise Hold("reporter-comment-http-" + str(error.code)) from None
                # A published advisory may reject new comments. Append only
                # the public PR acknowledgment, preserving the author's text.
                current = get(path)
                require(current["ghsa_id"] == item["ghsa_id"] and current["state"] == "published"
                        and not current.get("withdrawn_at") and original.strip()
                        and current["description"] == original, "changed-advisory")
                updated = original + "\n\n## Acknowledgment\n\n" + message
                get(path, "PATCH", {"description": updated})
                saved = get(path)
                require(saved["ghsa_id"] == item["ghsa_id"] and saved["state"] == "published"
                        and saved["description"] == updated, "acknowledgment-unconfirmed")
        try:
            closed = get("/issues/" + env["ISSUE"], "PATCH", {"state": "closed"})
        except urllib.error.HTTPError as error:
            raise Hold("tracker-close-http-" + str(error.code)) from None
        require(closed["state"] == "closed", "tracker-close-unconfirmed")
        return "posted"
    if stage == "publish" and state == "published":
        return "published"
    if stage == "close" and state == "closed":
        return "closed"
    require(state in ("triage", "draft"), "unexpected-state")
    verdict = scope(get, target, proof)
    if stage == "scope":
        return verdict
    verification = proof.get("verification")
    if state == "draft" and (item.get("submission") or {}).get("accepted") is True:
        require(verification in (None, "confirmed"), "conflicting-evidence")
        verification = "confirmed"
    if stage in ("scope-comment", "invalid-comment", "close"):
        excluded = verdict == "excluded"
        require(excluded or verification == "disproved", "no-negative-evidence")
        reason = ("Thank you for reporting this. The documented security scope excludes this case."
                  if excluded else "Thank you for reporting this. Review found the reported behavior was not present.")
        if stage == "close":
            require(posted(reason), "explain-before-close")
            require(get(path, "PATCH", {"state": "closed"})["state"] == "closed", "close-unconfirmed")
            return "closed"
        require(excluded == (stage == "scope-comment"), "wrong-disposition")
        return post(reason)
    require(verdict != "excluded", "outside-scope")
    private_design = any(owner(c, target) and has_design(c["body"]) for c in comments)
    if stage == "verification":
        if verification == "disproved":
            return verification
        require(verification in (None, "confirmed"), "await-independent-verification")
        if not linked(get, target, env["ISSUE"]):
            task = remediation_task(item, target, env["ISSUE"], get)
            post(task_marker(item, env, target, task["sha"]))
            if output is not None:
                task.update(command=env["COMMENT"], advisory=item["ghsa_id"])
                output["task"] = task
            return "needs-remediation"
        pr = fix(get, target, env["ISSUE"], "public-fix", posted)
        post("Proposed correction: https://github.com/" + target["repo"] + "/pull/" + str(pr["number"]))
        if not private_design:
            title = re.sub(r"[^a-zA-Z0-9 .,()_-]", "", pr.get("title") or "")[:160]
            require(len(title) >= 8, "missing-change-summary")
            post("## Remediation\n" + title + " (PR #" + str(pr["number"]) + ")."
                 + "\n\n## Acceptance criteria\nPreserve existing behavior outside the correction. "
                 + "Require the regression tests in commit " + pr["head"]["sha"]
                 + " to pass. This records a proposed fix, not an advisory disposition.")
        sha = pr["head"]["sha"]
        author = pr.get("user") or {}
        attestation = "Regression failed before and passed after: " + sha
        if (not verification and not pr["merged"] and pr["head"]["ref"] == "prbuilder/advisory-" + env["ISSUE"]
                and author.get("id") in (target["owner"], 214991067)
                and posted(task_marker(item, env, target, pr["base"]["sha"]))
                and attestation in pr["body"].splitlines()
                and re.fullmatch("[a-f0-9]{40}", sha)):
            post("Confirmed correction " + queue_key(env, pr))
            verification = "confirmed"
        return verification or "remediation-prepared"
    candidate = fix(get, target, env["ISSUE"], "public-fix", posted)
    automatic = [c["body"] for c in comments if owner(c, target)
                 and c["body"].startswith("Confirmed correction Advisory run " + env["COMMENT"] + " ")]
    require(all(msg == "Confirmed correction " + queue_key(env, candidate) for msg in automatic),
            "changed-regression-head")
    if verification is None and automatic:
        verification = "confirmed"
    require(verification == "confirmed", "missing-confirmation")
    require(private_design, "missing-private-design")
    edits = proof.get("metadata", {})
    require(isinstance(edits, dict) and set(edits) <= {"cvss_vector_string", "cwe_ids", "vulnerabilities"},
            "invalid-metadata")
    if stage == "metadata":
        if metadata_matches(item, edits):
            return "current"
        require(metadata_matches(get(path, "PATCH", edits), edits), "metadata-unconfirmed")
        return "updated"
    if stage in ("accept", "request-cve", "public-fix"):
        require(metadata_matches(item, edits), "metadata-drift")
    if stage == "accept":
        if state == "triage":
            item = get(path, "PATCH", {"state": "draft"})
        require(item["state"] == "draft", "acceptance-unconfirmed")
        return "draft"
    require(state == "draft", "await-draft")
    if stage == "request-cve":
        existing = linked(get, target, env["ISSUE"])
        require(existing or not private_design, "missing-private-fix")
        if item.get("cve_id"):
            return "existing" if existing else "assigned"
        marker = "CVE request submitted for " + item["ghsa_id"] + "."
        if not posted(marker) and proof.get("cve_pending") is not True:
            get(path + "/cve", "POST", {})
            post(marker)
        return "existing" if existing else "requested"
    require(item.get("cve_id") or posted("CVE request submitted for " + item["ghsa_id"] + ".") or proof.get("cve_pending") is True, "await-cve-status")
    pr = fix(get, target, env["ISSUE"], stage, posted)
    if stage == "public-fix":
        previous = [c["body"] for c in comments if owner(c, target)
                    and c["body"].startswith("Regression PR #")]
        require(all(message == receipt(pr) for message in previous), "changed-regression-head")
        post(receipt(pr))
        post(queue_key(env, pr))
        return "regression-tested"
    if stage == "merge":
        return "merged"
    if target["release"]:
        version = released(get, pr, proof)
        if stage == "release":
            return "released"
        rows = item["vulnerabilities"]
        require(rows and len(rows) == 1 and rows[0]["package"]["name"] and proof.get("package", rows[0]["package"]["name"]) == rows[0]["package"]["name"],
                "review-package-mapping")
        if stage == "fixed-version":
            if rows[0].get("patched_versions") != version:
                changed = dict(rows[0], patched_versions=version)
                item = get(path, "PATCH", {"vulnerabilities": [changed]})
            require(item["vulnerabilities"][0]["patched_versions"] == version, "version-unconfirmed")
            return "updated"
        require(rows[0].get("patched_versions") == version, "await-fixed-version")
    elif stage == "release":
        return "exempt"
    require(stage == "publish", "unexpected-stage")
    require(posted(queue_key(env, pr)), "unbound-wait")
    # GitHub can reject new comments once the report is published.
    post(acknowledgment(pr))
    require(get(path, "PATCH", {"state": "published"})["state"] == "published", "publication-unconfirmed")
    return "published"


if __name__ == "__main__":
    output = {}
    try:
        result = run(STAGE, TARGET, os.environ, api, output)
    except Hold as err:
        result = "hold-" + str(err)
    except urllib.error.HTTPError as error:
        # Expose no URLs, response bodies, credentials or reporter details.
        result = "hold-github-" + str(error.code)
    except Exception:
        result = "hold-check-evidence-or-access"
    with open(os.environ["OC_OUTPUT_FILE"], "w") as out:
        json.dump(dict(stage=STAGE, result=result, **output), out)
