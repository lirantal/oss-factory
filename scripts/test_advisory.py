import unittest
from unittest.mock import Mock
from plan_advisory import candidate, load
from custom_events import provision, advisory_request
from fac_events import route, confirm, advance, scope_result, rehearse

PLAN = load()
TRIGGER = PLAN["trigger"]
REPO = "demo/sample"
ID = "GHSA-2345-6789-cfgh"
URL = "https://workflow-dispatcher.overcut.ai/trigger-event/" + "x" * 24


class Advisory(unittest.TestCase):
    def test_delivery(self):
        body = dict(action="reported", repository=dict(id=7, full_name=REPO),
                    repository_advisory=dict(ghsa_id=ID, description="private sentinel"))
        def dispatch(payload):
            return route(TRIGGER, "repository_advisory", payload, 7, REPO)
        key = dispatch(body)
        self.assertEqual(key, (TRIGGER["slug"], 7, ID))
        self.assertEqual(key, dispatch(body))
        for invalid in [None, {}, dict(body, action="published"), dict(body, repository={}),
                        dict(body, repository=dict(id=8, full_name=REPO))]:
            self.assertIsNone(dispatch(invalid))
        record = dict(state="triage", ghsa_id=ID, submission={"accepted": False})
        self.assertTrue(confirm(key, record))
        claims = set()
        self.assertEqual(rehearse(PLAN, body, 7, REPO, record, claims), "scope")
        self.assertEqual(rehearse(PLAN, body, 7, REPO, record, claims), "duplicate")
        self.assertNotIn("sentinel", repr(claims))
        for bad in [dict(record, state="draft"), dict(record, submission=None), dict(record, ghsa_id="other")]:
            self.assertFalse(confirm(key, bad))
        self.assertEqual(candidate(PLAN, 7, REPO)["conditions"][1]["value"], 7)

    def test_scope(self):
        files = {"SECURITY.md": "Excluded category", "docs/THREAT_MODEL.md": "Outside domain"}
        self.assertEqual(scope_result(files, "excluded", files), "excluded")
        self.assertEqual(scope_result({}, "excluded", files), "unclear")
        self.assertEqual(scope_result(files, "excluded", {"SECURITY.md": "Excluded"}), "unclear")

    def test_hook(self):
        hooks = []
        def request(path, body=None):
            if body:
                hooks.append(dict(body, id=1))
            return {"enabled": True}
        def check(apply):
            return provision(request, lambda path: hooks, TRIGGER, URL, apply)
        self.assertFalse(check(False))
        self.assertFalse(hooks)
        self.assertFalse(check(True))
        self.assertFalse(check(True))
        self.assertEqual(len(hooks), 1)
        hooks[0]["active"] = True
        self.assertTrue(check(False))
        hooks[0]["events"] = ["*"]
        with self.assertRaises(ValueError):
            check(True)
        with self.assertRaises(ValueError):
            provision(request, None, TRIGGER, URL + "?bad", True)
        self.assertFalse(provision(Mock(return_value={"enabled": False}), None, TRIGGER, URL, True))

    def replay(self, results, required=True, stale=False):
        history = []
        stage = "scope"
        for result in results.split():
            history.append(dict(stage=stage, result=result, head="a"*40, merged_head="a"*40,
                                checks_passed_for=("b" if stale else "a")*40,
                                protections_satisfied=True, version="1.2.3", contains_fix=True))
            stage = advance(PLAN, history, release_required=required)
        return stage

    def test_routes(self):
        self.assertEqual(self.replay("excluded posted closed"), "declined")
        self.assertEqual(self.replay("unclear disproved posted closed"), "declined")
        self.assertEqual(self.replay("unclear"), "verification")
        path = "in_scope confirmed current draft requested regression-tested merged"
        self.assertEqual(self.replay(path), "release")
        self.assertEqual(self.replay(path + " released updated published posted"), "complete")
        self.assertEqual(self.replay(path + " exempt published posted", False), "complete")
        with self.assertRaises(ValueError):
            self.replay(path + " exempt")
        with self.assertRaises(ValueError):
            self.replay(path, stale=True)
        with self.assertRaises(ValueError):
            self.replay("unclear published")

    def test_requests(self):
        def render(stage, **kw):
            return advisory_request(stage, REPO, ID, **kw)
        self.assertEqual(render("accept")[2], {"state": "draft"})
        self.assertTrue(render("request-cve")[1].endswith("/cve"))
        self.assertIn("/pull/34", render("thank", pr=34)[2]["body"])
        with self.assertRaises(ValueError):
            render("metadata", metadata={"state": "published"})


if __name__ == "__main__":
    unittest.main()
