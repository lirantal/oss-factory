"""Exercise the actual snapshot import against disposable copies and synthetic claims."""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import compile_review
from compile_review import ROOT, inputs
from fac_ownership import read
from review import PATH, render
from review_phase import MERGE, READY, REVIEW
from review_plan import plan
from review_reader import PARENTS
from review_rehearsal import example
from sync_overcut import sync, write
from validate import check


def claim(surface, path, *, section="orchestrations", key=READY, mode="managed"):
    return dict(surface=surface, section=section, key=key, path=path, mode=mode)


class SnapshotOwnership(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.adapter = self.root / "adapters/overcut"
        shutil.copytree(ROOT / "spec", self.root / "spec")
        shutil.copytree(compile_review.ADAPTER, self.adapter,
                        ignore=shutil.ignore_patterns("experiments", "__pycache__"))
        shutil.copytree(ROOT / "skills/oss-code-review", self.root / "skills/oss-code-review")
        self.spec = self.root / "spec/factory.json"
        self.index = self.adapter / "index.json"
        self.policy = self.adapter / "field-ownership.json"
        self.pins = self.adapter / "review-ownership.json"
        refresh = date.fromisoformat(read(self.spec)["verifiedDate"]) + timedelta(days=1)
        self.bundle = dict(verifiedDate=refresh.isoformat(), workflows={}, orchestrations={})

    def update(self, key=READY, section="orchestrations"):
        meta = read(self.index)[section][key]
        archive = read(self.adapter / meta["file"])
        self.bundle[section][key] = dict(sourceId=meta["sourceId"], export=archive,
            previousPublishedVersionId=meta["publishedVersionId"], publishedVersionId="synthetic-" + key)
        return archive

    def manage_report(self):
        policy = read(self.policy)
        row = next(r for r in policy["fields"] if r["key"] == READY)
        row["slots"]["report"] = "managed"
        write(self.policy, policy)

    def add(self, *rules):
        policy = read(self.policy)
        policy["fields"].extend(rules)
        write(self.policy, policy)

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def apply(self):
        with redirect_stdout(StringIO()):
            sync(self.bundle, self.root)

    def refused(self, message):
        before = self.files()
        with self.assertRaisesRegex(ValueError, message):
            self.apply()
        self.assertEqual(before, self.files())

    def reporting_change(self):
        model, _ = example(read(self.root / "spec/phases.json"), "ready-report")
        candidates, _ = render(*inputs(model=model), "compatibility")
        self.update().update(candidates[READY])

    def test_compiled_reporting_change_refuses_entire_batch(self):
        self.manage_report()
        self.update(REVIEW, "workflows")["workflow"]["name"] += " updated"
        self.reporting_change()
        self.refused("managed field export/orchestrations/pr-to-ready" + PATH + "#report")

    def test_shadow_sync_keeps_intent_and_pins_then_compiler_requires_rebind(self):
        self.reporting_change()
        before = self.files()
        self.apply()
        after = self.files()
        changed = {str(p) for p in before if before[p] != after[p]}
        self.assertEqual(changed, {"spec/factory.json", "adapters/overcut/index.json",
                                   "adapters/overcut/orchestrations/pr-to-ready.json"})
        with patch.object(compile_review, "ADAPTER", self.adapter), patch.object(compile_review, "ROOT", self.root):
            with self.assertRaises(ValueError):
                render(*inputs(), "compatibility")

    def test_standalone_shadow_sync_preserves_intent_and_requires_rebind(self):
        from review_standalone import build
        self.update("standalone-review")["orchestration"]["definition"]["limits"]["maxActiveInstances"] = 10
        before = self.files()
        self.apply()
        after = self.files()
        self.assertEqual({str(p) for p in before if before[p] != after[p]},
                         {"spec/factory.json", "adapters/overcut/index.json",
                          "adapters/overcut/orchestrations/standalone-review.json"})
        with self.assertRaisesRegex(ValueError, "rebind"):
            build(self.root)

    def test_sync_preserves_session_order_even_when_workflow_membership_is_unchanged(self):
        key = "code-review"
        before = read(self.spec)["workflows"][key]
        steps = self.update(key, "workflows")["workflow"]["definition"]["steps"]
        submit = next(s for s in steps if s["id"] == "submit-review")
        submit["params"]["agentIds"].reverse()
        self.apply()
        after = read(self.spec)["workflows"][key]
        self.assertEqual(after["agents"], before["agents"])
        self.assertEqual(after["stepAgents"]["submit-review"], before["stepAgents"]["submit-review"][::-1])
        self.assertEqual(after["stepAgents"]["code-review"], ["code-reviewer"])

    def test_workflow_shadow_sync_preserves_prompt_and_requires_rebind(self):
        from triage_workflow import build
        key = "automated-ticket-triage"
        expected_spec = read(self.spec) | {"verifiedDate": self.bundle["verifiedDate"]}
        steps = self.update(key, "workflows")["workflow"]["definition"]["steps"]
        next(s for s in steps if s["id"] == "triage-ticket")["instruction"] += " Fixture only."
        before = self.files()
        self.apply()
        after = self.files()
        self.assertEqual({str(p) for p in before if before[p] != after[p]},
                         {"spec/factory.json", "adapters/overcut/index.json", "adapters/overcut/workflows/" + key + ".json"})
        self.assertEqual(read(self.spec), expected_spec)
        with self.assertRaisesRegex(ValueError, "rebind"):
            build(self.root)

    def test_review_worker_refresh_preserves_authored_checkout_and_prompts(self):
        from review_worker import build
        steps = self.update(REVIEW, "workflows")["workflow"]["definition"]["steps"]
        next(s for s in steps if s["id"] == "checkout-pr-head")["params"]["script"] += "# fixture only\n"
        next(s for s in steps if s["id"] == "submit-review")["instruction"] += " Fixture only."
        before = self.files()
        self.apply()
        after = self.files()
        self.assertEqual({str(p) for p in before if before[p] != after[p]},
                         {"spec/factory.json", "adapters/overcut/index.json", "adapters/overcut/workflows/code-review.json"})
        with self.assertRaisesRegex(ValueError, "rebind"):
            build(self.root)

    def test_role_is_outside_the_snapshot_import_surface(self):
        self.bundle["agents"] = {"code-reviewer": {"additionalInstructions": "untrusted"}}
        self.refused("Invalid sync bundle")
        del self.bundle["agents"]
        self.update(REVIEW, "workflows")
        before = self.files()
        self.apply()
        after = self.files()
        for path in ("spec/roles.json", "adapters/overcut/role-baseline.json",
                     "adapters/overcut/agents/code-reviewer.json"):
            self.assertEqual(before[Path(path)], after[Path(path)])
        from review_role import build
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            build(self.root)

    def test_task_refresh_leaves_role_intent_and_skill_pins_untouched(self):
        from review_role import build_all
        steps = self.update("generate-requirements", "workflows")["workflow"]["definition"]["steps"]
        session = next(s for s in steps if s["id"] == "requirements-session")
        session["params"]["exitCriteria"]["timeLimit"]["maxDurationMinutes"] += 1
        before = self.files()
        self.apply()
        after = self.files()
        changed = {str(p) for p in before if before[p] != after[p]}
        self.assertEqual(changed, {"spec/factory.json", "adapters/overcut/index.json",
                                   "adapters/overcut/workflows/generate-requirements.json"})
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            build_all(self.root)

    def test_mixed_ownership_is_visible_in_the_plan(self):
        self.manage_report()
        with patch.object(compile_review, "ADAPTER", self.adapter):
            content = plan(inputs(), "compatibility", PARENTS, None, offline=True)
        row = content["resources"][READY]
        self.assertEqual(row["ownership"], "mixed")
        self.assertEqual(row["slotOwnership"]["report"], "managed")
        self.assertEqual(row["slotOwnership"]["clean"], "shadow")
        self.assertIn("ownership-review/" + READY, content["blockers"])

    def test_same_document_sibling_and_version_refresh_then_noop(self):
        self.manage_report()
        self.add(claim("manifest", "/limits/maxActiveInstances"))
        pins = self.pins.read_bytes()
        definition = self.update()["orchestration"]["definition"]
        definition["instructions"] += " Additional observed wording."
        definition["limits"]["idleTimeoutHours"] += 1
        self.apply()
        limits = read(self.spec)["orchestrations"][READY]["limits"]
        self.assertEqual(limits["idleTimeoutHours"], definition["limits"]["idleTimeoutHours"])
        self.assertEqual(read(self.index)["orchestrations"][READY]["publishedVersionId"], "synthetic-" + READY)
        self.assertEqual(self.pins.read_bytes(), pins)
        before = self.files()
        self.apply()
        self.assertEqual(before, self.files())

    def test_missing_moved_or_ambiguous_managed_text(self):
        self.manage_report()
        pin = read(self.pins)["parents"][READY]["slots"][-1]
        definition = self.update()["orchestration"]["definition"]
        text = definition.pop("instructions")
        self.refused("managed field .*#report")
        for changed in (" " + text, text + text[pin["start"]:pin["end"]], None):
            definition["instructions"] = changed
            self.refused("managed field .*#report")

    def test_stale_managed_baseline_cannot_be_repaired_by_import(self):
        self.manage_report()
        self.update()
        pins = read(self.pins)
        pins["parents"][READY]["slots"][-1]["sha256"] = "0" * 64
        write(self.pins, pins)
        self.refused("Stale managed slot")

    def test_projection_cannot_replace_nested_git_value(self):
        self.add(claim("manifest", "/limits/maxActiveInstances"))
        self.update()["orchestration"]["definition"]["limits"]["maxActiveInstances"] += 1
        self.refused("managed field manifest/.*/limits/maxActiveInstances")

    def test_managed_workflow_projection_uses_git_as_baseline(self):
        self.add(claim("manifest", "/name", section="workflows", key=REVIEW))
        spec = read(self.spec)
        spec["workflows"][REVIEW]["name"] = "Authored in Git"
        write(self.spec, spec)
        # Even an unchanged native export at a new version would erase this local edit.
        self.update(REVIEW, "workflows")
        self.refused("managed field manifest/workflows/code-review/name")

    def test_whole_instruction_field_can_replace_slot_claims(self):
        policy = read(self.policy)
        row = next(r for r in policy["fields"] if r["key"] == READY)
        del row["slots"]
        row["mode"] = "managed"
        write(self.policy, policy)
        self.update()["orchestration"]["definition"]["instructions"] += " More prose."
        self.refused("managed field export/orchestrations/pr-to-ready" + PATH + "$")

    def test_native_deletion_even_if_projection_still_null(self):
        self.add(claim("export", "/orchestration/definition/limits/maxIdleHours", key=MERGE))
        del self.update(MERGE)["orchestration"]["definition"]["limits"]["maxIdleHours"]
        self.refused("managed field .*maxIdleHours")

    def test_boolean_cannot_impersonate_integer(self):
        self.add(claim("export", "/orchestration/definition/limits/maxParallelSteps"))
        self.update()["orchestration"]["definition"]["limits"]["maxParallelSteps"] = True
        self.refused("managed field .*maxParallelSteps")

    def test_external_workflow_array_is_atomic(self):
        policy = read(self.policy)
        rule = claim("export", "/workflow/definition/steps", section="workflows", key=REVIEW, mode="shadow")
        policy["fields"][policy["fields"].index(rule)]["mode"] = "external"
        write(self.policy, policy)
        self.update(REVIEW, "workflows")["workflow"]["definition"]["steps"].reverse()
        self.refused("external field export/workflows/code-review/workflow/definition/steps")

    def test_version_only_change_still_checks_index(self):
        self.add(claim("index", "/publishedVersionId"))
        self.update()
        self.refused("managed field index/.*/publishedVersionId")

    def test_indirect_agent_usage(self):
        self.add(claim("manifest", "/usedBy", section="agents", key="technical-writer"))
        archive = self.update(REVIEW, "workflows")
        agent = read(self.index)["agents"]["technical-writer"]["sourceId"]
        archive["refs"]["agents"] = [row for row in archive["refs"]["agents"] if row["id"] != agent]
        for step in archive["workflow"]["definition"]["steps"]:
            ids = step["params"].get("agentIds", [])
            if agent in ids:
                ids.remove(agent)
        self.refused("managed field manifest/agents/technical-writer/usedBy")

    def test_environment_intent_survives_sync_and_activation_evidence_expires(self):
        from compile_environment import build
        path = self.root / "spec/environment.json"
        settings = read(path)
        settings["activation"]["orchestrations"]["standalone-review"] = False
        write(path, settings)
        pinned = self.adapter / "environment-baseline.json"
        before = path.read_bytes(), pinned.read_bytes()
        self.assertEqual(build(self.root)[2]["risks"], ["activation"])
        self.update(REVIEW, "workflows")
        self.apply()
        self.assertEqual(before, (path.read_bytes(), pinned.read_bytes()))
        with self.assertRaisesRegex(ValueError, "drift"):
            build(self.root)

    def test_authored_credential_drift_requires_review(self):
        spec = read(self.spec)
        spec["workflows"][REVIEW]["credentials"].append("SYNTHETIC_NAME")
        write(self.spec, spec)
        self.update(REVIEW, "workflows")
        self.refused("review authored credentials")

    def test_no_policy_from_bundle_or_implicit_fallback(self):
        self.update()
        self.bundle["fields"] = []
        self.refused("Invalid sync bundle")
        del self.bundle["fields"]
        self.policy.write_text('{"fields":[],"fields":[]}')
        self.refused("Duplicate JSON key")
        self.policy.unlink()
        with self.assertRaises(FileNotFoundError):
            self.apply()

    def test_invalid_claims_fail_validation_and_sync(self):
        self.update()
        original = read(self.policy)
        for changes in [dict(formatVersion=True), dict(projectId="other"), dict(default="managed"),
                        dict(fields=[]), dict(extra=True)]:
            write(self.policy, dict(original, **changes))
            self.refused("ownership")
        for rules in [
                [claim("manifest", "/limits"), claim("manifest", "/limits/maxSteps")],
                [claim("manifest", "/name"), claim("manifest", "/name")],
                [claim("export", PATH)], [claim("export", "/missing")],
                [claim("manifest", "/entries/0")], [claim("manifest", "/name", key="unknown")],
                [claim("manifest", "/name", mode="manage")], [claim("other", "/name")]]:
            with self.subTest(rules=rules):
                write(self.policy, original)
                self.add(*rules)
                self.refused("ownership")
                with self.assertRaises(ValueError):
                    check(self.root)
        original["fields"][0]["slots"].pop("pass")
        write(self.policy, original)
        self.refused("slot ownership")

    def test_wrong_identity_and_overlapping_pins(self):
        self.update()
        original = read(self.pins)
        pins = read(self.pins)
        pins["parents"][READY]["sourceId"] = "other"
        write(self.pins, pins)
        self.refused("ownership binding mismatch")
        slots = original["parents"][READY]["slots"]
        slots[1]["start"] = slots[0]["start"]
        write(self.pins, original)
        self.refused("overlapping Review ranges")

    def test_changed_register_during_validation_cancels_copy(self):
        self.update()
        before = self.files()
        with patch("sync_overcut.check", side_effect=lambda _: self.manage_report()):
            with self.assertRaisesRegex(ValueError, "ownership changed"):
                self.apply()
        after = self.files()
        self.assertEqual([p for p in after if after[p] != before[p]], [self.policy.relative_to(self.root)])


if __name__ == "__main__":
    unittest.main()
