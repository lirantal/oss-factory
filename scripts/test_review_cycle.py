"""Hosted script replay using a bare, synthetic PR. No GitHub or Overcut client."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from compile_review import ROOT
from fac_ownership import read
from rehearse_review_cycle import rehearse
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

    def test_protected_replay_and_readiness(self):
        names = ["plan", "apply", "ci"]
        steps = [dict(id=name, stepId=name, action="script.run", runId="receiver", status="Completed",
                      output=dict(exitCode=0, output=self.execute(name))) for name in names]
        run = dict(self.run, workflowId="fix", runId="receiver", steps=deepcopy(steps))
        token_hash = sha256(self.token.encode()).hexdigest()

        followup = dict(self.step, id="followup", runId="second-review", stepId="recheck",
                        output=dict(message="week CLEAR\nname NIT"))
        second = dict(self.run, workflowId="followup", runId="second-review", steps=[followup])
        recheck = ("followup", "second-review", steps[2]["output"]["output"]["head"], second, followup)

        def check(pr, workflow, results):
            return rehearse(pr, self.root / "ledger.db", self.private, self.public, self.audience,
                            workflow["runId"], token_hash, workflow, results, self.run, self.step, recheck)

        for i, field, value in [(0, "receipt", "different"), (1, "threads", ["week", "name"]),
                                (1, "newHead", self.pr.original), (2, "head", self.pr.original),
                                (2, "green", 1), (2, "oldGreenAccepted", True)]:
            damaged = deepcopy(steps)
            damaged[i]["output"]["output"][field] = value
            with self.assertRaises(ValueError):
                check(self.pr, run, damaged)
            self.assertEqual(self.pr.head(), self.pr.original)
        result = check(self.pr, run, steps)
        trial = read(ROOT / "adapters/overcut/review-severity-observation.json")["canary"]["calendarCycle"]
        self.assertEqual(trial["initialHead"], result["original"])
        self.assertEqual(trial["fixedHead"], result["fixed"])
        self.assertEqual(trial["selected"], steps[1]["output"]["output"]["threads"])
        self.assertEqual(trial["collector"], "assisted")
        self.assertEqual(trial["postingEvidence"], "synthetic")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["next"], "check-ready-evidence")
        self.assertTrue(self.pr.check(result["fixed"]))
        # Simulate a restarted dispatcher, even with another receiver ID and a fresh checkout.
        for receiver in ("receiver", "second"):
            with tempfile.TemporaryDirectory() as folder:
                retry = PullRequest(folder)
                for row in steps:
                    row["runId"] = receiver
                    row["output"]["output"]["run"] = sha256(receiver.encode()).hexdigest()
                with self.assertRaisesRegex(ValueError, "claimed"):
                    check(retry, dict(run, runId=receiver), steps)
                self.assertEqual(retry.head(), retry.original)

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
