"""Detached signatures for a short-lived handoff. No service, credential or repository access.

The trusted relay supplies the signing key. Receivers pin its public key and select
the audience independently. Only the outer transport string crosses the trigger.
"""
import base64
import binascii
import json
from pathlib import Path
import subprocess
import tempfile
import time

TTL = 300
LIMIT = 16384


def encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def issue(private_key, audience, payload):
    """Called only after a trusted join. Never expose this function as a signing endpoint."""
    body = encode(dict(schema="fac-receipt-v1", audience=audience, issued=int(time.time()), payload=payload))
    signed = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(private_key)],
                            input=body, capture_output=True, check=True, timeout=10)
    token = ".".join(base64.b64encode(part).decode() for part in (body, signed.stdout))
    if len(token) > LIMIT:
        raise ValueError("Receipt too large")
    return token


def verify(public_key, audience, token):
    """Authenticate bytes before parsing. The payload still needs application-specific validation."""
    if not isinstance(token, str) or not 0 < len(token) <= LIMIT:
        return None
    try:
        body, signature = (base64.b64decode(part, validate=True) for part in token.split("."))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "signature"
            path.write_bytes(signature)
            result = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(public_key),
                                     "-signature", str(path)], input=body, capture_output=True, timeout=10)
        if result.returncode:
            return None
        data = json.loads(body)
        if (not isinstance(data, dict) or set(data) != {"schema", "audience", "issued", "payload"}
                or data["schema"] != "fac-receipt-v1" or encode(data["audience"]) != encode(audience)
                or type(data["issued"]) is not int or not 0 <= int(time.time()) - data["issued"] < TTL
                or not isinstance(data["payload"], dict) or encode(data) != body):
            return None
        return data["payload"]
    except (ValueError, TypeError, binascii.Error, RecursionError, OSError, subprocess.SubprocessError):
        return None
