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
    tracker = get(issue_path)
    evidence.add_text(object_text(tracker, "title", "body"), "tracking issue title or description")
    add_discussion(get, issue_path + "/comments", evidence, "tracking issue conversation")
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
                   and get(issue_path)["updated_at"] == tracker["updated_at"], "revision-changed")
    if collect:
        number = hits[0]["number"] if hits else None
        return evidence, dict(head=head, base=base, correction=number, ghsa=report["ghsa_id"],
                              request=env["COMMENT"])
    return evidence.result()


def intake_snapshot(env):
    get = intake_getter(env["REPO"])
    if env["LABEL"] in WAITS.values() or env["COMMAND"].strip().startswith("/advisory-intake "):
        target = ADVISORY_TARGETS.get(env["REPO"])
        require_intake(env["TYPE"] == "User" and target and not env["PR"], "unverified-request")
        evidence, identity = advisory_evidence(
            get, target, dict(env, BODY=env["COMMAND"], COMMENT=env["COMMENT_ID"]), collect=True)
        identity.update(kind="advisory", number=int(env["ISSUE"]))
    else:
        require_intake(env["LABEL"] in PUBLIC_LABELS and env["EVENT"], "unverified-request")
        public_bind()
        authorize()
        item, _ = current()
        initial = revision(item)
        evidence = public_evidence(get, kind, num, item, collect=True)
        authorize()
        require_intake(initial == revision(current()[0]), "revision-changed")
        identity = dict(revision=initial, kind=kind, number=int(num),
                        head=item["head"]["sha"] if kind == "pr" else None,
                        base=item["base"]["sha"] if kind == "pr" else None)
    identity.update(repository=env["REPO"], event=env["EVENT"])
    result = evidence.result()
    if result["status"] == "review":
        return result
    packet = json.dumps(dict(kind=identity["kind"], items=evidence.items), ensure_ascii=True, sort_keys=True)
    require_intake(len(packet) <= INTAKE_LIMITS["agentBytes"])
    binding = json.dumps([identity, evidence.digest.hexdigest(), packet], sort_keys=True, ensure_ascii=True)
    return dict(status="ready", case=hashlib.sha256(binding.encode("ascii")).hexdigest(),
                packet=packet, identity=identity)


def snapshot_or_hold(env):
    try:
        return intake_snapshot(env)
    except IntakeReview as err:
        return dict(status="review", reasons=[str(err)])
    except (SystemExit, Exception):
        return dict(status="review", reasons=["evidence-unavailable"])


def inspect_intake():
    env = os.environ
    try:
        if env["INTAKE_PHASE"] == "collect":
            # Invalidate the prior case before reading the provider. A failed
            # recollection cannot lend authority to an earlier verdict.
            nonce = secrets.token_hex(16)
            intake_write(INTAKE_PACKET, env, dict(status="review", nonce=nonce), replace=True)
            result = snapshot_or_hold(env)
            if result["status"] == "ready":
                intake_write(INTAKE_PACKET, env, dict(status="ready", nonce=nonce,
                             case=result["case"], packet=result["packet"]), replace=True)
                result = {"status": "ready"}
        else:
            result = decide_intake(env)
    except (OSError, ValueError, KeyError, TypeError):
        result = {"status": "review", "reasons": ["handoff-unavailable"]}
    intake_emit(env, result)


def decide_intake(env):
    def hold(reason):
        return dict(status="review", reasons=[reason])

    current_case = snapshot_or_hold(env)
    if current_case["status"] == "review":
        return current_case
    packet = intake_read(INTAKE_PACKET, env)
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
    if intake_read(INTAKE_PACKET, env) != packet:
        return hold("revision-changed")
    # A receipt is single-use, including a hold. Concurrent or replayed
    # validation cannot grant a second result for the same collection.
    intake_write("intake-consumed-" + nonce + ".json", env, dict(case=current_case["case"]))
    if verdict != "clear":
        return hold(category)
    identity = current_case["identity"].copy()
    for key in ("ghsa", "request"):
        identity.pop(key, None)
    return dict(status="clear", reasons=[], assessment="semantic", **identity)
