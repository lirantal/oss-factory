"""Overcut script.run entry point. Read-only. No report text leaves the reader."""
import json
import os
import re
import urllib.request

COMMAND = "/advisory-intake"
GHSA = r"GHSA-(?:[23456789cfghjmpqrvwx]{4}-){2}[23456789cfghjmpqrvwx]{4}"
FAKE = "GHSA-2345-6789-cfgh"


def command(comment, owner_id, since):
    return (comment.get("body", "").strip() == COMMAND
            and type(comment.get("id")) is int and comment["id"] > 0
            and comment.get("user", {}).get("type") == "User"
            and str(comment["user"].get("id")) == owner_id
            and comment.get("created_at") == comment.get("updated_at")
            and bool(since) and comment.get("created_at", "") >= since)


def read(path):
    request = urllib.request.Request("https://api.github.com/repos/" + os.environ["TARGET"] + path,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_ADVISORY_READ_TOKEN"],
                 "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def pages(path, get):
    for page in range(1, 11):
        rows = get(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError("Review pagination budget")


def intake(env, get=read):
    mode = env["MODE"]
    if mode == "fixture":
        if env.get("GHSA") != FAKE or env.get("ACTION") != "reported" or env.get("RID") != env["TARGET_ID"] or env.get("REPO") != env["TARGET"] or env.get("TEST") != "fixture-v1":
            return {"result": "ignored"}
        return {"result": "synthetic", "writes": 0}
    if not env.get("TARGET") or not env.get("TARGET_ID"):
        return {"result": "unbound"}
    if mode == "reported" and (env.get("REPO") != env["TARGET"] or env.get("RID") != env["TARGET_ID"]
            or env.get("ACTION") != "reported" or not re.fullmatch(GHSA, env.get("GHSA", ""))):
        return {"result": "ignored"}
    repo = get("")
    if (repo["full_name"] != env["TARGET"] or str(repo["id"]) != env["TARGET_ID"]
            or repo["private"] or repo["archived"]):
        raise ValueError("Repository binding mismatch")
    root = "/security-advisories/"
    cases = []
    if mode == "reported":
        ids = [env["GHSA"]]
    elif mode == "scheduled":
        ids = [row["ghsa_id"] for state in ("triage", "draft")
               for row in pages(root[:-1] + "?state=" + state, get)]
    else:
        raise ValueError("Unknown entry")
    for ghsa in ids:
        if not re.fullmatch(GHSA, ghsa):
            raise ValueError("Invalid identifier")
        item = get(root + ghsa)
        if item["ghsa_id"] != ghsa or item["state"] not in ("triage", "draft"):
            continue
        if mode == "reported":
            if item["state"] != "triage" or (item.get("submission") or {}).get("accepted") is not False:
                continue
            event = "reported"
        else:
            commands = [c["id"] for c in pages(root + ghsa + "/comments", get)
                        if command(c, env["OWNER_ID"], env["SINCE"])]
            if not commands:
                continue
            event = "comment-" + str(max(commands))
        cases.append({"case": env["TARGET_ID"] + ":" + ghsa, "event": event, "stage": "scope"})
    return {"result": "candidates", "cases": cases}


if __name__ == "__main__":
    try:
        output = intake(os.environ)
        with open(os.environ["OC_OUTPUT_FILE"], "w") as f:
            json.dump(output, f)
        print(output["result"])
    except Exception:
        raise SystemExit("Advisory read failed. Check binding, permissions and pagination.")
