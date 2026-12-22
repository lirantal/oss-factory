"""Synthetic state only. Exercise abrupt process loss as well as ordinary exceptions."""
from contextlib import closing
from copy import deepcopy
from datetime import timedelta
import json
import multiprocessing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fac_plan import digest, package, timestamp
from fac_simulation import Blocked, CONSUMERS, LocalTarget, PARENT, check, propose, transition
from fac_writer import Journal, exclusive, identity, run
from simulate_writer import drill

REVISION = "a" * 40


def kill_writer(directory, artifact, baseline, boundary, step):
    def crash(stage, i):
        if (stage, i) == (boundary, step):
            os._exit(77)
    run(directory, artifact, artifact["artifactDigest"], baseline, REVISION, interrupt=crash)


def outside_edit(target, state):
    # An independent console writer does not honor the FaC process lock.
    with closing(sqlite3.connect(target.path)) as db, db:
        db.execute("UPDATE current SET state=? WHERE id=1", (json.dumps(state),))


def publications(target):
    with closing(sqlite3.connect(target.path)) as db:
        return db.execute("SELECT COUNT(*) FROM effects WHERE action='publish'").fetchone()[0]


class Writer(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.target = LocalTarget(self.directory)
        self.before = self.target.observe()
        self.now = timestamp()
        self.plan = propose(self.before, 2, REVISION, self.now)
        self.approval = self.plan["artifactDigest"]

    def apply(self, **kwargs):
        return run(self.directory, self.plan, self.approval, self.before, REVISION, **kwargs)

    def events(self, i):
        return Journal(self.directory).history(identity(self.approval, i))

    def test_ready_lost_third_reply_recovers_three_publishes_two_then_zero(self):
        with patch("socket.socket", side_effect=AssertionError("no network")):
            result = drill(self.directory, REVISION, "after-publish", 3)
        self.assertEqual(result["operations"], [*CONSUMERS, PARENT, *CONSUMERS])
        self.assertEqual(result["recovery"]["recovered"], 3)
        self.assertEqual(result["recovery"]["publications"], 2)
        self.assertEqual(result["duplicatePublications"], 0)
        self.assertEqual(result["repeatOperations"], 0)
        self.assertEqual(result["restoredVersion"], 3)
        self.assertEqual(publications(self.target), 10)
        rows = self.target.observe()["resources"]
        self.assertEqual(rows[PARENT]["config"], self.before["resources"][PARENT]["config"])
        for key in CONSUMERS:
            self.assertEqual(rows[key]["config"]["accepts"], [3])
        with self.assertRaisesRegex(Blocked, "stale"):
            self.apply()  # Replaying the old approval after rollback cannot reapply it.

    def test_crash_matrix(self):
        for stage in ("before-publish", "after-publish", "during-verification"):
            for i in range(5):
                with self.subTest(stage=stage, step=i), TemporaryDirectory() as folder:
                    directory = Path(folder)
                    target = LocalTarget(directory)
                    before = target.observe()
                    artifact = propose(before, 2, REVISION, self.now)
                    approval = artifact["artifactDigest"]
                    child = multiprocessing.get_context("spawn").Process(
                        target=kill_writer, args=(directory, artifact, before, stage, i))
                    child.start()
                    child.join(15)
                    if child.is_alive():
                        child.kill()
                        child.join()
                        self.fail("simulated writer hung")
                    self.assertEqual(child.exitcode, 77)
                    journal = Journal(directory)
                    token = identity(approval, i)
                    self.assertEqual(journal.history(token), ["planned", "attempted"])
                    committed = i + int(stage != "before-publish")
                    self.assertEqual(publications(target), committed)
                    self.assertIsNone(check(target.observe()))
                    resumed = run(directory, artifact, approval, before, REVISION)
                    self.assertEqual(resumed["publications"], 5 - committed)
                    self.assertEqual(journal.history(token).count("verified"), 1)
                    self.assertEqual(publications(target), 5)
                    self.assertEqual(run(directory, artifact, approval, before, REVISION)["publications"], 0)
                    self.assertEqual(publications(target), 5)

    def test_partial_failure_and_roll_forward(self):
        def reject(stage, i):
            if stage == "before-publish" and i == 2:
                raise Blocked("fixture-rejection")
        with self.assertRaisesRegex(Blocked, "fixture-rejection"):
            self.apply(interrupt=reject)
        self.assertEqual(self.events(2)[-1], "failed")
        self.assertEqual(self.events(3), ["skipped"])
        self.assertEqual(publications(self.target), 2)
        rows = self.target.observe()["resources"]
        self.assertEqual(rows[PARENT]["version"], 1)
        for key in CONSUMERS:
            self.assertEqual(rows[key]["config"]["accepts"], [1, 2])
        self.assertEqual(self.apply()["publications"], 3)
        self.assertEqual(publications(self.target), 5)

    def test_timeout_and_lost_ack(self):
        for boundary in ("before-publish", "after-publish", "during-verification"):
            with self.subTest(boundary=boundary), TemporaryDirectory() as tmp:
                directory = Path(tmp)
                result = drill(directory, REVISION, boundary, 2)
                self.assertEqual(result["recovery"]["recovered"], 1 if boundary == "before-publish" else 2)
                journal = Journal(directory)
                self.assertIn("unknown", journal.history(identity(result["recovery"]["plan"], 1)))
                self.assertEqual(publications(LocalTarget(directory)), 10)

    def test_approval_scope_revision_and_expiry(self):
        with self.assertRaisesRegex(Blocked, "approval"):
            run(self.directory, self.plan, "wrong", self.before, REVISION)
        with self.assertRaisesRegex(Blocked, "expired"):
            run(self.directory, self.plan, self.approval, self.before, "b" * 40)
        for delta in (-1, 3600):
            with self.assertRaisesRegex(Blocked, "expired"):
                self.apply(clock=lambda: self.now + timedelta(seconds=delta))
        with TemporaryDirectory() as tmp, self.assertRaisesRegex(Blocked, "stale"):
            run(Path(tmp), self.plan, self.approval, self.before, REVISION)
        for change in ("scope", "operation", "target", "review"):
            content = deepcopy(self.plan["content"])
            if change == "scope":
                content["scope"].pop()
            elif change == "operation":
                content["operations"].reverse()
            elif change == "target":
                content["target"] = "other"
            else:
                content = dict(evidence="operator-receipt", writable=False, operations=[])
            forged = package(content, self.now, self.now.isoformat())
            with self.assertRaises(Blocked):
                run(self.directory, forged, forged["artifactDigest"], self.before, REVISION)
        self.assertEqual(publications(self.target), 0)

    def test_unsupported_or_lost_capability(self):
        for name in self.before["capabilities"]:
            for value in (False, None, 1):
                state = deepcopy(self.before)
                state["capabilities"][name] = value
                with self.assertRaisesRegex(Blocked, "manual-only"):
                    propose(state, 2, REVISION, self.now)
        outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "stale"):
            self.apply()
        self.assertEqual(publications(self.target), 0)

    def test_expiry_mid_rollout(self):
        current = self.now
        def expire(stage, i):
            nonlocal current
            if stage == "before-publish" and i == 1:
                current += timedelta(hours=1)
        with self.assertRaisesRegex(Blocked, "expired"):
            self.apply(interrupt=expire, clock=lambda: current)
        self.assertEqual(publications(self.target), 1)
        partial = self.target.observe()
        fresh = propose(partial, 2, REVISION, current)
        self.assertEqual(run(self.directory, fresh, fresh["artifactDigest"], partial, REVISION,
                             clock=lambda: current)["publications"], 4)

    def test_lock_and_atomic_precondition(self):
        with exclusive(self.directory), self.assertRaisesRegex(Blocked, "writer-busy"):
            self.apply()
        def edit(stage, i):
            if stage == "before-publish" and i == 1:
                state = self.target.observe()
                state["resources"][PARENT]["draft"] = "private-canary"
                outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "conditional-update"):
            self.apply(interrupt=edit)
        self.assertEqual(publications(self.target), 1)
        self.assertEqual(self.target.observe()["resources"][PARENT]["draft"], "private-canary")
        self.assertNotIn(b"private-canary", Journal(self.directory).path.read_bytes())
        with self.assertRaisesRegex(Blocked, "stale"):
            self.apply()

    def test_drift_and_matching_content_without_provenance(self):
        _, states = transition(self.before, 2)
        for changed in (states[1], states[3], states[-1]):
            outside_edit(self.target, changed)
            with self.assertRaisesRegex(Blocked, "ambiguous"):
                self.apply()
        for key, value in (("version", 9), ("activeVersion", 9), ("draft", "other"),
                           ("triggers", True), ("permissions", ["new"]), ("unknown", True)):
            state = deepcopy(self.before)
            state["resources"][PARENT][key] = value
            outside_edit(self.target, state)
            with self.assertRaisesRegex(Blocked, "stale"):
                self.apply()
        self.assertEqual(publications(self.target), 0)

    def test_verification_and_missing_evidence(self):
        def corrupt(stage, i):
            if stage == "after-publish" and i == 2:
                state = self.target.observe()
                state["resources"][PARENT]["activeVersion"] = 1
                outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "readback"):
            self.apply(interrupt=corrupt)
        self.assertEqual(self.events(2)[-1], "failed")
        self.assertEqual(publications(self.target), 3)
        with self.assertRaisesRegex(Blocked, "ambiguous"):
            self.apply()
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM effects WHERE token=?", (identity(self.approval, 0),))
        with self.assertRaisesRegex(Blocked, "missing-publication"):
            self.apply()

    def test_fresh_rollback_from_partial_rollout(self):
        for step in range(5):
            with self.subTest(step=step), TemporaryDirectory() as tmp:
                directory = Path(tmp)
                target = LocalTarget(directory)
                before = target.observe()
                forward = propose(before, 2, REVISION, self.now)

                def lost(stage, i):
                    if stage == "after-publish" and i == step:
                        raise ConnectionError

                with self.assertRaises(ConnectionError):
                    run(directory, forward, forward["artifactDigest"], before, REVISION, interrupt=lost)
                partial = target.observe()
                undo = propose(partial, 1, REVISION, self.now)
                with self.assertRaisesRegex(Blocked, "approval"):
                    run(directory, undo, forward["artifactDigest"], partial, REVISION)
                run(directory, undo, undo["artifactDigest"], partial, REVISION)
                self.assertEqual(propose(target.observe(), 1, REVISION, self.now)["content"]["operations"], [])
                self.assertEqual(target.observe()["resources"][PARENT]["version"], 1 if step < 2 else 3)

    def test_journal_loss_cannot_authorize_an_existing_result(self):
        self.apply()
        with closing(sqlite3.connect(Journal(self.directory).path)) as db, db:
            db.execute("DELETE FROM events WHERE step=2")
        with self.assertRaisesRegex(Blocked, "unattributed"):
            self.apply()
        self.assertEqual(publications(self.target), 5)

    def test_delayed_request_cannot_repeat_a_publish(self):
        def timeout(stage, i):
            if stage == "before-publish" and i == 0:
                raise TimeoutError
        with self.assertRaises(TimeoutError):
            self.apply(interrupt=timeout)
        self.apply()
        _, states = transition(self.before, 2)
        with self.assertRaisesRegex(Blocked, "conditional-update"):
            self.target.perform(identity(self.approval, 0), self.plan["content"]["operations"][0],
                                states[0], states[1], lambda: None)
        self.assertEqual(publications(self.target), 5)

    def test_rollback_incompatibility_and_pin_change(self):
        self.apply()
        current = self.target.observe()
        undo = propose(current, 1, REVISION, self.now)
        for changes in (dict(minimumPolicy=2), dict(inFlight=1)):
            with self.assertRaises(Blocked):
                propose(dict(current, **changes), 1, REVISION, self.now)
        incompatible = deepcopy(current)
        incompatible["resources"][CONSUMERS[0]]["config"]["accepts"] = [1]
        with self.assertRaisesRegex(Blocked, "incompatible-pin"):
            propose(incompatible, 1, REVISION, self.now)
        changed = deepcopy(current)
        changed["resources"][CONSUMERS[0]]["config"]["accepts"] = [2, 4]
        outside_edit(self.target, changed)
        with self.assertRaisesRegex(Blocked, "incompatible-pin"):
            propose(changed, 1, REVISION, self.now)
        with self.assertRaisesRegex(Blocked, "stale"):
            run(self.directory, undo, undo["artifactDigest"], current, REVISION)
        self.assertEqual(digest(self.target.observe()), digest(changed))
        self.assertEqual(publications(self.target), 5)


if __name__ == "__main__":
    unittest.main()
