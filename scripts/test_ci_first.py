"""Exercise the exported approval gate with fake transports. No credentials or network."""
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from regression_support import workflow

verify, = workflow("verify-ci")
assert verify["action"] == "script.run"
source = verify["params"]["script"].split("<<'PY'\n")[1].rsplit("\nPY", 1)[0]
compile(source, "verify", "exec")
source = source[:source.index("def github(")] + source[source.index("def pr("):]
source = source.replace("reader.start()", "reader.read = read")
assert "HTTPSConnection(\"api.github.com\"" not in source and "reader.start()" not in source
sha = "a"*40
repo = "lirantal/demo"
fork = dict(id=2, full_name="author/demo")
gate = "cmxwxj7ze00sa13z0laruzue1"
scope = "cmxu65g5x000l14ky0vywfa4w"
repair = "cmxwxja3y00shqlcyewtim03n"


def test(case, expected, writes=0):
    scope_step = dict(id="scope", workflowId=scope, runId="before", runStatus="Completed", causedByStepIds=[])
    current = dict(id="current", workflowId=gate, runId="now", causedByStepIds=["scope"])
    steps = [scope_step, current]
    if case == "after_fix":
        steps.insert(1,dict(id="initial",workflowId=gate,runId="first",runStatus="Completed",causedByStepIds=["scope"]))
        steps.insert(2,dict(id="fixed",workflowId=repair,runId="fixed",runStatus="Completed",causedByStepIds=["initial"]))
        current["causedByStepIds"]=["fixed"]
    instance = dict(id="instance", orchestrationId="cmxre6zbf03946356bd2s9v5a", orchestrationVersionNumber=9,
                    itemKey="Github:pr:lirantal/demo#2", steps=steps)
    if case == "child_instance":
        instance["orchestrationId"] = "review-child"
    if case == "child_result":
        current["causedByStepIds"] = ["child-fixer"]
    if case=="wrong_parent":
        current["causedByStepIds"]=["other"]
    decision = dict(verdict="in_scope", proceed=case!="no_scope", kind="pr", repository=repo,
                    number="2", head="b"*40 if case in ("stale","after_fix") else sha)
    def read(op,key):
        if op=="get_orchestration_instance":
            return instance
        fix = key=="fixed"
        step=dict(id=key,stepId="deliver-fix" if fix else "decide",action="script.run",runId=key,status="Completed")
        if op=="get_workflow_run":
            return dict(runId=key,workflowId=repair if fix else scope,steps=[step],version="1" if fix else "4",status="Completed")
        data=dict(status="pushed",preparedHead=sha) if fix else decision
        return dict(step,output=dict(exitCode=0,output=data))
    pr=dict(number=2,id=10,state="open",draft=False,merged=False,changed_files=1,
            base=dict(repo=dict(full_name=repo),ref="main",sha="c"*40),head=dict(repo=fork,ref="topic",sha=sha),
            labels=[] if case=="no_label" else [dict(name="pr-to-ready-authorized")])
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
    posted=[]
    def github(path,post=False):
        if post:
            assert path=="/actions/runs/99/approve"
            posted.append(path)
            row["conclusion"]="success"
            return
        if path=="/pulls/2":
            return pr
        if path.startswith("/pulls/2/files?"):
            return files[:100] if path.endswith("page=1") else files[100:]
        if path.startswith("/pulls?"):
            return [pr,pr] if case=="ambiguous" else [pr]
        if path.startswith("/actions/runs?"):
            return dict(total_count=1,workflow_runs=[row])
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
            exec(source,dict(read=read,github=github))
        result=json.loads(out.read_text())
        assert result["status"]==expected and len(posted)==writes,(case,result,posted)
        if case=="failure":
            assert result["failures"][0]["job"]==1

for case in ("stale","child_instance","child_result","wrong_parent","no_scope","no_label","truncated","race","ambiguous","cancelled","wrong_fork"):
    test(case,"blocked")
for case in ("deny","rename","page2"):
    test(case,"manual")
test("allow","green",1)
test("after_fix","green",1)
test("success","green")
test("pending","pending")
test("failure","failed")
fix = workflow("fix-ci-failures")
evidence=next(s for s in fix if s["id"]=="ci-evidence")["params"]["script"]
compile(evidence.split("<<'PY'\n")[1].rsplit("\nPY",1)[0],"evidence","exec")
assert "TOKEN" not in json.dumps(fix) and "Authorization" not in evidence
print("CI gate, provenance, path denial and repair checks passed")
