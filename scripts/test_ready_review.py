"""Offline production receipt and git-hunk checks, without access to GitHub."""
from contextlib import chdir
from hashlib import sha256
from pathlib import Path
import json
import os
import runpy
import sys
from unittest.mock import patch
import subprocess
import tempfile
import unittest

ADAPTER = Path(__file__).resolve().parents[1] / "adapters/overcut"
guard = runpy.run_path(str(ADAPTER / "scripts/ready-review.py"))


class ReviewScope(unittest.TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.pr = dict(base=dict(repo=dict(full_name="sample/project")), head=dict(sha=self.head),
                       number=110, state="open", draft=False, labels=[dict(name="pr-to-ready-authorized")])
        bot = dict(type="Bot", login="overcut-ai[bot]", id=214991067)
        marker = sha256(("instance/" + self.head).encode()).hexdigest()
        self.review = dict(id=9, user=bot, commit_id=self.head, submitted_at="2026-12-21T12:00:00Z",
                           state="COMMENTED", body="Summary\n<!-- fac-review " + marker + " -->")
        self.reviews = [self.review]
        self.high = dict(user=bot, commit_id=self.head, original_commit_id=self.head, id=7,
                         updated_at=self.review["submitted_at"], pull_request_review_id=9, path="parser", line=2,
                         side="RIGHT", body="[MAJOR] Scenario: Normal upload fails. Impact: Lost records. Likelihood: ordinary")
        self.prior = []
        self.comments = [self.high, dict(self.high, id=8, line=5, body="[NIT] Naming. Quoting [BLOCKER].")]

    def select(self, run="fix"):
        responses = {"": self.pr, "/reviews?per_page=100": self.reviews,
                     "/reviews/9/comments?per_page=100": self.comments, "/comments?per_page=100": self.prior}
        return guard["scope"]("sample/project", "110", self.head, "instance", run,
                              lambda path: responses[path.removeprefix("/repos/sample/project/pulls/110")])

    def checkout(self, mode):
        # Execute the real checkout policy boundary, replacing only GitHub reads.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "receipt"
            out.write_text(json.dumps(dict(head=self.head)))
            env = dict(OC_OUTPUT_FILE=str(out), REVIEW_SCOPE=mode, PR_REPO="sample/project",
                       PR_NUMBER="110", ORCHESTRATION_INSTANCE_ID="instance", AGENT_RUN_ID="fix")
            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["guard", self.head]), \
                    patch.dict(guard["main"].__globals__, scope=lambda *args: self.select()):
                guard["main"]()
            return json.loads(out.read_text())

    def test_caller_specific_prompts(self):
        workflow = json.loads((ADAPTER / "workflows/fix-review-comments.json").read_text())
        steps = {s["id"]: s for s in workflow["workflow"]["definition"]["steps"]}
        params = json.loads((ADAPTER / "index.json").read_text())["parameters"]
        binding, = [p for p in params if p["key"] == "review_fix_scope"]
        # PR 67 had only a MINOR test gap. Both callers must consider it.
        self.comments = [dict(self.high, id=8, line=34, path="__tests__/generator.test.js",
                              body="[MINOR] Assert npm files are absent on the default pnpm path.")]
        self.assertEqual(self.checkout(binding["overrides"]["pr-to-ready"])["review"]["allowed"][0]["level"], "MINOR")
        with self.assertRaises(ValueError):
            self.checkout(binding["default"])
        merge = self.checkout(binding["overrides"]["pr-to-merge"])
        self.comments.append(self.high)
        ready = self.checkout(binding["overrides"]["pr-to-ready"])
        self.assertEqual([x["comment"] for x in ready["review"]["allowed"]], [8, 7])
        for step in ("plan-fixes", "apply-fixes"):
            def render(receipt):
                template = steps[step]["instruction"]
                for key in ("fixPolicy", "selection"):
                    template = template.replace("{{outputs.checkout-pr-head.output." + key + "}}", receipt[key])
                return template
            broad, high = render(merge), render(ready)
            self.assertIn("All severities are eligible, including MINOR and NIT", broad)
            self.assertIn("missing regression assertion", broad)
            self.assertNotIn("Exclude MINOR", broad)
            self.assertNotIn("ready-high", broad)
            self.assertNotIn("Exclude MINOR", high)
            self.assertIn("root comment ID", high)
            self.assertIn("All severities", high)
            self.assertNotIn(self.comments[0]["body"], high)
        for caller in ("issue-to-pr-implementation", "standalone-fix-review"):
            self.assertEqual(self.checkout(binding["overrides"][caller]), merge)

    def test_mixed_and_changed_review(self):
        plan = self.select()
        self.assertEqual([x["comment"] for x in plan["allowed"]], [7, 8])
        self.assertNotEqual(plan, self.select("another"))
        self.high["body"] = self.high["body"].replace("MAJOR", "BLOCKER").replace("ordinary", "rare")
        self.review["state"] = "CHANGES_REQUESTED"
        self.assertNotEqual(plan, self.select())
        self.comments.pop(0)
        self.review["state"] = "COMMENTED"
        self.assertEqual(self.select()["allowed"][0]["level"], "NIT")

    def test_empty_approval_with_prior_minor(self):
        self.review.update(state="APPROVED")
        self.reviews.insert(0, dict(self.review, id=6, state="COMMENTED",
                                    body="<!-- fac-review " + "b"*64 + " -->"))
        self.prior = [dict(self.high, pull_request_review_id=6, body="[MINOR] Missing assertion")]
        self.comments = []
        plan = self.select()
        self.assertEqual(plan["review"], 9)
        self.assertEqual(plan["allowed"][0]["review"], 6)
        self.prior[0]["body"] += " changed"
        self.assertNotEqual(self.select()["fingerprint"], plan["fingerprint"])
        for field, bad in [("line", None), ("in_reply_to_id", 1), ("original_commit_id", "d"*40),
                           ("pull_request_review_id", 99), ("user", dict(self.high["user"], id=1))]:
            original = self.prior[0]
            self.prior = [dict(original, **{field: bad})]
            with self.assertRaises(ValueError):
                self.select()
            self.prior = [original]

    def test_untrusted_or_stale(self):
        for row, field, bad in [
            (self.pr, "labels", []), (self.pr, "draft", True), (self.pr["head"], "sha", "b"*40),
            (self.review, "body", "other instance"), (self.review, "state", "DISMISSED"),
            (self.high, "user", dict(self.high["user"], id=1)), (self.high, "body", "[MAJOR] No evidence"),
            (self.high, "line", None), (self.high, "side", "LEFT"), (self.high, "updated_at", "2027"),
            (self.high, "pull_request_review_id", 8), (self.high, "commit_id", "c"*40),
        ]:
            with self.subTest(field=field):
                old, row[field] = row[field], bad
                with self.assertRaises(ValueError):
                    self.select()
                row[field] = old
        self.reviews.append(dict(self.review, id=10))
        with self.assertRaises(ValueError):
            self.select()
        self.reviews[-1]["body"] = "different review"
        with self.assertRaises(ValueError):
            self.select()

    def test_fork_recheck_only_after_review_of_both_heads(self):
        old = "b" * 40
        self.pr["head"]["repo"] = {"full_name": "contributor/project"}
        self.review.update(state="APPROVED", submitted_at="2026-12-21T12:04:00Z")
        marker = sha256(("instance/" + old).encode()).hexdigest()
        before = dict(self.review, id=6, commit_id=old, submitted_at="2026-12-21T12:01:00Z",
                      body="<!-- fac-review " + marker + " -->")
        prior = dict(before, id=5, state="COMMENTED", body="<!-- fac-review " + "c"*64 + " -->")
        self.reviews[:0] = [prior, before]
        self.comments = []
        root = dict(self.high, pull_request_review_id=5, original_commit_id=old,
                    body="[MINOR] Missing default-path assertions.")
        commit = dict(sha=self.head, parents=[dict(sha=old)],
                      files=[dict(filename="parser", status="modified", patch="+assert")])
        path = "/repos/sample/project/pulls/110"
        data = {path: self.pr, path + "/reviews?per_page=100": self.reviews,
                path + "/comments?per_page=100": [root], path + "/reviews/9/comments?per_page=100": [],
                "/repos/sample/project/commits/" + self.head: commit,
                "/repos/sample/project/issues/110/comments?per_page=100": []}
        for label in ["pr-to-merge-authorized", "pr-to-ready-authorized"]:
            self.pr["labels"] = [dict(name=label)]

            def candidates():
                return guard["fork_candidates"]("sample/project", "110", self.head, "instance", label, data.__getitem__)

            self.assertEqual(candidates(), [7])
            for row, field, bad in [(root, "user", dict(root["user"], type="User")), (root, "line", None),
                                    (root, "path", "other"), (root, "updated_at", "2027"),
                                    (root, "pull_request_review_id", 6), (root, "original_commit_id", self.head)]:
                with patch.dict(row, {field: bad}):
                    self.assertEqual(candidates(), [])
            with patch.dict(data, {path + "/comments?per_page=100": [root, dict(root, id=8, in_reply_to_id=7)]}):
                self.assertEqual(candidates(), [])
            for row, field, bad in [(self.review, "state", "COMMENTED"), (before, "body", "wrong instance"),
                                    (self.pr["head"], "sha", old), (commit, "parents", []),
                                    (self.pr, "labels", []), (self.pr["head"]["repo"], "full_name", "sample/project")]:
                with patch.dict(row, {field: bad}), self.assertRaises(ValueError):
                    candidates()
        # The marker links the prior instance while approval still belongs to the current one.
        historical = sha256(("previous/" + old).encode()).hexdigest()
        before["body"] = f"<!-- fac-review {historical} -->"
        provenance = dict(user=dict(login="lirantal", id=316371, type="User"),
                          created_at="2026-12-21T12:03:00Z", updated_at="2026-12-21T12:03:00Z",
                          body=f"<!-- fac-verified-review-fix v1 {old} {self.head} {historical} -->\n"
                               "Verified earlier factory fix for this PR head.")
        data["/repos/sample/project/issues/110/comments?per_page=100"] = [provenance]
        self.assertEqual(candidates(), [7])
        with patch.dict(provenance, user=dict(provenance["user"], id=9)), self.assertRaises(ValueError):
            candidates()
        with patch.dict(provenance, updated_at="2026-12-21T12:05:00Z"), self.assertRaises(ValueError):
            candidates()
        # Ready may inspect historical IDs. A delivery recheck cannot use them to justify any edit.
        args = ("sample/project", "110", self.head, "instance", "run", data.__getitem__)
        self.assertEqual(guard["scope"](*args, inspection=True)["allowed"], [])
        with self.assertRaises(ValueError):
            guard["scope"](*args)

    def test_delivery_only_at_selected_lines(self):
        def git(*args):
            return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                            "-c", "commit.gpgsign=false", *args]).decode().strip()

        def commit(lines):
            Path("parser").write_text("\n".join(lines) + "\n")
            git("add", ".")
            git("commit", "-qm", "fixture")
            return git("rev-parse", "HEAD")

        with tempfile.TemporaryDirectory() as directory, chdir(directory):
            git("init", "-q")
            base = commit("abcdefghi")
            guard["check_patch"](self.select(), base, commit("aBcdefghi"))
            guard["check_patch"](self.select(), base, commit("aBcdEfghi"))
            for lines in ("aBcdefghI", "abcdefghI"):
                with self.assertRaises(ValueError):
                    guard["check_patch"](self.select(), base, commit(lines))
            Path("unrelated").write_text("change")
            with self.assertRaises(ValueError):
                guard["check_patch"](self.select(), base, commit("aBcdefghi"))


if __name__ == "__main__":
    unittest.main()
