import unittest
from unittest.mock import Mock

from compile_task_assigner import candidates


def rendered():
    for key, export in candidates():
        for step in export["workflow"]["definition"]["steps"]:
            script = step["params"].get("script", "")
            if "def assign_task" in script:
                yield step["id"], script.split("\n", 2)[2].rsplit("\n", 2)[0]


class Assignment(unittest.TestCase):
    def setUp(self):
        self.scripts = dict(rendered())
        self.env = {}
        exec(self.scripts["route"].split("emit(dispatch(")[0], self.env)
        self.item = dict(number=7, user=dict(login="alice"), assignees=[])

    def test_policy_and_replay(self):
        for kind, opener, expected in [
            ("issue", "alice", "lirantal"), ("issue", "lirantal", "lirantal"),
            ("pr", "alice", "alice"), ("pr", "lirantal", "lirantal"),
            ("pr", None, "lirantal"),
        ]:
            item = dict(self.item, user=dict(login=opener), assignees=[dict(login="bob")])
            def add(body):
                item["assignees"].append(dict(login=body["assignees"][0].upper()))
                return item
            write = Mock(side_effect=add)
            for _ in range(2):
                self.env["assign_task"](kind, item, "lirantal", write)
            write.assert_called_once_with({"assignees": [expected]})

    def test_unconfirmed(self):
        with self.assertRaises(ValueError):
            self.env["assign_task"]("pr", self.item, "lirantal", lambda body: self.item)

    def test_bot_opener_falls_back_to_maintainer(self):
        for user in (dict(login="overcut-ai[bot]", type="Bot"), dict(login="build[bot]"),
                     dict(login="factory", type="Bot")):
            target = dict(self.item, user=user, assignees=[dict(login="bob")])
            add = Mock(return_value=target | {"assignees": [dict(login="bob"), dict(login="lirantal")]})
            self.assertEqual(self.env["assign_task"]("pr", target, "lirantal", add), "assigned")
            add.assert_called_once_with({"assignees": ["lirantal"]})

    def test_route(self):
        for op, allowed, stale, repo, writes in [
            ("triage", True, False, "lirantal/paperlens", 1),


            ("triage", False, False, "lirantal/paperlens", 0),
            ("triage", True, True, "lirantal/paperlens", 0),
        ]:
            def authorize(e, allowed_ops, api, policies, snapshot):
                snapshot.update(self.item)
                return dict(binding="a"*64, authorized=allowed, operation=op,
                            policy="repository-writer", repository=repo, itemType="issue", number="7")
            write = Mock(return_value=dict(number=7, assignees=[dict(login="lirantal")]))
            self.env.update(authorize=authorize, github=write)
            def consume():
                self.env["dispatch"](dict(INTAKE_ROUTE=op, LABEL="test", COMMENT_ID="",
                                          PRIOR_BINDING=("b" if stale else "a")*64,
                                          PRIOR_DECISION="allow" if allowed else "deny"), None, write)
            if stale or not allowed:
                with self.assertRaises(SystemExit):
                    consume()
            else:
                consume()
            self.assertEqual(write.call_count, writes)
            if writes:
                write.assert_called_with("repos/lirantal/paperlens/issues/7/assignees",
                                         {"assignees": ["lirantal"]})

    def test_scope(self):
        script = self.scripts["snapshot"]
        compile(script, "snapshot", "exec")
        calls = []
        env = dict(repo="lirantal/paperlens", kind="pr", path="/issues/7", label="needs-scope",
                   bind=lambda: None, authorize=lambda: calls.append("authorized"),
                   current=lambda: (self.item, set()), require=self.env["check"],
                   docs=lambda: calls.append("docs"))
        def api(path, method, data):
            calls.append((path, method, data))
            return dict(number=7, assignees=[dict(login="alice")])
        env["api"] = api
        exec(script[script.index("def assign_task"):script.index("case=dict(id=")], env)
        self.assertEqual(calls, ["authorized", ("/issues/7/assignees", "POST",
                                                {"assignees": ["alice"]}), "docs"])


if __name__ == "__main__":
    unittest.main()
