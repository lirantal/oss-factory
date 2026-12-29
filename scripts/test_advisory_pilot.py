"""Offline checks of advisory pilot fixtures and comment authorization."""
from pathlib import Path
import sys
import unittest

from fac_events import advance, load

HERE = Path(__file__).resolve().parents[1] / "adapters/overcut"
sys.path.insert(0, str(HERE))
from advisory_fixture import exercise
from advisory_runtime import command, intake, FAKE


class AdvisoryPilot(unittest.TestCase):
    def test_command(self):
        since = "2026-12-24T19:44:46Z"
        comment = dict(body="/advisory-intake", user=dict(id=316371, type="User"),
                       id=99, created_at=since, updated_at=since)
        self.assertTrue(command(comment, "316371", since))
        for invalid in [dict(body="> /advisory-intake"), dict(body="/advisory-intake please"),
                        dict(user=dict(id=1, type="User")), dict(updated_at="later"),
                        dict(created_at="2025", updated_at="2025")]:
            self.assertFalse(command(dict(comment, **invalid), "316371", since))

    def test_fixture_marker(self):
        env = dict(MODE="fixture", TARGET="demo/sample", TARGET_ID="1",
                   REPO="demo/sample", RID="1", ACTION="reported", GHSA=FAKE)
        for marker, expected in [("fixture-v1", "synthetic"), ("", "ignored")]:
            with self.subTest(marker=marker):
                result = intake(dict(env, TEST=marker), lambda _: self.fail("Unexpected GitHub read"))
                self.assertEqual(result["result"], expected)

    def test_offline_routes(self):
        result = exercise(advance, load(), intake, FAKE, "demo/sample", "1")
        self.assertEqual(result["result"], "synthetic")
        self.assertEqual(result["writes"], 0)
        self.assertEqual(result["routes"], ["declined", "declined", "complete", "complete"])

    def test_report_binding(self):
        env = dict(MODE="reported", TARGET="demo/sample", TARGET_ID="1", GHSA=FAKE, ACTION="reported",
                   REPO="demo/sample", RID="2")
        self.assertEqual(intake(env, lambda _: self.fail())["result"], "ignored")
        env["RID"] = "1"
        def get(path):
            if not path:
                return dict(full_name="demo/sample", id=1, private=False, archived=False)
            return dict(ghsa_id=FAKE, state="draft")
        self.assertEqual(intake(env, get)["cases"], [])


if __name__ == "__main__":
    unittest.main()
