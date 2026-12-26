"""Exercise the exported verifier with synthetic GitHub responses and agent output."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compile_rca_event import candidate as rca_candidate

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"


def definition(name):
    return json.loads((ADAPTER / f"workflows/{name}.json").read_text())["workflow"]["definition"]


class Verification(unittest.TestCase):
    def setUp(self):
        self.worker = definition("bug-verification")
        self.steps = {s["id"]: s for s in self.worker["steps"]}
        self.sha = "a" * 40
        self.issue = dict(id=123, number=7, state="open", updated_at="today", title="Crash", body="data")
        self.env = dict(REPO="lirantal/paperlens", ISSUE="7", EVENT="event", ACTOR="lirantal", TYPE="User",
                        LABEL="issue-to-pr-authorized", COMMENT="", SCOPE="entire_issue", CONFIDENCE="high")
        self.url = "https://github.com/lirantal/paperlens/issues/7"
        self.issue.update(html_url=self.url, locked=False, labels=[dict(name=self.env["LABEL"])])
        self.events = [dict(event="labeled", actor=dict(login="lirantal"), created_at="1",
                            label=dict(name=self.env["LABEL"]))]
        self.comments = []
        self.request = dict(body="/bug-rca", user=dict(login="lirantal", type="User"),
                            issue_url="https://api.github.com/repos/lirantal/paperlens/issues/7",
                            created_at="1", updated_at="1")
        self.bot = dict(login="overcut-ai[bot]")
        self.comment = dict(html_url=self.url + "#issuecomment-42", user=self.bot, updated_at="2")
        base = self.run_step("baseline")
        self.env.update(SNAPSHOT=base["snapshot"], BASE=base["case"], CASE=base["case"], TESTED=self.sha,
                        VERDICT="reproduced", COMMAND="node test.js", REGRESSION="assert exit zero",
                        EXPECTED="exit zero", OBSERVED="exits with error", CONDITIONS="empty input",
                        EVIDENCE="uncaught exception in parser", LIMITATIONS="Linux only",
                        VERSIONS="reported v1, latest v2", SOURCES="[]",
                        TRACE="empty input reaches throw", REASON="requires unsupported OS",
                        REFERENCE="merged fix in PR 17")

    def fetch(self, url, timeout):
        data = {"/issues/comments/11": self.request, "/issues/7/events?per_page=100": self.events,
                "/issues/7/comments?per_page=100": self.comments, "/issues/comments/42": self.comment,
                "": {"default_branch": "trunk"}, "/issues/7": self.issue,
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
                try:
                    exec(compile(script, key, "exec"), {})
                except SystemExit as error:
                    if error.code != 0:
                        raise
                return json.loads(output.read_text())

    def test_comment_fallback(self):
        self.env.update(EVENT="", COMMENT="11", LABEL="")
        self.request.update(id=11, body="/issue-to-pr ")
        base = self.run_step("baseline")
        self.env["SNAPSHOT"] = base["snapshot"]
        case = base["case"]
        self.assertEqual(self.run_step(BASE=case, CASE=case)["route"], "proceed")
        self.assertNotEqual(case, self.run_step("baseline", EVENT="raw")["case"])
        for change, message in [
            (dict(updated_at="2"), "edited"), (dict(issue_url="other"), "another issue"),
            (dict(user=dict(login="other")), "actor mismatch"), (dict(body="/other"), "command"),
        ]:
            with patch.dict(self.request, change), self.assertRaisesRegex(SystemExit, message):
                self.run_step("baseline")
        self.events.append(dict(event="reopened", created_at="2"))
        with self.assertRaisesRegex(SystemExit, "Comment predates"):
            self.run_step("baseline")

    def test_label_fallback(self):
        self.env.update(EVENT="")
        self.events[0]["id"] = 81
        base = self.run_step("baseline")
        self.env["SNAPSHOT"] = base["snapshot"]
        case = base["case"]
        self.assertTrue(self.run_step(BASE=case, CASE=case)["proceed"])
        self.events[0]["id"] = 82
        with self.assertRaisesRegex(SystemExit, "changed since baseline"):
            self.run_step(BASE=case, CASE=case)
        self.events[0]["event"] = "unlabeled"
        with self.assertRaisesRegex(SystemExit, "authorization label"):
            self.run_step("baseline")

    def test_validation_messages(self):
        for change, message in [
            (dict(EVENT="", LABEL=""), "Missing event ID"),
            (dict(EVENT="", COMMENT="11"), "Conflicting"),
            (dict(ACTOR=""), "actor"), (dict(ISSUE="0"), "issue number"),
            (dict(REPO="other/repo"), "Repository outside"),
            (dict(CASE="other"), "Agent case mismatch"),
            (dict(TESTED="b"*40), "Tested commit mismatch"),
            (dict(COMMAND=""), "in command"),
        ]:
            with self.subTest(change=change), self.assertRaisesRegex(SystemExit, message):
                self.run_step(**change)
        for name in ("baseline", "decide", "confirm"):
            params = self.steps[name]["params"]
            for key in ("COMMENT", "LABEL", "EVENT"):
                self.assertEqual(params["env"][key], self.steps["decide"]["params"]["env"][key])
            self.assertNotIn("Invalid or stale verification evidence", params["script"])

    def inspection_checkout(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        root = Path("paperlens")
        root.mkdir()

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root).decode().strip()

        git("init", "-q")
        (root / "__tests__").mkdir()
        (root / "saofile.js").write_bytes(b"line\n" * 116)
        (root / "__tests__/generator.test.js").write_bytes(b"line\n" * 214 + b"last")
        (root / "link").symlink_to("saofile.js")
        (root / "binary").write_bytes(b"a\x00b")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
        self.sha = git("rev-parse", "HEAD")
        base = self.run_step("baseline")
        self.env.update(VERDICT="confirmed_by_inspection", BASE=base["case"], CASE=base["case"],
                        SNAPSHOT=base["snapshot"], TESTED=self.sha)
        return root

    def test_multiple_source_ranges(self):
        root = self.inspection_checkout()
        refs = [dict(path="saofile.js", start=5, end=5), dict(path="saofile.js", start=115, end=116),
                dict(path="__tests__/generator.test.js", start=99, end=99),
                dict(path="__tests__/generator.test.js", start=215, end=215)]
        (root / "saofile.js").write_text("working tree changed")
        result = self.run_step(SOURCES=json.dumps(refs))
        self.assertEqual(result["route"], "proceed")
        self.assertEqual(result["evidence"]["sources"], refs)
        with self.assertRaisesRegex(SystemExit, "reference 2: range exceeds"):
            self.run_step(SOURCES=json.dumps([refs[0], dict(refs[1], end=117)]))
        with self.assertRaisesRegex(SystemExit, "in trace"):
            self.run_step(SOURCES=json.dumps(refs), TRACE="")

    def test_invalid_sources(self):
        root = self.inspection_checkout()
        (root / "untracked").write_text("outside commit")
        ref = dict(path="saofile.js", start=1, end=1)
        for invalid in [[], {}, [None], [ref]*33, [dict(ref, extra=0)], [dict(ref, start=True)],
                        [dict(ref, start=0)], [dict(ref, end="1")], [dict(ref, start=2)],
                        *[[dict(ref, path=p)] for p in ("../secret", "/etc/passwd", "link", "binary",
                                                         "untracked", "missing", "__tests__", "*.js")]]:
            with self.subTest(invalid=invalid), self.assertRaises(SystemExit):
                self.run_step(SOURCES=json.dumps(invalid))
        with self.assertRaisesRegex(SystemExit, "Expected JSON"):
            self.run_step(SOURCES="saofile.js:5 and saofile.js:115-116")
        with self.assertRaisesRegex(SystemExit, "checkout HEAD mismatch"):
            self.sha = "b"*40
            base = self.run_step("baseline")
            self.run_step(BASE=base["case"], CASE=base["case"], TESTED=self.sha,
                          SNAPSHOT=base["snapshot"], SOURCES=json.dumps([ref]))

    def test_routes(self):
        for verdict, route in dict(reproduced="proceed",
                                   already_fixed="close", expected_behavior="close",
                                   cannot_reproduce="request_information", environment_blocked="report_blocker",
                                   inconclusive="maintainer_review").items():
            with self.subTest(verdict=verdict):
                result = self.run_step(VERDICT=verdict)
                self.assertEqual(result["route"], route)
                self.assertEqual(result["proceed"], route == "proceed")
                self.assertEqual(result["sha"], self.sha)

    def test_invalid_evidence(self):
        for change in [dict(COMMAND=""), dict(REGRESSION="unknown"), dict(VERDICT="pass"),
                       dict(VERDICT="confirmed_by_inspection", SOURCES="missing"),
                       dict(VERDICT="confirmed_by_inspection", TRACE=""),
                       dict(VERDICT="already_fixed", REFERENCE=""), dict(EVIDENCE="x"*701),
                       dict(CASE="other"), dict(TESTED="b"*40), dict(EVENT="later"),
                       dict(ACTOR="other"), dict(REPO="evil/repo"), dict(ISSUE="../7")]:
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.run_step(**change)

    def test_status_comment_does_not_invalidate_investigation(self):
        self.env.update(EVENT="", LABEL="", COMMENT="11")
        self.request.update(id=11, body="/issue-to-pr")
        base = self.run_step("baseline")
        self.comments.append(dict(user=self.bot, body="Verifying"))
        self.issue.update(updated_at="later", comments=1)
        self.comments[0]["body"] = "Investigated"
        self.issue["updated_at"] = "later still"
        self.assertEqual(base, self.run_step("baseline"))
        result = self.run_step(BASE=base["case"], CASE=base["case"], SNAPSHOT=base["snapshot"])
        self.assertTrue(result["proceed"])
        self.assertEqual(result["case"], base["case"])

    def test_exact_field_diagnostics(self):
        for edits, names in [
            (dict(title="Crash "), "issue.title"),
            (dict(body=None), "issue.body"),
            (dict(id=124), "issue.id"),
            (dict(title="secret", body="secret"), "issue.title, issue.body"),
        ]:
            with patch.dict(self.issue, edits), self.assertRaises(SystemExit) as error:
                self.run_step()
            self.assertEqual(str(error.exception), "Fields changed since baseline: " + names + ". Stop for review.")
        with self.assertRaisesRegex(SystemExit, "baseline: event, actor"):
            self.run_step(EVENT="other", ACTOR="other")
        self.sha = "b"*40
        with self.assertRaisesRegex(SystemExit, "baseline: commit.sha"):
            self.run_step(TESTED=self.sha)

    def test_snapshot_integrity(self):
        tampered = json.loads(self.env["SNAPSHOT"])
        tampered["actor"] = "0"*64
        for snapshot in ("", "{}", "null", json.dumps(tampered)):
            with self.subTest(snapshot=snapshot), self.assertRaises(SystemExit):
                self.run_step(SNAPSHOT=snapshot)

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
            zip(("", "baseline", "checkout", "investigate", "decide", "resolve"),
                ("baseline", "checkout", "investigate", "decide", "resolve", "confirm"))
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
            elif key in ("TYPE", "LABEL", "COMMENT"):
                self.assertTrue(value.startswith("{{trigger."))
            elif key in ("SCOPE", "CONFIDENCE"):
                self.assertEqual(value, "{{outputs.investigate." + key.lower() + "}}")
            elif key == "SNAPSHOT":
                self.assertEqual(value, "{{{outputs.baseline.output.snapshot}}}")
                self.assertEqual(value, self.steps["confirm"]["params"]["env"][key])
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

    def test_blocked_closure(self):
        for change in [dict(SCOPE="partial"), dict(CONFIDENCE="medium"), dict(TYPE="Bot"),
                       dict(LABEL="needs-rca"), dict(COMMENT="3", LABEL="")]:
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.run_step(VERDICT="already_fixed", **change)
        for change in [dict(locked=True), dict(labels=[]), dict(html_url=self.url + "8"),
                       dict(labels=self.issue["labels"] + [dict(name="security")])]:
            with patch.dict(self.issue, change), self.assertRaises(SystemExit):
                self.run_step(VERDICT="expected_behavior")
        self.events.append(dict(event="reopened", created_at="3"))
        with self.assertRaises(SystemExit):
            self.run_step(VERDICT="already_fixed")

    def test_existing_outcome_label_is_not_authorization(self):
        manifest = json.loads((ROOT / "spec/factory.json").read_text())
        label = manifest["labels"]["issue"]["resolved"]
        self.assertIn(label, json.loads((ROOT / "templates/labels.json").read_text()))
        self.issue["labels"].append(dict(name=label))
        for verdict in ("reproduced", "cannot_reproduce", "environment_blocked", "inconclusive"):
            decision = self.run_step(VERDICT=verdict)
            self.assertNotEqual(decision["route"], "close")
            self.assertNotIn("resolutionLabel", decision)
        self.events.clear()
        with self.assertRaises(SystemExit):
            self.run_step(VERDICT="already_fixed")

    def test_confirm_requires_closed_issue_and_matching_comment(self):
        self.assertFalse(self.run_step("confirm", ROUTE="proceed")["closed"])
        self.issue["labels"].extend([dict(name="bug"), dict(name="conf-high")])
        decision = self.run_step(VERDICT="already_fixed")
        self.assertEqual(decision["resolutionLabel"], "no-action-needed")
        args = dict(ROUTE="close", LINK=self.comment["html_url"], MARKER=decision["marker"],
                    PRIOR_LABELS=decision["priorLabels"])
        self.comment["body"] = decision["marker"] + self.sha + " fixed" * 30
        with self.assertRaises(SystemExit):
            self.run_step("confirm", **args)
        self.issue.update(state="closed", closed_by=self.bot, closed_at="3")
        with self.assertRaises(SystemExit):
            self.run_step("confirm", **args)  # Closed without the outcome label.
        self.issue["labels"].append(dict(name="no-action-needed"))
        for label in self.issue["labels"][:-1]:
            remaining = [item for item in self.issue["labels"] if item != label]
            with patch.dict(self.issue, labels=remaining), self.assertRaises(SystemExit):
                self.run_step("confirm", **args)
        self.issue["labels"].append(dict(name="concurrent-update"))
        original = self.steps
        for worker in ("bug-verification", "auto-root-cause-analysis"):
            worker_steps = (rca_candidate()["workflow"]["definition"] if worker == "auto-root-cause-analysis"
                            else definition(worker))
            self.steps = {s["id"]: s for s in worker_steps["steps"]}
            verified = self.run_step("confirm", REQUEST_EVENT=self.env["EVENT"], **args)
            self.assertTrue(verified["closed"])
            self.assertEqual(verified["resolutionLabel"], "no-action-needed")
        self.steps = original
        for change in [dict(user=dict(login="other")), dict(body="copied"), dict(updated_at="4")]:
            with patch.dict(self.comment, change), self.assertRaises(SystemExit):
                self.run_step("confirm", **args)
        self.sha = "b" * 40
        with self.assertRaises(SystemExit):
            self.run_step("confirm", **args)

    def rca_summary(self):
        self.steps = {s["id"]: s for s in rca_candidate()["workflow"]["definition"]["steps"]}
        self.assertEqual(self.run_step(MESSAGE="Need more evidence")["route"], "report_rca")
        self.env["BASE"] = case = self.run_step("baseline")["case"]
        self.comment["body"] = ("<!-- overcut:rca:done -->\n<!-- factory-resolution:" + case
                                + " -->" + self.sha + " Fixed in current release." * 6)
        summary = dict(case=case, sha=self.sha, route="close", scope="entire_issue", confidence="high",
                       verdict="already_fixed", reference="fixed in v2.0", comment=self.comment["html_url"])
        self.issue["labels"].append(dict(name="conf-high"))
        self.issue["updated_at"] = "after RCA"
        return summary

    def test_rca_verified_event_fallback(self):
        self.env["EVENT"] = ""
        self.events[0]["id"] = 81
        summary = self.rca_summary()
        self.assertEqual(self.run_step("baseline", EVENT="label-81")["case"], summary["case"])
        decision = self.run_step(MESSAGE=json.dumps(summary))
        self.assertEqual(decision["requestEvent"], "label-81")
        for step in ("baseline", "decide", "confirm"):
            self.assertEqual(self.steps[step]["params"]["env"]["LABEL"], "{{trigger.trigger.label}}")
            self.assertEqual(self.steps[step]["params"]["env"]["COMMENT"], "{{trigger.trigger.commentId}}")
        self.issue.update(state="closed", closed_by=self.bot, closed_at="3")
        self.issue["labels"].append(dict(name="no-action-needed"))
        args = dict(ROUTE="close", LINK=decision["comment"], MARKER=decision["marker"],
                    PRIOR_LABELS=decision["priorLabels"], REQUEST_EVENT=decision["requestEvent"])
        self.assertTrue(self.run_step("confirm", **args)["closed"])
        with patch.dict(self.events[0], id=82), self.assertRaisesRegex(SystemExit, "RCA request changed"):
            self.run_step("confirm", **args)
        with patch.dict(self.events[0], event="unlabeled"), self.assertRaisesRegex(SystemExit, "No current"):
            self.run_step("confirm", **args)
        with patch.dict(self.events[0], actor=dict(login="other")), self.assertRaisesRegex(SystemExit, "actor mismatch"):
            self.run_step("confirm", **args)

    def test_rca_rejects_changed_or_unsupported_event(self):
        self.env["EVENT"] = ""
        self.events[0]["id"] = 81
        summary = self.rca_summary()
        with patch.dict(self.events[0], id=82), self.assertRaises(SystemExit):
            self.run_step(MESSAGE=json.dumps(summary))
        self.events.append(dict(event="reopened", created_at="2"))
        with self.assertRaisesRegex(SystemExit, "predates issue reopening"):
            self.run_step("baseline")
        with self.assertRaisesRegex(SystemExit, "supported request trigger"):
            self.run_step("baseline", LABEL="needs-design")

    def test_rca_standalone_event_fallback(self):
        self.env.update(EVENT="", LABEL="needs-rca")
        self.events[0].update(id=81, label=dict(name="needs-rca"))
        label_summary = self.rca_summary()
        self.assertEqual(self.run_step(MESSAGE=json.dumps(label_summary))["requestEvent"], "label-81")
        self.env.update(LABEL="", COMMENT="11")
        self.events.clear()
        self.request["id"] = 11
        comment_summary = self.rca_summary()
        self.assertEqual(self.run_step(MESSAGE=json.dumps(comment_summary))["requestEvent"], "comment-11")
        with patch.dict(self.request, body="/issue-to-pr"), self.assertRaisesRegex(SystemExit, "Invalid RCA command"):
            self.run_step("baseline")

    def test_rca_recompiles_published_definition_without_changes(self):
        compiled = rca_candidate()
        with tempfile.TemporaryDirectory() as tmp:
            workflows = Path(tmp)
            (workflows / "auto-root-cause-analysis.json").write_text(json.dumps(compiled))
            (workflows / "bug-verification.json").write_bytes(
                (ADAPTER / "workflows/bug-verification.json").read_bytes())
            with patch("compile_rca_event.WORKFLOWS", workflows):
                self.assertEqual(rca_candidate(), compiled)

    def test_standalone_command(self):
        self.env.update(LABEL="", COMMENT="11")
        self.issue["labels"] = []
        self.events = []
        args = dict(MESSAGE=json.dumps(self.rca_summary()))
        self.assertEqual(self.run_step(**args)["route"], "close")
        for change in [dict(body="/triage"), dict(updated_at="3"), dict(user=dict(login="other", type="User"))]:
            with patch.dict(self.request, change), self.assertRaises(SystemExit):
                self.run_step(**args)
        self.events.append(dict(event="reopened", created_at="2"))
        with self.assertRaises(SystemExit):
            self.run_step(**args)

    def test_standalone_label(self):
        self.env["LABEL"] = self.events[0]["label"]["name"] = "needs-rca"
        self.issue["labels"] = []
        args = dict(MESSAGE=json.dumps(self.rca_summary()))
        self.assertEqual(self.run_step(**args)["route"], "close")
        self.events[0]["actor"]["login"] = "other"
        with self.assertRaises(SystemExit):
            self.run_step(**args)

    def test_rca(self):
        summary = self.rca_summary()
        decision = self.run_step(MESSAGE=json.dumps(summary))
        self.assertEqual(decision["route"], "close")
        self.assertEqual(decision["resolutionLabel"], "no-action-needed")
        for change in [dict(confidence="low"), dict(scope="partial"), dict(verdict="cannot_reproduce"),
                       dict(case="different"), dict(comment="https://example.org/")]:
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.run_step(MESSAGE=json.dumps(summary | change))
        self.comments.append(dict(id=11, user=dict(login="human"), updated_at="later"))
        with self.assertRaises(SystemExit):
            self.run_step(MESSAGE=json.dumps(summary))

    def test_supervisor(self):
        parent = json.loads((ADAPTER / "orchestrations/issue-to-pr-implementation.json").read_text())
        instructions = parent["orchestration"]["definition"]["instructions"]
        for phrase in ("Bug Verification", "direct reuse", "decide.output", "confirmed_by_inspection",
                       "cannot_reproduce", "Never close", "non-bugs", "reverify changed HEAD"):
            self.assertIn(phrase, instructions)
        for name in ("issue-to-pr-implementation", "standalone-bug-rca"):
            path = ADAPTER / f"orchestrations/{name}.json"
            policy = json.loads(path.read_text())["orchestration"]["definition"]["instructions"]
            self.assertIn("confirm.output with closed=true", policy)
            self.assertIn("Never retry writes", policy)
        self.assertIn("recommend Bug Verification", str(definition("automated-ticket-triage")))
        self.assertIn("regression test", str(definition("create-pr-from-design")))


if __name__ == "__main__":
    unittest.main()
