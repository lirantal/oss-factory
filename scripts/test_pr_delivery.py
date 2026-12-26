"""Test the candidate authorizer and final verifier without GitHub writes."""
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from compile_review import ROOT
from compile_pr_delivery import candidates
from compile_review_reconciliation import build_release as reconciliation_candidates
from fac_environment import resolve
from pr_delivery_candidate import AUTHORIZE, FINAL, VERIFY, final_merge, render_ci

workflows, _ = candidates()
authorizer = workflows[AUTHORIZE]["workflow"]["definition"]["steps"][0]["params"]["script"]
verifier = workflows[FINAL]["workflow"]["definition"]["steps"][0]["params"]["script"]
verify_ci = workflows[VERIFY]["workflow"]["definition"]["steps"][0]["params"]["script"]
assert final_merge(verifier) == verifier
assert render_ci(verify_ci, ROOT / "adapters/overcut") == verify_ci
spec = json.loads((ROOT / "spec/factory.json").read_text())
spec["merge"].update(json.loads((ROOT / "spec/pr-delivery.json").read_text()))
environment = json.loads((ROOT / "spec/environment.json").read_text())
environment["repositories"]["paperlens"]["baseBranch"] = "master"
assert "lirantal/paperlens" in resolve(spec, environment)["selected"]

