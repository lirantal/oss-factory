"""Read verified delivery history in the isolated CI runner and record its result."""
import hashlib


def delivery_proof(reader, item_key, parent, current, head, old):
    rows = reader.tool("list_orchestration_instances", {
        "orchestrationId": parent, "itemKey": item_key, "take": 8,
        "orderByLastActivityAt": "Desc"})["instances"]
    require(isinstance(rows, list) and len(rows) <= 8)
    proofs = set()
    for row in rows:
        require(row["itemKey"] == item_key and row["orchestrationId"] == parent)
        if row["id"] == current or row["status"] not in ("Completed", "Failed", "Cancelled"):
            continue
        history = reader.read("get_orchestration_instance", row["id"])
        require(history["id"] == row["id"] and history["itemKey"] == item_key
                and history["orchestrationId"] == parent and history["status"] == row["status"])
        steps = history["steps"]
        require(len(steps) <= 60)
        for i, step in enumerate(steps):
            if step["workflowId"] not in (FIX, FORK) or step["runStatus"] != "Completed" or i == 0:
                continue
            before = steps[i - 1]
            require(step["causedByStepIds"] == [before["id"]])
            if step["workflowId"] == FORK:
                if before["workflowId"] != FIX:
                    continue
                delivered = output(reader, step, HISTORY_FORK_VERSIONS, "deliver")
                if (delivered.get("stage") != "verified" or delivered.get("dryRun") is not False
                        or delivered.get("commit") != head):
                    continue
                fix = output(reader, before, HISTORY_FIX_VERSIONS, "deliver-fix")
                if fix.get("status") != "patch" or fix.get("forkDelivery", {}).get("reason") != "fork-permission-denied":
                    continue
                review = steps[i - 2] if i >= 2 else {}
                require(before["causedByStepIds"] == [review["id"]])
            else:
                fix = output(reader, step, HISTORY_FIX_VERSIONS, "deliver-fix")
                if fix.get("status") != "pushed" or fix.get("preparedHead") != head:
                    continue
                review = before
            if fix.get("reviewedHead") == old and review["workflowId"] == REVIEW and review["runStatus"] == "Completed":
                proofs.add(history["id"])
    require(len(proofs) <= 1)
    return next(iter(proofs), None)


def record_previous_fix(reader, item, credential):
    require(re.fullmatch(r"[A-Za-z0-9_]+", credential))
    instance = os.environ["ORCHESTRATION_INSTANCE_ID"]
    current = reader.read("get_orchestration_instance", instance)
    parent = current["orchestrationId"]
    require(current["id"] == instance and parent in CALLERS)
    item_key = "Github:pr:" + repo + "#" + number
    require(current["itemKey"] == item_key and pr() == identity)
    commit = github("/commits/" + sha)
    require(commit["sha"] == sha)
    if len(commit["parents"]) != 1:
        return
    old = commit["parents"][0]["sha"]
    require(re.fullmatch(r"[0-9a-f]{40}", old) and sha != old)
    proofs = {proof for owner in CALLERS if (proof := delivery_proof(reader, item_key, owner, instance, sha, old))}
    require(len(proofs) <= 1)
    if not proofs:
        return
    key = hashlib.sha256((proofs.pop() + "/" + old).encode()).hexdigest()
    body = "<!-- fac-verified-review-fix v1 " + old + " " + sha + " " + key + " -->\nVerified earlier factory fix for this PR head."
    path = "/repos/" + repo + "/issues/" + number + "/comments"
    rows = github(path.removeprefix("/repos/" + repo) + "?per_page=100")
    require(isinstance(rows, list) and len(rows) < 100)
    if any(row.get("body") == body and trusted_delivery_comment(row) for row in rows):
        return
    require(pr() == identity and item["head"]["sha"] == sha)
    connection = http.client.HTTPSConnection("api.github.com", timeout=15)
    try:
        headers = {"Authorization": "Bearer " + credential, "User-Agent": "oss-factory-ci",
                   "Content-Type": "application/json", "Accept": "application/vnd.github+json"}
        connection.request("GET", "/user", headers=headers)
        response = connection.getresponse()
        require(response.status == 200)
        actor = json.loads(response.read(1000000))
        require((actor.get("id"), actor.get("login"), actor.get("type")) == (316371, "lirantal", "User"))
        require(pr() == identity)
        connection.request("POST", path, json.dumps({"body": body}), headers)
        response = connection.getresponse()
        require(response.status == 201 and trusted_delivery_comment(json.loads(response.read(1000000))))
    finally:
        connection.close()
