"""Collect the bounded model input and validate the receipt without echoing evidence."""
import json
import os
import re
import urllib.request


def intake_getter(repo):
    require_intake(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo)
                   and repo.split("/")[1] not in (".", ".."), "unverified-request")
    token = os.environ.get("GITHUB_INTAKE_SECURITY_READ_TOKEN", "")
    require_intake(token and token.isascii() and not any(c.isspace() for c in token),
                   "evidence-unavailable")
    client = urllib.request.build_opener(NoRedirect)

    def get(path):
        request = urllib.request.Request("https://api.github.com/repos/" + repo + path, headers={
            "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
        })
        with client.open(request, timeout=15) as response:
            limit = INTAKE_LIMITS["responseBytes"]
            data = response.read(limit + 1)
            require_intake(len(data) <= limit)
        return json.loads(data)

    return get


def public_evidence(get, kind, number, item, *, collect=False):
    evidence = Evidence(collect)
    if kind == "pr":
        add_pull_evidence(get, f"/pulls/{number}", item, evidence)
    else:
        evidence.add_text(object_text(item, "title", "body"), "issue title or description")
        evidence.add_text((label["name"] for label in item.get("labels", [])), "issue label")
        add_discussion(get, f"/issues/{number}/comments", evidence, "issue conversation")
    if collect:
        return evidence
    return evidence.result()


def advisory_evidence(get, target, env, *, collect=False):
    if wait_stage(env):
        env = restore(env, target, get)
    path, report = bind(env, target, get)
    evidence = Evidence(collect)
    issue_path = "/issues/" + env["ISSUE"]
    discussion_path = issue_path + "/comments"

    def tracker_snapshot():
        issue = get(issue_path)
        tracker = {key: issue[key] for key in ("url", "state", "title", "body")}
        tracker["labels"] = sorted(label["name"] for label in issue["labels"])
        fields = ("id", "body", "path", "state", "author_association")
        discussion = [{key: row[key] for key in fields if key in row}
                      for row in bounded_rows(get, discussion_path)]
        return tracker, discussion

    tracker, discussion = tracker_snapshot()
    evidence.add_text(object_text(tracker, "title", "body"), "tracking issue title or description")
    add_discussion(lambda _: discussion, discussion_path, evidence, "tracking issue conversation")
    # Keep private advisory findings and correspondence in the deterministic scanner.
    evidence.add_text(object_text(report, "summary"), "private advisory summary", model=False)
    evidence.add_text(object_text(report, "description"), "private report", model=False)
    add_discussion(get, path + "/comments", evidence, "private advisory correspondence", model=False)
    hits = linked(get, target, env["ISSUE"])
    require_intake(len(hits) <= 1)
    head = base = None
    if hits:
        pr_path = "/pulls/" + str(int(hits[0]["number"]))
        pr = get(pr_path)
        require_intake(pr["id"] == hits[0]["id"] and pr["head"]["sha"] == hits[0]["head"]["sha"]
                       and pr["head"]["ref"] == "prbuilder/advisory-" + env["ISSUE"]
                       and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == target["id"]
                       and pr["base"]["ref"] == target["base"], "revision-changed")
        add_pull_evidence(get, pr_path, pr, evidence)
        head, base = pr["head"]["sha"], pr["base"]["sha"]
    require_intake(bind(env, target, get)[1] == report
                   and tracker_snapshot() == (tracker, discussion), "revision-changed")
    if collect:
        number = hits[0]["number"] if hits else None
        return evidence, dict(head=head, base=base, correction=number, ghsa=report["ghsa_id"],
                              request=env["COMMENT"])
    return evidence.result()


