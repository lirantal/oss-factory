"""Hosted script replay using a bare, synthetic PR. No GitHub or Overcut client."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from compile_review import ROOT
from fac_ownership import read
from review_cycle import attest, scripts, target
from review_cycle_fixture import PullRequest
from test_review_severity import keys


class Cycle(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.private, self.public = keys(self.root)
        self.pr = PullRequest(self.root)
        self.policy = read(ROOT / "spec/review-severity.json")
        self.audience = target("sandbox", "review", "producer", "fix", self.pr.original)
        self.run = dict(workflowId="review", runId="producer", eventType="manual", version="", status="Completed",
                        steps=[dict(stepId="calendar", id="step", status="Completed")])
        self.step = dict(self.run["steps"][0], runId="producer", action="agent.run",
                         output=dict(message="week MAJOR\nname NIT"))
        self.token = attest(self.private, self.audience, self.pr, self.run, self.step)
        self.script = scripts(self.public.read_bytes(), self.audience, self.policy)

    def execute(self, name, token=None, run="receiver"):
        out = self.root / "output"
        env = dict(PATH=os.environ["PATH"], RECEIPT=self.token if token is None else token,
                   OC_OUTPUT_FILE=str(out), AGENT_RUN_ID=run)
        subprocess.run(["bash", "-c", self.script[name]], cwd=self.root, check=True, env=env)
        return read(out)

    def test_recheck_and_ci(self):
        plan = self.execute("plan")
        self.assertEqual(plan["threads"], ["week"])
        self.assertEqual(plan["run"], sha256(b"receiver").hexdigest())
        self.assertFalse(self.execute("apply", run="substituted")["accepted"])
        self.assertFalse(self.execute("apply", self.token[:-4])["accepted"])
        self.assertFalse(self.execute("ci")["green"])
        result = self.execute("apply")
        self.assertTrue(result["accepted"])
        self.assertFalse(self.execute("apply")["accepted"])
        new = self.pr.apply()
        self.assertEqual(result["newHead"], new)
        self.assertEqual(self.execute("ci"), dict(run=plan["run"], head=new, green=True, oldGreenAccepted=False))

    def test_corrupt_receipt_never_edits(self):
        self.assertFalse(self.execute("plan", self.token[:-2])["accepted"])
        self.assertFalse(self.execute("apply", self.token[:-2])["accepted"])
        self.assertFalse(self.execute("ci")["green"])
        self.assertEqual(PullRequest.open(self.root / "calendar-canary", self.pr.original).head(), self.pr.original)

    def test_attestation(self):
        for step in [dict(self.step, runId="wrong"), dict(self.step, output=dict(message="week MAJOR\nname MAJOR"))]:
            with self.assertRaises(ValueError):
                attest(self.private, self.audience, self.pr, self.run, step)
        self.pr.apply()
        with self.assertRaises(ValueError):
            attest(self.private, self.audience, self.pr, self.run, self.step)


if __name__ == "__main__":
    unittest.main()
