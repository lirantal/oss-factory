"""No credentials, network or writes to indexed exports."""
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import plan_review
from compile_review import inputs
from fac_plan import classify, digest, package, timestamp, verify
from review import PROJECT, render
from review_impact import dependency_changes, impacts, risks
from review_plan import plan
from review_reader import collect, PARENTS
from review_phase import ISSUE, MERGE, READY


class Transport:
    """Only these five operations are allowed. Use short pages even at a larger requested size."""
    def __init__(self, index, archives):
        self.calls, self.rows, self.exports = [], {}, {}
        for kind in ("orchestrations", "workflows"):
            self.rows[kind] = {r["sourceId"]: dict(id=r["sourceId"], projectId=PROJECT, active=True,
                hasUnpublishedChanges=False, currentVersionId=r["publishedVersionId"]) for r in index[kind].values()}
        for key, data in archives.items():
            self.exports[index["orchestrations"][key]["sourceId"]] = data

    def __call__(self, method, project, **args):
        self.calls.append(method)
        if project != PROJECT:
            raise AssertionError("wrong project")
        if method in ("list_workflows", "list_orchestrations"):
            kind = method[5:]
            rows = list(self.rows[kind].values())
            start = args["skip"]
            return {"result" if kind == "workflows" else kind: rows[start:start + 4]}
        if method in ("get_workflow", "get_orchestration"):
            kind = method[4:]
            return self.rows[kind + "s"][args[kind + "Id"]]
        if method == "export_orchestration" and args.get("committed") is True:
            return {"json": self.exports[args["orchestrationId"]]}
        raise AssertionError("unexpected call")


