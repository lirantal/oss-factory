"""Exercise the exported approval gate with fake transports. No credentials or network."""
import os
import json
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch
from compile_pr_delivery import candidates, release_inputs
from pr_delivery_candidate import FORK, MERGE, READY, REPAIR, SCOPE, VALIDATE, VERIFY

workflows, _ = candidates()
_, versions = release_inputs()

def workflow(name):
    return workflows[name]["workflow"]["definition"]["steps"]

verify, = workflow("verify-ci")
assert verify["action"] == "script.run"
source = verify["params"]["script"].split("<<'PY'\n")[1].rsplit("\nPY", 1)[0]
compile(source, "verify", "exec")
source = source[:source.index("def github(")] + source[source.index("def open_threads("):]
source = source.replace("reader.start()", "reader.read = read")
if "def record_previous_fix(" in source:
    start = source.index("def record_previous_fix(")
    end = source.index('repo,number=os.environ["PR_REPO"]', start)
    source = source[:start] + "def record_previous_fix(*unused): pass\n\n" + source[end:]
reassessment = "def merge_intake(reader, steps, initial):" in source
assert "HTTPSConnection(\"api.github.com\"" not in source and "reader.start()" not in source
sha = "a"*40
repo = "lirantal/demo"
fork = dict(id=2, full_name="author/demo")
gate = "cmxwxj7ze00sa13z0laruzue1"
scope = "cmxu65g5x000l14ky0vywfa4w"
repair = "cmxwxja3y00shqlcyewtim03n"


