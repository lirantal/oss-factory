def fork_candidates(repo, number, head, instance, label, get=github):
    """Bound inspection after fork delivery. No write token, edits or resolution here."""
    require(instance and re.fullmatch("[a-f0-9]{40}", head))
    require(label in ("pr-to-merge-authorized", "pr-to-ready-authorized"))
    path = "/repos/" + repo + "/pulls/" + number
    pr = get(path)
    require(pr["base"]["repo"]["full_name"] == repo and str(pr["number"]) == number
            and pr["head"]["repo"]["full_name"] != repo and pr["head"]["sha"] == head
            and pr["state"] == "open" and pr["draft"] is False
            and label in [x["name"] for x in pr["labels"]])
    commit = get("/repos/" + repo + "/commits/" + head)
    parent, = commit["parents"]
    old = parent["sha"]
    require(commit["sha"] == head and re.fullmatch("[a-f0-9]{40}", old) and old != head)
    changed = {f["filename"] for f in commit["files"] if f["status"] == "modified" and f.get("patch")}
    reviews = [r for r in get(path + "/reviews?per_page=100") if bot(r)]

    def receipt(sha):
        marker = "<!-- fac-review " + sha256((instance + "/" + sha).encode()).hexdigest() + " -->"
        matches = [r for r in reviews if r["commit_id"] == sha]
        row, = [r for r in matches if marker in (r.get("body") or "").splitlines()]
        require(row == matches[-1] and row["submitted_at"])
        return row

    before, approval = receipt(old), receipt(head)
    require(approval == reviews[-1] and approval["state"] == "APPROVED"
            and before["state"] in ("APPROVED", "COMMENTED", "CHANGES_REQUESTED")
            and before["submitted_at"] < approval["submitted_at"])
    roots = {r["id"]: r for r in reviews if r["commit_id"] == old
             and r["state"] in ("COMMENTED", "CHANGES_REQUESTED") and r["submitted_at"] <= before["submitted_at"]
             and re.search(r"(?m)^<!-- fac-review [a-f0-9]{64} -->$", r.get("body") or "")}
    rows = get(path + "/comments?per_page=100")
    replies = {r.get("in_reply_to_id") for r in rows}
    candidates = []
    for row in rows:
        origin = roots.get(row["pull_request_review_id"])
        if (origin and bot(row) and row["original_commit_id"] == old and row["path"] in changed
                and row["updated_at"] <= origin["submitted_at"] and row.get("side") == "RIGHT"
                and type(row.get("line")) is int and row["line"] > 0 and not row.get("in_reply_to_id")
                and type(row["id"]) is int and row["id"] not in replies
                and re.match(r"^\[(BLOCKER|MAJOR|MINOR|NIT)\]:?\s+\S", row["body"])):
            candidates.append(row["id"])
    require(len(candidates) == len(set(candidates)))
    return candidates


def main():
    mode = os.environ["REVIEW_SCOPE"]
    require(mode in POLICIES)
    out = Path(os.environ["OC_OUTPUT_FILE"])
    get = lru_cache(maxsize=8)(github)
    candidates = []
    label = os.environ.get("REVIEW_LABEL")
    if len(sys.argv) == 2 and label == ("pr-to-ready-authorized" if mode == "ready-high" else "pr-to-merge-authorized"):
        try:
            candidates = fork_candidates(os.environ["PR_REPO"], os.environ["PR_NUMBER"], sys.argv[1],
                                         os.environ["ORCHESTRATION_INSTANCE_ID"], label, get)
        except (ValueError, KeyError, TypeError, IndexError, OSError, http.client.HTTPException):
            # Missing evidence never grants resolution or expands the edit selection.
            candidates = []
    if mode == "existing":
        plan = dict(mode=mode, fingerprint="existing")
    else:
        plan = scope(os.environ["PR_REPO"], os.environ["PR_NUMBER"], sys.argv[1],
                     os.environ["ORCHESTRATION_INSTANCE_ID"], os.environ["AGENT_RUN_ID"], get, bool(candidates))
    if len(sys.argv) == 3:
        require(plan["fingerprint"] == os.environ["REVIEW_FINGERPRINT"])
        if mode == "ready-high":
            check_patch(plan, sys.argv[1], sys.argv[2])
    else:
        out.write_text(json.dumps(dict(json.loads(out.read_text()), review=plan, fixPolicy=POLICIES[mode],
                                       forkInspection=json.dumps(candidates),
                                       selection=json.dumps(plan, separators=(",", ":")))))


if __name__ == "__main__":
    main()
