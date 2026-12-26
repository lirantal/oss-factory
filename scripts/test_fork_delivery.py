"""Exercise the isolated delivery script with a local bare remote and a fake API."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from compile_pr_delivery import candidates, release_inputs
from pr_delivery_candidate import MERGE, READY, REPAIR, VERIFY
import base64
step, = candidates()[0]["deliver-fork-fix"]["workflow"]["definition"]["steps"]
_, versions = release_inputs()
assert step["action"] == "script.run"
script = step["params"]["script"]
body = script.split("<<'PY'\n")[1].rsplit("\nPY", 1)[0]
# No network or real credential. Substitute the transport only.
body = body[:body.index("def api(")] + "api = fixture_api\n" + body[body.index("def verify("):]
body = body.replace("remote='https://github.com/'+fork+'.git'", "remote=local_remote")
assert "https://github.com/'+fork" not in body

body = body.replace("reader.start()", "reader.read = fixture_read")
assert "reader.start()" not in body
consumer = dict(id="delivery", workflowId="cmxw6456r00cr13z0jqcaemf6", runId="current", causedByStepIds=["fix"])
parent_step = dict(id="fix", workflowId="cmwi2y5jy018bi4v4f1e275w9", runId="producer",
                   runStatus="Completed", causedByStepIds=["review"])
review = dict(id="review", workflowId="cmwi2gjdg017ri4v4pkkb3lra", runId="reviewed", runStatus="Completed")
instance = dict(id="instance", orchestrationId="cmxre6zbf03946356bd2s9v5a", orchestrationVersionNumber=versions[READY],
                itemKey="Github:pr:lirantal/demo#2", steps=[review, parent_step, consumer])
delivery = dict(id="output", stepId="deliver-fix", runId="producer", action="script.run", status="Completed")
run = dict(runId="producer", workflowId=parent_step["workflowId"], status="Completed", version="10", steps=[delivery])

def git(*args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

with tempfile.TemporaryDirectory() as directory:
    repo = Path(directory)
    git("init", "-q", "-b", "topic")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "core.hooksPath", os.devnull)
    git("config", "commit.gpgsign", "false")
    (repo / "file").write_text("before\n")
    git("add", "file")
    git("commit", "-qm", "base")
    parent = git("rev-parse", "HEAD")
    git("init", "-q", "--bare", "remote.git")
    remote = (repo / "remote.git").as_uri()
    git("push", "-q", remote, "HEAD:refs/heads/topic")
    (repo / "file").write_text("after\n")
    git("add", "file")
    patch = subprocess.check_output(["git", "diff", "--cached"], cwd=repo)
    ticket = dict(base="lirantal/demo", baseId=1, number=2, prId=3, fork="author/demo",
                  forkId=4, branch="topic", head=parent, target="main", reason="fork-permission-denied",
                  digest=hashlib.sha256(patch).hexdigest(), tree=git("write-tree"), patch=base64.b64encode(patch).decode())
    pr = dict(id=3, number=2, labels=[dict(name="pr-to-ready-authorized")], draft=False, state="open", merged=False, maintainer_can_modify=True, issue_url="fixture",
              base=dict(ref="main", repo=dict(private=False, id=1, full_name="lirantal/demo", owner=dict(login="lirantal"), default_branch="main")),
              head=dict(ref="topic", sha=parent, repo=dict(id=4, full_name="author/demo",
                        owner=dict(type="User", login="author"), fork=True, private=False, default_branch="main")))
    api = {"user": {"login": "lirantal"}, "repos/lirantal/demo/pulls/2": pr}

    def attempt(mode, expected, **changes):
        env = dict(PATH=os.environ["PATH"], OC_OUTPUT_FILE=str(repo / "result"),
                   MODE=mode, GITHUB_FORK_PUSH_TOKEN="fixture", OVERCUT_FORK_DELIVERY_TOKEN="fixture",
                   ORCHESTRATION_INSTANCE_ID="instance", AGENT_RUN_ID="current", PR_REPO="lirantal/demo", PR_NUMBER="2")
        data = dict(status="patch", reviewedHead=parent, forkDelivery=ticket | changes)
        reads = {("get_orchestration_instance","instance"): instance, ("get_workflow_run","producer"): run,
                 ("get_run_step","output"): dict(delivery, output=dict(exitCode=0, output=data))}
        reads["get_workflow_run","reviewed"] = dict(workflowId=review["workflowId"],version=str(versions[VERIFY]),
            runId="reviewed",status="Completed",steps=[dict(id="verify-id",stepId="verify")])
        reads["get_run_step","verify-id"] = dict(id="verify-id",runId="reviewed",stepId="verify",
            action="script.run",status="Completed",output=dict(exitCode=0,output=dict(head=parent,status=gate_status)))
        ns = dict(fixture_read=lambda *args: reads[args], local_remote=remote, fixture_api=api.__getitem__)
        saved = os.environ
        try:
            os.environ = env
            try:
                exec(compile(body, "deliver.sh", "exec"), ns)
            except SystemExit:
                assert expected != "verified"
            assert ns["out"]["stage"] == expected
        finally:
            os.environ = saved
        return git("ls-remote", remote, "refs/heads/topic").split()[0]

    gate_status = "green"
    for obj, key, bad in [(instance, "orchestrationId", "review-child"),
                          (instance, "steps", [review, consumer]),
                          (parent_step, "causedByStepIds", ["child-review"]),
                          (instance,"orchestrationVersionNumber",7), (instance,"itemKey","Github:pr:lirantal/demo#3"), (run,"version","9"),
                          (consumer,"causedByStepIds",["fix","review"]), (delivery,"runId","another"),
                          (review,"runStatus","Failed"), (instance,"steps",instance["steps"]+[dict(consumer,runId="replay")])]:
        saved = obj[key]
        obj[key] = bad
        assert attempt("push", "delivery authorization") == parent
        obj[key] = saved
    assert attempt("push", "delivery authorization", reason="timeout") == parent
    assert attempt("dry-run", "verified") == parent
    assert attempt("push", "patch verification", tree="0"*40) == parent
    assert attempt("push", "delivery authorization", digest="0"*64) == parent
    pr["maintainer_can_modify"] = False
    assert attempt("push", "PR and patch provenance") == parent
    pr["maintainer_can_modify"] = True
    # The CI fixer must follow a verified failed gate on the identical head.
    parent_step["workflowId"] = run["workflowId"] = "cmxwxja3y00shqlcyewtim03n"
    run["version"] = str(versions[REPAIR])
    assert attempt("push", "delivery authorization") == parent
    review["workflowId"] = "cmxwxj7ze00sa13z0laruzue1"
    assert attempt("push", "delivery authorization") == parent
    gate_status = "failed"
    assert attempt("dry-run", "verified") == parent
    instance.update(orchestrationId="cmxrpnxk903s454k1tayisjst", orchestrationVersionNumber=versions[MERGE])
    assert attempt("push", "PR and patch provenance") == parent
    pr["labels"] = [dict(name="pr-to-merge-authorized")]
    pr["base"]["ref"] = "release"
    assert attempt("push", "PR and patch provenance", target="release") == parent
    pr["base"]["repo"]["default_branch"] = "master"
    pr["base"]["ref"] = "master"
    head = attempt("push", "verified", target="master")
    assert head != parent
    assert attempt("push", "bare fetch", target="master") == head
