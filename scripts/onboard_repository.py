"""Provision the metadata-only labeler from a trusted factory checkout."""
import argparse
import os
import sys
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1] / "templates"
FILES = {".github/" + name: (ROOT / name).read_text() for name in
         ("workflows/labeler.yml", "labeler.yml")}
LABELS = json.loads((ROOT / "labels.json").read_text())
POLICY = json.loads((ROOT / "policies/labeler.json").read_text())
BRANCH = "work/factory-labeler"


def api(path, body=None):
    args = ["gh", "api", "--hostname", "github.com", "-H",
            "X-GitHub-Api-Version: 2026-03-10", path]
    if body is not None:
        args.extend(["--method", "POST", "--input", "-"])
    return json.loads(subprocess.check_output(
        args, stderr=subprocess.DEVNULL if "/hooks" in path else None, input=None if body is None else json.dumps(body), text=True))


def blob(text):
    data = text.encode()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def onboard(repo, apply, advisories=False, *, hook_apply=None):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_][A-Za-z0-9_.-]*", repo):
        raise ValueError("Expected OWNER/REPO")

    def request(path="", body=None):
        return api(f"repos/{repo}{path}", body)

    def pages(path, key=None):
        page = 1
        while True:
            result = request(f"{path}?per_page=100&page={page}")
            rows = result[key] if key else result
            yield from rows
            if len(rows) < 100:
                return
            page += 1

    info = request()
    if info["full_name"] != repo or info["visibility"] != "public" or info["archived"]:
        raise ValueError("Expected an exact, public, unarchived repository")
    base = info["default_branch"]

    def head():
        return request("/git/ref/heads/" + quote(base, safe="/"))["object"]["sha"]

    sha = head()
    print(repo, base, sha)
    tree = request(f"/git/trees/{sha}?recursive=1")
    if tree["truncated"]:
        raise ValueError("Cannot verify incomplete tree")
    entries = {item["path"]: item for item in tree["tree"]}
    changes = []
    for path, content in FILES.items():
        item = entries.get(path)
        if item and item["mode"] != "100644":
            raise ValueError("Unexpected file mode at " + path)
        if not item or item["sha"] != blob(content):
            changes.append(dict(path=path, mode="100644", type="blob", content=content))
    if changes:
        print("Review template changes:", *[item["path"] for item in changes])
        owner = repo.split("/")[0]
        prs = request(f"/pulls?state=open&head={owner}:{BRANCH}")
        if prs:
            print("Existing onboarding PR, inspect before merging:", prs[0]["html_url"])
        elif apply:
            new_tree = request("/git/trees", dict(base_tree=tree["sha"], tree=changes))
            commit = request("/git/commits", dict(message="ci: configure metadata-only PR labels",
                                                   tree=new_tree["sha"], parents=[sha]))
            request("/git/refs", dict(ref="refs/heads/" + BRANCH, sha=commit["sha"]))
            pr = request("/pulls", dict(head=BRANCH, base=base, title="ci: configure PR labels",
                         body="Review the label mappings and privileged workflow. After merge, "
                              "rerun factory onboarding to provision labels and policy."))
            print(pr["html_url"])
        return False

    policies = [p for p in pages("/actions/policies", "policies") if p["name"] == POLICY["name"]]
    if len(policies) > 1:
        raise ValueError("Ambiguous labeler policies")
    if policies:
        current = request(f"/actions/policies/{policies[0]['id']}")
        if (current["source"] != repo or current["source_type"] != "Repository" or
                any(current.get(k) != v for k, v in POLICY.items())):
            raise ValueError("Labeler policy drift. Inspect manually before continuing.")
    labels = {row["name"].casefold(): row for row in pages("/labels")}
    if any(labels.get(name, {}).get("archived_at") for name in LABELS):
        raise ValueError("Required label archived")
    missing = LABELS.keys() - labels.keys()
    if not missing and policies:
        print("Verified both files, all labels and policy", current["id"], "— no changes")
        if advisories:
            # The shell wrapper runs Python in isolated mode.
            sys.path[:0] = [str(ROOT.parent / "scripts"), str(ROOT.parent / "adapters/overcut")]
            from fac_events import load
            from custom_events import provision
            print("Bind advisory trigger to repository ID", info["id"])
            return provision(request, pages, load()["trigger"], os.getenv("FAC_ADVISORY_URL", ""),
                             apply if hook_apply is None else hook_apply)
        return True
    print("Missing labels:", sorted(missing), "Create policy:", not policies)
    if apply:
        for name in sorted(missing):
            request("/labels", dict(name=name, color=LABELS[name]))
        if not policies:
            if head() != sha:
                raise ValueError("Default branch moved. Run again.")
            request("/actions/policies", POLICY)
        return onboard(repo, False, advisories, hook_apply=apply)
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("--apply", action="store_true", help="create missing resources")
    parser.add_argument("--advisories", action="store_true", help="check or stage direct advisory hook")
    args = parser.parse_args()
    try:
        raise SystemExit(0 if onboard(args.repo, args.apply, args.advisories) else 2)
    except (ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
