"""Read the PR target for a verified Issue to PR label event."""
import hashlib
import json
import os
import re
import urllib.request

API = "https://api.github.com"
GITHUB = "https://github.com"
SIGNER = (316371, "lirantal", "User")
BUILDER = (214991067, "overcut-ai[bot]", "Bot")
LABEL = "issue-to-pr-authorized"
REPOSITORIES = {"lirantal/create-node-lib", "lirantal/paperlens"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identity(user):
    return user.get("id"), user.get("login"), user.get("type")


def read(path):
    url = API + path
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": "oss-factory-issue-pr-handoff"})
    with urllib.request.urlopen(request, timeout=12) as response:
        require(response.url == url and 'rel="next"' not in response.headers.get("Link", ""),
                "Redirected or incomplete GitHub evidence")
        data = response.read(4_000_001)
    require(len(data) <= 4_000_000, "GitHub response exceeds evidence limit")
    return json.loads(data)


def rows(data):
    require(isinstance(data, list) and len(data) < 100, "Incomplete GitHub evidence page")
    return data


def resolve(env, get=read, fixing=False):
    repo, issue, instance = (env.get(key, "") for key in ("PR_REPO", "SOURCE_ISSUE", "ORCHESTRATION_INSTANCE_ID"))
    require(repo in REPOSITORIES and re.fullmatch(r"[1-9][0-9]{0,9}", issue)
            and re.fullmatch(r"[a-zA-Z0-9-]{8,100}", instance)
            and env.get("SOURCE_LABEL") == LABEL and env.get("SOURCE_ACTOR") == SIGNER[1],
            "Missing Issue to PR invocation evidence")
    base = f"/repos/{repo}"
    issue_path = f"{base}/issues/{issue}"
    issue_url = f"{GITHUB}/{repo}/issues/{issue}"
    current = get(issue_path)
    require(current["html_url"] == issue_url and current["number"] == int(issue)
            and current["state"] == "open" and "pull_request" not in current and
            any(label["name"] == LABEL for label in current["labels"]), "Issue handoff no longer active")
    changes = rows(get(issue_path + "/events?per_page=100"))
    stamps = [event for event in changes if event["event"] in ("labeled", "unlabeled")
              and event["label"]["name"] == LABEL]
    reopened = max((event["created_at"] for event in changes if event["event"] == "reopened"), default="")
    require(stamps and stamps[-1]["event"] == "labeled" and identity(stamps[-1]["actor"]) == SIGNER
            and type(stamps[-1].get("id")) is int and stamps[-1]["id"] > 0
            and stamps[-1]["created_at"] > reopened, "No verified current GitHub label event")
    event_id = env.get("SOURCE_EVENT", "")
    if event_id.startswith("label-"):
        require(event_id == f"label-{stamps[-1]['id']}", "Authorization event changed")

    linked = set()
    for event in rows(get(issue_path + "/timeline?per_page=100")):
        if event["event"] != "cross-referenced":
            continue
        item = (event.get("source") or {}).get("issue") or {}
        number = item.get("number")
        if (type(number) is int and number > 0 and "pull_request" in item
            and item.get("html_url") == f"{GITHUB}/{repo}/pull/{number}"
            and identity(item.get("user") or {}) == BUILDER):
            linked.add(number)
    require(0 < len(linked) <= 12, "No bounded set of linked factory pull requests")
    candidates = []
    for number in sorted(linked):
        pr = get(f"{base}/pulls/{number}")
        if pr["state"] != "open" or pr["draft"] or pr["merged"]:
            continue
        head, target = pr["head"], pr["base"]
        if (pr["html_url"] == f"{GITHUB}/{repo}/pull/{number}" and pr["number"] == number
            and type(pr["id"]) is int and pr["id"] > 0
            and identity(pr["user"]) == BUILDER
            and target["repo"]["full_name"] == head["repo"]["full_name"] == repo
            and type(target["repo"]["id"]) is int and target["repo"]["id"] == head["repo"]["id"]
            and head["ref"].startswith("prbuilder/")
            and re.fullmatch(r"[0-9a-f]{40}", head["sha"])
            and f"**Issue**: {issue_url}" in (pr["body"] or "").splitlines()):
            candidates.append((number, head["sha"]))
    require(len(candidates) == 1, "Missing or ambiguous verified implementation pull request")
    number, sha = candidates[0]
    native = env.get("PR_NUMBER", "")
    require(not native or native == str(number), "Native PR target conflicts with issue handoff")
    if fixing:
        marker = "<!-- fac-review " + hashlib.sha256(f"{instance}/{sha}".encode()).hexdigest() + " -->"
        reviews = rows(get(f"{base}/pulls/{number}/reviews?per_page=100"))
        require(any(identity(review["user"]) == BUILDER and review["commit_id"] == sha
                    and review["state"] in ("COMMENTED", "CHANGES_REQUESTED")
                    and marker in (review["body"] or "").splitlines() for review in reviews),
                "No current review receipt from this Issue to PR instance")
    return number, sha


if __name__ == "__main__":
    import sys
    try:
        number, head = resolve(os.environ, fixing="fix" in sys.argv[1:])
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        detail = str(error) if type(error) is ValueError else "GitHub evidence could not be read"
        sys.exit(f"Issue to PR handoff blocked: {detail}")
    print(number, head)
