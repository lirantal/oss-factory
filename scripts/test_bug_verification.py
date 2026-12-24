"""Exercise the exported verifier with synthetic GitHub responses and agent output."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"


def definition(name):
    return json.loads((ADAPTER / f"workflows/{name}.json").read_text())["workflow"]["definition"]


class Verification(unittest.TestCase):
    def setUp(self):
        self.worker = definition("bug-verification")
        self.steps = {s["id"]: s for s in self.worker["steps"]}
        self.sha = "a" * 40
        self.issue = dict(number=7, state="open", updated_at="today", title="Crash", body="data")
        self.env = dict(REPO="lirantal/paperlens", ISSUE="7", EVENT="event", ACTOR="writer")
        base = self.run_step("baseline")
        self.env.update(BASE=base["case"], CASE=base["case"], TESTED=self.sha,
                        VERDICT="reproduced", COMMAND="node test.js", REGRESSION="assert exit zero",
                        EXPECTED="exit zero", OBSERVED="exits with error", CONDITIONS="empty input",
                        EVIDENCE="uncaught exception in parser", LIMITATIONS="Linux only",
                        VERSIONS="reported v1, latest v2", LOCATION="lib/parser.js:31",
                        TRACE="empty input reaches throw", REASON="requires unsupported OS",
                        REFERENCE="merged fix in PR 17")

    def fetch(self, url, timeout):
        data = {"": {"default_branch": "trunk"}, "/issues/7": self.issue,
                "/branches/trunk": {"commit": {"sha": self.sha}}}
        response = io.BytesIO(json.dumps(data[url.removeprefix("https://api.github.com/repos/lirantal/paperlens")]).encode())
        response.url = url
        return response

    def run_step(self, key="decide", **changes):
        script = self.steps[key]["params"]["script"].split("\n", 2)[2].rsplit("\nPY", 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "result"
            with patch.dict(os.environ, {**self.env, **changes, "OC_OUTPUT_FILE": str(output)}, clear=True), \
                    patch("urllib.request.urlopen", self.fetch):
                exec(compile(script, key, "exec"), {})
                return json.loads(output.read_text())

    def test_routes(self):
        for verdict, route in dict(reproduced="proceed", confirmed_by_inspection="proceed",
                                   already_fixed="recommend_closure", expected_behavior="explain",
                                   cannot_reproduce="request_information", environment_blocked="report_blocker",
                                   inconclusive="maintainer_review").items():
            with self.subTest(verdict=verdict):
                result = self.run_step(VERDICT=verdict)
                self.assertEqual(result["route"], route)
                self.assertEqual(result["proceed"], route == "proceed")
                self.assertEqual(result["sha"], self.sha)

    def test_invalid_evidence(self):
        for change in [dict(COMMAND=""), dict(REGRESSION="unknown"), dict(VERDICT="pass"),
                       dict(VERDICT="confirmed_by_inspection", LOCATION="missing"),
                       dict(VERDICT="confirmed_by_inspection", TRACE=""),
                       dict(VERDICT="already_fixed", REFERENCE=""), dict(EVIDENCE="x"*701),
                       dict(CASE="other"), dict(TESTED="b"*40), dict(EVENT="later"),
                       dict(ACTOR="other"), dict(REPO="evil/repo"), dict(ISSUE="../7")]:
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.run_step(**change)

    def test_stale(self):
        self.sha = "b" * 40
        with self.assertRaises(SystemExit):
            self.run_step(TESTED=self.sha)
        self.sha = "a" * 40
        for change in [dict(body="changed"), dict(state="closed"), dict(pull_request={})]:
            with patch.dict(self.issue, change), self.assertRaises(SystemExit):
                self.run_step()

    def test_bindings(self):
        self.assertEqual(self.worker["flow"], [
            {"from": start, "to": end} for start, end in
            zip(("", "baseline", "checkout", "investigate"), ("baseline", "checkout", "investigate", "decide"))
        ])
        checkout = self.steps["checkout"]["params"]
        self.assertEqual(checkout["repoFullName"], "{{trigger.repository.fullName}}")
        self.assertEqual(checkout["branch"], "{{outputs.baseline.output.branch}}")
        bindings = self.steps["decide"]["params"]["env"]
        self.assertEqual(set(bindings), set(self.env))
        self.assertEqual(bindings["BASE"], "{{outputs.baseline.output.case}}")
        for key, value in bindings.items():
            if key in ("EVENT", "ACTOR", "ISSUE", "REPO"):
                self.assertEqual(value, self.steps["baseline"]["params"]["env"][key])
            elif key != "BASE":
                self.assertEqual(value, "{{{outputs.investigate." + key.lower() + "}}}")
        settings = json.loads((ADAPTER / "index.json").read_text())["workflows"]["bug-verification"]
        self.assertEqual(settings["secrets"], [])
        self.assertTrue(settings["standaloneFilterIntentionallyImpossible"])

    def test_route_scope(self):
        spec = json.loads((ROOT / "spec/factory.json").read_text())
        parents = spec["orchestrations"]
        callers = [key for key, row in parents.items() if "bug-verification" in row["workflows"]]
        self.assertEqual(callers, ["issue-to-pr-implementation"])
        routes = parents[callers[0]]["routes"]
        self.assertEqual([r["from"] for r in routes if r["to"] == "auto-root-cause-analysis"],
                         ["bug-verification"])
        self.assertEqual({r["to"] for r in routes if r["from"] == "bug-verification"},
                         {"auto-root-cause-analysis", "generate-technical-design-proposal", "create-pr-from-design"})

    def test_supervisor(self):
        parent = json.loads((ADAPTER / "orchestrations/issue-to-pr-implementation.json").read_text())
        instructions = parent["orchestration"]["definition"]["instructions"]
        for phrase in ("Bug Verification", "direct reuse", "decide.output", "confirmed_by_inspection",
                       "cannot_reproduce", "Never close", "non-bugs", "reverify changed HEAD"):
            self.assertIn(phrase, instructions)
        self.assertIn("recommend Bug Verification", str(definition("automated-ticket-triage")))
        self.assertIn("regression test", str(definition("create-pr-from-design")))


if __name__ == "__main__":
    unittest.main()
