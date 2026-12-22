"""Offline production receipt and git-hunk checks, without access to GitHub."""
from contextlib import chdir
from hashlib import sha256
from pathlib import Path
import runpy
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
        self.comments = [self.high, dict(self.high, id=8, line=5, body="[NIT] Naming. Quoting [BLOCKER].")]

    def select(self, run="fix"):
        responses = {"": self.pr, "/reviews?per_page=100": self.reviews,
                     "/reviews/9/comments?per_page=100": self.comments}
        return guard["scope"]("sample/project", "110", self.head, "instance", run,
                              lambda path: responses[path.removeprefix("/repos/sample/project/pulls/110")])

    def test_mixed_and_changed_review(self):
        plan, advisory = self.select()
        self.assertEqual([x["comment"] for x in plan["allowed"]], [7])
        self.assertEqual([x["comment"] for x in advisory], [8])
        self.assertNotEqual(plan, self.select("another")[0])
        self.high["body"] = self.high["body"].replace("MAJOR", "BLOCKER").replace("ordinary", "rare")
        self.review["state"] = "CHANGES_REQUESTED"
        self.assertNotEqual(plan, self.select()[0])
        self.comments.pop(0)
        self.review["state"] = "COMMENTED"
        with self.assertRaises(ValueError):
            self.select()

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
            guard["check_patch"](*self.select(), base, commit("aBcdefghi"))
            for lines in ("aBcdEfghi", "abcdEfghi", "aBcdefghI", "aBCDEfghi"):
                with self.assertRaises(ValueError):
                    guard["check_patch"](*self.select(), base, commit(lines))
            Path("unrelated").write_text("change")
            with self.assertRaises(ValueError):
                guard["check_patch"](*self.select(), base, commit("aBcdefghi"))


if __name__ == "__main__":
    unittest.main()
