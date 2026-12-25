"""End-to-end contract for the credential-free Review change packet."""
from contextlib import closing, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import rehearse_review as rehearsal
from compile_review import ROOT, inputs
from fac_plan import digest, package, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import run, simulate_operator
from review import PROJECT, parse, render
from fac_ownership import read
from review_phase import ISSUE, READY, MERGE
from review_reader import PARENTS
from review_rehearsal import example, project


class Rehearsal(unittest.TestCase):
    def setUp(self):
        network = patch("socket.socket", side_effect=AssertionError("network"))
        network.start()
        self.addCleanup(network.stop)

    def test_current_comparison_and_reproducibility(self):
        packet = rehearsal.rehearse()
        self.assertEqual(packet, rehearsal.rehearse())
        self.assertFalse(packet["writable"])
        self.assertEqual(packet["evidence"], "offline")
        self.assertEqual(packet["liveObservation"], "unknown")
        self.assertEqual(packet["liveAttribution"], "unknown")
        self.assertEqual(packet["blockers"], [])
        self.assertEqual(packet["operations"], [])
        self.assertEqual(packet["rehearsal"]["counts"], {})
        self.assertIsNone(packet["rehearsal"]["recovery"])
        for row in packet["parents"].values():
            self.assertEqual(row["baseline"], row["candidate"])
            self.assertEqual(row["ownership"], "shadow")

    def test_single_edit_reaches_three_complete_exports_and_preserves_pins(self):
        original = (ROOT / "spec/phases.json").read_bytes()
        model, _ = example(parse(original), "shared")
        args = inputs(model=model)
        compiled, _ = render(*args)
        packet = rehearsal.rehearse("shared")
        self.assertEqual(original, (ROOT / "spec/phases.json").read_bytes())
        self.assertEqual(packet["blockers"], ["review-version-pin/deliver-fork-fix", "review-version-pin/verify-ci"])
        self.assertEqual(set(packet["impact"]["affected"]), {*PARENTS, "deliver-fork-fix", "verify-ci"})
        ready_version = read(ROOT / "adapters/overcut/review-severity-observation.json")["versions"][READY]["number"]
        for consumer in ("verify-ci", "deliver-fork-fix"):
            self.assertEqual(packet["impact"]["pins"][consumer][READY], ready_version)
        for key, row in packet["parents"].items():
            self.assertEqual(row["candidate"], digest(compiled[key]))
            self.assertEqual(row["baseline"], digest(parse(args[-1][key])))
            self.assertEqual(packet["rehearsal"]["readbacks"][key],
                             dict(committed=row["candidate"], restored=row["baseline"]))
            self.assertEqual([edit["slot"] for edit in row["edits"]], ["pass"])
            edit = row["edits"][0]
            self.assertEqual(edit["before"], edit["after"].replace("reproduced, actionable", "actionable"))
            self.assertIn(edit["before"], rehearsal.report(packet))
        result = packet["rehearsal"]
        self.assertEqual(result["counts"], {"draft": 3, "publish": 3})
        self.assertEqual(result["actions"], [[k, a] for k in PARENTS for a in ("draft", "publish")])
        self.assertEqual(result["recovery"], dict(resource=READY, lastVerified=3, recovered=4, remaining=2))
        self.assertEqual(result["duplicateEffects"], 0)
        self.assertEqual(result["repeatOperations"], 0)
        self.assertTrue(result["restored"])
        self.assertFalse(result["triggers"])
        self.assertEqual(result["attribution"], "simulated-operator-only")
        for private in (PROJECT, "currentVersionId", "allowedWorkflows", "GITHUB_CI_AUTOMATION_TOKEN"):
            self.assertNotIn(private, json.dumps(packet) + rehearsal.report(packet))

    def test_caller_only_and_composed(self):
        packet = rehearsal.rehearse("ready-report")
        self.assertEqual([op["resource"] for op in packet["operations"]], [READY])
        self.assertEqual(packet["parents"][READY]["edits"][0]["slot"], "report")
        for key in (ISSUE, MERGE):
            self.assertEqual(packet["parents"][key]["edits"], [])
        self.assertEqual(packet["rehearsal"]["counts"], {"draft": 1, "publish": 1})
        composed = rehearsal.rehearse("current", "composed")
        self.assertEqual(len(composed["operations"]), 3)
        self.assertNotEqual(packet["rehearsal"]["binding"], composed["rehearsal"]["binding"])

    def test_incomplete_selection_or_dependency_drift_skips_all_effects(self):
        with patch.object(LocalTarget, "perform", side_effect=AssertionError("unexpected effect")):
            partial = rehearsal.rehearse("shared", selection=[READY])
            self.assertIn("partial-selection", partial["blockers"])
            self.assertEqual(partial["rehearsal"]["status"], "skipped")
            with patch("rehearse_review.local_dependencies", return_value={"verify-ci": ["checks"]}):
                changed = rehearsal.rehearse("shared")
                self.assertIn("unreviewed-dependencies", changed["blockers"])
                self.assertEqual(changed["rehearsal"]["status"], "skipped")

    def test_reject_scope_tampering_and_changed_source(self):
        content, _, _ = rehearsal.comparison("current", "compatibility", PARENTS)
        for field, value in (("ownership", "managed"), ("sourceMap", "other"), ("desired", "other")):
            altered = deepcopy(content)
            altered["resources"][ISSUE][field] = value
            with self.assertRaises(ValueError):
                project(inputs(), altered)
        for field, value in (("writable", True), ("evidence", "capture"), ("operations", [{}])):
            with self.assertRaises(ValueError):
                project(inputs(), dict(content, **{field: value}))
        with patch("rehearse_review.source", side_effect=[{"revision": "a"}, {"revision": "b"}]):
            with self.assertRaisesRegex(ValueError, "changed"):
                rehearsal.rehearse()

    def fixture(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        content, _, docs = rehearsal.comparison("shared", "compatibility", PARENTS)
        self.target = LocalTarget(self.path, documents=docs, binding=digest(content))
        before = self.target.observe()
        revision = content["source"]["revision"]
        self.plan = propose(before, 2, revision, timestamp())
        self.args = self.path, self.plan, self.plan["artifactDigest"], before, revision
        return content

    def test_real_plan_never_consumed_and_copy_cannot_activate(self):
        content = self.fixture()
        real = package(content, timestamp())
        with self.assertRaisesRegex(Blocked, "simulation-only"):
            run(self.path, real, real["artifactDigest"], *self.args[3:])
        forged = deepcopy(self.plan["content"])
        forged["operations"][0]["action"] = "activate"
        artifact = package(forged, timestamp(), self.plan["observedAt"])
        with self.assertRaises(Blocked):
            run(self.path, artifact, artifact["artifactDigest"], *self.args[3:])
        self.assertEqual(self.target.counts(), {})

    def test_reject_damaged_document_before_save(self):
        self.fixture()
        request = run(*self.args)["request"]
        self.assertNotIn("instructions", json.dumps(request))
        (self.path / request["desired"]["document"]).write_text('{"private-canary":true}')
        with self.assertRaisesRegex(ValueError, "Document readback mismatch"):
            simulate_operator(*self.args, request)
        self.assertEqual(self.target.counts(), {})

    def test_content_equality_without_attribution_does_not_resume(self):
        self.fixture()
        for _ in range(2):
            request = run(*self.args)["request"]
            simulate_operator(*self.args, request)
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM effects WHERE token=?", (request["token"],))
        self.assertEqual(self.target.observe()["resources"][ISSUE]["config"], request["desired"])
        with self.assertRaisesRegex(Blocked, "ambiguous"):
            run(*self.args)

    def test_cli_preserves_exit_status_and_separate_outputs(self):
        outputs = {}
        def save(folder, name, data):
            outputs[name] = data
        with patch("rehearse_review.save", side_effect=save), redirect_stdout(StringIO()) as stream:
            self.assertEqual(rehearsal.main([]), 0)
            self.assertEqual(rehearsal.main(["--scenario", "shared"]), 2)
        self.assertEqual(len(outputs), 4)
        packet = json.loads(outputs["review-shared-compatibility.json"])
        self.assertEqual(packet["rehearsal"]["status"], "verified")
        self.assertTrue(packet["blockers"])
        self.assertNotIn("Fix Review Comments", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
