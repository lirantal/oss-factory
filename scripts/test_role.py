"""Offline checks for role intent, references, access and impact."""
from copy import deepcopy
import unittest

from compile_role import ROOT, report
from fac_ownership import read
from fac_review_worker import resolve as resolve_worker
from fac_role import EXPLICIT, ROLE, UNVERIFIED, resolve
from fac_workflow import REVIEW
from review_compare import differences
from review_role import build, encode
from review_transfer import Mirror
from triage_workflow import build as triage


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


class RoleCompilation(unittest.TestCase):
    def test_full_saved_profile(self):
        candidate, plan, graph = build(ROOT)
        saved = ROOT / "adapters/overcut/agents/code-reviewer.json"
        self.assertEqual(encode(candidate).encode(), saved.read_bytes())
        self.assertEqual(plan["baselineSha256"], plan["candidateSha256"])
        self.assertFalse(plan["deployable"])
        self.assertEqual(plan["mode"], "shadow")
        self.assertEqual(plan["paths"], [])
        self.assertEqual(plan["affected"], [])
        self.assertEqual(plan["workerPaths"], [])
        self.assertEqual(plan["observed"], ["/active", "/color"])
        self.assertEqual(set(plan["sources"]) | set(plan["observed"]), {"/" + k for k in candidate})
        self.assertFalse(set(plan["sources"]) & set(plan["observed"]))
        self.assertEqual(candidate["modelKey"], plan["model"]["key"])
        self.assertNotIn("publishedVersionId", plan["binding"])
        self.assertNotIn(plan["binding"]["sourceId"], encode(graph))
        self.assertNotIn(plan["model"]["provider"], encode(graph))
        self.assertNotIn("{{", encode(graph))

    def test_instruction_edit_and_consumer_impact(self):
        with Mirror() as mirror:
            original, before, _ = build(mirror.root)
            path = mirror.root / "spec/roles.json"
            model = read(path)
            model["roles"][ROLE]["instructions"] += " Private fixture wording."
            path.write_text(encode(model))
            candidate, plan, _ = build(mirror.root)
            self.assertEqual(plan["paths"], ["/additionalInstructions"])
            self.assertEqual(differences(original, candidate), plan["paths"])
            self.assertEqual(plan["risks"], ["role-instructions"])
            parents = ["issue-to-pr-implementation", "pr-to-merge", "pr-to-ready", "standalone-review"]
            self.assertEqual(plan["impact"], dict(workflows=[REVIEW], parents=parents,
                                                 versionChecks=["deliver-fork-fix", "verify-ci"]))
            self.assertEqual(plan["affected"], [REVIEW, *parents])
            self.assertEqual(plan["workerPaths"], [])
            self.assertEqual(plan["callers"], before["callers"])
            self.assertEqual(plan["effectiveAccess"], before["effectiveAccess"])
            self.assertEqual(triage(mirror.root)[1]["paths"], [])
            mirror.verify("shadow")
            report(mirror.root)
            report(mirror.root, check=True)
            output = mirror.root / "fac-out" / ROLE
            for filename in ("summary.md", "plan.json"):
                self.assertNotIn("Private fixture wording", (output / filename).read_text())

    def test_workflow_change_is_separate_from_profile_change(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/review-prompts.json"
            prompts = read(path)
            prompts["prompts"]["optimize-review-item"]["lines"][0] += " Fixture."
            path.write_text(encode(prompts))
            _, plan, _ = build(mirror.root)
            self.assertEqual(plan["paths"], [])
            self.assertEqual(plan["affected"], [])
            self.assertEqual(plan["workerPaths"], ["/workflow/definition/steps/4/instruction"])

    def test_stale_profile_and_project_bindings(self):
        with Mirror() as mirror:
            claim = next(i for i, r in enumerate(read(mirror.policy)["fields"]) if r["key"] == ROLE)
            for file, path, value in [
                ("agents/code-reviewer.json", ["active"], False),
                ("agents/code-reviewer.json", ["additionalInstructions"], "other"),
                ("agents/code-reviewer.json", ["availableTools"], ["extra"]),
                ("agents/code-reviewer.json", ["secrets"], ["added"]),
                ("agents/code-reviewer.json", ["skills"], ["added"]),
                ("agents/code-reviewer.json", ["mcpServers"], ["extra"]),
                ("agents/code-reviewer.json", ["baseAgentType"], "other"),
                ("index.json", ["agents", ROLE, "sourceId"], "other"),
                ("index.json", ["model", "provider"], "other"),
                ("index.json", ["identities", "reviewBot", "login"], "other"),
                ("index.json", ["customMcpServers"], ["extra"]),
                ("index.json", ["skillImports", 0, "agent"], ROLE),
                ("index.json", ["workflows", REVIEW, "publishedVersionId"], "other"),
                ("field-ownership.json", ["fields", claim, "mode"], "managed"),
            ]:
                with self.subTest(path=path):
                    target = mirror.adapter / file
                    raw = target.read_bytes()
                    data = read(target)
                    node = data
                    for k in path[:-1]:
                        node = node[k]
                    node[path[-1]] = value
                    target.write_text(encode(data))
                    with self.assertRaises(ValueError):
                        build(mirror.root)
                    target.write_bytes(raw)

    def test_unindexed_uses_are_detected(self):
        with Mirror() as mirror:
            index = read(mirror.adapter / "index.json")
            profile = index["agents"][ROLE]
            path = mirror.adapter / "workflows/automated-ticket-triage.json"
            archive = read(path)
            task = next(s for s in archive["workflow"]["definition"]["steps"] if s["action"] == "agent.run")
            task["params"]["agentId"] = profile["sourceId"]
            archive["refs"]["agents"] = [dict(id=profile["sourceId"], name="Code Reviewer")]
            raw = path.read_bytes()
            path.write_text(encode(archive))
            with self.assertRaisesRegex(ValueError, "workflow reference"):
                build(mirror.root)
            path.write_bytes(raw)
            path = mirror.adapter / "orchestrations/standalone-triage.json"
            archive = read(path)
            archive["orchestration"]["definition"]["allowedWorkflows"].append(
                dict(id=index["workflows"][REVIEW]["sourceId"], name="Code Review"))
            path.write_text(encode(archive))
            with self.assertRaisesRegex(ValueError, "parent reference"):
                build(mirror.root)

    def test_verify_rejects_tampering_and_stale_intent(self):
        with Mirror() as mirror:
            report(mirror.root)
            for filename in ("candidate.json", "graph.json", "summary.md"):
                path = mirror.root / "fac-out" / ROLE / filename
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "altered"):
                    report(mirror.root, check=True)
                path.write_bytes(raw)
            path = mirror.root / "spec/roles.json"
            model = read(path)
            model["roles"][ROLE]["description"] += " Fixture."
            path.write_text(encode(model))
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                report(mirror.root, check=True)


if __name__ == "__main__":
    unittest.main()
