"""Prepare a signed synthetic review and the isolated, script-only verifier draft."""
from hashlib import sha256
from pathlib import Path
import re

from review_receipt import issue

ADAPTER = Path(__file__).parent
SCRIPTS = ADAPTER.parents[1] / "scripts"


def target(project, producer, attempt, fixer, head):
    if producer == fixer or not all(re.fullmatch("[a-zA-Z0-9-]+", s) for s in (project, producer, attempt, fixer)):
        raise ValueError("Unexpected workflow identities")
    return dict(purpose="calendar-review-v1", project=project, producer=producer, attempt=attempt,
                workflow=fixer, head=head)


def completed(run, workflow, run_id, names):
    steps = [s for s in run["steps"] if s["stepId"] != "_preparation"]
    if (run["workflowId"] != workflow or run["runId"] != run_id or run["status"] != "Completed"
            or run["eventType"] != "manual" or run["version"] != ""
            or [s["stepId"] for s in steps] != names or any(s["status"] != "Completed" for s in steps)
            or len({s["id"] for s in steps}) != len(names)):
        raise ValueError("Unexpected draft run")
    return steps


def read_step(run_id, expected, step, action):
    if (step["runId"] != run_id or step["id"] != expected["id"] or step["stepId"] != expected["stepId"]
            or step["action"] != action or step["status"] != "Completed"):
        raise ValueError("Wrong step")
    return step["output"]


def attest(private, audience, pr, run, step):
    """Authenticated connector observations plus a fixed independent Git reproduction."""
    attempt = audience["attempt"]
    expected, = completed(run, audience["producer"], attempt, ["calendar"])
    message = read_step(attempt, expected, step, "agent.run")["message"]
    if (message.strip().splitlines() != ["week MAJOR", "name NIT"]
            or audience["head"] != pr.original or not pr.check(pr.original, False) or pr.check(pr.original)):
        raise ValueError("Unconfirmed review")
    payload = dict(repository="example/calendar", number=26, head=pr.original,
                   findings={"week": "MAJOR", "name": "NIT"})
    return issue(private, audience, payload).encode().hex()


def scripts(public, audience, policy):
    """Bundle the same tested source in each isolated stage. No network loader or checkout."""
    if (not public.startswith(b"-----BEGIN PUBLIC KEY-----") or b"PRIVATE" in public
            or audience["purpose"] != "calendar-review-v1" or policy["autoFix"]["eligible"] != ["BLOCKER", "MAJOR"]):
        raise ValueError("Canary only")
    modules = [ADAPTER / "review_receipt.py", SCRIPTS / "review_cycle_fixture.py", ADAPTER / "review_cycle_probe.py"]
    # Import only from an isolated copy of checked-in files, never the workspace.
    bundle = "\n".join(f"    (Path(tmp) / {p.name!r}).write_text({p.read_text()!r})" for p in modules)
    return {name: f"""set -eu
python3 -I - <<'PY'
import os, sys, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
{bundle}
    sys.path.insert(0, tmp)
    from review_cycle_probe import stage
    from review_receipt import encode
    key = Path(tmp) / 'relay.pub'
    key.write_bytes({public!r})
    result = stage({name!r}, Path('calendar-canary'), os.environ['AGENT_RUN_ID'], key,
                   {audience!r}, os.getenv('RECEIPT', ''), {policy['autoFix']['eligible']!r})
    Path(os.environ['OC_OUTPUT_FILE']).write_bytes(encode(result))
PY
""" for name in ("plan", "apply", "ci")}
