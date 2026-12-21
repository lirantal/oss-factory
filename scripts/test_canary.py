"""No online target or vendor client. Test the canary and its refusal paths."""
from contextlib import closing, redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import prepare_canary as canary
from fac_documents import CANARY, REPORTS
from fac_plan import digest, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import run, simulate_operator
from review import PROJECT
from review_phase import ISSUE, READY, MERGE
from test_writer import outside_edit


class Canary(unittest.TestCase):
    def setUp(self):
        network = patch("socket.socket", side_effect=AssertionError("network"))
        network.start()
        self.addCleanup(network.stop)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.pair = [{"report": value} for value in REPORTS]

    def test_boundary_and_repeatable_proof(self):
        packet = canary.prepare()
        self.assertEqual(packet, canary.prepare())
        self.assertIsNone(packet["remoteTarget"])
        self.assertFalse(packet["writable"])
        self.assertEqual(packet["runtimeEvidence"], "unknown")
        self.assertEqual(set(packet["requiredEvidence"]), {"target", "mapping", "authority", "isolation",
                                                          "baseline", "approval", "attribution", "recovery"})
        self.assertTrue(all(v["status"] == "unverified" for v in packet["requiredEvidence"].values()))
        self.assertIn("CANARY_QUALIFICATION.md", canary.report(packet))
        intent = packet["intent"]
        self.assertEqual([intent["baseline"], intent["candidate"]], self.pair)
        self.assertEqual(intent["field"], "/report")
        origin = intent["origin"]
        self.assertEqual(set(origin["assessment"]), {ISSUE, READY, MERGE})
        self.assertEqual(origin["assessment"][READY]["reversePins"], ["deliver-fork-fix", "verify-ci"])
        self.assertEqual(origin["blockers"], ["review-version-pin/deliver-fork-fix", "review-version-pin/verify-ci"])
        self.assertNotIn(PROJECT, json.dumps(packet))
        for loss, drill in packet["drills"].items():
            self.assertEqual(drill["counts"], {"draft": 1, "publish": 1})
            self.assertEqual(drill["recovery"]["remaining"], int(loss == "draft"))
            self.assertEqual(drill["versions"], {CANARY: [1, 2, 3]})
            self.assertEqual(drill["readbacks"][CANARY], dict(committed=digest(self.pair[1]),
                                                            restored=digest(self.pair[0])))
            self.assertEqual(drill["duplicateEffects"], 0)
            self.assertEqual(drill["repeatOperations"], 0)

    def test_refuse_changes_to_scope_ownership_pins_or_input(self):
        baseline, _, _ = canary.comparison("current", "compatibility", canary.PARENTS)
        change, parents, _ = canary.comparison("ready-report", "compatibility", canary.PARENTS)
        args = canary.inputs()
        for path, value in [
                (("change", "dependencyChanges"), {"verify-ci": ["checks"]}),
                (("change", "blockers"), []), (("change", "writable"), True),
                (("change", "impact", "pins", "verify-ci", READY), 9),
                (("parents", READY, "ownership"), "managed"),
                (("parents", READY, "edits", 0, "after"), "Other text"),
                (("parents", ISSUE, "edits"), [{}])]:
            altered = deepcopy(dict(change=change, parents=parents))
            row = altered
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                canary.assess(args, baseline, altered["change"], altered["parents"])

    def test_reject_extra_field_or_parent_rebinding(self):
        for key, change in [(CANARY, {"triggers": []}), (CANARY, {"workflowId": "other"}),
                            (CANARY, {"report": "new"}), (READY, {})]:
            with TemporaryDirectory() as directory, self.assertRaises(ValueError):
                docs = {key: [self.pair[0], {**self.pair[1], **change}]}
                LocalTarget(Path(directory), documents=docs, binding="b" * 64)

    def fixture(self):
        self.target = LocalTarget(self.directory, documents={CANARY: self.pair}, binding="b" * 64)
        state = self.target.observe()
        plan = propose(state, 2, "a" * 40, timestamp())
        self.args = self.directory, plan, plan["artifactDigest"], state, "a" * 40

    def test_changed_permissions_triggers_or_activation_stop_before_save(self):
        self.fixture()
        for key, value in (("triggers", True), ("permissions", ["write"]), ("activeVersion", 1)):
            state = deepcopy(self.args[3])
            state["resources"][CANARY][key] = value
            with self.assertRaises(ValueError):
                propose(state, 2, "a" * 40, timestamp())
            outside_edit(self.target, state)
            with self.assertRaisesRegex(Blocked, "ambiguous"):
                run(*self.args)
        self.assertEqual(self.target.counts(), {})

    def test_preserve_competing_draft(self):
        self.fixture()
        simulate_operator(*self.args, run(*self.args)["request"])
        publish = run(*self.args)["request"]
        state = self.target.observe()
        state["resources"][CANARY]["draft"]["revision"] = "other-editor"
        outside_edit(self.target, state)
        with self.assertRaisesRegex(Blocked, "ambiguous"):
            simulate_operator(*self.args, publish)
        self.assertEqual(self.target.observe(), state)
        self.assertEqual(self.target.counts(), {"draft": 1})

    def test_lost_reply_without_attribution_never_retries(self):
        self.fixture()
        for _ in range(2):
            request = run(*self.args)["request"]
            simulate_operator(*self.args, request)
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("UPDATE effects SET actor='unknown' WHERE token=?", (request["token"],))
        with self.assertRaisesRegex(Blocked, "unattributed"):
            run(*self.args)
        self.assertEqual(self.target.counts(), {"draft": 1, "publish": 1})

    def test_refuse_wrong_recovery_receipt(self):
        result = canary.prepare()["drills"]["draft"]
        for field, value in (("duplicateEffects", False), ("restored", False), ("versions", {}),
                             ("triggers", True), ("counts", {"draft": 2, "publish": 1}), ("readbacks", {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                canary.accept(dict(result, **{field: value}), self.pair, "draft", result["binding"])

    def test_verify_rebuilds_without_overwriting_tampered_files(self):
        with patch.object(canary, "ROOT", self.directory), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(canary.main([]), 0)
            self.assertEqual(canary.main(["--verify"]), 0)
            for name in ("canary.md", "canary.json"):
                path = self.directory / "fac-out" / name
                original = path.read_bytes()
                path.write_text("{}")
                self.assertEqual(canary.main(["--verify"]), 2)
                self.assertEqual(path.read_text(), "{}")
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
