"""Lifecycle conformance tests. Every target, operator and publication is synthetic."""
from contextlib import closing
from copy import deepcopy
from datetime import timedelta
import multiprocessing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fac_plan import timestamp
from fac_simulation import Blocked, CONSUMERS, LocalTarget, PARENT, propose, transition
from fac_writer import Journal, identity, run, simulate_operator
from simulate_writer import drill
from test_writer import kill_writer, outside_edit, REVISION


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.now = timestamp()

    def fixture(self, profile="staged"):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.target = LocalTarget(self.path, profile)
        self.before = self.target.observe()
        self.plan = propose(self.before, 2, REVISION, self.now)
        self.approval = self.plan["artifactDigest"]
        self.args = (self.path, self.plan, self.approval, self.before, REVISION)
        self.journal = Journal(self.path)

    def test_distinct_states_and_running_pins(self):
        self.fixture()
        ops, states = transition(self.before, 2)
        self.assertEqual([op["action"] for op in ops], ["draft", "publish", "activate"] * 5)
        for i in range(0, 15, 3):
            key = ops[i]["resource"]
            old, draft, published, active = [s["resources"][key] for s in states[i:i + 4]]
            self.assertEqual(draft["config"], old["config"])
            self.assertEqual(draft["version"], old["version"])
            self.assertEqual(draft["draft"]["config"], published["config"])
            self.assertIsNone(published["draft"])
            self.assertEqual(published["version"], old["version"] + 1)
            self.assertEqual(published["activeVersion"], old["version"])
            self.assertEqual(published["activeConfig"], old["config"])
            self.assertEqual(active["version"], active["activeVersion"])
            self.assertEqual(active["config"], published["config"])
        for state in states:
            rows = state["resources"]
            for key in CONSUMERS:
                row = rows[key]
                self.assertIn(rows[PARENT]["activeVersion"], row.get("activeConfig", row["config"])["accepts"])
                self.assertIn(rows[PARENT]["version"], row["config"]["accepts"])

    def test_hard_exit_after_each_durable_effect(self):
        for i in range(15):
            with self.subTest(step=i):
                self.fixture()
                action = self.plan["content"]["operations"][i]["action"]
                process = multiprocessing.get_context("spawn").Process(
                    target=kill_writer, args=(self.path, self.plan, self.before, "after-" + action, i))
                process.start()
                process.join(15)
                if process.is_alive():
                    process.kill()
                    process.join()
                    self.fail("writer hung")
                self.assertEqual(process.exitcode, 77)
                self.assertEqual(self.journal.history(identity(self.approval, i)), ["planned", "attempted"])
                self.assertEqual(sum(self.target.counts().values()), i + 1)
                result = run(*self.args)
                self.assertEqual(result["recovered"], i + 1)
                self.assertEqual(result["effects"], 14 - i)
                self.assertEqual(run(*self.args)["effects"], 0)
                self.assertEqual(self.target.counts(), dict(draft=5, publish=5, activate=5))

    def test_timeout_and_verification_at_each_stage(self):
        for stage in ("before-draft", "before-publish", "before-activate", "during-verification"):
            for i in range(6, 9):
                self.fixture()
                op = self.plan["content"]["operations"][i]
                if stage != "during-verification" and stage != "before-" + op["action"]:
                    continue

                def timeout(boundary, index):
                    if (boundary, index) == (stage, i):
                        raise TimeoutError

                with self.subTest(stage=stage, step=i), self.assertRaises(TimeoutError):
                    run(*self.args, interrupt=timeout)
                self.assertEqual(self.journal.history(identity(self.approval, i))[-1], "unknown")
                self.assertEqual(run(*self.args)["recovered"], i + int(stage == "during-verification"))
                self.assertEqual(self.target.counts(), dict(draft=5, publish=5, activate=5))

    def test_human_draft_before_save_and_between_save_and_publish(self):
        for step in (0, 1, 2):
            self.fixture()

            def edit(stage, i):
                if i == step and stage.startswith("before-"):
                    state = self.target.observe()
                    state["resources"][CONSUMERS[0]]["draft"] = {"text": "private-canary"}
                    outside_edit(self.target, state)

            with self.assertRaisesRegex(Blocked, "conditional-update"):
                run(*self.args, interrupt=edit)
            with self.assertRaisesRegex(Blocked, "ambiguous") as error:
                run(*self.args)
            checkpoint = error.exception.last_verified
            self.assertEqual(checkpoint["step"] if checkpoint else 0, step)
            observed = self.target.observe()
            self.assertEqual(observed["resources"][CONSUMERS[0]]["draft"], {"text": "private-canary"})
            self.assertEqual(sum(self.target.counts().values()), step)
            with self.assertRaises(Blocked):
                propose(observed, 2, REVISION, self.now)
            self.assertNotIn(b"private-canary", self.journal.path.read_bytes())

    def test_identical_draft_text_under_a_new_revision_is_preserved(self):
        self.fixture("assisted")
        request = run(*self.args)["request"]
        simulate_operator(*self.args, request)
        publish = run(*self.args)["request"]
        state = self.target.observe()
        draft = state["resources"][CONSUMERS[0]]["draft"]
        self.assertEqual(publish["draftRevision"], draft["revision"])
        draft["revision"] = "other-editor"
        outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "ambiguous"):
            simulate_operator(*self.args, publish)
        self.assertEqual(self.target.observe(), state)
        self.assertEqual(self.target.counts(), {"draft": 1})

    def test_matching_publication_without_attribution(self):
        self.fixture()
        _, states = transition(self.before, 2)

        def external(stage, i):
            if stage == "before-publish" and i == 7:
                outside_edit(self.target, states[8])
                raise ConnectionError

        with self.assertRaises(ConnectionError):
            run(*self.args, interrupt=external)
        with self.assertRaisesRegex(Blocked, "ambiguous") as error:
            run(*self.args)
        self.assertEqual(error.exception.last_verified["step"], 7)
        self.assertEqual(self.target.observe()["resources"][PARENT]["activeVersion"], 1)
        self.assertEqual(self.target.counts(), dict(draft=3, publish=2, activate=2))

    def test_operator_scope_and_replay(self):
        self.fixture("assisted")
        with patch.object(LocalTarget, "perform", side_effect=AssertionError("unexpected mutation")):
            result = run(*self.args)
            self.assertEqual(result, run(*self.args))
        self.assertEqual(result["status"], "awaiting-operator")
        self.assertEqual(self.target.counts(), {})
        request = result["request"]
        self.assertEqual(request["desired"], {"accepts": [1, 2]})
        self.assertEqual(request["active"], [1, 1])
        for field in ("environment", "token", "action", "desired", "step", "plan", "after"):
            with self.assertRaisesRegex(Blocked, "invalid-operator"):
                simulate_operator(*self.args, dict(request, **{field: "other"}))
        with self.assertRaisesRegex(Blocked, "expired"):
            simulate_operator(*self.args, request, clock=lambda: self.now + timedelta(hours=1))
        self.assertEqual(self.target.counts(), {})
        simulate_operator(*self.args, request)
        with self.assertRaisesRegex(Blocked, "invalid-operator"):
            simulate_operator(*self.args, request)
        publish = run(*self.args)["request"]
        self.assertEqual(publish["action"], "publish")
        self.assertEqual(publish["published"], [1, 2])
        self.assertEqual(publish["active"], [1, 1])
        simulate_operator(*self.args, publish)
        resumed = run(*self.args)
        self.assertEqual(resumed["request"]["step"], 4)
        self.assertEqual(resumed["effects"], 1)
        self.assertEqual(self.target.counts(), dict(draft=1, publish=1, activate=1))

    def test_operator_evidence_and_intervening_edit(self):
        self.fixture("assisted")
        request = run(*self.args)["request"]
        simulate_operator(*self.args, request)
        publish = run(*self.args)["request"]
        state = self.target.observe()
        state["resources"][CONSUMERS[0]]["draft"]["config"] = {"accepts": [1]}
        outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "ambiguous"):
            simulate_operator(*self.args, publish)
        self.assertEqual(self.target.observe(), state)
        self.assertEqual(self.target.counts(), {"draft": 1})
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("UPDATE effects SET actor='writer'")
        with self.assertRaisesRegex(Blocked, "unattributed"):
            run(*self.args)

    def test_assistance_without_operator_audit_cannot_establish_success(self):
        self.fixture("assisted")
        self.before["capabilities"]["operatorAudit"] = False
        outside_edit(self.target, self.before)
        plan = propose(self.before, 2, REVISION, self.now)
        args = self.path, plan, plan["artifactDigest"], self.before, REVISION
        request = run(*args)["request"]
        with self.assertRaisesRegex(Blocked, "operator-evidence"):
            simulate_operator(*args, request)
        self.assertEqual(self.target.counts(), {})
        self.assertEqual(run(*args)["status"], "awaiting-operator")

    def test_missing_receipt_capability_and_unknown_grants(self):
        self.fixture()
        for condition, actor in (("conditionalDraft", "draft"), ("conditionalPublish", "publish"),
                                 ("conditionalActivation", "activate"), ("attemptReceipts", None)):
            before = deepcopy(self.before)
            del before["capabilities"][condition]
            ops, _ = transition(before, 2)
            for op in ops:
                manual = actor is None or op["action"] == actor
                self.assertEqual(op["executor"], "operator" if manual else "writer")
        before["capabilities"]["overlappingPins"] = False
        with self.assertRaisesRegex(Blocked, "manual-only"):
            transition(before, 2)

    def test_staged_and_assisted_repeat_and_rollback(self):
        for profile in ("staged", "assisted"):
            for fault in ("after-draft", "after-publish", "after-activate"):
                with TemporaryDirectory() as tmp, patch("socket.socket", side_effect=AssertionError("network")):
                    result = drill(Path(tmp), REVISION, fault, 3, profile)
                    count = {"after-draft": 7, "after-publish": 8, "after-activate": 9}[fault]
                    self.assertEqual(result["completedAtFault"], count)
                    self.assertEqual(result["remaining"], 15 - count)
                    self.assertEqual(result["recovery"]["recovered"], count)
                    self.assertEqual(result["recovery"]["effects"], 15 - count)
                    self.assertEqual(result["rollback"]["publications"], 5)
                    self.assertEqual(result["duplicateEffects"], 0)
                    self.assertEqual(result["repeatOperations"], 0)
                    self.assertEqual(result["restoredVersion"], 3)
                    self.assertEqual(len(result["handoffs"]), 10 if profile == "assisted" else 0)
                    self.assertEqual(LocalTarget(Path(tmp)).counts(), dict(draft=10, publish=10, activate=10))


if __name__ == "__main__":
    unittest.main()
