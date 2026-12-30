"""Offline contract and runner simulation. No provider calls or installs."""
import os
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from compile_run_policy import build, CANARY, ROOT
from npm_deployment import snapshot
from overcut_projection import ordered_steps


class RunPolicy(unittest.TestCase):
    def test_audience(self):
        plan = build()
        self.assertEqual(plan["guardrail"]["scope"], "SelectedProjects")
        self.assertIn("advisory-remediation", plan["workflows"])
        self.assertIn("standalone-review", plan["callers"])
        self.assertEqual(build(CANARY, True)["guardrail"]["scope"], "SelectedWorkflows")

    def test_deployment_evidence(self):
        adapter = ROOT / "adapters/overcut"
        record = json.loads((adapter / "npm-deployment.json").read_text())
        inventory = json.loads((adapter / "index.json").read_text())["workflows"]
        plan = build()
        self.assertEqual(snapshot(plan, inventory, record)["workflows"], sorted(inventory))
        inventory["code-review"]["sourceId"] = "replacement"
        self.assertNotIn("code-review", snapshot(plan, inventory, record)["workflows"])
        for field, value in (("scope", {}), ("blockDigest", ""), ("librarySecrets", [])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                snapshot(plan, inventory, dict(record, **{field: value}))

    def test_untrusted_settings(self):
        for url in ("http://proxy.test", "https://user:token@host", "https://host/?token=x",
                    "https://host/../abc", "https://host/\n", CANARY):
            with self.subTest(url=url), self.assertRaises(ValueError):
                build(url)

    def test_snyk_registry_uses_vault_references(self):
        plan = build()
        params = plan["block"]["definition"]["steps"][0]["params"]
        self.assertNotIn("env", params)
        tenant, token = plan["librarySecrets"]
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "runner"
            env = {"HOME": str(home), "PATH": os.environ["PATH"]}
            config = home / ".npmrc"

            # npm 10 refuses to display a registry containing a UUID.
            example_id = "01234567-89ab-4def-8123-456789abcdef"

            def setup(ok):
                result = subprocess.run(["sh", "-c", params["script"]], env=env,
                                        capture_output=True, text=True, cwd=folder)
                self.assertEqual(result.returncode == 0, ok)
                for value in (example_id, "private-token"):
                    self.assertNotIn(value, result.stdout + result.stderr)

            setup(False)
            env[tenant] = example_id
            setup(False)
            self.assertFalse(config.exists())
            env[token] = "private-token"
            setup(True)
            expected = ("registry=https://api.snyk.io/hidden/tenants/${SNYK_FIREWALL_TENANT_ID}/registry/npm_portable/\n"
                        "//api.snyk.io/hidden/tenants/${SNYK_FIREWALL_TENANT_ID}/registry/npm_portable/:_authToken=${SNYK_FIREWALL_TOKEN}\n"
                        "always-auth=true\n")
            self.assertEqual(config.read_text(), expected)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            setup(True)
            self.assertEqual(config.read_text(), expected)
            env[tenant] = "invalid/path"
            setup(False)
            self.assertEqual(config.read_text(), expected)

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
