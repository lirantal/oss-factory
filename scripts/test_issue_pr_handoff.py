"""Exercise the Issue to PR handoff without GitHub writes or an Overcut run."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from compile_issue_pr_handoff import ADAPTER, candidates


MODULE = importlib.util.spec_from_file_location("handoff", ADAPTER / "issue-pr-handoff/resolve.py")
handoff = importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(handoff)
REPO = "lirantal/create-node-lib"
URL = f"https://github.com/{REPO}"
BASE = f"/repos/{REPO}"
HEAD = "a" * 40
INSTANCE = "example-instance"


def user(who):
    return dict(zip(("id", "login", "type"), who))


class Handoff(unittest.TestCase):
    def setUp(self):
        self.env = dict(PR_REPO=REPO, PR_NUMBER="", SOURCE_ISSUE="49",
                        SOURCE_ACTOR="lirantal", SOURCE_LABEL=handoff.LABEL,
                        ORCHESTRATION_INSTANCE_ID=INSTANCE)
        self.label = dict(event="labeled", id=81, actor=user(handoff.SIGNER),
                          created_at="2026-01-02", label=dict(name=handoff.LABEL))
        self.issue = dict(state="open", number=49, html_url=URL+"/issues/49",
                          labels=[self.label["label"]])
        repo = dict(full_name=REPO, id=42)
        self.pr = dict(state="open", draft=False, merged=False, number=120, id=12120,
                       html_url=URL+"/pull/120", user=user(handoff.BUILDER),
                       head=dict(repo=repo, ref="prbuilder/example", sha=HEAD), base=dict(repo=repo),
                       body=f"**Issue**: {URL}/issues/49")
        self.reference = dict(event="cross-referenced", source=dict(issue=dict(
            number=120, pull_request={}, user=self.pr["user"], html_url=self.pr["html_url"])))
        self.marker = "<!-- fac-review " + hashlib.sha256(f"{INSTANCE}/{HEAD}".encode()).hexdigest() + " -->"
        self.review = dict(user=user(handoff.BUILDER), commit_id=HEAD, state="CHANGES_REQUESTED", body=self.marker)
        self.data = {BASE+"/issues/49": self.issue, BASE+"/issues/49/events?per_page=100": [self.label],
                     BASE+"/issues/49/timeline?per_page=100": [self.reference], BASE+"/pulls/120": self.pr,
                     BASE+"/pulls/120/reviews?per_page=100": [self.review]}

    def resolve(self, fixing=False, **changes):
        return handoff.resolve(self.env | changes, self.data.__getitem__, fixing=fixing,
                               read_pages=lambda path: self.data[path + "?per_page=100"])

    def test_pagination_keeps_the_endpoint_and_fails_closed_at_the_cap(self):
        path = BASE + "/issues/49/timeline"
        expected = [f"{path}?per_page=100&page={n}" for n in (1, 2)]
        data = {
            expected[0]: ([{"event": "commented"}] * 100,
                          "https://api.github.com/repositories/80343110/issues/49/timeline?per_page=100&page=2"),
            expected[1]: ([self.reference], None),
        }
        calls = []

        def fetch(url):
            calls.append(url)
            return data[url]

        self.assertEqual(handoff.pages(path, fetch)[100:], [self.reference])
        self.assertEqual(calls, expected)
        data[expected[0]] = ([{}] * 100, "https://example.com/?page=2")
        with self.assertRaisesRegex(ValueError, "next page"):
            handoff.pages(path, fetch)

        def never_ends(url):
            n = int(url.rsplit("=", 1)[1])
            return ([{}] * 100, f"{handoff.API}{path}?per_page=100&page={n+1}")

        with self.assertRaisesRegex(ValueError, "five-page"):
            handoff.pages(path, never_ends)

    def test_native_factory_author_requires_the_exact_pr(self):
        env = self.env | {"PR_NUMBER": "120"}
        self.assertTrue(handoff.factory_author(env, self.data.__getitem__))
        self.pr["user"] = user(handoff.SIGNER)
        self.assertFalse(handoff.factory_author(env, self.data.__getitem__))
        self.pr["number"] = 121
        with self.assertRaisesRegex(ValueError, "native PR identity"):
            handoff.factory_author(env, self.data.__getitem__)

    def test_linked_pr_and_review_receipt(self):
        self.assertEqual(self.resolve(), (120, HEAD))
        self.assertEqual(self.resolve(fixing=True, PR_NUMBER="120", SOURCE_EVENT="label-81"), (120, HEAD))
        for change in (dict(commit_id="b"*40), dict(body="different instance"),
                       dict(user=user((9, "someone-else", "User"))), dict(state="DISMISSED")):
            original = self.review.copy()
            self.review.update(change)
            with self.assertRaisesRegex(ValueError, "review receipt"):
                self.resolve(fixing=True)
            self.review.update(original)

    def test_authorization_and_target_must_match(self):
        for change in (dict(SOURCE_ACTOR="other"), dict(SOURCE_EVENT="label-82"), dict(PR_NUMBER="121"),
                       dict(ORCHESTRATION_INSTANCE_ID=""), dict(PR_REPO="other/repo")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.resolve(**change)
        history = self.data[BASE+"/issues/49/events?per_page=100"]
        for extra in (dict(self.label, event="unlabeled"), dict(event="reopened", created_at="2026-01-03")):
            history.append(extra)
            with self.assertRaisesRegex(ValueError, "label event"):
                self.resolve()
            history.pop()
        for change in (dict(draft=True), dict(state="closed"), dict(body=f"**Issue**: {URL}/issues/490"),
                       dict(user=user((999, "overcut-ai[bot]", "Bot"))),
                       dict(head=self.pr["head"] | {"repo": dict(full_name="someone/fork", id=100)})):
            original = self.pr.copy()
            self.pr.update(change)
            with self.assertRaisesRegex(ValueError, "implementation pull request"):
                self.resolve()
            self.pr.update(original)
        other = deepcopy(self.reference)
        other["source"]["issue"].update(number=121, html_url=URL+"/pull/121")
        self.data[BASE+"/issues/49/timeline?per_page=100"].append(other)
        self.data[BASE+"/pulls/121"] = self.pr | dict(number=121, html_url=URL+"/pull/121")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.resolve()

    def test_rendered_checkout_and_delivery_bindings(self):
        drafts = candidates()
        steps = lambda name: {step["id"]: step for step in drafts[name]["workflow"]["definition"]["steps"]}
        review = steps("code-review")
        fix = steps("fix-review-comments")
        for worker in (review, fix):
            self.assertIn("SOURCE_ISSUE", worker["checkout-pr-head"]["params"]["env"])
            self.assertIn('[[ -z "$issue_head" || "$head" == "$issue_head" ]]',
                          worker["checkout-pr-head"]["params"]["script"])
        self.assertIn("prNumber", review["submit-review"]["instruction"])
        self.assertIn("submit one COMMENT review", review["submit-review"]["instruction"])
        self.assertEqual(fix["deliver-fix"]["params"]["env"]["PR_NUMBER"],
                         "{{outputs.checkout-pr-head.output.prNumber}}")
        self.assertIn('[[ "$target_number" == "$PR_NUMBER" && "$target_sha" == "$CHECKOUT_HEAD" ]]',
                      fix["deliver-fix"]["params"]["script"])
        final = steps("create-pr-from-design")["finalize-pr"]["instruction"]
        self.assertIn("{{outputs.prep-context.message}}", final)
        self.assertIn("stop before any writes", final)
        for document in drafts.values():
            for step in document["workflow"]["definition"]["steps"]:
                if step["action"] == "script.run":
                    subprocess.run(["bash", "-n"], input=step["params"]["script"], text=True, check=True)

    def test_review_checkout_preserves_native_pr_and_stops_at_stale_issue_head(self):
        document = candidates()["code-review"]["workflow"]["definition"]
        script = next(step["params"]["script"] for step in document["steps"] if step["id"] == "checkout-pr-head")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = root/"git"
            git.write_text("#!/bin/sh\nif [ \"$1\" = rev-parse ]; then printf '%s\\n' \"$GIT_HEAD\"; fi\n")
            git.chmod(0o755)
            python = root/"python3"
            real_python = subprocess.check_output(["which", "python3"], text=True).strip()
            python.write_text(f'#!/bin/sh\ncase "$3" in\nreview) cat >/dev/null; echo "120 {HEAD}";;\n'
                              'factory-author) cat >/dev/null; echo true;;\n'
                              f'*) exec "{real_python}" "$@";;\nesac\n')
            python.chmod(0o755)
            result = root/"output.json"
            env = self.env | dict(PATH=tmp+":"+os.environ["PATH"], OC_OUTPUT_FILE=str(result), GIT_HEAD=HEAD)
            for label, pr in (("", "120"), (handoff.LABEL, "")):
                subprocess.run(["bash"], input=script, env=env | dict(SOURCE_LABEL=label, PR_NUMBER=pr),
                               text=True, check=True, cwd=tmp)
                output = json.loads(result.read_text())
                self.assertEqual(output["prNumber"], "120")
                self.assertEqual(output["issueHandoff"], bool(label))
                self.assertTrue(output["factoryAuthored"])
            result.unlink()
            failed = subprocess.run(["bash"], input=script, env=env | dict(GIT_HEAD="b"*40), text=True, cwd=tmp)
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(result.exists())


if __name__ == "__main__":
    unittest.main()
