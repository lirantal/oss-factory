"""Offline checks of the exact published pilot and comment authorization."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1] / "adapters/overcut"
sys.path.insert(0, str(HERE))
from advisory_runtime import command, intake, FAKE
from advisory_builder import entry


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

    def test_published_script(self):
        artifact = json.loads((HERE / "advisory-pilot/synthetic.json").read_text())
        params = artifact["export"]["workflow"]["definition"]["steps"][0]["params"]
        target = ("lirantal/daloradius", 34941695, 316371, "2026-12-24T19:44:46Z")
        self.assertEqual(params, entry("fixture", *target)["steps"][0]["params"])
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out"
            env = dict(params["env"], REPO=target[0], RID=str(target[1]), ACTION="reported",
                       TEST="fixture-v1", GHSA=FAKE, OC_OUTPUT_FILE=str(output))
            for marker, expected in [("fixture-v1", "synthetic"), ("", "ignored")]:
                subprocess.run(["bash", "-c", params["script"]], check=True,
                               env=dict(env, TEST=marker), capture_output=True)
                result = json.loads(output.read_text())
                self.assertEqual(result["result"], expected)
                if expected == "synthetic":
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
