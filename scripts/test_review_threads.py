"""Replay #67 and the merge verifier's actual reporting boundary without GitHub."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from compile_review import ROOT, ADAPTER, inputs
from review_threads import compose
from review_severity_pins import VERIFY, FORK, FIX, READY, MERGE, qualify

index = inputs()[2]
versions = qualify(ROOT, index)["versions"]
docs = compose(ROOT, {key: versions[key] for key in (READY, MERGE, VERIFY, FORK, FIX)})
for key, doc in docs.items():
    assert doc == json.loads((ADAPTER / index["orchestrations" if key in (READY, MERGE)
                                               else "workflows"][key]["file"]).read_text()), key
for key in (READY, MERGE):
    text = docs[key]["orchestration"]["definition"]["instructions"]
    for clause in ("openReviewThreads", "APPROVE with findings: []", "deduplicate", "even on an empty approval",
                   "MINOR and NIT", "Never repeat a fix", "Report blocked", "Never start a sixth"):
        assert clause in text, (key, clause)
report = docs[FIX]["workflow"]["definition"]["steps"][-1]["instruction"]
assert "Never resolve human discussions" in report and "Only after status pushed" in report
assert "forkInspection" not in report

# Only the shadow candidate may inspect already-delivered fork changes.
next_versions = {k: versions[k] + int(k in (FIX, VERIFY, FORK)) for k in (READY, MERGE, VERIFY, FORK, FIX)}
proposal = compose(ROOT, next_versions, fork_inspection=True)
assert {key for key in docs if docs[key] != proposal[key]} == {FIX, VERIFY, FORK}
steps = {s["id"]: s for s in proposal[FIX]["workflow"]["definition"]["steps"]}
assert steps["checkout-pr-head"]["params"]["env"]["REVIEW_LABEL"] == "{{trigger.trigger.label}}"
assert "forkInspection" in steps["checkout-pr-head"]["params"]["script"]
report = steps["report-fix"]["instruction"]
assert "Never resolve human discussions" in report and "For status pushed" in report
assert "For status no-changes only" in report and "output.forkInspection" in report
assert "fresh factory approval and green CI" in report and "with no replies" in report

script = docs["verify-and-merge-pr-to-main"]["workflow"]["definition"]["steps"][0]["params"]["script"]
prefix = script[:script.index('[[ "$PR_REPO"')]
check = script[script.index('review_clear()'):script.index('requirements()')]
assert "curl " not in prefix + check
with tempfile.TemporaryDirectory() as tmp:
    for case in ("active", "resolved", "outdated", "malformed", "rejected", "waiting", "stale", "unauthorized", "comment-error"):
        node = dict(isOutdated=case == "outdated", isResolved=case == "resolved")
        if case == "malformed":
            del node["isResolved"]
        graph = dict(headRefOid="a"*40, reviewDecision="APPROVED",
                     reviewThreads=dict(nodes=[node], pageInfo=dict(hasNextPage=False)))
        path = Path(tmp)
        (path/"page").write_text(json.dumps(dict(data=dict(repository=dict(pullRequest=graph)))))
        (path/"posted").write_text("")
        subprocess.run(["bash", "-c", prefix + check + r'''
head=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
authorized=verified
api=https://api.github.com
repo=$api/repos/sample/project
PR_NUMBER=67
owner=sample
name=project
response=page
OC_OUTPUT_FILE=output
github() {
  [[ "$1" == POST ]] || return 1
  if [[ "$2" == "$api/graphql" ]]; then echo 200; return; fi
  [[ "$2" == "$repo/issues/67/comments" ]] || return 1
  echo "${!#}" >> posted
  if [[ "$case" == comment-error ]]; then echo 403; else echo 201; fi
}
case "$case" in
  unauthorized) authorized=''; finish blocked 'No authorization.' ;;
  rejected) finish blocked 'GitHub rejected the merge (HTTP 409). UNTRUSTED' ;;
  waiting|stale) finish "$case" 'Recheck.' ;;
esac
review_reason='Review evidence unavailable.'
review_clear || finish blocked "$review_reason"
finish merged 'Confirmed.' bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
'''], cwd=tmp, env={"PATH": os.environ["PATH"], "case": case}, check=True, capture_output=True)
        output = json.loads((path/"output").read_text())
        expected = ("merged" if case in ("resolved", "outdated") else
                    case if case in ("waiting", "stale") else "blocked")
        assert output["status"] == expected
        body = (path/"posted").read_text()
        if case == "unauthorized":
            assert not body
            continue
        message = json.loads(body)["body"]
        assert expected in message and "a"*40 in message and "UNTRUSTED" not in message
        assert ("b"*40 in message) == (expected == "merged")
        assert ("unresolved current" in message) == (case in ("active", "comment-error"))
print("Verified shared prior-thread routing, review gate and authorized outcome comments")
