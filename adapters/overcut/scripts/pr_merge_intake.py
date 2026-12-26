"""Validate the delivery and assessment sequence before using a changed PR head."""

def merge_target_binding(pr):
    # The head SHA is bound separately by the delivery and assessment receipts.
    fields = [pr["id"], pr["number"], pr["title"], pr["body"], pr["base"]["sha"]]
    fields += [[pr[end]["ref"], pr[end]["repo"]["id"]] for end in ("head", "base")]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=True).encode("ascii")).hexdigest()


def merge_intake(reader, steps, initial):
    # The caller has already authenticated the run, scope, and single causal chain.
    assessed = initial
    at = 4
    retries = 0
    while at < len(steps):
        gate = steps[at]
        require(gate["workflowId"] == VERIFY)
        if at == len(steps) - 1:
            return assessed
        last_gate = output(reader, gate, MERGE_CI_VERSION, "verify")
        require(last_gate["head"] == assessed["head"])
        at += 1
        if last_gate["status"] == "pending":
            retries += 1
            require(retries == 1 and steps[at]["workflowId"] == VERIFY)
            continue

        if last_gate["status"] == "green":
            require(steps[at]["workflowId"] == REVIEW)
            at += 1
            fixer, version = FIX, MERGE_REVIEW_FIX_VERSION
        else:
            require(last_gate["status"] == "failed" and last_gate["failures"])
            fixer, version = REPAIR, MERGE_CI_FIX_VERSION
        require(steps[at]["workflowId"] == fixer)
        fixed = output(reader, steps[at], version, "deliver-fix")
        require(fixed["reviewedHead"] == assessed["head"])
        at += 1
        if fixed["status"] == "patch":
            require(fixed["forkDelivery"]["reason"] == "fork-permission-denied"
                    and steps[at]["workflowId"] == FORK)
            delivered = output(reader, steps[at], MERGE_FORK_VERSION, "deliver")
            require(delivered["stage"] == "verified" and delivered["dryRun"] is False)
            head = delivered["commit"]
            at += 1
        else:
            require(fixed["status"] == "pushed")
            head = fixed["preparedHead"]
        require(re.fullmatch(r"[0-9a-f]{40}", head) and head != assessed["head"])

        if [step["workflowId"] for step in steps[at:at + 3]] != list(MERGE_INTAKE_WORKFLOWS):
            raise IntakeReview("delivery-intake-required")
        refreshed = output(reader, steps[at + 2], MERGE_VALIDATOR_VERSION, "inspect")
        if (refreshed.get("status") != "clear" or refreshed.get("assessment") != "semantic"
                or refreshed.get("head") != head
                or any(refreshed.get(key) != initial[key] for key in
                       ("kind", "repository", "number", "event", "base"))):
            raise IntakeReview("delivery-intake-mismatch")
        assessed = refreshed
        at += 3
        retries = 0
    raise ValueError("Missing CI step")


