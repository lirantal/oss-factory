import unittest
from unittest.mock import patch

import onboard_repository as setup
from fac_binding_fixture import TARGET, check_onboarding


class Onboarding(unittest.TestCase):
    def setUp(self):
        self.repo = "owner/example"
        self.head = "abc"
        self.entries = [dict(path=p, mode="100644", sha=setup.blob(v))
                        for p, v in setup.FILES.items()]
        self.labels = []
        self.policies = []
        self.prs = []
        self.writes = []
        mock = patch.object(setup, "api", self.api)
        mock.start()
        self.addCleanup(mock.stop)

    def api(self, path, body=None):
        prefix = "repos/" + self.repo
        self.assertTrue(path.startswith(prefix))
        route = path[len(prefix):].split("?")[0]
        if body is not None:
            self.writes.append(route)
            if route == "/labels":
                self.labels.append(body)
            if route == "/actions/policies":
                self.policies.append(dict(body, id=1, source=self.repo, source_type="Repository"))
            if route == "/pulls":
                self.prs.append(dict(html_url="preview"))
                return self.prs[0]
            return dict(sha="new")
        return {
            "": dict(full_name=self.repo, visibility="public", archived=False, default_branch="main"),
            "/git/ref/heads/main": dict(object=dict(sha=self.head)),
            "/git/trees/" + self.head: dict(tree=self.entries, truncated=False, sha="tree"),
            "/labels": self.labels, "/pulls": self.prs,
            "/actions/policies": dict(policies=self.policies),
            "/actions/policies/1": next(iter(self.policies), None),
        }[route]

    @patch.dict("os.environ", FAC_ADVISORY_URL="https://workflow-dispatcher.overcut.ai/trigger-event/" + "z"*24)
    def test_advisory_opt_in(self):
        hooks = []
        def api(path, body=None):
            if path.endswith("/private-vulnerability-reporting"):
                return {"enabled": True}
            if "/hooks" in path:
                if body:
                    hooks.append(dict(body, id=21))
                return hooks
            return dict(self.api(path, body), id=7) if path.endswith(self.repo) else self.api(path, body)
        with patch.object(setup, "api", api):
            self.assertFalse(setup.onboard(self.repo, True, True))
            self.assertFalse(hooks[0]["active"])
            self.assertFalse(setup.onboard(self.repo, True, True))
            self.assertEqual(len(hooks), 1)
            hooks[0]["active"] = True
            self.assertTrue(setup.onboard(self.repo, False, True))

    def test_create_verify_repeat(self):
        self.assertFalse(setup.onboard(self.repo, False))
        self.assertEqual(self.writes, [])
        self.assertTrue(setup.onboard(self.repo, True))
        self.assertEqual(self.writes, ["/labels"] * len(setup.LABELS) + ["/actions/policies"])
        self.assertIn("no-action-needed", {label["name"] for label in self.labels})
        self.assertIn("security-advisory-tracking", {label["name"] for label in self.labels})
        self.writes.clear()
        self.assertTrue(setup.onboard(self.repo, True))
        self.assertEqual(self.writes, [])

    def test_changed_workflow_only_proposes_once(self):
        self.entries[0]["sha"] = "unknown"
        for _ in range(2):
            self.assertFalse(setup.onboard(self.repo, True))
        self.assertEqual(self.writes, ["/git/trees", "/git/commits", "/git/refs", "/pulls"])

    def test_registration_requires_successful_onboarding_readback(self):
        self.head = TARGET["head"]
        decision = dict(target=TARGET, mode="selected", optIn=True)

        def check():
            result = setup.onboard(self.repo, False)
            receipt = dict(target=dict(TARGET, repository=self.repo, head=self.head),
                           exitCode=0 if result else 2, pendingPR=bool(self.prs))
            check_onboarding(TARGET, decision, receipt)

        with self.assertRaises(ValueError):
            check()
        self.assertTrue(setup.onboard(self.repo, True))
        check()
        self.prs.append(dict(html_url="pending"))
        with self.assertRaises(ValueError):
            check()
        self.entries[0]["sha"] = "unreviewed"
        with self.assertRaises(ValueError):
            check()

    def test_drift(self):
        setup.onboard(self.repo, True)
        self.policies[0]["conditions"] = {}
        self.writes.clear()
        with self.assertRaises(ValueError):
            setup.onboard(self.repo, True)
        self.assertEqual(self.writes, [])

    def test_changed_head(self):
        def move(path, body=None):
            result = self.api(path, body)
            if body and path.endswith("/labels"):
                self.head = "changed"
            return result
        with patch.object(setup, "api", move), self.assertRaises(ValueError):
            setup.onboard(self.repo, True)
        self.assertNotIn("/actions/policies", self.writes)


if __name__ == "__main__":
    unittest.main()
