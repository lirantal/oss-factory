"""Compile the RCA workflow draft with Bug Verification's request fallback."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / "adapters/overcut/workflows"
RCA = "auto-root-cause-analysis"
CHECKS = ("baseline", "decide", "confirm")


def candidate():
    draft = json.loads((WORKFLOWS / f"{RCA}.json").read_text())
    verifier = json.loads((WORKFLOWS / "bug-verification.json").read_text())
    baseline = next(step["params"] for step in verifier["workflow"]["definition"]["steps"]
                    if step["id"] == "baseline")
    source = baseline["script"]
    request = source[source.index('actor = env.get("ACTOR"'):source.index('issue = get("/issues/"')]
    # RCA also receives standalone requests. Use the same event checks with its
    # two entry labels and exact command.
    request = request.replace('label == "issue-to-pr-authorized"',
                              'label in ("issue-to-pr-authorized", "needs-rca")')
    request = request.replace("/issue-to-pr", "/bug-rca").replace("Invalid issue-to-PR command",
                                                                  "Invalid RCA command")
    steps = {step["id"]: step["params"] for step in draft["workflow"]["definition"]["steps"]}
    for name in CHECKS:
        params = steps[name]
        params["env"].update({key: baseline["env"][key] for key in ("LABEL", "COMMENT")})
        script = params["script"]
        start = script.index("require(re.fullmatch", script.index('repo, number = env["REPO"]'))
        end = script.index('issue = get("/issues/"', start)
        guard = 'require(re.fullmatch("[1-9][0-9]{0,9}", number), "Invalid issue number")\n' + request
        if name == "confirm":
            guard += 'require(event == env["REQUEST_EVENT"], "RCA request changed")\n'
        script = script[:start] + guard + script[end:]
        script = script.replace("def require(ok):", 'def require(ok, reason="Invalid or stale verification evidence"):')
        script = script.replace('raise SystemExit("Invalid or stale verification evidence. Stop for review.")',
                                'raise SystemExit(reason + ". Stop for review.")')
        if name == "confirm":
            params["env"]["REQUEST_EVENT"] = "{{outputs.decide.output.requestEvent}}"
            # Confirmation uses the decision's case in the verified comment
            # marker. A new case computed after closure cannot match that case.
            start = script.index("identity = ") if "identity = " in script else -1
            if start >= 0:
                script = script[:start] + script[script.index('require(env["ROUTE"]', start):]
        else:
            script = script.replace('env["EVENT"], env["ACTOR"], branch, sha', "event, actor, branch, sha")
        if name == "decide" and "requestEvent=event," not in script:
            script = script.replace('route="close", proceed=False, evidence=evidence,',
                                    'route="close", proceed=False, evidence=evidence, requestEvent=event,')
        params["script"] = script
    return draft


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / f"fac-out/rca/{RCA}.json")
    output = parser.parse_args().output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(candidate(), indent=2, ensure_ascii=False) + "\n")
