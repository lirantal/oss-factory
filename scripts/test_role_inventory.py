"""Offline inventory parity, change impact and drift. No scanner, remote skill or role execution."""
from copy import deepcopy
import unittest

from compile_role import ROOT, inventory
from fac_ownership import read
from fac_role import SCAN, SECURE, SKILL, VERIFY, compare_fixture
from review_compare import differences
from review_role import build_all, encode
from review_transfer import Mirror

ADAPTER = ROOT / "adapters/overcut"


class Inventory(unittest.TestCase):
    def test_all_profiles_and_execution_settings(self):
        results, workers, settings = build_all(ROOT)
        index = read(ADAPTER / "index.json")
        self.assertEqual(len(results), 13 + ("intake-security-assessor" in results)
                         + ("advisory-private-designer" in results)
                         + ("advisory-intake-security-assessor" in results)
                         + ("issue-triage-checkpoint-assessor" in results))
        self.assertEqual(results.keys(), index["agents"].keys())
        self.assertEqual(set(workers), {k for k, v in index["workflows"].items() if v["agents"]})
        self.assertEqual(len(workers), 14 + ("intake-security-assessor" in results)
                         + ("advisory-intake-security-assessor" in results)
                         + ("issue-triage-checkpoint-assessor" in results))
        unused = []
        for key, (candidate, plan, graph) in results.items():
            with self.subTest(role=key):
                self.assertEqual(encode(candidate).encode(), (ADAPTER / f"agents/{key}.json").read_bytes())
                self.assertFalse(plan["deployable"])
                self.assertEqual(plan["paths"], [])
                self.assertEqual(len(plan["sources"]), 9)
                if key in {"advisory-private-designer", "advisory-intake-security-assessor"}:
                    from native_advisory import PRIVATE_DESIGNER_MODEL
                    self.assertEqual(candidate["modelKey"], PRIVATE_DESIGNER_MODEL)
                    self.assertEqual(len(candidate["mcpServers"]), 1)
                else:
                    self.assertEqual(candidate["modelKey"], index["model"]["key"])
                self.assertEqual(set(graph["effectiveAccess"].values()), {"unknown"})
                self.assertEqual(set(graph["consumers"]), set(index["agents"][key]["usedBy"]))
                if not graph["consumers"]:
                    unused.append(key)
                    self.assertEqual(plan["impact"]["parents"], [])
                for role in index["agents"].values():
                    self.assertNotIn(role["sourceId"], encode(graph))
        self.assertEqual(sorted(unused), ["devops-engineer"])
        self.assertIsNone(results["repository-scope-assessor"][0]["description"])
        for key, candidate in workers.items():
            self.assertEqual(encode(candidate).encode(), (ADAPTER / f"workflows/{key}.json").read_bytes())
            self.assertEqual(settings[key]["paths"], [])

    def test_skill_and_credential_evidence(self):
        profile, plan, graph = build_all(ROOT)[0][SECURE]
        self.assertEqual(len(profile["availableTools"]), 23)
        self.assertEqual(profile["skills"], [SKILL])
        self.assertEqual(profile["secrets"], [])
        self.assertEqual(graph["toolCapabilities"]["run-command"], "shell")
        self.assertEqual(graph["effectiveAccess"]["shell"], "unknown")
        self.assertEqual(sorted(graph["consumers"]), [SCAN, VERIFY])
        self.assertEqual(graph["callers"], ["issue-to-pr-implementation", "standalone-security-scan",
                                             "standalone-security-scan-merged", "standalone-security-verify"])
        for k, uses in graph["consumers"].items():
            self.assertEqual([u["step"] for u in uses], ["prepare-target", "report-findings"])
            self.assertTrue(all(u["promptMentions"] is None for u in uses))
            self.assertEqual(plan["workflows"][k]["credentials"], ["SNYK_TOKEN"])
        pin = graph["skills"][SKILL]
        self.assertEqual(pin["revision"], plan["skill"]["ref"])
        self.assertIn(pin["revision"], profile["additionalInstructions"])
        self.assertFalse(plan["skill"]["contentVerified"])
        self.assertFalse(plan["skill"]["runtimeVerified"])

    def test_grant_edits_show_exact_scope(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/roles.json"
            model = read(path)
            model["roles"][SECURE]["explicit"]["tools"].remove("run-command")
            path.write_text(encode(model))
            results, _, settings = build_all(mirror.root)
            self.assertEqual([k for k, (_, p, _) in results.items() if p["paths"]], [SECURE])
            _, plan, graph = results[SECURE]
            self.assertEqual(plan["paths"], ["/availableTools"])
            self.assertEqual(plan["risks"], ["tools-removed"])
            self.assertEqual(plan["toolChanges"]["removed"], [dict(key="run-command", capability="shell")])
            self.assertFalse(plan["toolChanges"]["reordered"])
            self.assertEqual(plan["affected"], [SCAN, VERIFY, *graph["callers"]])
            self.assertTrue(all(not s["paths"] for s in settings.values()))
            # A synthetic grant on an unused profile has no consumer but still changes access.
            model["roles"]["devops-engineer"]["explicit"]["tools"].append("read-file")
            path.write_text(encode(model))
            _, plan, _ = build_all(mirror.root)[0]["devops-engineer"]
            self.assertEqual(plan["toolChanges"]["added"], [dict(key="read-file", capability="file-read")])
            self.assertEqual(plan["risks"], ["tools-added"])
            self.assertFalse(plan["deployable"])
            self.assertEqual(plan["affected"], [])

    def test_session_change_keeps_other_fields_and_roles_intact(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/role-tasks.json"
            tasks = read(path)
            key = "generate-requirements"
            session = tasks["workflows"][key][1]
            session["maxMinutes"] = 12
            path.write_text(encode(tasks))
            roles, workers, settings = build_all(mirror.root)
            self.assertEqual([k for k, row in settings.items() if row["paths"]], [key])
            diff = differences(read(mirror.adapter / f"workflows/{key}.json"), workers[key])
            self.assertEqual(len(diff), 1)
            self.assertTrue(diff[0].endswith("/exitCriteria/timeLimit/maxDurationMinutes"))
            self.assertEqual(settings[key]["risks"], ["execution-settings"])
            self.assertEqual(settings[key]["callers"], ["issue-to-pr-implementation", "standalone-requirements"])
            self.assertTrue(all(not p["paths"] for _, p, _ in roles.values()))
            self.assertEqual(roles["system-architect"][2]["consumers"][key][0]["session"]["maxMinutes"], 12)

    def test_pin_mismatches(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/roles.json"
            model = read(path)
            revision = model["skills"][SKILL]["revision"]
            for ref in ("main", "a" * 40):
                changed = deepcopy(model)
                changed["skills"][SKILL]["revision"] = ref
                path.write_text(encode(changed))
                with self.assertRaisesRegex(ValueError, "skill|Skill"):
                    build_all(mirror.root)
            path.write_text(encode(model))
            for key, step, field in [(SCAN, "run-evo", "script"), (VERIFY, "run-evo", "script"),
                                     (SCAN, "report-findings", "instruction")]:
                target = mirror.adapter / f"workflows/{key}.json"
                data = read(target)
                row = next(s for s in data["workflow"]["definition"]["steps"] if s["id"] == step)
                if field == "script":
                    row = row["params"]
                row[field] = row[field].replace(revision, "b" * 40)
                original = target.read_bytes()
                target.write_text(encode(data))
                with self.assertRaisesRegex(ValueError, "skill pin drift"):
                    build_all(mirror.root)
                target.write_bytes(original)

    def test_closed_catalog_and_assignment_boundaries(self):
        with Mirror() as mirror:
            for file, path, value in [
                ("spec/roles.json", ["roles", SECURE, "explicit", "tools"], ["activate-skill"] * 2),
                ("spec/roles.json", ["roles", SECURE, "explicit", "tools"], ["missing"]),
                ("spec/roles.json", ["roles", "devops-engineer", "description"], ""),
                ("spec/roles.json", ["roles", "devops-engineer", "instructions"], ""),
                ("spec/roles.json", ["roles", SECURE, "explicit", "skills"], []),
                ("spec/roles.json", ["roles", SECURE, "explicit", "credentials"], ["other"]),
                ("spec/roles.json", ["roles", SECURE, "model"], "unbound"),
                ("spec/roles.json", ["tools", "run-command"], "status"),
                ("spec/role-tasks.json", ["workflows", SCAN, 0, "role"], "code-reviewer"),
                ("spec/role-tasks.json", ["workflows", "create-pr-from-design", 1, "maxMinutes"], True),
                ("spec/role-tasks.json", ["workflows", "generate-requirements", 1, "keepOpen"], 1),
                ("spec/role-tasks.json", ["workflows", "generate-requirements", 1, "stopSignals"], []),
                ("adapters/overcut/role-bindings.json", ["tools", "read-file"], "run_terminal_cmd"),
                ("adapters/overcut/index.json", ["model", "key"], "different"),
                ("adapters/overcut/index.json", ["skillImports", 0, "path"], "different"),
                ("adapters/overcut/index.json", ["workflows", SCAN, "secrets"], []),
                ("adapters/overcut/index.json", ["orchestrations", "standalone-security-verify",
                                                "defaultModelKey"], "other"),
            ]:
                with self.subTest(path=path):
                    target = mirror.root / file
                    original = target.read_bytes()
                    data = read(target)
                    node = data
                    for k in path[:-1]:
                        node = node[k]
                    node[path[-1]] = value
                    target.write_text(encode(data))
                    with self.assertRaises(ValueError):
                        build_all(mirror.root)
                    target.write_bytes(original)

    def test_effective_access_fixture_is_separate_from_configuration(self):
        results, _, _ = build_all(ROOT)
        graph = results[SECURE][2]
        fixture = dict(role=SECURE, workflow=SCAN, step="prepare-target", model="project-default",
                       tools=graph["role"]["explicit"]["tools"].copy(), access={"network": False},
                       skills={SKILL: graph["skills"][SKILL]["revision"]})
        clean = compare_fixture(graph, fixture)
        self.assertEqual(clean["evidence"], "synthetic")
        self.assertFalse(clean["deployable"])
        self.assertTrue(clean["modelMatches"])
        self.assertEqual(clean["missingTools"] + clean["extraTools"] + clean["skillDifferences"], [])
        self.assertEqual(clean["access"]["network"], "unavailable")
        self.assertEqual(clean["access"]["environment"], "unknown")
        fixture["tools"].remove("run-command")
        fixture["tools"].append("inherited-memory")
        fixture.update(model="fixture-override", skills={SKILL: "b" * 40},
                       access={"memory": True, "environment": True, "shell": False})
        changed = compare_fixture(graph, fixture)
        self.assertEqual(changed["missingTools"], ["run-command"])
        self.assertEqual(changed["extraTools"], ["inherited-memory"])
        self.assertFalse(changed["modelMatches"])
        self.assertEqual(changed["skillDifferences"], [SKILL])
        self.assertEqual(changed["access"]["memory"], "available")
        self.assertEqual(changed["access"]["environment"], "available")
        self.assertEqual(set(graph["effectiveAccess"].values()), {"unknown"})
        for update in (dict(step="run-evo"), dict(role="code-reviewer"), dict(access={"environment": "value"}),
                       dict(access={"dump": True}), dict(skills={SKILL: "main"})):
            with self.assertRaises(ValueError):
                compare_fixture(graph, dict(fixture, **update))

    def test_complete_report_and_readback(self):
        with Mirror() as mirror:
            plan = inventory(mirror.root)
            split = "intake-security-assessor" in read(ROOT / "spec/roles.json")["roles"]
            private_designer = "advisory-private-designer" in plan["roles"]
            private_assessor = "advisory-intake-security-assessor" in plan["roles"]
            progress = "issue-triage-checkpoint-assessor" in plan["roles"]
            self.assertEqual(plan["counts"], dict(profiles=13 + split + private_designer + private_assessor + progress,
                                                  unused=1, workflows=14 + split + private_assessor + progress,
                                                  tasks=22 + split + private_assessor + progress, sessions=13))
            self.assertEqual(len(plan["callers"]), 15)
            self.assertIn("advisory-intake", plan["callers"])
            model = plan["models"]["project-default"]
            self.assertFalse(model["versionVerified"])
            self.assertEqual(model["roles"], sorted(k for k, role in plan["roles"].items()
                                                   if role["model"] == "project-default"))
            self.assertEqual(model["workflows"], sorted(k for k in plan["workflows"]
                                                        if k != "assess-advisory-intake-security"))
            self.assertEqual(model["callers"], plan["callers"])
            if private_designer:
                image_model = plan["models"]["advisory-vision"]
                self.assertEqual(image_model["roles"], (["advisory-intake-security-assessor"] if private_assessor else [])
                                 + ["advisory-private-designer"])
                self.assertEqual(image_model["workflows"], ["advisory-remediation"]
                                 + (["assess-advisory-intake-security"] if private_assessor else []))
                self.assertEqual(image_model["callers"], ["advisory-intake"])
            self.assertEqual(plan["changedRoles"], [])
            self.assertEqual(plan["changedWorkflows"], [])
            inventory(mirror.root, check=True)
            folder = mirror.root / "fac-out/roles"
            target = folder / f"workflow-{SCAN}.json"
            target.write_bytes(target.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "altered"):
                inventory(mirror.root, check=True)


if __name__ == "__main__":
    unittest.main()
