"""Offline compiler and observation fixtures. No platform client or executing prompts."""
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from compile_review import build, inputs, ROOT
from review_phase import ISSUE, MERGE, READY, resolve
from review import PATH, PROJECT, parse, render
from review_compare import compare, differences


def instructions(doc):
    return doc["orchestration"]["definition"]["instructions"]


class Reader:
    def __init__(self, index, archives):
        self.calls = []
        self.rows, self.exports = {}, {}
        for key, data in archives.items():
            row = index["orchestrations"][key]
            identity = row["sourceId"]
            self.rows[identity] = dict(id=identity, projectId=PROJECT, currentVersionId=row["publishedVersionId"],
                                       active=True, hasUnpublishedChanges=False)
            self.exports[identity] = parse(data)

    def __call__(self, method, project, orchestrationId, **kwargs):
        self.calls.append((method, orchestrationId))
        if project == PROJECT:
            if method == "get_orchestration" and not kwargs:
                return self.rows[orchestrationId]
            if method == "export_orchestration" and kwargs == {"committed": True}:
                return {"json": json.dumps(self.exports[orchestrationId])}
        raise AssertionError("Unexpected operation or draft export")


class Pilot(unittest.TestCase):
    def setUp(self):
        self.graph, self.spec, self.index, self.reg, self.archives = inputs()
        self.model = parse((ROOT / "spec/phases.json").read_bytes())
        self.reader = Reader(self.index, self.archives)
        self.ready = self.index["orchestrations"][READY]["sourceId"]

    def compile(self, mode="compatibility"):
        graph = resolve(self.spec, self.model)
        graph["severity"] = self.graph["severity"]
        return render(graph, self.spec, self.index, self.reg, self.archives, mode)

    def compare(self, reader=None):
        return compare(reader or self.reader, self.index, self.archives, self.compile()[0])

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as root, redirect_stdout(StringIO()), \
                patch("socket.socket", side_effect=AssertionError("network")):
            def run(folder):
                folder.mkdir()
                build(folder)
                return {f.name: f.read_bytes() for f in (folder / "fac-out").iterdir()}
            files = run(Path(root)/"a")
            self.assertEqual(files, run(Path(root)/"b"))
            for key, data in self.archives.items():
                self.assertEqual(files[key + ".json"], data)
        self.assertFalse(self.reader.calls)

    def test_merge_composition(self):
        from merge_ci import compose
        docs = {key: parse(data) for key, data in self.archives.items()}
        self.assertEqual(compose(self.graph, self.index, docs), docs[MERGE])
        ready = docs[READY]["orchestration"]["definition"]
        ready["instructions"] += " After scope passes, run Verify CI directly."
        with self.assertRaises(ValueError):
            compose(self.graph, self.index, docs)

    def test_complete_exports(self):
        for key, doc in self.compile()[0].items():
            self.assertEqual(differences(parse(self.archives[key]), doc), [])
        docs, sources = self.compile("composed")
        self.assertEqual(set(docs), {ISSUE, READY, MERGE})
        for k, doc in docs.items():
            baseline = parse(self.archives[k])
            self.assertEqual(differences(baseline, doc), [PATH])
            old, new = instructions(baseline), instructions(doc)
            a = b = 0
            changed = []
            for span in sources[k][PATH]:
                self.assertEqual((a, b), (span["baseline"][0], span["candidate"][0]))
                x, y = span["baseline"][1], span["candidate"][1]
                if old[a:x] != new[b:y]:
                    changed.append(span["slot"])
                a, b = x, y
            self.assertEqual((a, b), (len(old), len(new)))
            self.assertEqual(changed, ["pass"])
            self.assertEqual(new.count("once directly after"), 1)
            self.assertIn("exact current head", new)
        for key, evidence in {
            ISSUE: ["findings_persist", "rerun verification at the new head", "Review the changed head again"],
            READY: ["Never start a sixth", "direct successor", "fresh authorization", "Never merge"],
            MERGE: ["at most five combined fix attempts", "one additional wait window", "exact-SHA merge", "GitHub merge commit SHA"],
        }.items():
            for clause in evidence:
                self.assertIn(clause, instructions(docs[key]))

    def test_mutations(self):
        for mode in ("compatibility", "composed"):
            with self.subTest(mode=mode):
                self.setUp()
                self.check_mutations(mode)

    def check_mutations(self, mode):
        originals, _ = self.compile(mode)
        self.model["definitions"]["review"]["pass"]["eligibility"] = "reproduced-clear-scoped-current"
        shared, _ = self.compile(mode)
        self.model["delivery"][READY]["review"]["report"] = "include-check-links"
        ready, _ = self.compile(mode)
        for key in originals:
            before = instructions(originals[key])
            self.assertEqual(differences(originals[key], shared[key]), [PATH])
            self.assertEqual(instructions(shared[key]).replace("reproduced, actionable", "actionable"), before)
            self.assertEqual(differences(shared[key], ready[key]), [PATH] if key == READY else [])
        self.assertIn("outstanding checks with check links", instructions(ready[READY]))
        self.spec["orchestrations"]["standalone-review"]["workflows"].append("fix-review-comments")
        with self.assertRaises(ValueError):
            self.compile()

    def test_invalid(self):
        for mutate in [
            lambda: self.model.update(formatVersion=2),
            lambda: self.spec["merge"].update(maxFixPasses=2),
            lambda: self.reg.update(formatVersion=True),
            lambda: self.model["definitions"]["review"]["pass"].update(maxFixes=2),
            lambda: self.model["definitions"]["review"]["pass"]["evidence"].remove("head"),
            lambda: self.model["delivery"][MERGE]["review"].update(extraWaitWindows=2),
            lambda: self.model["delivery"][READY]["review"].update(entry="in-scope-main"),
            lambda: self.model["delivery"][ISSUE]["review"].pop("security"),
            lambda: self.spec["orchestrations"][READY]["routes"].pop(),
            lambda: self.reg["parents"][READY]["slots"][1].update(start=0),
            lambda: self.reg["parents"][ISSUE]["slots"].reverse(),
            lambda: self.index["workflows"]["code-review"].update(sourceId=self.index["workflows"]["verify-ci"]["sourceId"]),
            lambda: self.index["workflows"].pop("code-review"),
            lambda: self.archives.update({READY: self.archives[READY] + b" "}),
        ]:
            self.setUp()
            mutate()
            with self.assertRaises((ValueError, KeyError)):
                self.compile()
        with self.assertRaises(ValueError):
            parse('{"x":1,"x":2}')

    def test_policy_traces(self):
        # Synthetic expectations for supervisor choices, never a dispatch implementation.
        issue, ready, merge = [self.graph["parents"][k] for k in (ISSUE, READY, MERGE)]

        def route(parent, worker, condition):
            return [r["to"] for r in parent["transitions"] if r["from"] == worker and r["when"] == condition]

        for fixer in ready["fixers"]:
            self.assertEqual(route(ready, fixer, "confirmed-push"), ["verify-ci"])
            self.assertEqual(route(ready, fixer, "fork-permission-denied"), ["deliver-fork-fix"])
            self.assertFalse(route(ready, fixer, "patch"))
        self.assertEqual(route(ready, "deliver-fork-fix", "verified-fork-push"), ["verify-ci"])
        self.assertEqual(route(ready, "verify-ci", "ci-green"), ["code-review"])
        self.assertEqual(ready["policy"]["entry"], "green-current-head")
        for parent, history in [(ready, ["fix-ci-failures", "fix-review-comments"] * 2 + ["fix-ci-failures"]),
                                (merge, ["fix-review-comments", "fix-ci-failures"] * 2 + ["fix-review-comments"])]:
            left = parent["fixLimit"]
            for worker in history:
                self.assertGreater(left, 0)
                self.assertIn(worker, parent["fixers"])
                left -= 1
            self.assertEqual(left, 0)
        verifier = merge["policy"]["clean"]
        self.assertEqual(route(merge, verifier, "head-changed"), [])
        self.assertEqual(route(merge, verifier, "checks-still-pending-and-additional-window-available"), [verifier])
        self.assertEqual(merge["policy"]["extraWaitWindows"], 1)
        self.assertEqual(route(issue, "code-review", "marked-paperlens-remediation"), ["snyk-evo-verify-security-fix"])
        self.assertEqual(issue["policy"]["security"], "verify-marked-current-head")
        self.assertEqual(issue["policy"]["patch"], "await-application")
        self.assertEqual(issue["policy"]["pushed"], "code-review")
        self.assertEqual(merge["fixers"], ready["fixers"])
        self.assertEqual(merge["policy"]["patch"], ready["policy"]["patch"])
        if self.spec["merge"].get("reassessVerifiedFixes"):
            collector, validator = "collect-intake-security", "validate-intake-security"
            self.assertEqual(merge["policy"]["pushed"], collector)
            for worker in (*merge["fixers"], "deliver-fork-fix"):
                self.assertEqual(route(merge, worker, "verified-fix-delivery"), [collector])
            self.assertEqual(route(merge, validator, "verified-fix-intake-clear"), ["verify-ci"])
            self.assertEqual(route(merge, validator, "verified-fix-intake-blocked"), [verifier])
            self.assertEqual(route(merge, "fix-review-comments", "no-changes"), [verifier])
            self.assertEqual(route(ready, "fix-review-comments", "no-changes"), [])
        else:
            self.assertEqual(merge["transitions"][:-2], ready["transitions"])
            self.assertEqual(merge["policy"]["pushed"], "verify-ci")
        docs, _ = self.compile()
        self.assertIn("run Fix Review Comments with its exact blockers, then Code Review, then verification again",
                      instructions(docs[ISSUE]))
        self.assertIn("After the second waiting result", instructions(docs[MERGE]))
        self.assertIn("If the head changes outside confirmed delivery, stop for fresh authorization",
                      instructions(docs[READY]))

    def test_observation(self):
        result = self.compare()
        self.assertEqual(len(self.reader.calls), 12)
        for row in result.values():
            self.assertEqual(row["baselineToLive"], [])
            self.assertEqual(row["liveToCandidate"], [])
        self.reader.rows[self.ready].update(active=False, hasUnpublishedChanges=True, currentVersionId="next")
        row = self.compare()[READY]
        self.assertTrue(row["versionChanged"] and row["draft"] and not row["active"])
        self.assertEqual(row["baselineToLive"], [])
        self.reader.exports[self.ready]["orchestration"]["definition"].update(gates=[{}], unknown="private-canary")
        row = self.compare()[READY]
        self.assertEqual(row["baselineToLive"], ["/orchestration/definition/gates", "/orchestration/definition/unknown"])
        self.assertNotIn("private-canary", str(row))
        self.reader.exports[self.ready]["refs"]["workflows"].pop()
        with self.assertRaises(ValueError):
            self.compare()

    def test_refuse_incomplete(self):
        for call in (3, 10):
            self.reader = Reader(self.index, self.archives)
            def moving(*args, **kwargs):
                row = self.reader(*args, **kwargs)
                return dict(row, currentVersionId="moved") if len(self.reader.calls) == call else row
            with self.assertRaises(ValueError):
                self.compare(moving)
        def draft(*args, **kwargs):
            return dict(self.reader(*args, **kwargs), committed=False)
        with self.assertRaises(ValueError):
            self.compare(draft)
        del self.reader.exports[self.ready]["orchestration"]["definition"]["instructions"]
        with self.assertRaises(ValueError):
            self.compare()
        self.reader.rows[self.ready]["projectId"] = "other"
        with self.assertRaises(ValueError):
            self.compare()
        for method in ("export_orchestration", "publish"):
            with self.assertRaises(AssertionError):
                self.reader(method, PROJECT, self.ready)


if __name__ == "__main__":
    unittest.main()