def test(case, expected, writes=0, *, merge=False):
    scope_step = dict(id="scope", workflowId=scope, runId="before", runStatus="Completed", causedByStepIds=[])
    current = dict(id="current", workflowId=gate, runId="now", causedByStepIds=["scope"])
    steps = [scope_step, current]
    if case in ("after_fix", "review_fix", "old_review_fix", "fork", "fork_dry_run", "retry", "old_retry"):
        steps.insert(1,dict(id="initial",workflowId=gate,runId="first",runStatus="Completed",causedByStepIds=["scope"]))
        steps.insert(2,dict(id="fixed",workflowId=repair,runId="fixed",runStatus="Completed",causedByStepIds=["initial"]))
        if case in ("review_fix", "old_review_fix"):
            steps.insert(2, dict(id="review", workflowId="cmwi2gjdg017ri4v4pkkb3lra", runId="review",
                                 runStatus="Completed", causedByStepIds=["initial"]))
            steps[3].update(workflowId="cmwi2y5jy018bi4v4f1e275w9", causedByStepIds=["review"])
        if case in ("retry", "old_retry"):
            steps.pop(2)
        if case in ("fork", "fork_dry_run"):
            steps.insert(3, dict(id="delivered", workflowId="cmxw6456r00cr13z0jqcaemf6", runId="fork",
                                 runStatus="Completed", causedByStepIds=["fixed"]))
        current["causedByStepIds"]=[steps[-2]["id"]]

    upstream = [
        dict(id="collect", workflowId="cmy3bd5oy002yhx2kqe3fmj8i", runId="collect", runStatus="Completed", causedByStepIds=[]),
        dict(id="assess", workflowId="cmy3ark93003413tigj1doy7b", runId="assess", runStatus="Completed", causedByStepIds=["collect"]),
        dict(id="risk", workflowId="cmy3bd7kn00327czety6ovnim", runId="risk", runStatus="Completed", causedByStepIds=["assess"]),
    ]
    scope_step["causedByStepIds"] = ["risk"]
    steps[:0] = upstream
    instance = dict(id="instance", orchestrationId="cmxre6zbf03946356bd2s9v5a", orchestrationVersionNumber=versions[READY],
                    itemKey="Github:pr:lirantal/demo#2", steps=steps)
    label = "pr-to-merge-authorized" if merge else "pr-to-ready-authorized"
    if merge:
        instance.update(orchestrationId="cmxrpnxk903s454k1tayisjst", orchestrationVersionNumber=versions[MERGE])
    if case == "swapped_version":
        instance["orchestrationVersionNumber"] = versions[READY if merge else MERGE]
    if case == "child_instance":
        instance["orchestrationId"] = "review-child"
    if case == "child_result":
        current["causedByStepIds"] = ["child-fixer"]
    if case=="wrong_parent":
        current["causedByStepIds"]=["other"]
    decision = dict(verdict="in_scope", proceed=case!="no_scope", kind="pr", repository=repo,
                    number="2", revision="fixture-revision", base="master" if merge else ("release" if case=="retarget" else "main"), head="b"*40 if case in ("stale","after_fix","review_fix","old_review_fix","fork","fork_dry_run") else sha)
    if merge and reassessment:
        fields = [repo, "pr", "2", 10, "Fix a bug", "", decision["head"], "c"*40,
                  "lirantal", label, "label-8", "", [("topic", 2), (decision["base"], 1)]]
        decision["revision"] = hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()

    def read(op,key):
        if op=="get_orchestration_instance":
            return instance
        job = next(s for s in steps if s["runId"] == key)
        action, version, data = {
            "risk": ("inspect", str(versions[VALIDATE]), dict(status="clear", assessment="semantic", kind="pr",
                      number="2", head=decision["head"], revision=decision["revision"], base="c"*40,
                      repository=repo, event="label-8")),
            "before": ("decide", ("1" if case == "old_scope" else str(versions[SCOPE])), decision),
            "fixed": ("deliver-fix", {"review_fix": "10", "old_review_fix": "9"}.get(case, str(versions[REPAIR])),
                      dict(status="patch" if case.startswith("fork") else "pushed", preparedHead=sha)),
            "first": ("verify", str(versions[VERIFY] - (case == "old_retry")), dict(status="pending", head=sha)),
            "fork": ("deliver", str(versions[FORK]), dict(stage="verified", dryRun=case=="fork_dry_run", commit=sha)),
        }[key]
        step=dict(id=key,stepId=action,action="script.run",runId=key,status="Completed")
        if op=="get_workflow_run":
            return dict(runId=key,workflowId=job["workflowId"],steps=[step],version=version,status="Completed")
        return dict(step,output=dict(exitCode=0,output=data))
    pr=dict(number=2,id=10,state="open",draft=False,merged=False,changed_files=1,
            base=dict(repo=dict(id=1, full_name=repo, default_branch=decision["base"]),ref=decision["base"],sha="c"*40),head=dict(repo=fork,ref="topic",sha=sha), title="Fix a bug",body="",
            labels=[] if case=="no_label" else [dict(name=label)])
    if case == "other_label":
        pr["labels"] = [dict(name="pr-to-ready-authorized" if merge else "pr-to-merge-authorized")]
    if case == "retarget":
        pr["base"]["ref"] = "release"
    row=dict(id=99,event="pull_request",head_sha=sha,repository=dict(full_name=repo),
             head_repository=fork,head_branch="topic",pull_requests=[],run_attempt=1,status="completed",conclusion="action_required")
    files=[dict(filename="src/main.py",status="modified")]
    if case=="deny":
        files[0]["filename"]=".github/actions/build/action.yml"
    if case=="rename":
        files[0].update(status="renamed",previous_filename=".github/workflows/ci.yml")
    if case=="truncated":
        pr["changed_files"]=2
    if case=="page2":
        files=[dict(filename=str(i),status="added") for i in range(100)]+[dict(filename=".github/x",status="removed")]
        pr["changed_files"]=101
    if case in ("failure","cancelled","success"):
        row["conclusion"]=case
    if case=="pending":
        row.update(status="in_progress",conclusion=None)
    if case=="wrong_fork":
        row["head_repository"]=dict(id=5,full_name="other/demo")
    no_actions = {"empty", "external_green", "external_pending", "external_incomplete", "external_red"}
    posted=[]
    def github(path,post=False):
        if post:
            assert path=="/actions/runs/99/approve"
            posted.append(path)
            row["conclusion"]="success"
            return
        if path=="/pulls/2":
            return pr
        if path == "/issues/2/events?per_page=100":
            return [dict(id=8, event="labeled", created_at="2026-01-01",
                         actor=dict(login="lirantal", type="User"), label=dict(name=label))]
        if path in ("/issues/2/comments?per_page=100", "/pulls/2/comments?per_page=100", "/pulls/2/reviews?per_page=100"):
            return []
        if path == "/pulls/2/files?per_page=100":
            return [dict(file, additions=1, deletions=0, patch="@@ -0,0 +1 @@\n+test") for file in files]
        if path.startswith("/pulls/2/files?"):
            return files[:100] if path.endswith("page=1") else files[100:]
        if path.startswith("/pulls?"):
            return [pr,pr] if case=="ambiguous" else [pr]
        if path.startswith("/actions/runs?"):
            return dict(total_count=0, workflow_runs=[]) if case in no_actions else dict(total_count=1, workflow_runs=[row])
        if "/check-runs?" in path:
            rows = [dict(head_sha=sha, status="completed", conclusion="success")] if case == "external_green" else []
            if case == "external_pending":
                rows = [dict(head_sha=sha, status="in_progress", conclusion=None)]
            if case == "external_incomplete":
                return dict(total_count=1, check_runs=[])
            return dict(total_count=len(rows), check_runs=rows)
        if path.endswith("/status?per_page=100"):
            rows = [dict(state="failure")] if case == "external_red" else []
            return dict(total_count=len(rows), statuses=rows, sha=sha)
        if path=="/actions/runs/99":
            return dict(row,head_sha="d"*40) if case=="race" else row
        if path.startswith("/actions/runs/99/jobs"):
            return dict(jobs=[dict(id=1,name="test",head_sha=sha,conclusion="failure",steps=[])])
        raise AssertionError(path)
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"out"
        env=dict(PR_REPO=repo,PR_NUMBER="2",OC_OUTPUT_FILE=str(out),AGENT_RUN_ID="now",
                 ORCHESTRATION_INSTANCE_ID="instance",OVERCUT_FORK_DELIVERY_TOKEN="fake",GITHUB_CI_AUTOMATION_TOKEN="fixture")
        with patch.dict(os.environ,env,clear=True), patch("time.sleep"), patch("time.monotonic",side_effect=[0,1,999]):
            def threads(owner, name, number, cursor):
                assert (owner, name, number) == ("lirantal", "demo", "2")
                if case == "partial":
                    return {"errors": [{"message": "incomplete"}]}
                entries = [dict(id="old", isResolved=True, isOutdated=False),
                           dict(id="stale", isResolved=False, isOutdated=True)]
                if case == "missing":
                    del entries[0]["isResolved"]
                if cursor:
                    assert cursor == "page2"
                    entries = [dict(id="prior", isResolved=False, isOutdated=False)]
                more = case in ("prior", "moving") and cursor is None
                pull = dict(headRefOid="c"*40 if cursor and case == "moving" else sha,
                            reviewThreads=dict(nodes=entries, pageInfo=dict(hasNextPage=more, endCursor="page2")))
                return dict(data=dict(repository=dict(pullRequest=pull)))
            exec(source,dict(read=read,github=github,read_threads=threads))
        result=json.loads(out.read_text())
        assert result["status"]==expected and len(posted)==writes,(case,result,posted)
        if expected == "green":
            assert result["openReviewThreads"] == (["prior"] if case == "prior" else [])
        if expected == "green":
            assert result["noChecks"] == (case == "empty")
        if case=="failure":
            assert result["failures"][0]["job"]==1
            # The secret-free fixer independently checks the live label, head and failed jobs.
            env = dict(PR_REPO=repo, PR_NUMBER="2", CHECKOUT_HEAD=sha, CI_LABEL=label, OC_OUTPUT_FILE=str(out))
            with patch.dict(os.environ, env, clear=True):
                exec(fixer, dict(github=github))
                assert json.loads(out.read_text())["head"] == sha
                for invalid in ("other", "pr-to-ready-authorized" if merge else "pr-to-merge-authorized"):
                    os.environ["CI_LABEL"] = invalid
                    try:
                        exec(fixer, dict(github=github))
                    except SystemExit:
                        continue
                    raise AssertionError("Wrong authorization accepted")

