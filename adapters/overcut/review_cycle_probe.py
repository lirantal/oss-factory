"""Repository-free script stages for the calendar canary. No real PR or writer authority."""
from hashlib import sha256
import os
from pathlib import Path
import sqlite3


def select(public, audience, token, head, eligible):
    from review_receipt import verify
    if not token or len(token) > 32768 or any(c not in "0123456789abcdef" for c in token):
        return None
    try:
        receipt = verify(public, audience, bytes.fromhex(token).decode("ascii"))
    except ValueError:
        return None
    # A synthetic, independently reproduced regression and one optional suggestion.
    if receipt != dict(head=head, repository="example/calendar", number=26,
                       findings={"week": "MAJOR", "name": "NIT"}):
        return None
    return sorted(k for k, level in receipt["findings"].items() if k == "week" and level in eligible)


def stage(name, folder, run_id, public, audience, token, eligible):
    """Only these fixed fixture bytes may be exercised in this throwaway checkout."""
    from review_cycle_fixture import PullRequest
    from review_receipt import encode
    if not run_id or audience["purpose"] != "calendar-review-v1":
        raise ValueError("Missing canary identity")
    run = sha256(run_id.encode()).hexdigest()
    original = audience["head"]
    plan = folder / "plan.json"
    if name == "plan":
        folder.mkdir(mode=0o700)
        pr = PullRequest(folder)
    else:
        pr = PullRequest.open(folder, original)
    if name == "ci":
        new = pr.head()
        if not plan.exists() or new == original or pr.git("rev-parse", new + "^") != original:
            return dict(run=run, green=False)
        return dict(run=run, head=new, green=pr.check(new), oldGreenAccepted=pr.check(original, False))
    selected = select(public, audience, token, original, eligible)
    if (selected != ["week"] or pr.head() != original or not pr.check(original, False)
            or pr.check(original)):
        return dict(run=run, accepted=False)
    batch = dict(run=run, head=original, threads=selected, receipt=sha256(token.encode()).hexdigest())
    if name == "plan":
        plan.write_bytes(encode(batch))
        return dict(batch, accepted=True)
    if name != "apply" or plan.read_bytes() != encode(batch):
        return dict(run=run, accepted=False)
    # The shared run directory is disposable. Cross-run claims belong to the external gate.
    try:
        with sqlite3.connect(folder / "claims.db") as db:
            db.execute("CREATE TABLE IF NOT EXISTS claimed (run TEXT PRIMARY KEY)")
            db.execute("INSERT INTO claimed VALUES (?)", (run,))
    except sqlite3.Error:
        return dict(run=run, accepted=False)
    return dict(batch, accepted=True, newHead=pr.apply())
