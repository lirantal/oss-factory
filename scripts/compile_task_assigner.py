"""Inline Task Assigner in the two privileged gates without changing published exports."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
OUT = ROOT / "fac-out/task-assigner"


def candidates():
    policy = json.loads((ROOT / "spec/task-assigner.json").read_text())
    owner = policy.pop("maintainer")
    routes = policy.pop("afterAuthorization")
    parents = {p.stem: json.loads(p.read_text())["orchestration"]["definition"]
               for p in (ADAPTER / "orchestrations").glob("*.json")}
    jobs = {key for key in parents if key.startswith("standalone-")}
    if not isinstance(owner, str) or not owner:
        raise ValueError("Missing maintainer")
    if policy != dict(key="task-assigner", name="Task Assigner", issue="maintainer",
                      pr="opener", fallback="maintainer", mode="add"):
        raise ValueError("Unsupported assignment policy")
    scope = {"issue-to-pr-implementation", "pr-to-ready", "pr-to-merge", "standalone-review"}
    if (set(routes["scope"]) != scope or set(routes["intake"]) != jobs - scope
            or set(parents) != jobs | scope | {"advisory-intake"}):
        raise ValueError("Review assignment coverage")
    for name in jobs:
        operation = name.removeprefix("standalone-")
        if f"operation={operation}, intakeRoute={operation}," not in parents[name]["instructions"]:
            raise ValueError("Check standalone operation for " + name)
    worker = (ADAPTER / "scripts/task_assigner.py").read_text()
    for key, step in [("github-issue-intake", "route"), ("assess-repository-scope", "snapshot")]:
        export = json.loads((ADAPTER / "workflows" / (key + ".json")).read_text())
        steps = export["workflow"]["definition"]["steps"]
        required = {"authorize", "route"} if step == "route" else {"snapshot"}
        for target in required:
            params, = [s["params"] for s in steps if s["id"] == target]
            script = params["script"]
            start = script.index('"""Run only with the target snapshot')
            end = script.index("def authorize(" if step == "route" else "bind()\nauthorize()", start)
            script = script[:start] + worker + "\n" + script[end:]
            prefix = 'assign_task(d["itemType"], snapshot, ' if step == "route" else "assign_task(kind, v, "
            if script.count(prefix) != 1:
                raise ValueError("Unexpected assignment call")
            start = script.index(prefix) + len(prefix)
            end = script.index(", lambda body:", start)
            params["script"] = script[:start] + repr(owner) + script[end:]
        yield key, export


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for key, export in candidates():
        (OUT / (key + ".json")).write_text(json.dumps(export, indent=2) + "\n")
