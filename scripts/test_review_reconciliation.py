"""Replay historical delivery provenance and validate the generated review release."""
import json
import re
import subprocess
import unittest

from compile_review_reconciliation import build_release, REVIEW, VERIFY


class ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workers, cls.parent, cls.versions = build_release()
        for key, worker in cls.workers.items():
            for step in worker["workflow"]["definition"]["steps"]:
                if step["action"] != "script.run":
                    continue
                script = step["params"]["script"]
                subprocess.run(["bash", "-n"], input=script, text=True, check=True)
                for body in re.finditer(r"<<'([A-Z_]+)'\n(.*?)\n\1(?=\n|$)", script, re.S):
                    compile(body[2], key, "exec")
        source = cls.workers[VERIFY]["workflow"]["definition"]["steps"][0]["params"]["script"]
        cls.scope = {}
        exec(source.split("<<'PY'\n", 1)[1].split('\nrepo,number=os.environ', 1)[0], cls.scope)

    def test_approval_bound_to_authorship_and_github_readback(self):
        steps = self.workers[REVIEW]["workflow"]["definition"]["steps"]
        prompt = next(s["instruction"] for s in steps if s["id"] == "submit-review")
        for text in ("For false, explicitly pass event APPROVE", "For true, explicitly pass event COMMENT",
                     "Use the GitHub submission result", "Do not substitute a COMMENT"):
            self.assertIn(text, prompt)

    def test_thread_selection_must_match_the_checkout_proof(self):
        verifier = self.workers["verify-and-merge-pr-to-main"]["workflow"]["definition"]["steps"][0]["params"]["script"]
        namespace = {}
        exec(verifier.split("<<'LINEAGE'\n", 1)[1].split("\ntry:\n    reader = Reader(", 1)[0], namespace)
        head = "a" * 40
        message = {"message": "FAC_ADDRESSED_ROOTS: [7]"}
        fixer = {"runId": "fixer"}
        namespace["output"] = lambda *_: {"head": head, "forkInspection": "[7]"}

        class History:
            def read(self, name, identifier):
                if name == "get_workflow_run":
                    return {"runId": "fixer", "workflowId": namespace["FIX"], "status": "Completed",
                            "version": namespace["MERGE_REVIEW_FIX_VERSION"],
                            "steps": [{"id": "report", "stepId": "report-fix"}]}
                return {"id": "report", "runId": "fixer", "stepId": "report-fix", "action": "agent.run",
                        "status": "Completed", "output": message}

        select = lambda: namespace["review_resolution"](History(), fixer, head)
        self.assertEqual(select(), [7])
        message["message"] = "FAC_ADDRESSED_ROOTS: [9]"
        with self.assertRaises(ValueError):
            select()
        message["message"] = "FAC_ADDRESSED_ROOTS: [7]\nFAC_ADDRESSED_ROOTS: []"
        with self.assertRaises(ValueError):
            select()

    def test_verifies_prior_fork_delivery_and_causal_fixer(self):
        head, old = "a" * 40, "b" * 40
        item, parent = "Github:pr:demo/repo#3", "merge"
        envelope = dict(id="previous", itemKey=item, orchestrationId=parent, status="Completed")
        receipt = dict(stage="verified", dryRun=False, commit=head)
        scope = self.scope

        def step(kind, identifier, caused_by=()):
            return dict(workflowId=scope[kind], id=identifier, runStatus="Completed", causedByStepIds=list(caused_by))

        steps = [step("REVIEW", "review"), step("FIX", "fix", ["review"]), step("FORK", "push", ["fix"])]

        class History:
            def tool(self, name, args):
                assert (name, args["orchestrationId"], args["itemKey"]) == ("list_orchestration_instances", parent, item)
                return {"instances": [envelope]}

            def read(self, name, identifier):
                assert (name, identifier) == ("get_orchestration_instance", "previous")
                return envelope | {"steps": steps}

        def output(reader, row, versions, key):
            if row["id"] == "push":
                self.assertEqual(key, "deliver")
                return receipt
            self.assertEqual((row["id"], key), ("fix", "deliver-fix"))
            if len(steps) == 2:
                return dict(status="pushed", reviewedHead=old, preparedHead=head)
            return dict(status="patch", reviewedHead=old, forkDelivery=dict(reason="fork-permission-denied"))

        namespace = scope["delivery_proof"].__globals__
        prior = namespace["output"]
        try:
            namespace["output"] = output
            check = lambda: scope["delivery_proof"](History(), item, parent, "active", head, old)
            self.assertEqual(check(), "previous")
            receipt["dryRun"] = True
            self.assertIsNone(check())
            receipt["dryRun"] = False
            receipt["commit"] = "c" * 40
            self.assertIsNone(check())
            receipt["commit"] = head
            steps[-1]["causedByStepIds"] = ["other"]
            with self.assertRaises(ValueError):
                check()
            steps.pop()
            self.assertEqual(check(), "previous")
            self.assertIsNone(scope["delivery_proof"](History(), item, parent, "previous", head, old))
        finally:
            namespace["output"] = prior


if __name__ == "__main__":
    unittest.main()
