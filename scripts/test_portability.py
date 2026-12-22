"""Cross-target contract, detached reader and clean installation regressions."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from check_portability import ACTIONS, ROOT, contracts
from fac_ownership import read
from fac_plan import digest
from fac_standalone import KEY, TRIAGE, compare
from github_actions.adapter import KEYS, encode, parse, project, readback, workflow
from github_actions.isolation import STAGING, install, template, verify_selection
from github_actions.planning import diagnose, incompatibilities, observe, plan
from github_actions.replay import exercise
from review_standalone import build
from review_transfer import Mirror


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = contracts(ROOT)

    def small(self, key=KEY):
        vectors = deepcopy(self.jobs[key])
        vectors["cases"] = {"command": vectors["cases"]["command"]}
        return vectors

    def test_all_paths_match_without_oracle_or_expectations(self):
        for key, count in ((KEY, 30), (TRIAGE, 24)):
            _, original, vectors = build(ROOT, key)
            self.assertEqual(self.jobs[key], vectors)
            with patch("fac_standalone.trace", side_effect=AssertionError("oracle invoked")), \
                    patch("review_standalone.trace", side_effect=AssertionError("oracle invoked")):
                raw, result = plan(vectors)
            self.assertEqual(len(result["cases"]), count)
            self.assertEqual(result["cases"], original["cases"])
            self.assertEqual(result["comparison"], "unchanged")
            self.assertFalse(result["issues"])
            self.assertFalse(result["deployable"])
            self.assertEqual(result["baseline"], result["observed"])
            self.assertEqual(result["desired"], result["observed"])
            self.assertEqual(readback(key, raw, vectors["graph"])["workflows"], vectors["graph"]["workflows"])
            self.assertTrue(set(vectors["required"]) <= result["capabilityGaps"].keys())
            changed = deepcopy(vectors)
            changed["cases"]["command"]["expected"]["visited"] = []
            self.assertIn("command", compare(changed, result["cases"], {})["mismatches"])

    def test_stable_dependency_order_across_plan_serializations(self):
        agents = [k for k in build(ROOT, KEY)[1]["dependencies"] if k.startswith("agent/")]
        self.assertEqual(len(agents), 4)
        self.assertEqual(agents, sorted(agents))

    def test_entry_shapes_and_no_automatic_event_or_checkout(self):
        for key in KEYS:
            doc = workflow(key, self.jobs[key]["graph"])
            self.assertEqual(doc["permissions"], {})
            self.assertEqual(set(doc["on"]), {"workflow_call"})
            self.assertNotIn("secrets", doc["on"]["workflow_call"])
            check = doc["jobs"]["check"]
            self.assertEqual(check["env"], {"FAC_CASE": "${{ inputs.fixture }}"})
            self.assertTrue(all("uses" not in step and "${{" not in step["run"] for step in check["steps"]))
            self.assertEqual([s["id"] for s in check["steps"]],
                             ["entry", "intake"] + (["scope"] if key == KEY else []) + ["worker"])

    def test_missing_and_cross_request_evidence(self):
        graph = self.jobs[KEY]["graph"]
        cases, expected = {}, {}
        for field in ("eventId", "requestId", "instance", "attempt", "head", "requester", "number"):
            case = deepcopy(self.jobs[KEY]["cases"]["command"]["inputs"])
            for row in case.values():
                del row["identity"][field]
            cases[field] = case
            expected[field] = "denied"
        for stage, field, outcome in (("intake", "authorized", "denied"), ("scope", "producer", "scope-blocked"),
                                      ("worker", "beforePost", "review-blocked"), ("worker", "checkout", "review-blocked"),
                                      ("worker", "final", "review-blocked"), ("scope", "identity", "scope-blocked")):
            case = deepcopy(self.jobs[KEY]["cases"]["command"]["inputs"])
            del case[stage][field]
            cases[field] = case
            expected[field] = outcome
        foreign = deepcopy(self.jobs[KEY]["cases"]["command"]["inputs"])
        for row in foreign.values():
            row["identity"]["repository"] = "different/project"
        cases["foreign"], expected["foreign"] = foreign, "denied"
        actual = exercise(KEY, graph, workflow(KEY, graph), cases)
        self.assertEqual({k: v["outcome"] for k, v in actual.items()}, expected)

    def test_untrusted_comment_cannot_inject_a_command_or_output(self):
        vector = self.small()
        vector["cases"]["command"]["inputs"]["request"]["comment.body"] = (
            "/review\n${{ secrets.IGNORED }}\n::error::injected\nresult=denied\n/fix-review")
        raw, result = plan(vector)
        self.assertNotIn("IGNORED", raw + json.dumps(result))
        self.assertEqual(result["cases"]["command"]["outcome"], "reviewed")

    def test_unsupported_gate_and_capability_loss(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/factory.json"
            spec = read(path)
            spec["orchestrations"][KEY]["gates"] = ["mandatory-approval"]
            path.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError, "Unsupported gate"):
                contracts(mirror.root)
        available = dict.fromkeys(self.jobs[KEY]["required"], True)
        del available["same-head-through-post"]
        available["final-result-provenance"] = "claimed"
        self.assertEqual(set(incompatibilities(KEY, available, ["approval"])),
                         {"same-head-through-post", "final-result-provenance", "unsupported-gate"})

    def test_limit_change_never_disappears_in_translation(self):
        with Mirror() as mirror:
            path = mirror.root / "spec/standalone.json"
            model = read(path)
            model["jobs"][KEY]["limits"]["maxActiveInstances"] = 9
            path.write_text(json.dumps(model))
            vectors = contracts(mirror.root)[KEY]
            self.assertEqual(build(mirror.root)[1]["paths"], ["/orchestration/definition/limits/maxActiveInstances"])
            vectors["cases"] = self.small()["cases"]
            _, second = plan(vectors)
            self.assertEqual(second["comparison"], "unchanged")
            self.assertIn("unsupported-intent", second["issues"])
            self.assertEqual(second["unsupportedLimits"]["maxActiveInstances"], 9)

    def test_lost_gates_and_changed_programs_are_data_only(self):
        graph = self.jobs[KEY]["graph"]
        original = workflow(KEY, graph)
        for step, flag in ((1, "requester-authorization"), (2, "final-result-provenance"),
                           (3, "same-head-through-post"), (0, "entry-selection")):
            changed = deepcopy(original)
            changed["jobs"]["check"]["steps"][step]["run"] = "raise RuntimeError('never-execute')\n"
            issues = diagnose(KEY, encode(changed).encode(), original)
            self.assertIn(flag, issues)
            with self.assertRaises(ValueError):
                project(KEY, changed)
            with self.assertRaises(ValueError):
                exercise(KEY, graph, changed, {})
        added = deepcopy(original)
        added["jobs"]["check"]["steps"].append({"id": "fix"})
        self.assertIn("unsupported-gate", diagnose(KEY, encode(added).encode(), original))
        with self.assertRaises(ValueError):
            parse(encode(original) + '"permissions": {}\n')

    def test_version_and_definition_drift_missing_and_symlink(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "snapshot"
            shutil.copytree(ACTIONS / "snapshots", folder)
            state = read(folder / "state.json")
            state["jobs"][KEY]["version"] += 1
            (folder / "state.json").write_text(json.dumps(state))
            _, different = plan(self.small(), folder)
            self.assertEqual(different["comparison"], "drift")
            self.assertEqual(set(different["issues"]), {"binding-drift"})
            path = folder / (KEY + ".yml")
            doc = parse(path.read_text())
            doc["jobs"]["check"]["steps"][-1]["run"] = "raise RuntimeError('sensitive-fixture')\n"
            path.write_text(encode(doc))
            _, drift = plan(self.small(), folder)
            self.assertIn("same-head-through-post", drift["issues"])
            self.assertNotIn("sensitive-fixture", json.dumps(drift))
            path.unlink()
            _, missing = plan(self.small(), folder)
            self.assertEqual(missing["comparison"], "unknown")
            self.assertIn("missing-observation", missing["issues"])
            path.symlink_to(ACTIONS / "snapshots" / (KEY + ".yml"))
            with self.assertRaises(ValueError):
                observe(folder, KEY)


class Isolation(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.destination = Path(folder.name).resolve() / "inactive"
        self.destination.mkdir()
        self.docs = {k: (ACTIONS / "snapshots" / (k + ".yml")).read_bytes() for k in KEYS}
        self.receipt = digest([STAGING, {k: sha256(v).hexdigest() for k, v in self.docs.items()}])

    def test_template_excludes_source_authority(self):
        sources = template(ROOT)
        self.assertFalse(any(n.startswith((".github/", "adapters/overcut/")) for n in sources))
        data = "\n".join(sources.values())
        index = read(ROOT / "adapters/overcut/index.json")
        for section in ("agents", "workflows", "orchestrations"):
            self.assertTrue(all(r["sourceId"] not in data for r in index[section].values()))
        spec = read(ROOT / "spec/factory.json")
        for marker in [*spec["repositories"]["workspaceInventory"], index["identities"]["handoffSigner"]["login"],
                       *(c["key"] for c in spec["credentials"])]:
            self.assertNotIn(marker, data)
        self.assertFalse(any(json.loads(sources["destination.json"]).values()))

    def test_staging_requires_separate_identity_and_repository(self):
        for key in STAGING:
            missing = deepcopy(STAGING)
            del missing[key]
            with self.assertRaises(ValueError):
                verify_selection(missing)
        for change in (dict(environment="production"), dict(credentialRef="inherited"),
                       dict(signer="original"), dict(target="source"), dict(token="invalid"),
                       dict(branchRules=dict(STAGING["branchRules"], bypass=True)),
                       dict(selection=dict(STAGING["selection"], optIn=False)),
                       dict(selection=dict(STAGING["selection"], id="different"))):
            with self.assertRaises(ValueError):
                install(self.destination, dict(STAGING, **change), self.docs, self.receipt)
        self.assertFalse(list(self.destination.iterdir()))

    def test_resume_and_empty_repeat(self):
        def stop(_):
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            install(self.destination, STAGING, self.docs, self.receipt, stop)
        self.assertEqual(len(list(self.destination.iterdir())), 1)
        self.assertEqual(install(self.destination, STAGING, self.docs, self.receipt), 2)
        self.assertEqual(install(self.destination, STAGING, self.docs, self.receipt), 0)
        marker = read(self.destination / "verified.json")
        self.assertFalse(marker["active"] or marker["deployable"] or marker["credentials"])

    def test_missing_completed_file_and_conflict_are_never_overwritten(self):
        install(self.destination, STAGING, self.docs, self.receipt)
        path = self.destination / (KEY + ".yml")
        path.write_text("unreviewed")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            install(self.destination, STAGING, self.docs, self.receipt)
        self.assertEqual(path.read_text(), "unreviewed")
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            install(self.destination, STAGING, self.docs, self.receipt)

    def test_wrong_approval_and_substituted_input(self):
        with self.assertRaisesRegex(ValueError, "Stale"):
            install(self.destination, STAGING, self.docs, "other")
        self.docs[KEY] = b"unapproved"
        receipt = digest([STAGING, {k: sha256(raw).hexdigest() for k, raw in self.docs.items()}])
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            install(self.destination, STAGING, self.docs, receipt)


if __name__ == "__main__":
    unittest.main()
