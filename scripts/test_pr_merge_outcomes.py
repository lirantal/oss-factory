"""Validate the portable Merge outcomes and compare key cases with indexed exports."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from fac_ownership import read
from pr_merge_outcomes import CATALOG, ROOT, RUNBOOK, load, runbook


class MergeOutcomes(unittest.TestCase):
    def setUp(self):
        self.spec = read(ROOT / "spec/factory.json")
        self.outcomes = load(ROOT, self.spec)

    def test_rejects_invalid_outcomes(self):
        original = read(ROOT / CATALOG)
        for field, bad in (
            ("id", original["outcomes"][1]["id"]),
            ("disposition", "silently-continue"),
            ("workflows", ["standalone-review"]),
            ("evidence", "invalid\nline"),
        ):
            with self.subTest(field=field), TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / CATALOG
                target.parent.mkdir()
                catalog = deepcopy(original)
                catalog["outcomes"][0][field] = bad
                target.write_text(json.dumps(catalog))
                with self.assertRaises(ValueError):
                    load(root, self.spec)

    def test_runbook_matches_catalog(self):
        runbook(ROOT, self.outcomes)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / RUNBOOK
            target.parent.mkdir()
            target.write_text((ROOT / RUNBOOK).read_text().replace("| Fix already present |", "| Stale caption |"))
            with self.assertRaisesRegex(ValueError, "table drift"):
                runbook(root, self.outcomes)
            runbook(root, self.outcomes, write=True)
            runbook(root, self.outcomes)

    def test_outcomes_follow_the_saved_merge_workers(self):
        adapter = ROOT / "adapters/overcut"
        index = read(adapter / "index.json")

        def script(name, step):
            definition = read(adapter / index["workflows"][name]["file"])["workflow"]["definition"]
            return next(s for s in definition["steps"] if s["id"] == step)["params"]["script"]

        merge = "verify-and-merge-pr-to-main"
        auth = "authorize-pr-to-merge"
        ci = "verify-ci"
        fix = "fix-review-comments"
        scripts = {
            auth: script(auth, "authorize-and-label"),
            ci: script(ci, "verify"),
            fix: script(fix, "deliver-fix"),
            merge: script(merge, "verify-and-merge"),
        }
        by_id = {row["id"]: row for row in self.outcomes}
        for key, worker, marker, disposition in (
            ("authorization-unverified", auth, "Cannot verify the sender's repository permission", "maintainer"),
            ("intake-held", ci, 'status="security-review"', "maintainer"),
            ("revision-changed", merge, "finish stale", "fresh-request"),
            ("actions-approval-required", ci, 'status="manual"', "maintainer"),
            ("ci-pending", ci, 'status="pending"', "retry"),
            ("prior-fix-reconciliation", fix, "status no-changes", "continue"),
            ("thread-reconciliation-unverified", merge, "could not confirm resolution of a previously addressed review thread", "stop"),
            ("active-review-threads", merge, "An unresolved current review thread remains", "stop"),
            ("approval-missing", merge, "approval on this exact PR head is missing", "stop"),
            ("merge-waiting", merge, "finish waiting", "retry"),
            ("merge-rejected", merge, "GitHub rejected the merge", "stop"),
            ("merged", merge, "finish merged", "complete"),
        ):
            with self.subTest(outcome=key):
                self.assertIn(marker, scripts[worker])
                self.assertIn(worker, by_id[key]["workflows"])
                self.assertEqual(by_id[key]["disposition"], disposition)
        native = read(adapter / index["orchestrations"]["pr-to-merge"]["file"])
        self.assertIn("After Fix Review Comments reports no-changes, run the final verifier once",
                      native["orchestration"]["definition"]["instructions"])
        self.assertIn({"from": fix, "when": "no-changes", "to": merge},
                      self.spec["orchestrations"]["pr-to-merge"]["routes"])


if __name__ == "__main__":
    unittest.main()
