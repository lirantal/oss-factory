"""Exercise project settings in disposable mirrors. No integrations or credential values."""
from copy import deepcopy
import unittest

from compile_environment import ROOT, build, encode, report
from fac_environment import LABELS, ROUTE, resolve
from fac_ownership import read
from review_transfer import Mirror


class ProjectSettings(unittest.TestCase):
    def setUp(self):
        self.spec = read(ROOT / "spec/factory.json")
        self.model = read(ROOT / "spec/environment.json")
        self.index = read(ROOT / "adapters/overcut/index.json")

    def test_project_and_resource_parity(self):
        candidate, graph, plan = build(ROOT)
        self.assertFalse(plan["deployable"])
        self.assertEqual(plan["paths"], [])
        self.assertEqual(plan["baselineDigest"], plan["candidateDigest"])
        self.assertEqual(candidate["repositories"], ["lirantal/create-node-lib", "lirantal/paperlens"])
        self.assertEqual(graph["inventoryOnly"], sorted(set(self.spec["repositories"]["workspaceInventory"]) - set(candidate["repositories"])))
        self.assertIn("immutable-repository-id", plan["unknown"])
        self.assertEqual(candidate["repositoryMode"], "SELECTED")
        for section, count in (("agents", 13), ("workflows", 36), ("orchestrations", 15)):
            if "collect-intake-security" in self.index["workflows"]:
                count += {"agents": 1, "workflows": 3, "orchestrations": 0}[section]
            if "collect-advisory-intake-security" in self.index["workflows"]:
                count += {"agents": 1, "workflows": 3, "orchestrations": 0}[section]
            if section == "agents" and "advisory-private-designer" in self.index["agents"]:
                count += 1
            if "check-issue-progress" in self.index["workflows"]:
                count += {"agents": 1, "workflows": 2, "orchestrations": 0}[section]
            self.assertEqual(len(candidate["activation"][section]), count)
            self.assertEqual(candidate["activation"][section],
                             {r["sourceId"]: True for r in self.index[section].values()})
        self.assertEqual(len(graph["directEntries"]), 5)
        self.assertEqual(sum(graph["scanEntries"].values()), 4)
        self.assertNotIn("PAPERLENS_INTAKE_GITHUB_TOKEN", encode(candidate))

    def test_create_node_lib_has_independent_opt_in_and_no_scan_access(self):
        model = self.model
        self.assertEqual(model["repositories"]["create-node-lib"], {
            "repository": "lirantal/create-node-lib", "baseBranch": "main", "optIn": True})
        registered = resolve(self.spec, model)
        self.assertEqual(registered["scanScope"], {"repository": "lirantal/paperlens", "baseBranch": "main"})
        model["repositories"]["create-node-lib"]["optIn"] = False
        without = resolve(self.spec, model)
        self.assertEqual(without["selected"], ["lirantal/paperlens"])
        self.assertEqual(registered, dict(without, selected=registered["selected"]))

    def test_every_direct_and_parent_context(self):
        candidate, graph, _ = build(ROOT)
        rows = graph["effectiveParameters"]
        self.assertEqual(set(rows), {"direct", *self.index["orchestrations"]})
        for key, row in rows.items():
            single = key.startswith("standalone-")
            issue = key == "issue-to-pr-implementation"
            self.assertEqual(row[ROUTE], dict(value=key[11:] if single else "issue-to-pr",
                                              source="override" if single else "default"))
            self.assertEqual(row[LABELS], dict(value="true" if issue else "false",
                                               source="override" if issue else "default"))
        for saved in self.index["parameters"]:
            self.assertEqual(candidate["parameters"][saved["key"]],
                             dict(default=saved["default"], overrides={
                                 self.index["orchestrations"][k]["sourceId"]: v for k, v in saved["overrides"].items()}))
        self.assertEqual(graph["parameterSteps"]["review_fix_scope"],
                         {"fix-review-comments": ["checkout-pr-head", "deliver-fix"]})
        self.assertEqual(len(graph["parameterSteps"][LABELS]), 5)
        self.assertEqual(graph["parameterSteps"][ROUTE], {"github-issue-intake": ["authorize", "route"],
                                                         "assess-repository-scope": ["snapshot", "decide"]})

    def test_credential_coverage_and_script_references(self):
        candidate, graph, plan = build(ROOT)
        bindings = candidate["workflowCredentials"]
        split = "collect-intake-security" in self.index["workflows"]
        private = "collect-advisory-intake-security" in self.index["workflows"]
        progress = "check-issue-progress" in self.index["workflows"]
        final_id = self.index["workflows"]["verify-and-merge-pr-to-main"]["sourceId"]
        reassessment = int("OVERCUT_FORK_DELIVERY_TOKEN" in bindings[final_id])
        verify_id = self.index["workflows"]["verify-ci"]["sourceId"]
        earlier_fix = int("GITHUB_ISSUE_AUTOMATION_TOKEN" in bindings[verify_id])
        self.assertEqual(sum(map(len, bindings.values())), 27 + 2 * (split + private) + progress + reassessment + earlier_fix)
        self.assertEqual(sum(bool(v) for v in bindings.values()), 25 + 2 * (split + private) + progress)
        if progress:
            self.assertEqual(graph["credentials"]["fork-evidence"]["scriptSteps"]["check-issue-progress"],
                             ["progress"])
            self.assertFalse(bindings[self.index["workflows"]["assess-preclassified-issue"]["sourceId"]])
        self.assertEqual(bindings, {r["sourceId"]: sorted(r["secrets"]) for r in self.index["workflows"].values()})
        for alias, record in graph["credentials"].items():
            self.assertEqual(set(record["scriptSteps"]), set(record["workflows"]))
            self.assertEqual(record["workflows"], sorted(k for k, v in self.spec["workflows"].items()
                                                         if plan["credentialNames"][alias] in v["credentials"]))
        self.assertEqual(graph["credentials"]["issue-automation"]["parents"], sorted(self.spec["orchestrations"]))
        self.assertEqual(graph["credentials"]["ci-approval"]["parents"], ["pr-to-merge", "pr-to-ready"])
        self.assertEqual(graph["credentials"]["scanner"]["scriptSteps"]["snyk-evo-scan-merged-code"], ["run-evo"])

    def test_no_implicit_opt_in_or_resource_defaults(self):
        for field, value in [("repository", "lirantal/boxdown"), ("repository", "other/paperlens"),
                             ("baseBranch", ""), ("optIn", 1)]:
            model = deepcopy(self.model)
            model["repositories"]["paperlens"][field] = value
            with self.assertRaises(ValueError):
                resolve(self.spec, model)
        for category, key, value in [("credentials", "scanner", ["code-review", "code-review"]),
                                     ("credentials", "scanner", ["absent"]),
                                     ("repositories", "duplicate", self.model["repositories"]["paperlens"]),
                                     ("activation", "agents", {}), ("activation", "workflows", {"probe": True})]:
            model = deepcopy(self.model)
            model[category][key] = value
            with self.assertRaises(ValueError):
                resolve(self.spec, model)
        self.model["activation"]["agents"]["secure-coding"] = 0
        with self.assertRaises(ValueError):
            resolve(self.spec, self.model)

    def test_route_substitution_and_wider_scan_scope_rejected(self):
        for key, value in [(ROUTE, "review"), (LABELS, False)]:
            spec = deepcopy(self.spec)
            row = next(p for p in spec["parameters"] if p["key"] == key)
            row["default"] = value
            with self.assertRaises(ValueError):
                resolve(spec, self.model)
        for change in ("duplicate", "missing", "wrong-parent", "swapped"):
            spec = deepcopy(self.spec)
            rows = spec["parameters"]
            overrides = next(p for p in rows if p["key"] == ROUTE)["overrides"]
            if change == "duplicate":
                rows.append(rows[0])
            elif change == "missing":
                del overrides["standalone-review"]
            elif change == "swapped":
                overrides["standalone-review"] = "triage"
            else:
                overrides["pr-to-ready"] = "review"
            with self.assertRaises(ValueError):
                resolve(spec, self.model)
        for key in ("standalone-security-verify", "standalone-security-scan", "standalone-security-scan-merged"):
            spec = deepcopy(self.spec)
            rules = spec["orchestrations"][key]["entries"][-1]["filter"]["and"]
            rules[:] = [r for r in rules if r["field"] != ("pr.baseBranch" if key.endswith("merged") else "repository")]
            with self.assertRaises(ValueError):
                resolve(spec, self.model)

    def test_disabled_role_and_direct_handoff(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/environment.json"
            for section, key, expected in (
                ("agents", "secure-coding", 6), ("workflows", "authorize-pr-to-ready", 1),
                ("orchestrations", "standalone-triage", 0)):
                model = deepcopy(self.model)
                model["activation"][section][key] = False
                path.write_text(encode(model))
                _, graph, plan = build(mirror.root)
                self.assertEqual(plan["paths"], [f"/activation/{section}/" + self.index[section][key]["sourceId"]])
                self.assertEqual(len(graph["affectedByDeactivation"]), expected)
                self.assertEqual(plan["activationChanges"], {section + "/" + key: False})
                self.assertEqual("active-dependent" in plan["risks"], bool(expected))

    def test_attachment_changes_and_detachment_do_not_mutate_exports(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/environment.json"
            self.model["credentials"]["ci-approval"] = ["code-review"]
            self.model["repositories"]["paperlens"]["optIn"] = False
            path.write_text(encode(self.model))
            def sources():
                return {p: p.read_bytes() for folder in (mirror.adapter, mirror.root / "spec")
                        for p in folder.rglob("*.json")}
            before = sources()
            candidate, _, plan = build(mirror.root)
            self.assertEqual(candidate["repositories"], ["lirantal/create-node-lib"])
            self.assertEqual(plan["risks"], ["repository-selection", "credential-access"])
            change = plan["credentialChanges"]["ci-approval"]
            self.assertEqual(change["added"], ["code-review"])
            self.assertEqual(change["removed"], ["verify-ci"])
            self.assertEqual(len(change["affected"]["parents"]), 4)
            report(mirror.root)
            self.assertIsNone(read(mirror.root / "fac-out/environment/rehearsal.json"))
            self.assertEqual(sources(), before)

    def test_target_version_name_and_policy_drift(self):
        with Mirror() as mirror:
            for filename, path, value in [
                ("index.json", ["projectRepositoryMode"], "ALL"),
                ("index.json", ["workflows", "code-review", "secrets"], ["unexpected"]),
                ("index.json", ["workflows", "verify-ci", "publishedVersionId"], "changed"),
                ("index.json", ["parameters", 0, "default"], "true"),
                ("environment-baseline.json", ["credentialNames", "ci-approval"], "unexpected"),
                ("environment-baseline.json", ["projectId"], "different"),
                ("environment-baseline.json", ["activeVersions", "workflows", "verify-ci"], "changed"),
                ("agents/secure-coding.json", ["active"], False),
                ("../../spec/factory.json", ["credentials", 0, "scope"], "all"),
                ("../../spec/environment.json", ["credentials", "unused"], []),
            ]:
                target = mirror.adapter / filename
                original = target.read_bytes()
                data = read(target)
                node = data
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = value
                target.write_text(encode(data))
                with self.subTest(path=path), self.assertRaises(ValueError):
                    build(mirror.root)
                target.write_bytes(original)

    def test_readback_and_stale_inputs(self):
        with Mirror() as mirror:
            report(mirror.root)
            report(mirror.root, check=True)
            for name in ("candidate.json", "graph.json", "summary.md", "rehearsal.json"):
                output = mirror.root / "fac-out/environment" / name
                raw = output.read_bytes()
                output.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "altered"):
                    report(mirror.root, check=True)
                output.write_bytes(raw)
            self.model["activation"]["orchestrations"]["standalone-review"] = False
            (mirror.root / "spec/environment.json").write_text(encode(self.model))
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                report(mirror.root, check=True)


if __name__ == "__main__":
    unittest.main()
