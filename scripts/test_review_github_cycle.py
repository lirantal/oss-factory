"""Offline replay of the GitHub calendar canary. All IDs and review records are illustrative."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from compile_review import ROOT
from fac_ownership import read
from review_cycle_fixture import FIXED
from review_github_cycle import MAJOR, NIT, batch, repair_script, verified_patch
from review_receipt import issue
from review_worker import build
from test_review_severity import keys


class GitHubCycle(unittest.TestCase):
    def setUp(self):
        self.policy = read(ROOT / "spec/review-severity.json")
        self.graph = build(ROOT)[2]
        self.target = dict(purpose="github-calendar-v1", project="isolated", workflow="fix", attempt="run",
                           repo="example/canary", repoId=7, owner="owner", pr=1, head="a"*40, base="b"*40,
                           ci=8, submission=9, bot="actor")
        bot = {"login": "github-actions", "__typename": "Bot", "id": "actor"}
        self.review = dict(id="review", databaseId=10, commit=dict(oid="a"*40), state="COMMENTED", author=bot)
        self.threads = []
        for line, body, key in [(7, NIT, "advice"), (3, MAJOR, "repair")]:
            row = dict(id="comment-" + key, author=deepcopy(bot), body=body,
                       originalCommit=dict(oid="a"*40), pullRequestReview=dict(id="review"))
            self.threads.append(dict(id=key, line=line, path="calendar_view.py", isResolved=False,
                                     isOutdated=False, comments=dict(totalCount=1, nodes=[row])))
        self.pr = dict(state="OPEN", isDraft=False, author=dict(login="owner"), number=1, headRefName="work/calendar",
                       baseRefName="main", baseRefOid="b"*40, headRefOid="a"*40, changedFiles=1,
                       headRepository=dict(databaseId=7), reviews=dict(totalCount=1, nodes=[self.review]),
                       reviewThreads=dict(totalCount=2, nodes=self.threads))
        self.repo = dict(nameWithOwner="example/canary", databaseId=7, isPrivate=True, isArchived=False, pullRequest=self.pr)
        self.receipt = dict(head="a"*40, review="review", databaseId=10, comments=["comment-repair", "comment-advice"])
        self.ci = dict(id=8, head="a"*40, status="completed", conclusion="success",
                       name="Calendar CI", branch="work/calendar", repoId=7)

    def plan(self):
        return batch(self.policy, self.graph, self.target, self.repo, self.receipt, self.ci)

    def test_historical_evidence_keeps_production_in_shadow(self):
        trial = read(ROOT / "adapters/overcut/review-severity-observation.json")["canary"]["privateGitHub"]
        self.assertEqual(trial["selected"], ["MAJOR"])
        self.assertEqual(trial["applications"], 1)
        self.assertEqual(trial["ciTrigger"], "manual")
        self.assertFalse(trial["productionQualified"])

    def test_live_drift(self):
        self.assertEqual(self.plan()["threads"], ["repair"])
        thread = self.threads[1]
        comment = thread["comments"]["nodes"][0]
        for row, key, bad in [
                (self.repo, "isPrivate", False), (self.pr["headRepository"], "databaseId", 6),
                (self.pr, "headRefOid", "c"*40), (self.pr, "isDraft", True), (self.ci, "head", "b"*40),
                (self.ci, "conclusion", "failure"), (self.review["author"], "id", "other"),
                (self.pr["reviewThreads"], "totalCount", 3), (thread, "isResolved", True),
                (thread, "isOutdated", True), (comment, "body", "[MAJOR] Different"),
                (comment, "id", "unknown"), (comment["pullRequestReview"], "id", "wrong"),
                (self.receipt, "comments", ["comment-advice", "comment-repair"])]:
            with self.subTest(field=key):
                saved, row[key] = row[key], bad
                with self.assertRaises(ValueError):
                    self.plan()
                row[key] = saved

    def test_worker_and_external_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            private, public = keys(Path(tmp))
            plan = self.plan()
            token = issue(private, self.target, plan).encode().hex()
            with self.assertRaises(ValueError):
                repair_script(public.read_bytes() + b"PRIVATE", self.target, plan)
            script = repair_script(public.read_bytes(), self.target, plan)
            output = Path(tmp) / "output"
            for value in (token[:-2], token):
                subprocess.run(["bash", "-c", script], cwd=tmp, check=True,
                               env=dict(PATH=os.environ["PATH"], RECEIPT=value, OC_OUTPUT_FILE=str(output),
                                        AGENT_RUN_ID="receiver"))
                result = read(output)
                self.assertEqual(result["accepted"], value == token)
            self.assertEqual(verified_patch(self.target, "receiver", plan, result), FIXED.encode())
            for change in [dict(file="00"), dict(run=sha256(b"other").hexdigest()),
                           dict(batch=dict(plan, threads=["advice", "repair"]))]:
                with self.assertRaises(ValueError):
                    verified_patch(self.target, "receiver", plan, dict(result, **change))


if __name__ == "__main__":
    unittest.main()