fix = workflow("fix-ci-failures")
evidence=next(s for s in fix if s["id"]=="ci-evidence")["params"]["script"]
compile(evidence.split("<<'PY'\n")[1].rsplit("\nPY",1)[0],"evidence","exec")
assert "TOKEN" not in json.dumps(fix) and "Authorization" not in evidence
fixer = evidence.split("<<'PY'\n")[1].rsplit("\nPY", 1)[0]
fixer = fixer[:fixer.index("def github(")] + fixer[fixer.index("def pr("):]
assert "HTTPSConnection" not in fixer
assert next(s for s in fix if s["id"]=="ci-evidence")["params"]["env"]["CI_LABEL"] == "{{trigger.trigger.label}}"

for merge in (False, True):
    for case in ("stale", "child_instance", "child_result", "wrong_parent", "swapped_version", "other_label",
                 "no_scope", "no_label", "race", "ambiguous", "cancelled", "wrong_fork"):
        test(case, "blocked", merge=merge)
    for case in ("deny", "rename"):
        test(case, "manual", merge=merge)
    for oversized in ("page2", "truncated", "after_fix", "review_fix", "fork"):
        status = "blocked" if merge and reassessment and oversized in ("after_fix", "review_fix", "fork") else "security-review"
        test(oversized, status, merge=merge)
    test("allow", "green", 1, merge=merge)
    test("prior", "green", 1, merge=merge)
    for incomplete in ("partial", "moving", "missing"):
        test(incomplete, "blocked", 1, merge=merge)
    for case in ("retry",):
        test(case, "green", 1, merge=merge)
    for case in ("old_review_fix", "old_scope", "old_retry", "fork_dry_run"):
        test(case, "blocked", merge=merge)
    test("success", "green", merge=merge)
    test("empty", "green", merge=merge)
    test("external_green", "green", merge=merge)
    test("external_pending", "pending", merge=merge)
    test("external_red", "blocked", merge=merge)
    test("external_incomplete", "blocked", merge=merge)
    test("pending", "pending", merge=merge)
    test("failure", "failed", merge=merge)
test("retarget", "blocked", merge=True)
test("retarget", "green", 1)
print("CI gate, provenance, path denial and repair checks passed")
