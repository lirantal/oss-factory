"""Exercise the compiled Merge verifier against trusted and stale delivery histories."""
import copy
import os
import re
import subprocess
import unittest
from unittest.mock import patch

from compile_pr_merge_intake import ADAPTER, ROOT, candidates, read
from pr_delivery_candidate import FINAL, SCOPE, VERIFY, release_baseline

HEAD = "a" * 40
FIXED = "b" * 40
BASE = "c" * 40
REPO = "lirantal/demo"
REQUEST = "label-19"


class MergeIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workers, cls.parent, cls.versions = candidates()
        cls.scope_version = str(release_baseline(ROOT, read(ADAPTER / "index.json"))[SCOPE])
        # A published v6 snapshot can render its credentialed reporter repair separately.
        final = cls.workers[FINAL]["workflow"]["definition"]["steps"][0]["params"]["script"]
        if "PROJECT = " not in final:
            cls.workers, cls.parent, cls.versions = candidates({FINAL: cls.versions[FINAL] + 1})
        cls.scripts = {key: item["workflow"]["definition"]["steps"][0]["params"]["script"]
                       for key, item in cls.workers.items()}
        for key, script in cls.scripts.items():
            subprocess.run(["bash", "-n"], input=script, text=True, check=True)
            for match in re.finditer(r"<<'([A-Z]+)'\n(.*?)\n\1(?=\n|$)", script, re.S):
                compile(match[2], key, "exec")
        ci = cls.scripts[VERIFY].split("<<'PY'\n", 1)[1].split('\nrepo,number=os.environ', 1)[0]
        cls.ci = dict(repo=REPO, number="27")
        exec(ci, cls.ci)
        final = cls.scripts[FINAL].split("<<'LINEAGE'\n", 1)[1].split("\ntry:\n", 1)[0]
        cls.final = {}
        exec(final, cls.final)

    def setUp(self):
        self.steps = []
        self.results = {}
        self.names = {key: self.ci[key] for key in ("SCOPE", "VERIFY", "REVIEW", "FIX", "REPAIR", "FORK", "FINAL")}
        collect, assess, validator = self.ci["MERGE_INTAKE_WORKFLOWS"]
        self.names.update(collect=collect, assess=assess, validator=validator)
        self.assessed = dict(status="clear", assessment="semantic", kind="pr", repository=REPO,
                             number=27, head=HEAD, revision="initial", base=BASE,
                             event="entry")
        for role in ("collect", "assess"):
            self.add(role)
        self.add("validator", "inspect", self.ci["MERGE_VALIDATOR_VERSION"], self.assessed)
        self.add("SCOPE", "decide", self.scope_version, dict(verdict="in_scope", proceed=True, kind="pr",
                 number=27, repository=REPO, revision="initial", head=HEAD, base="master"))

    def add(self, role, key=None, version=None, result=None, run_status="Completed"):
        run = role + "-" + str(len(self.steps))
        step = dict(id=run, runId=run, workflowId=self.names[role], runStatus=run_status,
                    causedByStepIds=[self.steps[-1]["id"]] if self.steps else [])
        self.steps.append(step)
        self.results[run] = key, version, result
        return step

    def read(self, operation, identifier):
        if operation == "get_orchestration_instance":
            return dict(id="instance", orchestrationId=self.ci["MERGE_PARENT"],
                        orchestrationVersionNumber=self.versions["pr-to-merge"],
                        itemKey=f"Github:pr:{REPO}#27", steps=self.steps)
        step = next(s for s in self.steps if s["id"] == identifier)
        key, version, result = self.results[identifier]
        if operation == "get_workflow_run":
            return dict(workflowId=step["workflowId"], runId=identifier, status=step["runStatus"],
                        version=version, steps=[dict(stepId=key, id=identifier)])
        return dict(id=identifier, runId=identifier, stepId=key, action="script.run",
                    status="Completed", output=dict(exitCode=0, output=result))

    def delivery(self, *, fork=False, ci_failure=False, dry=False):
        prior = dict(head=HEAD, status="failed", failures=[{"job": 7}]) if ci_failure else dict(head=HEAD, status="green")
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], prior)
        if not ci_failure:
            self.add("REVIEW")
        role = "REPAIR" if ci_failure else "FIX"
        proof = dict(status="patch" if fork else "pushed", reviewedHead=HEAD, preparedHead=FIXED)
        if fork:
            proof["forkDelivery"] = {"reason": "fork-permission-denied"}
        version = self.ci["MERGE_CI_FIX_VERSION" if ci_failure else "MERGE_REVIEW_FIX_VERSION"]
        self.add(role, "deliver-fix", version, proof)
        if fork:
            self.add("FORK", "deliver", self.ci["MERGE_FORK_VERSION"],
                     dict(stage="verified", dryRun=dry, commit=FIXED))

    def reassess(self, **updates):
        self.add("collect")
        self.add("assess")
        receipt = self.assessed | dict(head=FIXED, revision="refreshed") | updates
        self.add("validator", "inspect", self.ci["MERGE_VALIDATOR_VERSION"], receipt)

    def ci_authorize(self):
        current = self.add("VERIFY", run_status="Running")
        with patch.dict(os.environ, {"AGENT_RUN_ID": current["runId"], "ORCHESTRATION_INSTANCE_ID": "instance"}):
            return self.ci["authorize"](self)

    def outcome(self, head):
        current = self.add("FINAL", run_status="Running")
        with patch.dict(os.environ, dict(AGENT_RUN_ID=current["runId"], ORCHESTRATION_INSTANCE_ID="instance",
                                         PR_REPO=REPO, PR_NUMBER="27", INTAKE_EXPECTED_HEAD=head)):
            return self.final["merge_outcome"](self)

    def test_first_head(self):
        self.assertEqual(self.ci_authorize()[1], HEAD)

    def test_review_fix_reassessed_then_ci(self):
        self.delivery()
        self.reassess()
        self.assertEqual(self.ci_authorize()[1], FIXED)

    def test_ci_failure_delivered_to_fork_then_reassessed(self):
        self.delivery(fork=True, ci_failure=True)
        self.reassess()
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], dict(status="pending", head=FIXED))
        self.assertEqual(self.ci_authorize()[1], FIXED)

    def test_dry_run_is_not_delivery(self):
        self.delivery(fork=True, dry=True)
        self.reassess()
        with self.assertRaises(ValueError):
            self.ci_authorize()

    def test_delivery_without_reassessment_holds(self):
        self.delivery(fork=True)
        with self.assertRaisesRegex(self.ci["IntakeReview"], "delivery-intake-required"):
            self.ci_authorize()

    def test_wrong_head_cannot_use_clear_receipt(self):
        self.delivery()
        self.reassess(head="e" * 40)
        with self.assertRaisesRegex(self.ci["IntakeReview"], "delivery-intake-mismatch"):
            self.ci_authorize()

    def test_other_base_or_entry_invalidates_reassessment(self):
        for field, value in (("base", "e" * 40), ("event", "new-entry")):
            with self.subTest(field=field):
                steps, results = self.steps[:], copy.deepcopy(self.results)
                self.delivery()
                self.reassess(**{field: value})
                with self.assertRaisesRegex(self.ci["IntakeReview"], "delivery-intake-mismatch"):
                    self.ci_authorize()
                self.steps, self.results = steps, results

    def test_hold_cannot_supply_green_ci_receipt(self):
        self.delivery()
        self.reassess(status="review")
        with self.assertRaisesRegex(self.ci["IntakeReview"], "delivery-intake-mismatch"):
            self.ci_authorize()

    def test_changed_metadata_changes_binding(self):
        pr = dict(id=4, number=27, title="title", body="body",
                  base=dict(sha=BASE, ref="master", repo=dict(id=1)),
                  head=dict(sha=HEAD, ref="feature", repo=dict(id=2)))
        bind = self.ci["merge_target_binding"]
        original = bind(pr)
        pr["head"]["sha"] = FIXED
        self.assertEqual(bind(pr), original)
        pr["body"] = "new description"
        self.assertNotEqual(bind(pr), original)

    def test_receipt_binds_exact_metadata_and_label_event(self):
        import hashlib
        import json

        pr = dict(id=4, number=27, title="title", body="body",
                  base=dict(sha=BASE, ref="master", repo=dict(id=1)),
                  head=dict(sha=FIXED, ref="feature", repo=dict(id=2)))
        matches = self.ci["merge_revision_matches"]
        for provider_event, receipt_event in (("delivery-id", "delivery-id"), ("", REQUEST)):
            fields = [REPO, "pr", "27", 4, "title", "body", HEAD, BASE, "lirantal",
                      "pr-to-merge-authorized", REQUEST, provider_event, [("feature", 2), ("master", 1)]]
            proof = dict(head=HEAD, event=receipt_event,
                         revision=hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest())
            self.assertTrue(matches(pr, proof, REPO, "27", REQUEST))
            self.assertFalse(matches(pr, proof, REPO, "27", "label-20"))
            self.assertFalse(matches(pr | {"body": "edited"}, proof, REPO, "27", REQUEST))

    def test_blocked_ci_reports_without_merge_authority(self):
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], dict(status="manual", head=HEAD))
        self.assertIn("maintainer", self.outcome(HEAD)["blocked"])

    def test_intake_failure_can_report_without_merge_authority(self):
        self.delivery(fork=True)
        self.add("collect", run_status="Failed")
        self.assertIn("Intake security", self.outcome(FIXED)["blocked"])

    def test_final_reader_binds_the_project(self):
        reader = self.final["Reader"]("fixture")
        with patch.object(reader, "_send", return_value={"content": [
            {"text": '{"tool":"get_orchestration_instance","result":{"id":"instance"}}'}
        ]}) as send:
            self.assertEqual(reader.read("get_orchestration_instance", "instance"), {"id": "instance"})
        self.assertEqual(send.call_args.args[1]["arguments"]["projectId"], self.ci["PROJECT"])

    def test_final_rechecks_live_review_after_no_changes(self):
        evidence = dict(status="green", head=HEAD, base=BASE, request=REQUEST, targetBinding="d" * 64)
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], evidence)
        self.add("REVIEW")
        self.add("FIX", "deliver-fix", self.ci["MERGE_REVIEW_FIX_VERSION"],
                 dict(status="no-changes", reviewedHead=HEAD, preparedHead=HEAD))
        if "def delivery_proof(reader" in self.scripts[VERIFY]:
            self.assertEqual(self.outcome(HEAD), evidence)
        else:
            self.assertIn("open review threads", self.outcome(HEAD)["blocked"])

    def test_final_uses_green_ci_and_current_review(self):
        self.delivery(fork=True)
        self.reassess()
        evidence = dict(status="green", head=FIXED, base=BASE, request=REQUEST, targetBinding="d" * 64)
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], evidence)
        self.add("REVIEW")
        self.assertEqual(self.outcome(FIXED), evidence)

    def test_final_rejects_review_on_a_different_head(self):
        self.add("VERIFY", "verify", self.ci["MERGE_CI_VERSION"], dict(status="green", head=HEAD))
        self.add("REVIEW")
        with self.assertRaises(ValueError):
            self.outcome(FIXED)


if __name__ == "__main__":
    unittest.main()
