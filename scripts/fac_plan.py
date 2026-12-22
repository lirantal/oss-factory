"""Pure read-only planning primitives. Plans describe review work, never vendor calls."""
import hashlib
import json
from datetime import datetime, timedelta, timezone


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def classify(baseline, desired, observed, *, supported=True, owned=True):
    """Arguments are complete payload fingerprints. Missing means unknown, never delete."""
    if not owned or baseline is None:
        return "unmanaged"
    if not supported:
        return "unsupported"
    if observed is None or desired is None:
        return "unknown"
    if baseline == desired:
        return "unchanged" if baseline == observed else "drift"
    if observed == baseline:
        return "intended"
    return "converged-externally" if desired == observed else "conflict"


def closure(roots, edges):
    """Transitive impact, including cycles. This is not a deployment ordering."""
    seen = set()
    pending = list(roots)
    while pending:
        key = pending.pop()
        if key not in seen:
            seen.add(key)
            pending.extend(edges.get(key, ()))
    return sorted(seen)


def instant(value):
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.utcoffset() != timedelta(0):
        raise ValueError("UTC timestamp required")
    return date


def package(content, now, observed_at=None):
    # Local freshness budget. No runnable commands or approval is embedded here.
    expiry = now + timedelta(hours=1)
    if observed_at and content["evidence"] in ("capture", "operator-receipt"):
        expiry = min(expiry, instant(observed_at) + timedelta(hours=1))
    envelope = dict(formatVersion=1, createdAt=now.isoformat(), expiresAt=expiry.isoformat(),
                    observedAt=observed_at, content=content, fingerprint=digest(content))
    return {**envelope, "artifactDigest": digest(envelope)}


def verify(artifact, content, observed_at, now):
    issued = instant(artifact["createdAt"])
    if not issued <= now < instant(artifact["expiresAt"]):
        raise ValueError("Expired or future plan")
    if digest(artifact) != digest(package(content, issued, observed_at)):
        raise ValueError("Plan or inputs changed")


def timestamp():
    return datetime.now(timezone.utc).replace(microsecond=0)