def merge_outcome(reader):
    instance = os.environ["ORCHESTRATION_INSTANCE_ID"]
    item = reader.read("get_orchestration_instance", instance)
    require(item["id"] == instance and item["orchestrationId"] == MERGE_PARENT
            and item["orchestrationVersionNumber"] == MERGE_PARENT_VERSION
            and item["itemKey"] == "Github:pr:" + os.environ["PR_REPO"] + "#" + os.environ["PR_NUMBER"])
    steps = item["steps"]
    require(len(steps) >= 2 and steps[-1]["workflowId"] == FINAL
            and steps[-1]["runId"] == os.environ["AGENT_RUN_ID"]
            and all(b["causedByStepIds"] == [a["id"]] for a, b in zip(steps, steps[1:])))
    before = steps[-2]
    kind = before["workflowId"]
    if kind == FINAL:
        require(len(steps) >= 4 and steps[-3]["workflowId"] == REVIEW)
        result = output(reader, before, MERGE_FINAL_VERSION, "verify-and-merge")
        require(result["status"] == "waiting" and result["head"] == os.environ["INTAKE_EXPECTED_HEAD"])
        before = steps[-3]
        kind = REVIEW
        gate = steps[-4]
    elif kind == REVIEW:
        require(len(steps) >= 3)
        gate = steps[-3]
    if kind == REVIEW:
        require(before["runStatus"] == "Completed" and gate["workflowId"] == VERIFY)
        evidence = output(reader, gate, MERGE_CI_VERSION, "verify")
        require(evidence["status"] == "green" and evidence["head"] == os.environ["INTAKE_EXPECTED_HEAD"])
        return evidence
    if kind == VERIFY and before["runStatus"] == "Completed":
        evidence = output(reader, before, MERGE_CI_VERSION, "verify")
        return {"blocked": {
            "security-review": "Intake security could not clear the current revision.",
            "manual": "GitHub Actions needs a maintainer's approval.",
            "pending": "GitHub Actions or required checks are still pending.",
            "failed": "CI reported a failure on the current commit.",
        }.get(evidence["status"], "CI could not verify the current commit or its authorization.")}
    if kind in MERGE_INTAKE_WORKFLOWS:
        message = "Intake security could not clear the current revision."
        if before["runStatus"] == "Completed" and kind == MERGE_INTAKE_WORKFLOWS[-1]:
            evidence = output(reader, before, MERGE_VALIDATOR_VERSION, "inspect")
            reasons = set(evidence.get("reasons", ()))
            if "revision-changed" in reasons:
                message = "The PR revision changed during intake assessment. Review it and request a fresh run."
            elif "unverified-request" in reasons:
                message = "Intake security could not verify the current merge authorization."
            elif reasons & {"evidence-unavailable", "handoff-unavailable", "assessment-unavailable"}:
                message = "Intake security could not verify its evidence or assessment receipt."
        return {"blocked": message}
    if kind == FIX and before["runStatus"] == "Completed":
        evidence = output(reader, before, MERGE_REVIEW_FIX_VERSION, "deliver-fix")
        if evidence["status"] == "no-changes":
            return {"blocked": "The review fixer produced no new commit. Check the open review threads "
                               "and the fresh bot approval required for merge."}
    if kind in (FIX, REPAIR, FORK):
        return {"blocked": "The factory could not verify delivery of the proposed fix."}
    if kind == SCOPE:
        return {"blocked": "The scope decision did not authorize work on the current PR."}
    return {"blocked": "The factory could not verify the preceding workflow result."}


def merge_request(get, number):
    rows = get("/issues/" + number + "/events?per_page=100")
    if not isinstance(rows, list) or len(rows) >= 100:
        raise ValueError("Incomplete authorization history")
    relevant = [row for row in rows if row["event"] in ("labeled", "unlabeled")
                and (row.get("label") or {}).get("name") == "pr-to-merge-authorized"]
    event = max(relevant, key=lambda row: (row["created_at"], row["id"]))
    if (event["event"] != "labeled" or event["actor"]["login"] != "lirantal"
            or event["actor"]["type"] != "User" or any(
                row["event"] in ("closed", "reopened") and row["created_at"] >= event["created_at"]
                for row in rows)):
        raise ValueError("Merge authorization changed")
    return "label-" + str(event["id"])



def merge_revision_matches(pr, receipt, repo, number, request):
    # Use the same fields and serialization as the published intake revision.
    # A missing provider delivery ID is represented by the verified label ID
    # in the receipt, and by an empty string in its original revision digest.
    events = (receipt["event"],)
    if receipt["event"] == request:
        events += ("",)
    for event in events:
        fields = [repo, "pr", number, pr["id"], pr["title"], pr["body"],
                  receipt["head"], pr["base"]["sha"], "lirantal",
                  "pr-to-merge-authorized", request, event,
                  [(pr[end]["ref"], pr[end]["repo"]["id"]) for end in ("head", "base")]]
        if hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest() == receipt["revision"]:
            return True
    return False
