"""Single-stage GitHub operations. Parent routing belongs to the native supervisor."""
import base64
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import quote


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
        operations = {"scope-comment":"POST", "invalid-comment":"POST", "close":"PATCH",
                      "metadata":"PATCH", "accept":"PATCH", "request-cve":"POST",
                      "public-fix":"POST", "merge":"PUT", "fixed-version":"PATCH",
                      "publish":"PATCH", "thank":"POST"}
        require(operations.get(STAGE) == method, "unexpected-write")
    req = urllib.request.Request("https://api.github.com/repos/" + TARGET["repo"] + path,
        data=None if body is None else json.dumps(body).encode(), method=method,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_ISSUE_AUTOMATION_TOKEN"],
                 "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "X-GitHub-Api-Version": "2026-03-10"})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=12) as response:
        return json.loads(response.read() or b"{}")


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


def fix(get, target, proof, stage):
    branch, head = proof["branch"], proof["head"]
    require(re.fullmatch(r"fix/[a-z0-9-]+", branch) and re.fullmatch("[0-9a-f]{40}", head)
            and proof["regression_passed_for"] == head and proof["public_approved"] is True,
            "missing-reviewed-fix")
    base = target["base"]
    hits = list(pages(get, "/pulls?state=all&base=" + base + "&head=" + target["repo"].split("/")[0] + ":" + branch))
    if not hits and stage == "public-fix":
        require(get("/git/ref/heads/" + branch)["object"]["sha"] == head, "head-drift")
        hits = [get("/pulls", "POST", dict(head=branch, base=base, title="Fix reported behavior and add regression coverage",
                                         body="Includes regression coverage for the corrected behavior."))]
    require(len(hits) == 1, "missing-or-ambiguous-pr")
    pr = get("/pulls/" + str(int(hits[0]["number"])))
    require(pr["head"]["repo"]["id"] == target["id"] and pr["base"]["repo"]["id"] == target["id"]
            and pr["head"]["ref"] == branch and pr["base"]["ref"] == base and pr["head"]["sha"] == head,
            "pr-binding-drift")
    if stage == "public-fix":
        require(pr["state"] == "open" or pr["merged"], "closed-pr")
        return pr
    if not pr["merged"] and stage == "merge":
        protection = get("/branches/" + base + "/protection")
        checks = protection.get("required_status_checks") or {}
        require(checks.get("strict") and checks.get("contexts") and protection["enforce_admins"]["enabled"]
                and pr.get("mergeable_state") == "clean" and pr["mergeable"] is True and not pr["draft"]
                and proof.get("merge_approved_for") == head, "await-protected-green-head")
        path = "/pulls/" + str(pr["number"])
        get(path + "/merge", "PUT", {"sha": head, "merge_method": "squash"})
        pr = get(path)
    require(pr["merged"] and pr["head"]["sha"] == head and pr["merge_commit_sha"], "await-merge")
    return pr


def released(get, pr, proof):
    tag = proof["tag"]
    require(re.fullmatch(r"v?\d+(?:\.\d+){1,3}", tag), "invalid-tag")
    rel = get("/releases/tags/" + quote(tag, safe=""))
    require(not rel["draft"] and not rel["prerelease"] and rel["tag_name"] == tag
            and get("/compare/" + pr["merge_commit_sha"] + "..." + tag)["status"] in ("identical", "ahead"),
            "await-containing-release")
    return tag.removeprefix("v")


def run(stage, target, env, get):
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
    if stage == "thank":
        require(state == "published", "await-publication")
        pr = fix(get, target, proof, stage)
        return post("Thank you for reporting this vulnerability. Fixed in https://github.com/" +
                    target["repo"] + "/pull/" + str(pr["number"]) + ".")
    if stage == "publish" and state == "published":
        return "published"
    if stage == "close" and state == "closed":
        return "closed"
    require(state in ("triage", "draft"), "unexpected-state")
    verdict = scope(get, target, proof)
    if stage == "scope":
        return verdict
    verification = proof.get("verification")
    if stage in ("scope-comment", "invalid-comment", "close"):
        require(proof.get("decline") is True, "await-decline-approval")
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
    if stage == "verification":
        require(verification in ("confirmed", "disproved"), "await-independent-verification")
        return verification
    require(verification == "confirmed", "missing-confirmation")
    require(proof.get("accept") is True, "await-acceptance-approval")
    edits = proof["metadata"]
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
        if item.get("cve_id"):
            return "assigned"
        if proof.get("cve_pending") is not True:
            require(proof.get("request_cve") is True, "await-cve-approval")
            get(path + "/cve", "POST", {})
        return "requested"
    require(item.get("cve_id") or proof.get("cve_pending") is True, "await-cve-status")
    pr = fix(get, target, proof, stage)
    if stage == "public-fix":
        return "regression-tested"
    if stage == "merge":
        return "merged"
    if target["release"]:
        version = released(get, pr, proof)
        if stage == "release":
            return "released"
        rows = item["vulnerabilities"]
        require(rows and len(rows) == 1 and rows[0]["package"]["name"] == proof["package"],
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
    require(stage == "publish" and item.get("cve_id") and proof.get("publish") is True, "await-disclosure")
    require(get(path, "PATCH", {"state": "published"})["state"] == "published", "publication-unconfirmed")
    return "published"


if __name__ == "__main__":
    try:
        result = run(STAGE, TARGET, os.environ, api)
    except Hold as err:
        result = "hold-" + str(err)
    except Exception:
        result = "hold-check-evidence-or-access"
    with open(os.environ["OC_OUTPUT_FILE"], "w") as out:
        json.dump(dict(stage=STAGE, result=result), out)
