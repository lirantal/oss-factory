"""Offline contract and runner simulation. No provider calls or installs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from compile_run_policy import build, CANARY
from overcut_projection import ordered_steps


class RunPolicy(unittest.TestCase):
    def test_audience(self):
        plan = build("https://proxy.example/npm")
        self.assertEqual(plan["guardrail"]["scope"], "SelectedProjects")
        self.assertIn("advisory-remediation", plan["workflows"])
        self.assertIn("standalone-review", plan["callers"])
        self.assertEqual(build(CANARY, True)["guardrail"]["scope"], "SelectedWorkflows")

    def test_untrusted_settings(self):
        for url in ("http://proxy.test", "https://user:token@host", "https://host/?token=x",
                    "https://host/../abc", "https://host/\n", CANARY):
            with self.subTest(url=url), self.assertRaises(ValueError):
                build(url)

    def test_local_slots_never_silently_disappear(self):
        for slot in ("onStart", "onFailure", "onEnd"):
            for form in ({}, {"flow": [{"from": "", "to": "main"}]}):
                with self.assertRaisesRegex(ValueError, "lifecycle"):
                    ordered_steps(dict(form, steps=[{"id": "main"}], **{slot: [{"id": "gate"}]}))

    def test_runner(self):
        params = build(CANARY, True)["block"]["definition"]["steps"][0]["params"]
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "new-home"
            env = {"HOME": str(home), "PATH": os.environ["PATH"]}
            config = home / ".npmrc"

            def run(ok=True):
                proc = subprocess.run(["sh", "-c", params["script"]], env=dict(env, **params["env"]),
                                      cwd=folder, capture_output=True, text=True)
                self.assertNotIn("synthetic-secret", proc.stdout + proc.stderr)
                self.assertEqual(proc.returncode == 0, ok, proc.stderr)

            run()
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            extra = "@private:registry=https://private.invalid/\n//private.invalid/:_authToken=synthetic-secret\n"
            config.write_text(extra + " registry = https://old.invalid/\n")
            run()
            run()
            self.assertEqual(config.read_text(), extra + "registry=" + CANARY + "\n")
            if shutil.which("npm"):
                value = subprocess.check_output(["npm", "config", "get", "registry"],
                                                cwd=folder, env=env, text=True)
                self.assertEqual(value.strip(), CANARY)
            config.unlink()
            config.symlink_to(home / "other")
            run(False)
            self.assertFalse((home / "other").exists())


if __name__ == "__main__":
    unittest.main()
