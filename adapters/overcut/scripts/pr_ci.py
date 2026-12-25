"""Verify CI's polling loop. Rendered into the workflow after the existing approval helpers."""


def commit_ci():
    prefix = "/commits/" + sha
    checks = github(prefix + "/check-runs?filter=latest&per_page=100")
    statuses = github(prefix + "/status?per_page=100")
    check_rows, status_rows = checks["check_runs"], statuses["statuses"]
    for data, rows in ((checks, check_rows), (statuses, status_rows)):
        require(isinstance(rows, list) and type(data["total_count"]) is int
                and len(rows) == data["total_count"] < 100)
    require(statuses["sha"] == sha)
    require(all(row["head_sha"] == sha and isinstance(row["status"], str)
                for row in check_rows))
    require(all(row["state"] in ("success", "pending", "error", "failure")
                for row in status_rows))
    if any(row["status"] == "completed" and row["conclusion"] not in ("success", "skipped", "neutral")
           for row in check_rows) or any(row["state"] in ("error", "failure") for row in status_rows):
        return "blocked", False
    if any(row["status"] != "completed" for row in check_rows) or any(
        row["state"] == "pending" for row in status_rows
    ):
        return "pending", False
    return "green", not (check_rows or status_rows)


def gate():
    approved = set()
    deadline = time.monotonic() + 480
    while True:
        require(pr() == identity)
        rows = runs()
        needs_approval = [row for row in rows
                          if row["conclusion"] == "action_required" and row["id"] not in approved]
        if needs_approval:
            if not safe_diff():
                return dict(status="manual", reason=".github path requires human approval")
            for row in needs_approval:
                approve(row)
                approved.add(row["id"])
        elif all(row["status"] == "completed" and row["conclusion"] != "action_required" for row in rows):
            if any(row["conclusion"] not in ("success", "skipped", "neutral", "failure") for row in rows):
                return dict(status="blocked", reason="inconclusive CI")
            if failures(rows):
                require(pr() == identity)
                return dict(status="failed", failures=summary(rows))
            status, empty = commit_ci()
            require(pr() == identity)
            if status == "blocked":
                return dict(status=status, reason="a check run or commit status failed")
            if status == "green":
                return dict(status=status, runs=[row["id"] for row in rows], noChecks=empty and not rows)
        if time.monotonic() >= deadline:
            return dict(status="pending", reason="waiting for CI")
        time.sleep(20)
