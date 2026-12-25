"""Exchange bounded intake data through the current orchestration's asset directory."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat

INTAKE_ASSETS = Path("/agent-files/orchestration/assets")
INTAKE_PACKET = "intake-security-packet.json"
INTAKE_MAX_ASSET = 120000


def intake_instance(env):
    instance = env.get("ORCHESTRATION_INSTANCE_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", instance):
        raise ValueError("Missing instance identity")
    return instance


def intake_emit(env, result):
    Path(env["OC_OUTPUT_FILE"]).write_text(json.dumps(result), encoding="utf-8")


def intake_read(name, env):
    fd = os.open(INTAKE_ASSETS / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= INTAKE_MAX_ASSET:
            raise ValueError("Invalid intake asset")
        data = source.read(INTAKE_MAX_ASSET + 1)
    if len(data) > INTAKE_MAX_ASSET:
        raise ValueError("Oversized intake asset")
    value = json.loads(data)
    if value["instance"] != intake_instance(env):
        raise ValueError("Intake asset belongs to a different instance")
    return value


def intake_write(name, env, fields, *, replace=False):
    data = json.dumps(dict(fields, instance=intake_instance(env)), ensure_ascii=True).encode("ascii")
    if len(data) > INTAKE_MAX_ASSET:
        raise ValueError("Oversized intake asset")
    target = INTAKE_ASSETS / name
    temp = INTAKE_ASSETS / (".intake-" + secrets.token_hex(16))
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
        if replace:
            os.replace(temp, target)
        else:
            os.link(temp, target, follow_symlinks=False)
    finally:
        temp.unlink(missing_ok=True)


def intake_token_absent(env):
    # Any appearance of the named vault credential is a wiring error.
    return "GITHUB_INTAKE_SECURITY_READ_TOKEN" not in env


def intake_packet_digest(current):
    return hashlib.sha256(current["packet"].encode("ascii")).hexdigest()


def intake_load(env):
    if not intake_token_absent(env):
        return {"status": "review", "reasons": ["credential-isolation-failed"]}
    try:
        current = intake_read(INTAKE_PACKET, env)
        if current["status"] != "ready":
            raise ValueError("Evidence not ready")
        return dict({key: current[key] for key in ("status", "case", "nonce", "packet")},
                    packetDigest=intake_packet_digest(current))
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "review", "reasons": ["handoff-unavailable"]}


def intake_seal(env):
    if not intake_token_absent(env):
        return {"status": "review", "reasons": ["credential-isolation-failed"]}
    try:
        current = intake_read(INTAKE_PACKET, env)
        case, nonce = current["case"], current["nonce"]
        if (current["status"] != "ready" or env.get("LOADED_CASE") != case
                or env.get("LOADED_NONCE") != nonce or env.get("ASSESS_CASE") != case
                or env.get("LOADED_PACKET_DIGEST") != intake_packet_digest(current)
                or not re.fullmatch("[a-f0-9]{32}", nonce)):
            raise ValueError("Assessment binding mismatch")
        verdict, category = env.get("ASSESS_VERDICT"), env.get("ASSESS_CATEGORY")
        if (verdict, category) not in INTAKE_DECISIONS:
            raise ValueError("Invalid assessment result")
        intake_write("intake-verdict-" + nonce + ".json", env,
                     dict(nonce=nonce, case=case, packetDigest=intake_packet_digest(current),
                          verdict=verdict, category=category))
        return {"status": "sealed"}
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "review", "reasons": ["assessment-unavailable"]}
