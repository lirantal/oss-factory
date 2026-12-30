"""Check spec projection and reproducibility without a browser or a network."""

import base64
import json
import tempfile
import unittest
from pathlib import Path
import sys


EXPLORER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPLORER))
from build import build, to_snapshot  # noqa: E402
from preview import preview, CALLERS


SPEC = EXPLORER.parent / "spec" / "factory.json"


class ExplorerBuildTest(unittest.TestCase):
    def test_reproducible_public_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build(SPEC, root / "first")
            build(SPEC, root / "second")
            first = {p.name: p.read_bytes() for p in (root / "first").iterdir()}
            second = {p.name: p.read_bytes() for p in (root / "second").iterdir()}
            self.assertEqual(first, second)
            self.assertEqual(set(first), {
                "index.html", "styles.css", "app.js", "phases.html", "phases.css", "phases.js", "phase-model.js", "canvas-model.js", "phase-details.js", "canvas.js", "flows.js", "pr-layers.js", "swimlanes.js", "full-lanes.js", "components.js", "relationships.js", "pencil.js", "snapshot.js", ".nojekyll",
            })
            fonts = EXPLORER / "fonts"
            self.assertIn(base64.b64encode((fonts / "PatrickHand-Regular.ttf").read_bytes()), first["pencil.js"])
            self.assertIn(json.dumps((fonts / "OFL.txt").read_text(encoding="utf-8")).encode(), first["pencil.js"])
            saved = json.loads(first["snapshot.js"].decode().split(" = ", 1)[1].strip().rstrip(";"))
            policy = saved["runPolicy"]
            self.assertEqual(set(policy), {"verified", "workflows"})
            self.assertEqual(policy["workflows"], sorted(json.loads(SPEC.read_text())["workflows"]))
            self.assertNotIn(b"SNYK_FIREWALL_", first["snapshot.js"])
            for private in (b"fac-registry.invalid", b"overcut.ai/", b"GITHUB_ISSUE_AUTOMATION_TOKEN", b"SNYK_TOKEN"):
                self.assertNotIn(private, first["snapshot.js"])

    def test_preview_projects_only_safe_state(self):
        content = dict(resources={}, source={"revision": "a" * 40}, mode="compatibility",
                       evidence="offline", baselineDate="2026-12-21", blockers=["private-canary"],
                       impact=dict(pinnedConsumers=[], dependencies={k: [] for k in CALLERS}))
        for key in CALLERS:
            content["resources"][key] = dict(baselineToDesired={"count": 0}, observed=None,
                                             instructions="private-canary")
        artifact = dict(content=content, observedAt=None, createdAt="2026-12-21T00:00:00Z")
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            preview(artifact, folder)
            page = (folder / "review.html").read_text()
            self.assertNotIn("private-canary", page)
            self.assertEqual(page.count("Matches baseline"), 3)
            self.assertIn("Unknown", page)
            self.assertIn("Candidate plan", (folder / "index.html").read_text())
            self.assertIn('new URL("index.html",location.href)', (folder / "phases.html").read_text())
            self.assertIn('"candidate":true', (folder / "snapshot.js").read_text())
            for _, view in CALLERS.values():
                self.assertIn(f"index.html?view={view}&amp;mode=phases&amp;node=review", page)

            self.assertNotIn("severityProposal", (folder / "snapshot.js").read_text())
            content["proposal"] = "review-severity"
            preview(artifact, folder)
            self.assertIn("Check prior open threads", (folder / "review.html").read_text())
            self.assertNotIn("severityProposal", (folder / "snapshot.js").read_text())
            self.assertNotIn("private-canary", (folder / "snapshot.js").read_text())
            del content["proposal"]
            content["evidence"] = "operator-receipt"
            content["resources"]["pr-to-ready"].update(
                observed={"issues": []}, baseline="a", observedPayload="b", baselineToObserved=None)
            preview(artifact, folder)
            page = (folder / "review.html").read_text()
            self.assertIn("Operator receipt · unverified", page)
            self.assertIn("Content differs", page)
            self.assertNotIn("private-canary", page)

    def test_declared_scopes_exclude_credential_identifiers_and_private_fields(self):
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        for grant in spec["credentials"]:
            grant["private"] = "never-project-this-fixture"
        snapshot = to_snapshot(spec)
        workflows = {w["id"]: w for w in snapshot["workflows"]}
        self.assertEqual(workflows["code-review"]["declaredAccess"], [])
        scope = workflows["assess-repository-scope"]["declaredAccess"][0]
        self.assertIn("issues", scope["readWrite"])
        for grant in spec["credentials"]:
            self.assertNotIn(grant["key"], json.dumps(snapshot))
        self.assertNotIn("never-project-this-fixture", json.dumps(snapshot))

    def test_merge_outcomes_use_the_portable_catalog(self):
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        catalog = json.loads((SPEC.parent / "pr-merge-outcomes.json").read_text(encoding="utf-8"))
        merge = to_snapshot(spec)["prToMerge"]
        outcomes = merge["outcomes"]
        self.assertEqual([{k: v for k, v in row.items() if k != "dispositionLabel"} for row in outcomes],
                         catalog["outcomes"])
        by_id = {row["id"]: row for row in outcomes}
        self.assertEqual(by_id["ci-pending"]["dispositionLabel"], "Bounded retry")
        self.assertEqual(by_id["revision-changed"]["dispositionLabel"], "Fresh request")
        self.assertIn({"from": "fix-review-comments", "to": "verify-and-merge-pr-to-main", "when": "no-changes"},
                      merge["routes"])

    def test_repository_inventory_stays_out_of_the_explorer(self):
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        self.assertEqual(to_snapshot(spec)["repositories"], {
            "securityScanScope": spec["repositories"]["securityScanScope"]
        })

    def test_agent_inventory_and_ordered_step_assignments(self):
        spec = json.loads(SPEC.read_text())
        spec["agents"]["fixture"] = dict(name="Unassigned", usedBy=[], instructions="private-canary")
        snapshot = to_snapshot(spec)
        self.assertEqual(snapshot["agents"].keys(), spec["agents"].keys())
        self.assertEqual(snapshot["agents"]["fixture"], {"name": "Unassigned", "usedBy": []})
        self.assertNotIn("private-canary", json.dumps(snapshot))
        for workflow in snapshot["workflows"]:
            source = spec["workflows"][workflow["id"]]
            self.assertEqual(workflow["agentIds"], source["agents"])
            self.assertEqual({s["name"]: s["agentIds"] for s in workflow["steps"] if s["agentIds"]},
                             source["stepAgents"])
        review = next(w for w in snapshot["workflows"] if w["id"] == "code-review")
        self.assertEqual(review["steps"][-1]["agentIds"],
                         ["code-reviewer", "senior-developer", "technical-writer"])

    def test_spec_changes_reach_the_snapshot(self):
        spec = json.loads(SPEC.read_text(encoding="utf-8"))
        spec["orchestrations"]["standalone-review"]["entries"][0]["event"] = "fixture_event"
        spec["workflows"]["code-review"]["executionOrder"].append(
            {"key": "record-fixture-verdict", "kind": "script"}
        )
        spec["orchestrations"]["pr-to-ready"]["limits"]["maxSteps"] = 8
        spec["orchestrations"]["pr-to-ready"]["routes"][0]["when"] = "fixture-finding"
        snapshot = to_snapshot(spec)
        review = next(row for row in snapshot["workflows"] if row["id"] == "code-review")
        self.assertEqual(review["requestTriggers"][0]["event"], "fixture_event")
        self.assertEqual(review["steps"][-1], {"name": "record-fixture-verdict", "action": "script", "agentIds": []})
        self.assertEqual(snapshot["prToReady"]["limits"]["steps"], 8)
        self.assertEqual(snapshot["prToReady"]["routes"][0]["when"], "fixture-finding")


if __name__ == "__main__":
    unittest.main()