class Planning(unittest.TestCase):
    def setUp(self):
        self.args = inputs()
        self.graph, self.spec, self.index, _, archives = self.args
        self.transport = Transport(self.index, archives)
        self.data = collect(self.transport, self.index)

    def run_plan(self, mode="compatibility", keys=PARENTS):
        return plan(self.args, mode, keys, self.data)

    def test_classification(self):
        for values, label in [
            (("a", "a", "a"), "unchanged"), (("a", "b", "a"), "intended"),
            (("a", "a", "b"), "drift"), (("a", "b", "c"), "conflict"),
            (("a", "b", "b"), "converged-externally"), (("a", "b", None), "unknown"),
            ((None, "b", "b"), "unmanaged"), (("a", None, "a"), "unknown"),
        ]:
            self.assertEqual(classify(*values), label)
        self.assertEqual(classify("a", "b", "c", supported=False), "unsupported")
        self.assertNotEqual(digest({"value": False}), digest({"value": 0}))

    def test_noop_and_repeat(self):
        with patch("socket.socket", side_effect=AssertionError("network")):
            before = self.run_plan()
            self.assertFalse(before["blockers"] or before["operations"] or before["writable"])
            self.assertEqual(before, self.run_plan())
            now = timestamp()
            first = package(before, now, self.data["observedAt"])
            second = package(before, now + timedelta(seconds=1), self.data["observedAt"])
            self.assertEqual(first["fingerprint"], second["fingerprint"])
            verify(first, before, self.data["observedAt"], now)
            with self.assertRaises(ValueError):
                verify(first, before, self.data["observedAt"], now + timedelta(hours=1))
            first["content"]["mode"] = "forged"
            with self.assertRaises(ValueError):
                verify(first, self.run_plan(), self.data["observedAt"], now)

    def test_closure(self):
        result = self.run_plan("composed", [ISSUE])
        self.assertIn("partial-selection", result["blockers"])
        self.assertEqual(result["impact"]["pinnedConsumers"], ["deliver-fork-fix", "verify-ci"])
        self.assertEqual(len(result["operations"]), 3)
        self.assertTrue(all(op["action"] == "review-instructions" for op in result["operations"]))
        self.assertEqual(result["impact"]["pins"]["verify-ci"][READY], 8)
        self.assertEqual(result["impact"]["pins"]["deliver-fork-fix"][READY], 8)
        self.assertEqual(result["impact"]["affected"], sorted([*PARENTS, "deliver-fork-fix", "verify-ci"]))
        self.data["workflows"]["code-review"]["hasUnpublishedChanges"] = True
        result = self.run_plan()
        self.assertIn("dependency-draft/code-review", result["blockers"])
        self.assertIn("standalone-review", result["impact"]["affected"])
        self.assertNotIn("standalone-fix-review", result["impact"]["affected"])
        impacted = impacts(self.graph, self.index, self.spec, ["credential/GITHUB_CI_AUTOMATION_TOKEN"])
        self.assertIn(READY, impacted["affected"])

    def test_dependency_changes(self):
        locked = {"formatVersion": 1, "fingerprints": {"agent/code-reviewer": "old", "verify-ci": "old"}}
        changes = dependency_changes({"agent/code-reviewer": "new", "policy/access": "new"}, locked)
        self.assertIn("permissions", changes["policy/access"])
        self.assertIn("model", changes["agent/code-reviewer"])
        self.assertIn("checks", changes["verify-ci"])
        result = plan(self.args, "compatibility", [ISSUE], None, offline=True, local_changes=changes)
        self.assertIn("unreviewed-dependencies", result["blockers"])
        self.assertIn("partial-selection", result["blockers"])
        self.assertFalse(result["operations"])

    def test_moving_or_incomplete(self):
        self.assertGreater(self.transport.calls.count("list_workflows"), 4)
        for fault in ("missing", "duplicate", "draft", "moving", "dependency"):
            def broken(method, project, **kw):
                response = self.transport(method, project, **kw)
                if method == "list_workflows" and kw["skip"] == 4:
                    if fault == "missing":
                        return {"result": []}
                    if fault == "duplicate":
                        return {"result": response["result"] * 2}
                if method == "export_orchestration":
                    if fault == "draft":
                        return dict(response, committed=False)
                    if fault == "moving":
                        self.transport.rows["orchestrations"][kw["orchestrationId"]]["active"] = False
                    if fault == "dependency":
                        next(iter(self.transport.rows["workflows"].values()))["currentVersionId"] = "next"
                return response
            with self.subTest(fault=fault), self.assertRaises((ValueError, KeyError)):
                collect(broken, self.index)
        for method in ("update_orchestration", "trigger_workflow", "export_orchestration"):
            with self.assertRaises(AssertionError):
                self.transport(method, PROJECT)

    def test_version_and_unknown(self):
        row = self.data["parents"][MERGE]
        row.update(currentVersionId="different", active=False, hasUnpublishedChanges=True)
        result = self.run_plan()
        self.assertEqual(result["resources"][MERGE]["classification"], "unchanged")
        for issue in ("version", "draft", "inactive"):
            self.assertIn("parent-" + issue + "/" + MERGE, result["blockers"])
        row["payload"]["_formatVersion"] = "future"
        self.assertIn("unsupported/" + MERGE, self.run_plan()["blockers"])
        unknown = plan(self.args, "compatibility", PARENTS, None)
        self.assertIn("missing-observation", unknown["blockers"])
        self.assertEqual(unknown["resources"][READY]["classification"], "unknown")

    def test_drift_conflict_and_convergence(self):
        row = self.data["parents"][ISSUE]
        row["payload"]["orchestration"]["definition"]["instructions"] = "private-canary"
        self.assertIn("drift/" + ISSUE, self.run_plan()["blockers"])
        self.assertIn("conflict/" + ISSUE, self.run_plan("composed")["blockers"])
        self.assertNotIn("private-canary", json.dumps(self.run_plan()))
        row["payload"] = render(*self.args, "composed")[0][ISSUE]
        result = self.run_plan("composed")
        self.assertIn("converged-externally/" + ISSUE, result["blockers"])
        self.assertNotIn(ISSUE, [op["resource"] for op in result["operations"]])
        self.assertEqual(set(risks(["/orchestration/definition/" + k for k in
            ("instructions", "entryTriggers", "autoApprove", "defaultModelKey")])),
            {"prompt", "branch-selection", "checks", "trigger-breadth", "target-repositories",
             "permissions", "model", "provider-defaults"})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder, patch("plan_review.ROOT", Path(folder)), \
                patch("plan_review.source", return_value={"revision": "fixture"}), redirect_stdout(StringIO()) as out:
            run = plan_review.main
            # An isolated Issue edit exercises exit 1 without a pinned Ready update.
            def issue_only(*args, **kwargs):
                docs, sources = render(*args, **kwargs)
                docs[ISSUE]["orchestration"]["definition"]["instructions"] += " Synthetic change."
                return docs, sources
            with patch("review_plan.render", side_effect=issue_only):
                self.assertEqual(run(["--offline"]), 1)
            self.assertEqual(run(["--offline"]), 0)
            file = Path(folder) / "fac-out/plan.json"
            self.assertEqual(run(["--offline", "--verify", str(file)]), 0)
            file.write_text("{}")
            self.assertEqual(run(["--offline", "--verify", str(file)]), 2)
            self.assertEqual(run([]), 2)
            with tempfile.TemporaryDirectory() as private:
                data = Path(private) / "capture.json"
                for invalid in ({"private-canary": True}, dict(self.data, inventory={}),
                                dict(self.data, observedAt="2020-01-01T00:00:00Z"),
                                dict(self.data, projectId="wrong")):
                    data.write_text(json.dumps(invalid))
                    self.assertEqual(run(["--observation", str(data)]), 2)
                data.write_text(json.dumps(self.data))
                self.assertEqual(run(["--observation", str(data)]), 0)
                self.assertEqual(run(["--observation", str(data), "--mode", "composed"]), 2)
            self.assertNotIn("private-canary", out.getvalue())
            self.assertNotIn(PROJECT, out.getvalue())


if __name__ == "__main__":
    unittest.main()
