"""Offline checks for role intent, references, access and impact."""
from copy import deepcopy
from pathlib import Path
import unittest

from fac_ownership import read
from fac_review_worker import resolve as resolve_worker
from fac_role import EXPLICIT, ROLE, UNVERIFIED, resolve
from fac_workflow import REVIEW

ROOT = Path(__file__).resolve().parents[1]


class RoleContract(unittest.TestCase):
    def setUp(self):
        self.spec, self.model, self.prompts, phases, jobs, workflows = [
            read(ROOT / "spec" / name) for name in ("factory.json", "roles.json", "review-prompts.json",
                                                  "phases.json", "standalone.json", "workflows.json")]
        self.worker = resolve_worker(self.spec, workflows, self.prompts, phases, jobs)

    def resolve(self):
        return resolve(self.spec, self.model, self.worker, self.prompts)

    def test_tasks_sessions_and_references(self):
        graph = self.resolve()
        analysis, optimize, submit = graph["consumers"][REVIEW]
        self.assertEqual(analysis["members"], [ROLE])
        self.assertEqual(analysis["session"]["maxMinutes"], 10)
        self.assertFalse(analysis["session"]["listenToComments"])
        # Even an explicit prohibition mentions the tool. Neither mentions nor effects are grants.
        self.assertIn("submit-review", analysis["promptMentions"])
        self.assertEqual(analysis["stepEffects"], [])
        self.assertNotIn("session", optimize)
        self.assertIn("read-file", optimize["promptMentions"])
        self.assertNotIn("review-findings", optimize["promptMentions"])
        self.assertEqual(submit["members"], [ROLE, "senior-developer", "technical-writer"])
        self.assertEqual(submit["session"]["maxMinutes"], 30)
        self.assertTrue(submit["session"]["listenToComments"])
        self.assertEqual(submit["stepEffects"], ["post-review-threads", "submit-review"])
        self.assertEqual(graph["role"]["explicit"], {k: [] for k in EXPLICIT})
        self.assertEqual(graph["effectiveAccess"], {k: "unknown" for k in UNVERIFIED})

    def test_unsupported_bindings(self):
        original = self.model["roles"][ROLE]
        for field, value in [("baseRole", "other"), ("model", "other"), ("instructions", "{{event}}"),
                             ("description", ""), ("name", "renamed"), ("active", False), ("explicit", {})]:
            self.model["roles"][ROLE] = original | {field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.resolve()
        for field in EXPLICIT:
            for value in (None, ["unreviewed"], False):
                role = deepcopy(original)
                role["explicit"][field] = value
                self.model["roles"][ROLE] = role
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.resolve()

    def test_no_hidden_or_duplicate_consumer(self):
        self.worker["steps"][3]["roles"].append(ROLE)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.resolve()
        self.worker["steps"][3]["roles"].pop()
        self.spec["workflows"]["automated-ticket-triage"]["agents"].append(ROLE)
        with self.assertRaisesRegex(ValueError, "consumer"):
            self.resolve()


if __name__ == "__main__":
    unittest.main()
