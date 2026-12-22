"""Reproduce the isolated session-to-script probe. Synthetic labels confer no fix authority."""
from hashlib import sha256
from pathlib import Path
import re

from review_receipt import encode, issue


def audience(project, producer, run, receiver):
    if producer == receiver or not all((project, producer, run, receiver)):
        raise ValueError("Missing or overlapping canary endpoints")
    return dict(purpose="synthetic-calibration-v1", project=project, workflow=receiver,
                producer=producer, run=run)


def relay(private_key, target, run, step, cases):
    """Require fresh connector reads of the known isolated producer and its completed session."""
    sessions = [s for s in run["steps"] if s["stepId"] != "_preparation"]
    if (target["purpose"] != "synthetic-calibration-v1" or run["workflowId"] != target["producer"]
            or run["runId"] != target["run"] or run["eventType"] != "manual" or run["version"] != ""
            or run["status"] != "Completed" or len(sessions) != 1 or sessions[0]["id"] != step["id"]
            or sessions[0]["status"] != "Completed" or sessions[0]["stepId"] != "delegated"
            or step["runId"] != run["runId"] or step["stepId"] != "delegated"
            or step["action"] != "agent.session" or step["status"] != "Completed"):
        raise ValueError("Unexpected calibration source")
    rows = step["output"]["message"].strip().splitlines()
    labels = [re.fullmatch(r"([A-H]):? (MAJOR|MINOR|BLOCKER|NIT)", row) for row in rows]
    if (len(labels) != 8 or not all(labels)
            or [m.groups() for m in labels] != [(c["case"], c["expected"]) for c in cases]):
        raise ValueError("Unexpected calibration result")
    payload = dict(result=sha256(encode(rows)).hexdigest(),
                   selected=[m[1] for m in labels if m[2] in ("MAJOR", "BLOCKER")])
    # Use an alphanumeric trigger value. Reject transport changes before checking the signature.
    return issue(private_key, target, payload).encode("ascii").hex(), payload


def receiver(public_key, target):
    """Build the manual draft script before sending the token. Input is data in RECEIPT only."""
    if target["purpose"] != "synthetic-calibration-v1":
        raise ValueError("Canary only")
    verifier = Path(__file__).with_name("review_receipt.py").read_text()
    return f"""set -eu
python3 - <<'PY'
{verifier}
import os
with tempfile.TemporaryDirectory() as folder:
    key = Path(folder) / "relay.pub"
    key.write_bytes({public_key!r})
    raw = os.getenv("RECEIPT", "")
    token = None
    if 0 < len(raw) <= LIMIT * 2 and len(raw) % 2 == 0 and all(c in "0123456789abcdef" for c in raw):
        token = bytes.fromhex(raw).decode("ascii", errors="replace")
    payload = verify(key, {target!r}, token)
    result = dict(accepted=payload is not None)
    if payload is not None:
        result.update(selected=payload["selected"], result=payload["result"])
    Path(os.environ["OC_OUTPUT_FILE"]).write_bytes(encode(result))
PY
"""
