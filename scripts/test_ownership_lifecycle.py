"""Refusal, recovery and end-to-end proofs on inert local copies only."""
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import rehearse_ownership as drill
import fac_documents as docs
from fac_documents import CONSOLE, REPORTS, TRANSFER
from fac_plan import digest, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import identity, run, simulate_operator
from review import PROJECT, render
from review_phase import READY
from review_transfer import Mirror
from compile_review import ADAPTER, ROOT, inputs
from test_writer import outside_edit

REVISION = "b" * 40


class Transfer(unittest.TestCase):
    def setUp(self):
        offline = patch("socket.socket", side_effect=AssertionError("network"))
        offline.start()
        self.addCleanup(offline.stop)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.values = [{"report": value} for value in (*REPORTS, CONSOLE)]
        self.target = LocalTarget(self.directory, documents={TRANSFER: self.values}, binding="a" * 64)

    def conflict(self):
        drill.decide(self.target, "adopt")
        drill.console(self.target)

    def repaired(self):
        self.conflict()
        drill.decide(self.target, "keep-git")
        args, _ = drill.resolve(self.target, REVISION)
        return args

    def test_packet_round_trip_and_tamper(self):
        originals = [ROOT / "spec/phases.json", ROOT / "spec/factory.json",
                     ADAPTER / "field-ownership.json", ADAPTER / "review-ownership.json",
                     ADAPTER / "index.json", ADAPTER / f"orchestrations/{READY}.json"]
        before = [p.read_bytes() for p in originals]
        with patch.object(drill, "ROOT", self.directory), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(drill.main([]), 0)
            self.assertEqual(drill.main(["--verify"]), 0)
            folder = self.directory / "fac-out"
            packet = json.loads((folder / "ownership.json").read_bytes())
            self.assertIsNone(packet["remoteTarget"])
            self.assertFalse(packet["writable"])
            self.assertNotIn(PROJECT, json.dumps(packet))
            self.assertEqual(packet["blockers"], ["review-version-pin/deliver-fork-fix", "review-version-pin/verify-ci"])
            self.assertEqual([packet[k] for k in ("baseline", "desired", "console")], [*REPORTS, CONSOLE])
            self.assertEqual(packet["result"], dict(
                classification="conflict", managedImport="refused", resolution="keep-git", versions=[1, 2, 3, 4],
                verification=dict(effects={"draft": 1, "publish": 1}, duplicateEffects=0,
                                  repeatOperations=0, repeatEffects=0),
                phase="observed", previousApproval="refused", observedImport="accepted"))
            for name in ("ownership.json", "ownership.md"):
                path = folder / name
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with patch.object(drill, "rehearse", return_value=packet):
                    self.assertEqual(drill.main(["--verify"]), 2)
                self.assertEqual(path.read_bytes(), original + b" ")
                path.write_bytes(original)
        self.assertEqual(before, [p.read_bytes() for p in originals])

    def test_fixture_cannot_expand_canary_or_add_bindings(self):
        for key, values in [(docs.CANARY, self.values), (TRANSFER, self.values[:2]),
                            (TRANSFER, [*self.values[:2], dict(self.values[-1], trigger=True)])]:
            with TemporaryDirectory() as directory, self.assertRaises(ValueError):
                LocalTarget(Path(directory), documents={key: values}, binding="a" * 64)

    def test_adoption_requires_exact_baseline_and_no_draft(self):
        for field, value in [("draft", {}), ("triggers", True), ("permissions", ["write"]),
                             ("version", 2), ("config", {"document": digest(self.values[1])})]:
            state = self.target.observe()
            state["resources"][TRANSFER][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                docs.decision(state, "adopt")
        self.assertEqual(self.target.counts(), {})

    def test_review_bound_to_environment_and_action(self):
        proposal = docs.decision(self.target.observe(), "adopt")
        with self.assertRaises(Blocked):
            self.target.decide_transfer("adopt", digest(dict(proposal, action="handback")))
        with TemporaryDirectory() as directory:
            other = LocalTarget(Path(directory), documents={TRANSFER: self.values}, binding="a" * 64)
            with self.assertRaises(Blocked):
                other.decide_transfer("adopt", digest(proposal))
        self.target.decide_transfer("adopt", digest(proposal))
        with self.assertRaises(ValueError):
            self.target.decide_transfer("adopt", digest(proposal))

    def test_no_implicit_repair_or_early_handback(self):
        self.conflict()
        with self.assertRaises(ValueError):
            propose(self.target.observe(), 2, REVISION, timestamp())
        with self.assertRaises(ValueError):
            drill.decide(self.target, "handback", "c" * 64)
        drill.decide(self.target, "keep-git")
        with self.assertRaises(ValueError):
            propose(self.target.observe(), 1, REVISION, timestamp())
        self.assertEqual(self.target.counts(), {"draft": 1, "publish": 1})

    def test_version_only_race_invalidates_review_and_operator_request(self):
        self.conflict()
        state = self.target.observe()
        approval = digest(docs.decision(state, "keep-git"))
        state["resources"][TRANSFER]["version"] += 1
        outside_edit(self.target, state)
        with self.assertRaises(ValueError):
            self.target.decide_transfer("keep-git", approval)
        state["resources"][TRANSFER]["version"] -= 1
        outside_edit(self.target, state)
        drill.decide(self.target, "keep-git")
        state = self.target.observe()
        plan = propose(state, 2, REVISION, timestamp())
        args = self.directory, plan, plan["artifactDigest"], state, REVISION
        request = run(*args)["request"]
        fresh = self.target.observe()
        fresh["resources"][TRANSFER]["version"] += 1
        outside_edit(self.target, fresh)
        with self.assertRaises(Blocked):
            simulate_operator(*args, request)
        self.assertEqual(self.target.counts(), {"draft": 1, "publish": 1})

    def test_missing_receipt_blocks_freeze_and_release(self):
        plan = self.repaired()[2]
        with self.assertRaises(Blocked):
            drill.decide(self.target, "freeze", "c" * 64)
        drill.decide(self.target, "freeze", plan)
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM effects WHERE token=?", (identity(plan, 0),))
        with self.assertRaisesRegex(Blocked, "missing-resolution-receipt"):
            drill.decide(self.target, "handback", plan)
        self.assertEqual(self.target.observe()["phase"], "frozen")

    def test_restart_at_freeze_rejects_old_plan_and_allows_one_release(self):
        args = self.repaired()
        plan = args[2]
        drill.decide(self.target, "freeze", plan)
        reopened = LocalTarget(self.directory)
        with self.assertRaises(ValueError):
            drill.console(reopened)
        with self.assertRaises(Blocked):
            run(*args)
        before = reopened.counts()
        drill.decide(reopened, "handback", plan)
        with self.assertRaises(ValueError):
            drill.decide(reopened, "handback", plan)
        with self.assertRaises(ValueError):
            propose(reopened.observe(), 2, REVISION, timestamp())
        self.assertEqual(reopened.counts(), before)
        drill.observe(reopened, 3, REPORTS[1])

    def test_late_edit_cancels_handback(self):
        plan = self.repaired()[2]
        drill.decide(self.target, "freeze", plan)
        state = self.target.observe()
        approval = digest(docs.decision(state, "handback", plan))
        state["resources"][TRANSFER]["version"] += 1
        outside_edit(self.target, state)
        with self.assertRaises(ValueError):
            self.target.decide_transfer("handback", approval, plan)
        self.assertEqual(self.target.observe()["phase"], "frozen")

    def test_import_rejects_bad_readback_and_keeps_other_slots_shadow(self):
        with Mirror() as mirror:
            mirror.change_mode("shadow", "managed")
            prior = mirror.fingerprint()
            with self.assertRaises(ValueError):
                mirror.record_resolution(CONSOLE)
            self.assertEqual(prior, mirror.fingerprint())
            mirror.record_resolution(REPORTS[1])
            mirror.change_mode("managed", "observed")
            mirror.confirm_handback(CONSOLE)
            args = inputs(root=mirror.root)
            modes = args[0]["reviewOwnership"]
            self.assertEqual(modes[READY]["report"], "observed")
            self.assertEqual([m for row in modes.values() for m in row.values()].count("shadow"), 9)
            with self.assertRaisesRegex(ValueError, "baseline or ownership changed"):
                render(*args)


if __name__ == "__main__":
    unittest.main()