# Use the complete scripts with stubbed GitHub requests. The stub only accepts the
# encoded default branch and logs each mutation to a disposable directory.
auth_stub = r'''
github_status() {
  case "$1 $2" in
    "GET $repo_api/collaborators/writer/permission")
      echo '{"user":{"login":"writer"},"permission":"write"}' > "$response" ;;
    "GET $repo_api/pulls/2") printf '%s' "$PULL" > "$response" ;;
    "GET $api_root/user") echo '{"login":"lirantal","type":"User"}' > "$response" ;;
    "GET $repo_api/labels/pr-to-merge"|"GET $repo_api/labels/pr-to-merge-authorized")
      echo '{}' > "$response" ;;
    "POST $repo_api/issues/2/labels")
      printf '%s\n' "$*" >> writes
      echo '[{"name":"pr-to-merge-authorized"}]' > "$response" ;;
    *) return 1 ;;
  esac
  echo 200
}
'''
merge_stub = r'''
sleep() { SECONDS=$((SECONDS+31)); }
mock_intake() { [[ "$INTAKE_EXPECTED_BRANCH" == release/stable ]]; }
github() {
  case "$1 $2" in
    "GET $repo/pulls/2") printf '%s' "$PULL" > "$response" ;;
    "GET $repo")
      branch=release/stable
      if [[ -e metadata-read && "$CASE" == renamed ]]; then branch=another; fi
      touch metadata-read
      jq -nc --arg branch "$branch" '{full_name:"demo/project", default_branch:$branch, private:false, allow_merge_commit:true}' > "$response" ;;
    "GET $repo/rules/branches/release%2Fstable")
      if [[ "$CASE" == required ]]; then
        echo '[{"type":"required_status_checks","parameters":{"required_status_checks":[{"context":"tests"}]}}]' > "$response"
      elif [[ "$CASE" == malformed-rule ]]; then
        echo '[{"type":"required_status_checks","parameters":null}]' > "$response"
      else echo '[]' > "$response"; fi ;;
    "GET $repo/branches/release%2Fstable/protection")
      echo '{"message":"Branch not protected"}' > "$response"
      echo 404
      return ;;
    "GET $repo/issues/2/events?per_page=100&page=1")
      echo '[{"id":1,"event":"labeled","label":{"name":"pr-to-merge-authorized"},"actor":{"login":"lirantal","type":"User"},"created_at":"2026-01-01"}]' > "$response" ;;
    "GET $pull/reviews?per_page=100&page=1")
      review_key=$(printf '%s/%s' "$ORCHESTRATION_INSTANCE_ID" "$head" | sha256sum)
      event=APPROVED
      if [[ "$CASE" == comment-only ]]; then event=COMMENTED; fi
      jq -nc --arg sha "$head" --arg event "$event" --arg marker "<!-- fac-review ${review_key%% *} -->" '[{id:1,user:{login:"overcut-ai[bot]",type:"Bot"},state:$event,commit_id:$sha,submitted_at:"2026-01-02",body:$marker}]' > "$response" ;;
    "GET $repo/pulls/comments/7")
      jq -nc --arg target "$pull" '{id:7,pull_request_url:$target,user:{login:"overcut-ai[bot]",type:"Bot",id:214991067},original_commit_id:("e"*40),body:"[MINOR] Duplicate output"}' > "$response" ;;
    "POST $api/graphql")
      if [[ "${!#}" == *resolveReviewThread* ]]; then
        touch resolved-thread
        echo '{"data":{"resolveReviewThread":{"thread":{"id":"test-thread","isResolved":true}}}}' > "$response"
      else
        threads='[]'
        if [[ "$CASE" == open-thread ]]; then threads='[{"isResolved":false,"isOutdated":false}]'; fi
        if [[ "$CASE" == historical* ]]; then
          count=1; resolved=false
          if [[ "$CASE" == historical-reply ]]; then count=2; fi
          if [[ -e resolved-thread ]]; then resolved=true; fi
          threads=$(jq -nc --argjson count "$count" --argjson resolved "$resolved" '
            [{id:"test-thread",isResolved:$resolved,isOutdated:false,comments:{totalCount:$count,
              nodes:[{url:"https://github.com/demo/project/pull/2#discussion_r7"}]}}]')
        fi
        jq -nc --arg sha "$head" --argjson threads "$threads" '{data:{repository:{pullRequest:{headRefOid:$sha,reviewDecision:"APPROVED",reviewThreads:{nodes:$threads,pageInfo:{hasNextPage:false}}}}}}' > "$response"
      fi ;;
    "GET $repo/commits/$head/check-runs?per_page=100&filter=latest&page=1")
      echo '{"check_runs":[]}' > "$response" ;;
    "GET $repo/commits/$head/status?per_page=100&page=1")
      echo '{"statuses":[]}' > "$response" ;;
    "PUT $pull/merge")
      printf '%s\n' "${!#}" >> writes
      jq -nc '{merged:true,sha:("d"*40)}' > "$response" ;;
    "POST $repo/issues/2/comments")
      printf '%s\n' "${!#}" >> comments
      echo 201
      return ;;
    *) printf 'Unexpected request: %s %s\n' "$1" "$2" >&2; return 1 ;;
  esac
  echo 200
}
'''
mock = r'''
mock_lineage() {
  if [[ "$CASE" == held ]]; then
    echo '{"blocked":"Intake security could not clear the current revision."}'
  elif [[ "$CASE" == historical* ]]; then
    jq -nc '{targetBinding:("f"*64),base:("b"*40),request:"label-1",reviewResolution:[7]}'
  else
    jq -nc '{targetBinding:("f"*64),base:("b"*40),request:"label-1"}'
  fi
}
'''
authorizer = authorizer[:authorizer.index("github_status() {")] + auth_stub + authorizer[
    authorizer.index('status=$(github_status GET "$repo_api/collaborators/'):]

verifier = verifier[:verifier.index("github() {")] + merge_stub + verifier[verifier.index("get() {"):]
verifier = mock + verifier.replace("python3 -I - <<'LINEAGE'", "mock_lineage <<'LINEAGE'")
verifier = verifier.replace("python3 -I - <<'INTAKE'", "mock_intake <<'INTAKE'")
verifier = verifier.replace("deadline=$((SECONDS + 1500))", "deadline=$((SECONDS + 90))")


