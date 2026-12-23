"""Inline Task Assigner in the two privileged gates without changing published exports."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
OUT = ROOT / "fac-out/task-assigner"


def replace(script, anchor, replacement):
    if script.count(anchor) != 1:
        raise ValueError("Unexpected gate structure: " + anchor)
    return script.replace(anchor, replacement)


def candidates():
    policy = json.loads((ROOT / "spec/task-assigner.json").read_text())
    owner = policy.pop("maintainer")
    routes = policy.pop("afterAuthorization")
    parents = {p.stem: json.loads(p.read_text())["orchestration"]["definition"]
               for p in (ADAPTER / "orchestrations").glob("*.json")}
    jobs = {key for key in parents if key.startswith("standalone-")}
    if owner != json.loads((ROOT / "spec/environment.json").read_text())["repositories"]["paperlens"]["repository"].split("/")[0]:
        raise ValueError("Check maintainer binding")
    if policy != dict(key="task-assigner", name="Task Assigner", issue="maintainer",
                      pr="opener", fallback="maintainer", mode="add"):
        raise ValueError("Unsupported assignment policy")
    scope = {"issue-to-pr-implementation", "pr-to-ready", "pr-to-merge", "standalone-review"}
    if (set(routes["scope"]) != scope or set(routes["intake"]) != jobs - scope
            or set(parents) != jobs | scope):
        raise ValueError("Review assignment coverage")
    for name in jobs:
        operation = name.removeprefix("standalone-")
        if f"operation={operation}, intakeRoute={operation}," not in parents[name]["instructions"]:
            raise ValueError("Check standalone operation for " + name)
    worker = (ADAPTER / "scripts/task_assigner.py").read_text()
    for key, step in [("github-issue-intake", "route"), ("assess-repository-scope", "snapshot")]:
        export = json.loads((ADAPTER / "workflows" / (key + ".json")).read_text())
        params, = [s["params"] for s in export["workflow"]["definition"]["steps"] if s["id"] == step]
        script = params["script"]
        if "def assign_task(" in script:
            if worker not in script or repr(owner) not in script:
                raise ValueError("Published assignment differs from policy")
            yield key, export
            continue
        if step == "snapshot":
            script = replace(script, "bind()\nauthorize()", worker + "\nbind()\nauthorize()")
            script = replace(script, "doc=docs()", f"""assign_task(kind, v, {owner!r}, lambda body: api(path+'/assignees','POST',body))
doc=docs()""")
        else:
            script = replace(script, "def authorize(e, allowed, api, policies=OVERRIDES):",
                             worker + "\ndef authorize(e, allowed, api, policies=OVERRIDES, snapshot=None):")
            script = replace(script, '    result["binding"] = digest(result)',
                             '    if snapshot is not None:\n        snapshot.update(item)\n    result["binding"] = digest(result)')
            script = replace(script, "    decision = authorize(e, allowed, api, policies)",
                             "    decision = authorize(e, allowed, api, policies, snapshot)")
            script = replace(script, "expected, policies=OVERRIDES):", "expected, policies=OVERRIDES, snapshot=None):")
            script = replace(script, "def intake(e, api, prior=None):", "def intake(e, api, prior=None, snapshot=None):")
            script = replace(script, "consume(e,{route},api,*prior)", "consume(e,{route},api,*prior,snapshot=snapshot)")
            script = replace(script, "    d = intake(e, api, (e[\"PRIOR_BINDING\"],e[\"PRIOR_DECISION\"]))",
                             '    snapshot = {}\n    d = intake(e, api, (e["PRIOR_BINDING"],e["PRIOR_DECISION"]), snapshot)')
            script = replace(script, '    return dict(d,dispatch="standalone")', f"""    if d["operation"] != "review":
        path = "repos/" + d["repository"] + "/issues/" + d["number"] + "/assignees"
        assign_task(d["itemType"], snapshot, {owner!r}, lambda body: write(path, body))
    return dict(d,dispatch="standalone")""")
            first, = [s["params"] for s in export["workflow"]["definition"]["steps"] if s["id"] == "authorize"]
            first["script"] = replace(script, "emit(dispatch(os.environ,read_only,github))", "emit(intake(os.environ,read_only))")
        params["script"] = script
        yield key, export


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for key, export in candidates():
        (OUT / (key + ".json")).write_text(json.dumps(export, indent=2) + "\n")
