"""Regression tests for offline GitHub PAT requirements. No credentials or API calls."""
import unittest
from urllib.parse import parse_qsl, urlsplit

from compile_github_tokens import ROOT, encode, report
from fac_ownership import read
from review_transfer import Mirror
from validate import check


class GitHubTokens(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(Mirror()).root
        self.path = self.root / "spec/github-tokens.json"
        self.policy = read(self.path)
        self.tokens = self.policy["tokens"]

    def test_forms_are_minimal_and_repository_selection_is_explicit(self):
        plan = report(self.root)
        self.assertFalse(plan["deployable"])
        expected = {
            "issue-automation": dict(administration="read", contents="write", issues="write",
                                     metadata="read", pull_requests="write", repository_advisories="write", statuses="read"),
            "ci-approval": dict(actions="write", metadata="read", pull_requests="read"),
            "intake-security-read": dict(issues="read", metadata="read", pull_requests="read", repository_advisories="read"),
        }
        for alias, permissions in expected.items():
            token = plan["tokens"][alias]
            url = urlsplit(token["form"])
            self.assertEqual((url.scheme, url.netloc, url.path),
                             ("https", "github.com", "/settings/personal-access-tokens/new"))
            params = dict(permissions, target_name="lirantal", name=token["key"])
            self.assertCountEqual(parse_qsl(url.query), params.items())
            expected_repos = (read(ROOT / "spec/factory.json")["repositories"]["advisoryIntake"]
                              if alias != "ci-approval" else ["lirantal/create-node-lib", "lirantal/paperlens"])
            self.assertEqual(token["selectedRepositories"], expected_repos)
        self.assertIn("verify-and-merge-pr-to-main", plan["tokens"]["issue-automation"]["workflows"])
        self.assertEqual(plan["tokens"]["ci-approval"]["workflows"], ["verify-ci"])
        workers = ["collect-intake-security", "validate-intake-security"]
        if "collect-advisory-intake-security" in read(self.root / "spec/factory.json")["workflows"]:
            workers += ["collect-advisory-intake-security", "validate-advisory-intake-security"]
        self.assertEqual(plan["tokens"]["intake-security-read"]["workflows"], sorted(workers))
        self.assertEqual(plan["tokens"]["intake-security-read"].get("mode"),
                         None if "collect-intake-security" in read(self.root / "spec/factory.json")["workflows"] else "shadow")
        fork = plan["tokens"]["fork-push"]
        self.assertEqual(fork["workflows"], ["deliver-fork-fix"])
        self.assertEqual(fork["scopes"], ["public_repo"])
        self.assertNotIn("selectedRepositories", fork)
        self.assertNotIn("form", fork)

    def test_missing_or_excessive_permission_fails_factory_validation(self):
        permissions = self.tokens["issue-automation"]["permissions"]
        del permissions["administration"]
        for change in ({}, {"administration": "write"}, {"administration": "read", "actions": "write"}):
            with self.subTest(change=change):
                permissions.update(change)
                self.path.write_text(encode(self.policy))
                with self.assertRaisesRegex(ValueError, "issue-automation.permissions"):
                    check(self.root)

    def test_rejects_other_token_types_grants_owners_and_secret_fields(self):
        for alias, change in [
            ("issue-automation", {"repositories": "all"}),
            ("issue-automation", {"type": "classic"}),
            ("ci-approval", {"permissions": {"actions": "read"}}),
            ("ci-approval", {"value": "synthetic-private-value"}),
            ("intake-security-read", {"permissions": dict(self.tokens["intake-security-read"]["permissions"], issues="write")}),
            ("fork-push", {"scopes": ["repo"]}),
            ("fork-push", {"key": "GITHUB_CI_AUTOMATION_TOKEN"}),
        ]:
            with self.subTest(alias=alias, fields=list(change)):
                policy = read(ROOT / "spec/github-tokens.json")
                policy["tokens"][alias].update(change)
                self.path.write_text(encode(policy))
                with self.assertRaisesRegex(ValueError, "Invalid token requirements") as error:
                    report(self.root)
                self.assertNotIn("synthetic-private-value", str(error.exception))
        self.policy["resourceOwner"] = "someone-else"
        self.path.write_text(encode(self.policy))
        with self.assertRaisesRegex(ValueError, "resource owner"):
            report(self.root)

    def test_rejects_extra_consumer(self):
        path = self.root / "spec/environment.json"
        model = read(path)
        model["credentials"]["fork-push"].append("code-review")
        path.write_text(encode(model))
        with self.assertRaisesRegex(ValueError, "binding drift"):
            report(self.root)

    def test_opt_out_invalidates_previous_checklist(self):
        path = self.root / "spec/environment.json"
        model = read(path)
        report(self.root)
        report(self.root, True)
        for repo in ("paperlens", "create-node-lib"):
            model["repositories"][repo]["optIn"] = False
            path.write_text(encode(model))
            with self.assertRaisesRegex(ValueError, "Plan or inputs changed"):
                report(self.root, True)
            tokens = report(self.root)["tokens"]
            self.assertIn("lirantal/" + repo, tokens["issue-automation"]["selectedRepositories"])
            for alias in ("ci-approval",):
                self.assertNotIn("lirantal/" + repo, tokens[alias]["selectedRepositories"])
                self.assertEqual("form" in tokens[alias], repo == "paperlens")

        summary = (self.root / "fac-out/github-tokens/summary.md").read_text()
        self.assertNotIn("name=GITHUB_CI_AUTOMATION_TOKEN", summary)

    def test_inventory_cannot_contradict_the_branch_protection_requirement(self):
        path = self.root / "spec/factory.json"
        spec = read(path)
        row = next(r for r in spec["credentials"] if r["key"] == self.tokens["issue-automation"]["key"])
        row["read"].remove("administration")
        path.write_text(encode(spec))
        with self.assertRaisesRegex(ValueError, "inventory lacks administration read"):
            check(self.root)

    def test_detects_modified_checklist(self):
        report(self.root)
        (self.root / "fac-out/github-tokens/summary.md").write_text("Select all repositories")
        with self.assertRaisesRegex(ValueError, "Stale or altered"):
            report(self.root, True)


if __name__ == "__main__":
    unittest.main()