# The app edits its progress notification in place as the workflow advances.
# Exclude only these fixed templates. Free-form workflow output is still evidence.
INTAKE_STATUS_MARKER = r'<!-- overcut:workflow-status-comment -->\n'
INTAKE_STATUS_NAMES = (
    "Authorize Intake", "Collect Intake Security Evidence",
    "Assess Intake Security", "Validate Intake Security Assessment",
)
INTAKE_STATUS_NAME = r'([^"\n]+)'
INTAKE_RUN_URL = r'https://app\.overcut\.ai/r/[0-9a-f-]{36}'
INTAKE_STATUS_COMPLETE = re.compile(
    rf'{INTAKE_STATUS_MARKER}### Completed Working on "{INTAKE_STATUS_NAME}"\n\n'
    r'✅ Workflow completed successfully\.\n\n---\n'
    rf'👉 \[View complete log\]\({INTAKE_RUN_URL}\)'
)
INTAKE_STATUS_PROGRESS = re.compile(
    rf'{INTAKE_STATUS_MARKER}### <img src="https://raw\.githubusercontent\.com/'
    r'overcut-ai/awesome-overcut/main/overcut-loading\.gif" width="16px" height="16px" '
    r'style="vertical-align: middle; margin-top: 0px;" /> '
    rf'Working on "{INTAKE_STATUS_NAME}"\n\n'
    r'Progress: 🟩⬜⬜⬜⬜⬜⬜⬜⬜⬜ 0%\n\n'
    r'(?:⏳ Initializing|🔄 Preparing next steps)\.\.\.\n\n---\n'
    rf'👉 \[View live progress & logs\]\({INTAKE_RUN_URL}\)\n\n'
    r"<sub>I'll update this comment with progress and post final results when complete\.</sub>"
)


def intake_status_comment(row, names=INTAKE_STATUS_NAMES):
    author = row.get("user") or {}
    app = row.get("performed_via_github_app") or {}
    body = row.get("body")
    if (author.get("id") != 214991067 or author.get("type") != "Bot"
            or app.get("id") != 1367736 or not isinstance(body, str)):
        return False
    match = INTAKE_STATUS_COMPLETE.fullmatch(body) or INTAKE_STATUS_PROGRESS.fullmatch(body)
    return match is not None and match[1] in names


def intake_snapshot(env, *, private=False):
    github = intake_getter(env["REPO"])
    notice_names = INTAKE_STATUS_NAMES
    if not private and env["PR"]:
        notice_names += ("Authorize PR to Ready", "Authorize PR to Merge")

    def get(path):
        rows = github(path)
        if re.fullmatch(r"/issues/[1-9][0-9]*/comments\?per_page=[1-9][0-9]*", path):
            # Preserve the incomplete-history hold even if filtering would hide the full page.
            require_intake(isinstance(rows, list) and len(rows) < INTAKE_LIMITS["commentsPerSurface"])
            return [row for row in rows if not intake_status_comment(row, notice_names)]
        return rows

    event = env["EVENT"]
    if env["LABEL"] in WAITS.values() or env["COMMAND"].strip().startswith("/advisory-intake "):
        target = ADVISORY_TARGETS.get(env["REPO"])
        require_intake(env["TYPE"] == "User" and target and not env["PR"], "unverified-request")
        evidence, identity = advisory_evidence(
            get, target, dict(env, BODY=env["COMMAND"], COMMENT=env["COMMENT_ID"]),
            collect=True)
        identity.update(kind="advisory", number=int(env["ISSUE"]))
    else:
        require_intake(not private, "unverified-request")
        require_intake(env["LABEL"] in PUBLIC_LABELS, "unverified-request")
        try:
            public_bind()
            # Overcut can omit its delivery ID for a genuine label trigger.
            # Recover the provider request only for the original label entry.
            if not event:
                expected_event = "pull_request_labeled" if kind == "pr" else "issue_labeled"
                require_intake(env.get("REVIEW_EVENT") == expected_event
                               and not env["COMMAND"] and not env["COMMENT_ID"], "unverified-request")
            authorize()
        except Hold:
            raise IntakeReview("unverified-request") from None
        require_intake(re.fullmatch(r"label-[1-9][0-9]*", request_key), "unverified-request")
        event = event or request_key
        item, _ = current()
        initial = revision(item)
        evidence = public_evidence(get, kind, num, item, collect=True)
        authorize()
        require_intake(initial == revision(current()[0]), "revision-changed")
        identity = dict(revision=initial, kind=kind, number=int(num),
                        head=item["head"]["sha"] if kind == "pr" else None,
                        base=item["base"]["sha"] if kind == "pr" else None)
    identity.update(repository=env["REPO"], event=event)
    result = evidence.result()
    if result["status"] == "review":
        return result
    packet = json.dumps(dict(kind=identity["kind"], items=evidence.items), ensure_ascii=True, sort_keys=True)
    require_intake(len(packet) <= INTAKE_LIMITS["agentBytes"])
    binding = json.dumps([identity, evidence.digest.hexdigest(), packet], sort_keys=True, ensure_ascii=True)
    return dict(status="ready", case=hashlib.sha256(binding.encode("ascii")).hexdigest(),
                packet=packet, identity=identity)