def run(directory, script, case, branch, *, authorized=False):
    directory.mkdir()
    pr = dict(number=2, state="open", draft=False, title="Fix a test", body="Keep expected output",
              mergeable=True, mergeable_state="clean", html_url="https://github.com/demo/project/pull/2",
              labels=[dict(name="pr-to-merge-authorized")] if authorized else [],
              base=dict(ref=branch, sha="b"*40, repo=dict(full_name="demo/project", default_branch="release/stable")),
              head=dict(ref="topic", sha="a"*40, repo=dict(full_name="demo/project")))
    env = dict(PATH=os.environ["PATH"], REQUEST_REPO="demo/project", REQUEST_ACTOR="writer",
               REQUEST_ACTOR_TYPE="User", REQUEST_PR="2", REQUEST_LABEL="",
               PR_REPO="demo/project", PR_NUMBER="2", GITHUB_ISSUE_AUTOMATION_TOKEN="fixture",
               ORCHESTRATION_INSTANCE_ID="fixture-instance",
               OC_OUTPUT_FILE="output", PULL=json.dumps(pr), CASE=case)
    result = subprocess.run(["bash", "-c", script], env=env, cwd=directory,
                            capture_output=True, text=True, timeout=15)
    output = directory / "output"
    writes = directory / "writes"
    return result, json.loads(output.read_text()) if output.exists() else None, writes


with TemporaryDirectory() as directory:
    root = Path(directory)
    for case, branch in (("allowed", "release/stable"), ("wrong", "main")):
        process, output, writes = run(root / ("auth-" + case), authorizer, case, branch)
        assert writes.exists() == (case == "allowed"), process.stderr
        if case == "allowed":
            assert process.returncode == 0 and output["result"] == "handoff-labeled"
        else:
            assert process.returncode == 1 and output is None
    for case, branch, expected in (
        ("empty", "release/stable", "merged"),
        ("required", "release/stable", "waiting"),
        ("malformed-rule", "release/stable", "blocked"),
        ("renamed", "release/stable", "stale"),
        ("wrong", "main", "blocked"),
    ):
        process, output, writes = run(root / ("merge-" + case), verifier, case, branch, authorized=True)
        assert process.returncode == 0 and output["status"] == expected, (case, output, process.stderr)
        assert writes.exists() == (expected == "merged")
        if expected == "merged":
            payload = json.loads(writes.read_text())
            assert payload["sha"] == "a"*40 and payload["merge_method"] == "merge"
            assert "release/stable" in (writes.parent / "comments").read_text()

workers, _, _ = reconciliation_candidates()
reassessed = workers[FINAL]["workflow"]["definition"]["steps"][0]["params"]["script"]
reassessed = reassessed[:reassessed.index("github() {")] + merge_stub + reassessed[reassessed.index("get() {"):]
reassessed = mock + reassessed.replace("python3 -I - <<'LINEAGE'", "mock_lineage <<'LINEAGE'")
reassessed = reassessed.replace("python3 -I - <<'INTAKE'", "mock_intake <<'INTAKE'")
with TemporaryDirectory() as directory:
    for case, expected in (("held", "blocked"), ("comment-only", "blocked"), ("open-thread", "blocked"), ("historical-reply", "blocked"),
                           ("historical-fix", "merged"), ("assessed", "merged")):
        process, output, writes = run(Path(directory) / case, reassessed, case, "release/stable", authorized=True)
        assert process.returncode == 0 and output["status"] == expected, (output, process.stderr)
        comment = json.loads((writes.parent / "comments").read_text())["body"]
        assert "**PR to Merge · " + expected + "**" in comment
        if case == "held":
            assert "Intake security could not clear the current revision." in comment and not writes.exists()
        elif case == "comment-only":
            assert "approval" in comment and not writes.exists()
        elif case == "open-thread":
            assert "unresolved current review thread" in comment and not writes.exists()
        elif case == "historical-reply":
            assert "could not confirm resolution" in comment and not writes.exists()
            assert not (writes.parent / "resolved-thread").exists()
        else:
            assert "d" * 40 in comment and json.loads(writes.read_text())["sha"] == "a" * 40
            assert (writes.parent / "resolved-thread").exists() == (case == "historical-fix")

print("Verified merge authorization, encoded default branch, empty CI, required checks and stale branch")
