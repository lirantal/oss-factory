"""Exercise the exported issue intake script against a hermetic GitHub fixture."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "adapters/overcut/workflows/github-issue-intake.json"
MOCK_CURL = r'''
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

args = sys.argv[1:]
url = urlparse(next(arg for arg in args if arg.startswith("https://")))
assert url.netloc == "api.github.com", url
method = args[args.index("--request") + 1] if "--request" in args else "GET"
case = os.environ["INTAKE_TEST_CASE"]
actor = os.environ["ISSUE_ACTOR"]
repo = "/repos/lirantal/paperlens"
status = 200

if url.path == repo + "/issues/42" and method == "GET":
    response = {
        "number": 42, "state": "open", "user": {"login": actor, "type": "User"},
        "created_at": "2026-12-17T10:00:00Z",
        "html_url": os.environ["ISSUE_URL"],
        "labels": [{"name": "intake-passed"}] if case == "manual_label" else [],
    }
elif url.path == repo + f"/collaborators/{actor}/permission":
    status = 403 if case == "permission_error" else 200
    response = {"user": {"login": actor},
                "permission": "write" if case in {"write", "manual_label", "manual_command", "wrong_signer"} else "read"}
elif url.path == "/search/issues":
    query = next(arg for arg in args if arg.startswith("q="))
    assert f"author:{actor} is:pr is:merged merged:<" in query
    found = ((case == "same_repo_history" and "repo:lirantal/paperlens" in query)
             or (case == "owner_history" and "user:lirantal" in query))
    response = {"incomplete_results": False, "total_count": int(found)}
elif url.path == "/user":
    response = {"login": "wrong-signer" if case == "wrong_signer" else "lirantal", "type": "User"}
elif url.path.startswith(repo + "/labels/") and method == "GET":
    status = 404
    response = {"message": "Label not found"}
elif url.path in {repo + "/labels", repo + "/issues/42/labels"} and method == "POST":
    payload = json.loads(args[args.index("--data") + 1])
    if url.path == repo + "/labels":
        assert payload["color"] in {"1D76DB", "0E8A16", "FBCA04"}
        response, status = payload, 201
        action = ["create", payload["name"]]
    else:
        assert len(payload["labels"]) == 1
        label = payload["labels"][0]
        response = [{"name": label}]
        action = ["apply", label]
    with Path(os.environ["INTAKE_TEST_WRITES"]).open("a", encoding="utf-8") as log:
        print(json.dumps(action), file=log)
else:
    raise RuntimeError((method, url.path))

if "--output" in args:
    Path(args[args.index("--output") + 1]).write_text(json.dumps(response), encoding="utf-8")
    print(status, end="")
elif status >= 400 and "--fail" in args:
    sys.exit(22)
else:
    print(json.dumps(response), end="")
'''

HANDOFF = "issue-to-pr-authorized"
PASS = "intake-passed"
REVIEW = "intake-needs-review"
CASES = {
    "write": ([HANDOFF, PASS], "repository-write-access"),
    "same_repo_history": ([HANDOFF, PASS], "prior-merged-pull-request"),
    "owner_history": ([HANDOFF, PASS], "prior-merged-pull-request-in-owner-repository"),
    "review": ([REVIEW], "insufficient-history"),
    "manual_label": ([HANDOFF], "repository-write-access"),
    "manual_command": ([HANDOFF], "repository-write-access"),
    "denied_command": ([], "insufficient-history"),
    "permission_error": ([], None),
    "wrong_signer": ([], None),
}


def check_script(workflow):
    definition = json.loads(workflow.read_text(encoding="utf-8"))["workflow"]["definition"]
    script = next(step["params"]["script"] for step in definition["steps"]
                  if step["id"] == "check-issue-author")
    assert "--arg label " not in script, "jq label is a reserved word"
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        stub = directory / "curl"
        stub.write_text(f"#!{sys.executable}\n{MOCK_CURL}", encoding="utf-8")
        stub.chmod(0o700)
        for case, (labels, reason) in CASES.items():
            writes = directory / "writes.jsonl"
            output = directory / "result.json"
            writes.unlink(missing_ok=True)
            output.unlink(missing_ok=True)
            issue_url = "https://github.com/lirantal/paperlens/issues/42"
            is_comment = case in {"manual_command", "denied_command"}
            actor = "maintainer" if case != "wrong_signer" else "trusted-contributor"
            env = dict(os.environ, PATH=os.pathsep.join([temporary, os.environ["PATH"]]),
                       INTAKE_TEST_CASE=case, INTAKE_TEST_WRITES=str(writes),
                       ISSUE_URL=issue_url, ISSUE_ACTOR=actor, ISSUE_ACTOR_TYPE="User",
                       ISSUE_LABEL=PASS if case == "manual_label" else "",
                       ISSUE_NUMBER="42", ISSUE_COMMENT_ID="123" if is_comment else "",
                       ISSUE_OBJECT_URL=issue_url + ("#issuecomment-123" if is_comment else ""),
                       ISSUE_REPOSITORY="lirantal/paperlens", GITHUB_TRUSTED_REPOSITORY_OWNER="lirantal",
                       EXTERNAL_CONTRIBUTOR_PASS_ENABLED="false",
                       GITHUB_ISSUE_AUTOMATION_TOKEN="fixture_token", OC_OUTPUT_FILE=str(output))
            result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
            assert (result.returncode == 0) == (reason is not None), (case, result.stderr)
            actual_writes = [json.loads(line) for line in writes.read_text().splitlines()] if writes.exists() else []
            assert actual_writes == [[action, label] for label in labels for action in ("create", "apply")], (
                case, actual_writes
            )
            if reason is not None:
                assert json.loads(output.read_text()) == {
                    "passed": HANDOFF in labels,
                    "label": labels[0] if labels else "",
                    "reason": reason,
                }, case
            print(f"{case}: passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, default=EXPORT, help="workflow export to test")
    check_script(parser.parse_args().workflow)