def snapshot_or_hold(env, *, private=False):
    try:
        return intake_snapshot(env, private=private)
    except IntakeReview as err:
        return dict(status="review", reasons=[str(err)])
    except (SystemExit, Exception):
        return dict(status="review", reasons=["evidence-unavailable"])


def inspect_intake(*, private=False):
    env = os.environ
    packet_name = ADVISORY_INTAKE_PACKET if private else INTAKE_PACKET
    try:
        if env["INTAKE_PHASE"] == "collect":
            # Invalidate the prior case before reading the provider. A failed
            # recollection cannot lend authority to an earlier verdict.
            nonce = secrets.token_hex(16)
            if private:
                (INTAKE_ASSETS / ADVISORY_INTAKE_CLEAR).unlink(missing_ok=True)
            intake_write(packet_name, env, dict(status="review", nonce=nonce), replace=True)
            result = snapshot_or_hold(env, private=private)
            if result["status"] == "ready":
                asset = dict(status="ready", nonce=nonce, case=result["case"], packet=result["packet"])
                if private:
                    asset["readerId"] = secrets.token_hex(32)
                intake_write(packet_name, env, asset, replace=True)
                result = {"status": "ready"}
        else:
            try:
                result = decide_intake(env, private=private)
            finally:
                if private:
                    (INTAKE_ASSETS / packet_name).unlink(missing_ok=True)
    except (OSError, ValueError, KeyError, TypeError):
        result = {"status": "review", "reasons": ["handoff-unavailable"]}
    intake_emit(env, result)


def decide_intake(env, *, private=False):
    def hold(reason):
        return dict(status="review", reasons=[reason])

    packet_name = ADVISORY_INTAKE_PACKET if private else INTAKE_PACKET
    current_case = snapshot_or_hold(env, private=private)
    if current_case["status"] == "review":
        return current_case
    packet = intake_read(packet_name, env)
    nonce = packet.get("nonce", "")
    if packet.get("status") != "ready" or (packet.get("case"), packet.get("packet")) != (current_case["case"], current_case["packet"]):
        return hold("revision-changed")
    if not re.fullmatch("[a-f0-9]{32}", nonce):
        return hold("assessment-unavailable")
    try:
        assessment = intake_read("intake-verdict-" + nonce + ".json", env)
    except FileNotFoundError:
        return hold("assessment-unavailable")
    if (assessment.get("nonce") != nonce or assessment.get("case") != current_case["case"]
            or assessment.get("packetDigest") != intake_packet_digest(packet)
            or set(assessment) != {"instance", "nonce", "case", "packetDigest", "verdict", "category"}):
        return hold("assessment-unavailable")
    verdict, category = assessment["verdict"], assessment["category"]
    if (verdict, category) not in INTAKE_DECISIONS:
        return hold("assessment-unavailable")
    if intake_read(packet_name, env) != packet:
        return hold("revision-changed")
    # A receipt is single-use, including a hold. Concurrent or replayed
    # validation cannot grant a second result for the same collection.
    intake_write("intake-consumed-" + nonce + ".json", env, dict(case=current_case["case"]))
    if verdict != "clear":
        return hold(category)
    identity = current_case["identity"].copy()
    if private:
        design = identity.pop("design")
        (INTAKE_ASSETS / packet_name).unlink()
        if identity["correction"] is None:
            intake_write(ADVISORY_INTAKE_CLEAR, env, design)
    for key in ("ghsa", "request"):
        identity.pop(key, None)
    return dict(status="clear", reasons=[], assessment="semantic", **identity)
