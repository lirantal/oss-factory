"""Render Overcut definitions for isolated advisory pilot runs."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENT = "github_advisory_reported_v1"


def worker(name, script, env, triggers):
    return dict(name=name, triggers=triggers, steps=[dict(id="advisory", action="script.run",
                name=name, params=dict(script="set -eu\npython3 - <<'PYTHON'\n" + script + "\nPYTHON",
                                       env=env, timeoutSeconds=120))], flow=[{"from": "", "to": "advisory"}])


def entry(mode, repo="", rid="", owner="", since=""):
    names = {"fixture": "Advisory Intake · Synthetic Test", "reported": "Advisory Intake · Private Report",
             "scheduled": "Advisory Intake · Command Reader"}
    env = dict(MODE=mode, TARGET=repo, TARGET_ID=str(rid), OWNER_ID=str(owner), SINCE=since)
    if mode == "scheduled":
        trigger = dict(event="scheduled", schedule=dict(cronExpression="*/15 * * * *",
                       scheduleContextSettings={"type": "Single"}))
    else:
        fields = {"REPO": "repository.full_name", "RID": "repository.id", "ACTION": "action",
                  "GHSA": "repository_advisory.ghsa_id"}
        env.update({key: "{{trigger.payload." + field + "}}" for key, field in fields.items()})
        filters = {"action": "reported", "repository.full_name": repo}
        if mode == "fixture":
            filters["fac_test"] = "fixture-v1"
            env["TEST"] = "{{trigger.payload.fac_test}}"
        trigger = dict(event="custom_event", customEvent={"name": EVENT},
                       conditions=dict(combinator="and", rules=[
                           dict(field="payload." + field, operator="equals", value=value)
                           for field, value in filters.items()]))
    script = (HERE / "advisory_runtime.py").read_text()
    if mode == "fixture":
        import json
        root = HERE.parents[1]
        plan = json.loads((root / "spec/advisory-intake.json").read_text())
        engine = (root / "scripts/fac_events.py").read_text()
        fixture = (HERE / "advisory_fixture.py").read_text()
        script = engine + "\n" + fixture + "\nPLAN = " + repr(plan) + "\n" + script.replace(
            'return {"result": "synthetic", "writes": 0}', 'return exercise(advance, PLAN, intake, FAKE, env["TARGET"], env["TARGET_ID"])')
    return worker(names[mode], script, env, [trigger])
