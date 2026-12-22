"""Exercise synthetic onboarding, credential changes and recovery without an integration."""
from copy import deepcopy
import unittest

from compile_environment import ROOT, build
from fac_binding_fixture import TARGET, BindingFixture, rehearsal
from fac_ownership import read


class Lifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.graph, plan = build(ROOT)
        rows = {r["key"]: r for r in read(ROOT / "spec/factory.json")["credentials"]}
        cls.scopes = {key: rows[name] for key, name in plan["credentialNames"].items()}

    def setUp(self):
        self.env = BindingFixture(self.graph, self.scopes)
        self.settings = self.graph["effectiveParameters"]
        self.decision = dict(target=TARGET, optIn=True, mode="selected")
        self.receipt = dict(target=TARGET, exitCode=0, pendingPR=False)

    def configure(self):
        self.env.select(TARGET, self.decision, self.receipt)
        for name in self.scopes:
            self.env.bind(name, 1)
        self.env.activate(TARGET, self.settings)

    def test_onboarding_is_bound_to_identity_branch_head_and_opt_in(self):
        for key in TARGET:
            other = dict(TARGET, **{key: "different"})
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.env.select(other, self.decision, self.receipt)
            with self.assertRaises(ValueError):
                self.env.select(TARGET, self.decision, dict(self.receipt, target=other))
            with self.assertRaises(ValueError):
                self.env.select(TARGET, dict(self.decision, target=other), self.receipt)
        for update in (dict(optIn=False), dict(optIn=1), dict(mode="all")):
            with self.assertRaises(ValueError):
                self.env.select(TARGET, dict(self.decision, **update), self.receipt)
        for update in (dict(exitCode=1), dict(exitCode=2), dict(exitCode=False), dict(pendingPR=True)):
            with self.assertRaises(ValueError):
                self.env.select(TARGET, self.decision, dict(self.receipt, **update))
        self.assertEqual(self.env.events, [])

    def test_activation_and_scan_scope(self):
        with self.assertRaises(ValueError):
            self.env.bind("scanner", 1)
        self.env.select(TARGET, self.decision, self.receipt)
        with self.assertRaises(ValueError):
            self.env.activate(TARGET, self.settings)
        for key in self.scopes:
            self.env.bind(key, 1)
        self.assertFalse(self.env.active)
        wrong = deepcopy(self.settings)
        wrong["standalone-triage"] = wrong["standalone-review"]
        with self.assertRaises(ValueError):
            self.env.activate(TARGET, wrong)
        self.env.activate(TARGET, self.settings)
        self.assertTrue(self.env.eligible(TARGET, "orchestrations", "standalone-review"))
        self.assertFalse(self.env.eligible(dict(TARGET, repositoryId="other"), "orchestrations", "standalone-review"))
        for key in self.graph["scanEntries"]:
            self.assertFalse(self.env.eligible(TARGET, "orchestrations", key))
        for key in self.graph["credentials"]["scanner"]["workflows"]:
            self.assertFalse(self.env.eligible(TARGET, "workflows", key))

    def test_reject_broader_grants_and_stale_readback(self):
        self.configure()
        alias = "ci-approval"
        proof = self.env.expected(alias, 2)
        for change in (dict(scope="other"), dict(owner="wrong"), dict(globalInjection=True),
                       dict(agentAccess=True), dict(target=dict(TARGET, repositoryId="other")),
                       dict(consumers=["verify-ci", "code-review"]), dict(generation=4),
                       dict(generation=True), dict(value="never-record-this")):
            with self.assertRaises(ValueError) as ctx:
                self.env.stage(dict(proof, **change))
            self.assertNotIn("never-record-this", str(ctx.exception))
        self.assertFalse(self.env.pending)
        self.env.stage(proof)
        with self.assertRaises(ValueError):
            self.env.confirm(alias, 1, proof)
        for incomplete in (dict(proof, consumers=[]), None, dict(proof, generation=float("nan"))):
            with self.assertRaisesRegex(ValueError, "readback"):
                self.env.confirm(alias, 2, incomplete)
            self.assertEqual(self.env.generations[alias], 1)
        self.assertFalse(self.env.revoked)
        self.env.bind(alias, 2)
        self.assertEqual(self.env.events[-3:], ["switch", "verify", "revoke-previous"])
        self.assertIn((alias, 1), self.env.revoked)
        with self.assertRaises(ValueError):
            self.env.bind(alias, 1)

    def test_every_credential_rotates_and_revocation_removes_pending_grants(self):
        self.configure()
        for alias in self.scopes:
            env = deepcopy(self.env)
            env.bind(alias, 2)
            env.stage(env.expected(alias, 3))
            env.revoke(alias)
            held = len(env.events)
            env.revoke(alias)
            self.assertEqual(len(env.events), held)
            self.assertNotIn(alias, env.generations)
            self.assertNotIn(alias, env.pending)
            self.assertEqual(env.revoked, {(alias, n) for n in (1, 2, 3)})
            for generation in (1, 2, 3):
                with self.assertRaises(ValueError):
                    env.bind(alias, generation)
            self.assertEqual({p.split("/")[1] for p in env.blocked() if p.startswith("orchestrations/")},
                             set(self.graph["credentials"][alias]["parents"]))

    def test_rehearsal_is_deterministic(self):
        result = rehearsal(self.graph, self.scopes)
        self.assertEqual(result, rehearsal(self.graph, self.scopes))
        self.assertFalse(result["deployable"])
        self.assertEqual(result["repeatedEffects"], 0)
        self.assertEqual(result["finalState"], "detached")
        self.assertEqual(len(result["blockedAfterScannerRevocation"]), 6)
        self.assertIn("restore", result["events"])
        self.assertLess(result["events"].index("deactivate"), result["events"].index("detach"))


if __name__ == "__main__":
    unittest.main()
