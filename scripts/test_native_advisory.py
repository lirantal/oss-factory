"""Exercise individual operations with synthetic responses. No credentials or network."""
import json
import sys
import unittest
from unittest.mock import patch
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "adapters/overcut"
sys.path.insert(0, str(HERE))
import native_worker as w
from native_advisory import load_native, definitions, supervisor

CONFIG, PLAN = load_native()
TARGET = CONFIG["targets"]["lirantal/daloradius"]
GHSA = "GHSA-2345-6789-cfgh"
HEAD = "a"*40
ROOT = "/security-advisories/" + GHSA


class Case(unittest.TestCase):
    def manual_publication(self):
        self.item.update(state="published", published_at="2020-01-01T00:00:00Z")
        self.created = True
        self.pr.update(merged=True, merge_commit_sha="b"*40)
        self.comments = [dict(self.user, body=m) for m in
                         (w.receipt(self.pr), w.queue_key(self.env, self.pr))]

    def test_manual_publication(self):
        for stage in (*w.WAITS, None):
            with self.subTest(stage=stage):
                self.setUp()
                self.manual_publication()
                if stage:
                    self.labels.add(w.WAITS[stage])
                self.assertEqual(w.wake(TARGET, self.request), 1)
                self.assertFalse(self.labels)
                self.env["LABEL"] = w.WAITS[stage or "publish"]
                self.assertEqual(self.call("bind"), "resume-publish")
                self.assertEqual(self.call("publish"), "published")
                self.assertNotIn(("PATCH", ROOT), self.writes)
                self.assertEqual(self.call("thank"), "posted")
                self.assertIn("https://github.com/lirantal/daloradius/pull/45.", self.comments[-1]["body"])
                self.assertEqual(self.tracker, "closed")
                self.assertEqual(w.wake(TARGET, self.request), 0)

    def test_manual_publication_requires_bound_merge(self):
        self.manual_publication()
        self.labels.add(w.WAITS["publish"])
        self.pr["merged"] = False
        self.assertEqual(w.wake(TARGET, self.request), 0)
        self.pr["merged"] = True
        self.comments.pop()
        self.assertEqual(w.wake(TARGET, self.request), 0)
        with self.assertRaisesRegex(w.Hold, "unbound-wait"):
            self.call("thank")
        self.assertFalse(self.writes)

    def test_bounded_recovery_and_safe_comment_failure(self):
        self.manual_publication()
        def denied(path, method="GET", body=None):
            if method == "POST":
                raise w.urllib.error.HTTPError("private", 403, "private", {}, None)
            return self.request(path, method, body)
        with self.assertRaisesRegex(w.Hold, "^reporter-comment-http-403$"):
            w.run("thank", TARGET, self.env, denied)
        self.assertEqual(self.tracker, "open")
        self.events = [dict(event="unlabeled", label=dict(name=w.WAITS["publish"]),
                            created_at="2021-01-01T00:00:00Z")] * 3
        self.assertEqual(w.wake(TARGET, self.request), 0)
        self.assertFalse(self.writes)

    def test_published_comment_rejected(self):
        self.manual_publication()
        original = "Original text and whitespace.  \n"
        self.item["description"] = original
        def reject(path, method="GET", body=None):
            if method == "POST":
                self.assertEqual(path, ROOT + "/comments")
                raise w.urllib.error.HTTPError("private", 422, "private", {}, None)
            if path == ROOT and method == "PATCH":
                self.assertEqual(set(body), {"description"})
            return self.request(path, method, body)
        self.assertEqual(w.run("thank", TARGET, self.env, reject), "posted")
        self.assertTrue(self.item["description"].startswith(original))
        self.assertIn("https://github.com/lirantal/daloradius/pull/45.", self.item["description"])
        self.assertEqual(self.tracker, "closed")
        self.tracker = "open"
        self.call("thank")
        self.assertEqual(self.writes.count(("PATCH", ROOT)), 1)
        self.assertNotIn(("POST", ROOT + "/comments"), self.writes)

    def test_changed_description_prevents_closure(self):
        self.manual_publication()
        self.item["description"] = "Initial"
        def race(path, method="GET", body=None):
            if method == "POST":
                self.item["description"] = "Maintainer edit"
                raise w.urllib.error.HTTPError("private", 422, "private", {}, None)
            return self.request(path, method, body)
        with self.assertRaisesRegex(w.Hold, "changed-advisory"):
            w.run("thank", TARGET, self.env, race)
        self.assertFalse(self.writes)

    def test_close_retry_preserves_thanks(self):
        self.manual_publication()
        def fail_close(path, method="GET", body=None):
            if method == "PATCH":
                return {"state": "open"}
            return self.request(path, method, body)
        with self.assertRaisesRegex(w.Hold, "tracker-close-unconfirmed"):
            w.run("thank", TARGET, self.env, fail_close)
        self.assertEqual(self.tracker, "open")
        self.assertEqual(self.call("thank"), "posted")
        self.assertEqual(self.writes.count(("POST", ROOT + "/comments")), 1)

    def test_compiled_assignment(self):
        workers = dict(definitions(CONFIG))
        self.created = True
        for stage, path in (("bind", "/issues/1"), ("verification", "/issues/45")):
            script = workers[stage]["steps"][0]["params"]["script"]
            namespace = {"__name__": "fixture"}
            exec(script.split("\n", 2)[2].rsplit("\nWORKER", 1)[0], namespace)
            users = [{"id": 99, "login": "other"}]
            writes = []

            def request(url, method="GET", body=None):
                if url == path + "/assignees":
                    self.assertEqual((method, body), ("POST", {"assignees": ["lirantal"]}))
                    writes.append(url)
                    users.append({"id": TARGET["owner"], "login": "lirantal"})
                    return {"assignees": users}
                if url == path:
                    return dict(self.request(url) if stage == "bind" else {}, assignees=users)
                return self.request(url, method, body)

            for expected in ("added", "present"):
                output = {}
                namespace["run"](stage, TARGET, self.env, request, output)
                self.assertEqual(output["assignment"], expected)
            self.assertEqual(writes, [path + "/assignees"])
            self.assertEqual(users[0]["login"], "other")
            with self.assertRaises(namespace["Hold"]):
                namespace["run"](stage, TARGET, dict(self.env, ACTOR="other"), request, {})
            self.assertEqual(len(writes), 1)

    def setUp(self):
        self.env = dict(REPO=TARGET["repo"], ACTOR="lirantal", COMMENT="71", ISSUE="1",
                        BODY="/advisory-intake " + GHSA)
        self.user = dict(user=dict(id=316371, type="User"), created_at="a", updated_at="a")
        self.item = dict(ghsa_id=GHSA, state="triage", vulnerabilities=[dict(package=dict(name="demo"))])
        self.proof = dict(command=71, verification="confirmed", metadata={"cwe_ids":["CWE-20"]})
        self.comments = []
        self.pr = dict(number=45, title="Correct rounding", body="https://github.com/lirantal/daloradius/issues/1", merged=False, state="open", mergeable=True, mergeable_state="clean",
                       draft=False, head=dict(repo=dict(id=TARGET["id"]), ref="prbuilder/advisory-1", sha=HEAD),
                       base=dict(repo=dict(id=TARGET["id"]), ref="master"))
        self.created = False
        self.writes = []
        self.status = "ahead"
        self.docs = False
        self.checks = []
        self.statuses = []
        self.labels = set()
        self.tracker = "open"
        self.events = []

    def request(self, path, method="GET", body=None):
        if method != "GET":
            self.writes.append((method, path))
        if path == "":
            return dict(full_name=TARGET["repo"], id=TARGET["id"], default_branch="master", archived=False, private=False, owner={"id":316371})
        if path.startswith("/issues?"):
            return [dict(number=1, labels=[dict(name=l) for l in self.labels],
                         updated_at="2020-01-01T00:00:00Z")] if self.tracker == "open" else []
        if path.startswith("/issues/1/events?"):
            return self.events
        if path.startswith("/issues/1/comments?"):
            return [self.request("/issues/comments/71")]
        if path.startswith("/labels/"):
            return {}
        if path == "/issues/1/labels":
            self.labels.update(body["labels"])
            return [dict(name=l) for l in self.labels]
        if method == "DELETE":
            self.labels.remove(path.split("/")[-1])
            return []
        if path.startswith("/commits/" + HEAD + "/status?"):
            return dict(sha=HEAD, statuses=self.statuses,total_count=len(self.statuses))
        if path.startswith("/commits/" + HEAD + "/check-runs?"):
            return dict(check_runs=self.checks,total_count=len(self.checks))
        if path == "/issues/1":
            if method == "PATCH":
                self.assertEqual(body, {"state": "closed"})
                self.tracker = "closed"
            return dict(user=self.user["user"], body="## Remediation\nCorrect rounding\n## Acceptance criteria\nTest rounding", url="issue", state=self.tracker, labels=[{"name":"security-advisory-tracking"}])
        if path == "/issues/comments/71":
            return dict(self.user, id=71, body=self.env["BODY"], issue_url="issue")
        if path == ROOT:
            if method == "PATCH":
                self.item.update(body)
            return self.item
        if path.startswith(ROOT + "/comments"):
            if method == "POST":
                self.comments.append(dict(self.user, **body))
                return self.comments[-1]
            return self.comments + [dict(self.user, id=11, body="/advisory-evidence " + json.dumps(self.proof))]
        if path == "/commits/master":
            return {"sha": HEAD}
        if path.startswith("/contents/"):
            if self.docs:
                return dict(type="file", encoding="base64", content="YWJj")
            raise w.urllib.error.HTTPError("example", 404, "Missing", {}, None)
        if path == ROOT + "/cve":
            self.item["cve_id"] = "CVE-2026-0000"
            return {}
        if path.startswith("/pulls?"):
            return [self.pr] if self.created else []
        if path.startswith("/pulls/45/files?"):
            return [dict(filename=f, additions=1) for f in ("code.py", "tests/test_code.py")]
        if path == "/releases/latest":
            return {"tag_name":"v1.1"}
        if path == "/pulls/45":
            return self.pr
        if path == "/branches/master/protection":
            return dict(required_status_checks=dict(strict=True, contexts=["test"]), enforce_admins=dict(enabled=True))
        if path == "/pulls/45/merge":
            self.assertEqual(body["sha"], HEAD)
            self.pr.update(merged=True, merge_commit_sha="b"*40)
            return {}
        if path == "/releases/tags/v1.1":
            return dict(tag_name="v1.1", draft=False, prerelease=False)
        if path == "/compare/" + "b"*40 + "...v1.1":
            return {"status": self.status}
        self.fail(path)

    def call(self, stage):
        return w.run(stage, TARGET, self.env, self.request)

    def test_publish_while_cve_pending(self):
        self.created = True
        for stage in ("verification", "metadata", "accept", "request-cve"):
            self.call(stage)
        self.item["cve_id"] = None
        for stage in ("public-fix", "merge", "release"):
            self.call(stage)
        with self.assertRaisesRegex(w.Hold, "await-fixed-version"):
            self.call("publish")
        self.assertEqual(self.call("fixed-version"), "updated")
        self.assertEqual(self.call("publish"), "published")
        self.assertIn("pull/45", self.comments[-1]["body"])
        self.assertEqual(self.writes[-2:], [("POST", ROOT + "/comments"), ("PATCH", ROOT)])
        self.assertEqual(self.call("publish"), "published")
        self.assertEqual(self.call("thank"), "posted")
        self.assertFalse(self.labels)
        self.assertEqual(self.writes.count(("POST", ROOT + "/cve")), 1)

    def test_success(self):
        self.assertEqual(self.call("bind"), "bound")
        self.created = True
        stage = "scope"
        while stage != "complete":
            if stage == "public-fix":
                self.created = True
            result = self.call(stage)
            stage = "public-fix" if result == "existing" else PLAN["steps"][stage][result]
        self.assertEqual(self.item["state"], "published")
        self.assertEqual(self.item["vulnerabilities"][0]["patched_versions"], "1.1")
        self.assertIn("/pull/45", self.comments[-1]["body"])
        self.assertEqual(self.tracker, "closed")
        self.assertEqual(w.wake(TARGET, self.request), 0)
        self.assertEqual(len(self.comments), 6)

    def test_decline(self):
        self.proof["verification"] = "disproved"
        with self.assertRaises(w.Hold):
            self.call("close")
        self.call("invalid-comment")
        self.assertEqual(self.call("close"), "closed")

    def test_policies(self):
        self.proof.update(scope="excluded", citations={"SECURITY.md":"abc","THREAT_MODEL.md":"abc"}, policy_sha=HEAD)
        self.assertEqual(self.call("scope"), "unclear")
        self.docs = True
        self.assertEqual(self.call("scope"), "excluded")
        self.call("scope-comment")
        self.assertEqual(self.call("close"), "closed")

    def test_target_selection(self):
        for repo, target in CONFIG["targets"].items():
            def read(path):
                if not path:
                    return dict(full_name=repo, id=target["id"], default_branch=target["base"],
                                archived=False, private=False, owner={"id":316371})
                return self.request(path)
            self.assertEqual(w.run("bind",target,dict(self.env,REPO=repo),read),"bound")
            with self.assertRaises(w.Hold):
                w.run("bind",dict(target,id=42),dict(self.env,REPO=repo),read)
        with self.assertRaises(w.Hold):
            w.run("bind",None,self.env,self.request)
        with self.assertRaises(w.Hold):
            w.run("bind",TARGET,self.env,lambda p: dict(self.request(p),labels=[]))

    def test_untrusted(self):
        self.user["user"]["id"] = 8
        with self.assertRaises(w.Hold):
            self.call("bind")
        self.assertFalse(self.writes)

    def test_ci_and_release(self):
        self.created = True
        self.call("verification")
        for stage in ("metadata", "accept", "request-cve", "public-fix"):
            self.call(stage)
        self.pr["mergeable_state"] = "blocked"
        self.assertEqual(self.call("merge"), "queued")
        self.pr["mergeable_state"] = "clean"
        self.call("merge")
        self.status = "behind"
        with self.assertRaises(w.Hold):
            self.call("publish")
        self.assertEqual(self.item["state"], "draft")

    def test_accepted_and_changed_head(self):
        self.item.update(state="draft", submission={"accepted":True}, cve_id="CVE-2026-0000")
        self.proof = {}
        self.created = True
        self.assertEqual(self.call("verification"), "confirmed")
        self.created = True
        self.assertEqual(self.call("request-cve"), "existing")
        self.call("public-fix")
        self.pr["head"]["sha"] = "d"*40
        with self.assertRaisesRegex(w.Hold, "unverified-head"):
            self.call("merge")

    def test_blank_tracking_issue(self):
        self.proof = {}
        def blank(path, *args):
            row = self.request(path, *args)
            if path == "/issues/1":
                row["body"] = None
            return row
        with self.assertRaisesRegex(w.Hold, "insufficient-task"):
            w.run("verification", TARGET, self.env, blank)
        self.item.update(summary="Incorrect invoice rounding", description="src/billing.php PRIVATE")
        output = {}
        self.assertEqual(w.run("verification", TARGET, self.env, blank, output), "needs-remediation")
        self.assertEqual(output["task"]["files"], ["src/billing.php"])
        self.assertNotIn("PRIVATE", str(output))
        self.assertEqual(len(self.comments), 1)
        self.created = True
        self.assertEqual(w.run("verification", TARGET, self.env, blank), "remediation-prepared")
        self.assertEqual(w.run("verification", TARGET, self.env, blank), "remediation-prepared")
        self.assertEqual(len(self.comments), 3)
        with self.assertRaisesRegex(w.Hold, "missing-confirmation"):
            w.run("accept", TARGET, self.env, blank)

    def test_private_design(self):
        self.proof = {}
        self.created = True
        self.comments = [dict(self.user, body="## Remediation\nRounding\n## Acceptance criteria\nRound totals")]
        def blank(path, *args):
            row = self.request(path, *args)
            if path == "/issues/1":
                row["body"] = None
            return row
        self.assertEqual(w.run("verification", TARGET, self.env, blank), "remediation-prepared")
        with self.assertRaises(w.Hold):
            w.run("accept", TARGET, self.env, blank)
        self.assertEqual(self.comments[-1]["body"], "Proposed correction: https://github.com/lirantal/daloradius/pull/45")
        self.item.update(state="draft", submission={"accepted":True}, cve_id="CVE-2026-0000")
        self.assertEqual(w.run("metadata", TARGET, self.env, blank), "current")
        self.assertEqual(w.run("request-cve", TARGET, self.env, blank), "existing")

    def test_automatic_disposition_and_continuations(self):
        self.proof = {}
        self.item["summary"] = "Invoice totals rounded incorrectly"
        self.assertEqual(self.call("verification"), "needs-remediation")
        self.created = True
        self.pr["user"] = {"id":214991067}
        self.pr["head"]["ref"] = "prbuilder/advisory-1"
        self.pr["base"]["sha"] = HEAD
        self.pr["body"] += "\nRegression failed before and passed after: " + HEAD
        self.assertEqual(self.call("verification"), "confirmed")
        self.assertEqual(self.call("metadata"), "current")
        self.assertEqual(self.call("accept"), "draft")
        self.assertEqual(self.call("request-cve"), "existing")
        self.item.pop("cve_id")
        self.call("public-fix")
        self.checks = [dict(head_sha=HEAD, status="completed", conclusion="failure")]
        self.assertEqual(self.call("merge"), "queued")
        self.assertEqual(w.wake(TARGET, self.request), 0)
        self.checks[0].update(conclusion="success")
        self.assertEqual(w.wake(TARGET, self.request), 1)
        self.env["LABEL"] = w.WAITS["merge"]
        self.assertEqual(self.call("bind"), "resume-merge")
        self.assertEqual(self.call("merge"), "merged")
        self.status = "behind"
        self.assertEqual(self.call("release"), "queued")
        self.assertEqual(w.wake(TARGET, self.request), 0)
        self.status = "ahead"
        self.assertEqual(w.wake(TARGET, self.request), 1)
        self.env["LABEL"] = w.WAITS["release"]
        self.assertEqual(self.call("bind"), "resume-release")
        self.call("release")
        self.call("fixed-version")
        self.assertFalse(self.item.get("cve_id"))
        self.assertNotIn(w.WAITS["publish"], self.labels)
        # Simulate a case queued by the previous deployment.
        self.labels.add(w.WAITS["publish"])
        row = self.item["vulnerabilities"][0]
        version = row.pop("patched_versions")
        self.assertEqual(w.wake(TARGET, self.request), 0)
        row["patched_versions"] = version
        self.assertEqual(w.wake(TARGET, self.request), 1)
        self.env["LABEL"] = w.WAITS["publish"]
        self.assertEqual(self.call("bind"), "resume-publish")
        self.assertEqual(self.call("publish"), "published")
        self.assertEqual(self.call("thank"), "posted")
        self.assertEqual(self.writes.count(("POST", ROOT + "/cve")), 1)
        self.assertEqual(self.writes.count(("PUT", "/pulls/45/merge")), 1)

    def test_status_and_untrusted_attestation(self):
        self.statuses = [dict(state="pending")]
        self.assertFalse(w.green(self.request, self.pr))
        self.statuses = []
        self.assertTrue(w.green(self.request, self.pr))
        self.checks = [dict(head_sha="b"*40, status="completed", conclusion="success")]
        self.assertFalse(w.green(self.request, self.pr))
        self.proof = {}
        self.item["summary"] = "Invoice totals rounded incorrectly"
        self.call("verification")
        self.created = True
        self.pr["user"] = {"id":3}
        self.pr["head"]["ref"] = "prbuilder/advisory-1"
        self.pr["body"] += "\nRegression failed before and passed after: " + HEAD
        self.assertEqual(self.call("verification"), "remediation-prepared")

    def test_private_task_binding(self):
        self.item.update(summary="Incorrect invoice rounding", description="billing.php")
        output = {}
        self.assertEqual(w.run("verification", TARGET, self.env, self.request, output), "needs-remediation")
        self.assertEqual(output["task"]["advisory"], GHSA)
        self.assertEqual(output["task"]["command"], "71")
        self.assertEqual(output["task"]["files"], ["billing.php"])
        self.assertIn("Base revision", self.comments[-1]["body"])
        self.assertIn(GHSA, self.comments[-1]["body"])
        self.created = True
        self.pr["head"]["ref"] = "prbuilder/advisory-2"
        self.assertFalse(w.linked(self.request, TARGET, "1"))
        self.pr["head"]["ref"] = "prbuilder/advisory-1"
        self.pr["body"] += "\nhttps://github.com/lirantal/daloradius/issues/2"
        with self.assertRaisesRegex(w.Hold, "conflicting-pr-tracker"):
            self.call("verification")
        def conflicting(path, *args):
            row = self.request(path, *args)
            if path == "/issues/1":
                row["title"] = "GHSA-cccc-cccc-cccc"
            return row
        with self.assertRaisesRegex(w.Hold, "conflicting-advisory"):
            w.run("bind", TARGET, self.env, conflicting)

    def test_asset_isolation(self):
        from tempfile import TemporaryDirectory
        from advisory_asset import check_task, save_task, validate_task
        self.item.update(summary="Invoice rounding correction", description="src/billing.php")
        output = {}
        w.run("verification", TARGET, self.env, self.request, output)
        task = output["task"]
        with TemporaryDirectory() as work:
            path = Path(work) / "advisory-task.json"
            with self.assertRaises(ValueError):
                check_task(self.env, CONFIG["targets"], path)
            save_task(task, self.env, CONFIG["targets"], path)
            check_task(self.env, CONFIG["targets"], path)
            with self.assertRaises(FileExistsError):
                save_task(task, self.env, CONFIG["targets"], path)
            for key, value in [("ISSUE","2"), ("COMMENT","72"), ("REPO","lirantal/npq"),
                               ("BODY","/advisory-intake GHSA-cccc-cccc-cccc")]:
                with self.assertRaises(ValueError):
                    check_task(dict(self.env, **{key:value}), CONFIG["targets"], path)
            for change in [dict(extra="data"), dict(files=["../secret.txt"]), dict(base="other")]:
                with self.assertRaises(ValueError):
                    validate_task(dict(task, **change), self.env, CONFIG["targets"])

    def test_private_report_preserves_markdown_and_limits_attachment_requests(self):
        from tempfile import TemporaryDirectory
        from advisory_report import check_report, write_report

        first = "https://github.com/user-attachments/assets/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        second = "https://user-images.githubusercontent.com/123/synthetic.png"
        foreign = "https://other.example/ignored.png"
        markdown = ("# Synthetic report\n\n" + "Original observations. " * 300 + "\n\n"
                    f"![primary]({first})\n![reference][fixture]\n"
                    f"[fixture]: {second}\n<img src='{foreign}'>\n"
                    f"![duplicate]({first})\n")
        png = b"\x89PNG\r\n\x1a\nsynthetic payload"
        calls = []

        def download(url):
            calls.append(url)
            return ("png", png) if url == first else None

        with TemporaryDirectory() as work:
            task = Path(work) / "advisory-task.json"
            task.write_bytes(b"case-bound synthetic brief")
            write_report(markdown, task, download=download)
            self.assertEqual(calls, [first, second])
            manifest = check_report(task)
            self.assertEqual([row["status"] for row in manifest["images"]],
                             ["available", "unavailable", "unavailable"])
            report = task.with_name("advisory-report")
            self.assertEqual((report / "report.md").read_bytes(), markdown.encode())
            self.assertNotIn(first, (report / "manifest.json").read_text())
            sandbox = {"__name__": "advisory_image_canary"}
            code = "\n".join((HERE / file).read_text() for file in
                             ("advisory_report.py", "advisory_image_mcp.py"))
            exec(code, sandbox)
            from base64 import b64decode
            (report / "image-1.ocr.txt").write_text("Synthetic screenshot words")
            transcript, content = sandbox["image_content"](1, task)
            self.assertIn("Synthetic screenshot words", transcript["text"])
            self.assertEqual(sandbox["image_content"](1, task, False), [transcript])
            self.assertEqual((content["type"], content["mimeType"], b64decode(content["data"])),
                             ("image", "image/png", png))
            for index in (True, "../manifest.json", 2):
                with self.assertRaises(ValueError):
                    sandbox["image_content"](index, task)
            with self.assertRaises(FileExistsError):
                write_report("replacement", task, download=download)
            image = report / manifest["images"][0]["file"]
            image.write_bytes(png + b"changed")
            with self.assertRaisesRegex(ValueError, "Changed private image"):
                check_report(task)
            image.write_bytes(png)
            task.write_text("different case")
            with self.assertRaisesRegex(ValueError, "Changed private report"):
                check_report(task)

    def test_private_report_candidate_does_not_change_production_binding(self):
        from compile_advisory_evidence import build

        candidate = build()
        verifier = candidate["advisory-verification.json"]["workflow"]["definition"]["steps"][0]
        code = verifier["params"]["script"].split("\n", 2)[2].rsplit("\nWORKER", 1)[0]
        compile(code, "advisory-verification", "exec")
        fix = candidate["advisory-remediation.json"]["workflow"]["definition"]
        self.assertEqual([step["id"] for step in fix["steps"]],
                         ["validate", "clone", "revision", "ocr", "design", "cleanup", "implement"])
        self.assertNotEqual(fix["steps"][4]["params"]["agentId"], fix["steps"][-1]["params"]["agentId"])
        self.assertEqual(fix["statusUpdateMethod"], "none")
        self.assertFalse(fix["allowTaskOutcome"])
        self.assertEqual(candidate["designer.json"]["secrets"], [])
        self.assertEqual(candidate["image-server.json"]["allowedTools"], ["read_advisory_image"])
        self.assertNotIn("advisory-report", dict(definitions(CONFIG))["verification"]["steps"][0]["params"]["script"])

    def test_ocr_inherits_runner_registry_without_forwarding_job_secrets(self):
        import advisory_ocr as ocr
        report = {"images": [{"status": "available", "file": "synthetic.png"}]}
        firewall = {"SNYK_FIREWALL_TENANT_ID": "fixture", "SNYK_FIREWALL_TOKEN": "synthetic"}
        environment = {**firewall, "PATH": "/bin", "HOME": "/runner", "SECRET": "private",
                       "npm_config_registry": "https://override.invalid/"}
        with patch.object(ocr, "check_report", return_value=report, create=True), \
                patch.dict(os.environ, environment, clear=True), \
                patch.object(ocr.subprocess, "run") as run:
            ocr.transcribe_screenshots(Path("task.json"), {})
        install, recognize = run.call_args_list
        command = install.args[0]
        self.assertEqual(command[:-1], ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"])
        self.assertTrue(command[-1].startswith("--cache="))
        base = {"PATH": "/bin", "HOME": "/runner", "TMPDIR": str(install.kwargs["cwd"])}
        self.assertEqual(install.kwargs["env"], {**base, **firewall})
        self.assertEqual(recognize.kwargs["env"], base)

    def test_signed_github_asset_redirect_is_bound_to_the_requested_image(self):
        from advisory_report import AttachmentRedirect, attachment_url
        from urllib.request import Request

        identity = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        source = Request(f"https://github.com/user-attachments/assets/{identity}")
        target = f"https://github-production-user-asset-6210df.s3.amazonaws.com/1/2-{identity}.png?signature=test"
        handler = AttachmentRedirect()
        self.assertFalse(attachment_url(target))
        accepted = handler.redirect_request(source, None, 302, "", {}, target)
        self.assertEqual(accepted.full_url, target)
        for url in (target.replace(identity, "ffffffff-bbbb-cccc-dddd-eeeeeeeeeeee"),
                    target.replace("s3.amazonaws.com", "s3.amazonaws.com.example"), target.split("?")[0]):
            self.assertIsNone(handler.redirect_request(source, None, 302, "", {}, url))

    def test_compiled_private_report_receipt_omits_evidence(self):
        import os
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        definition = dict(definitions(CONFIG, private_report=True))["verification"]
        script = definition["steps"][0]["params"]["script"]
        source = script.split("\n", 2)[2].rsplit("\nWORKER", 1)[0]
        before, main = source.rsplit('if __name__ == "__main__":\n', 1)
        namespace = {"__name__": "advisory_receipt_fixture"}
        self.item.update(summary="Correct invoice rounding", description="Private synthetic report marker.")
        with TemporaryDirectory() as work:
            path = Path(work) / "advisory-task.json"
            receipt = Path(work) / "receipt.json"
            with patch.dict(os.environ, dict(self.env, OC_OUTPUT_FILE=str(receipt))):
                exec(before, namespace)
                save = namespace["save_task"]
                namespace.update(api=self.request, ASSET=path,
                                 save_task=lambda task, env, targets: save(task, env, targets, path))
                exec('if True:\n' + main, namespace)
            written = path.with_name("advisory-report") / "report.md"
            self.assertEqual(written.read_text(), self.item["description"])
            self.assertEqual(json.loads(receipt.read_text()), dict(stage="verification", result="needs-remediation",
                                                                  asset="advisory-task.json"))

    def test_merge_event_readback(self):
        self.created = True
        self.pr.update(merged=True, state="closed")
        events = [dict(event="merged", commit_id="c"*40)]
        def get(path, *args):
            if path.startswith("/issues/45/events?"):
                return events
            return self.request(path, *args)
        result = w.fix(get, TARGET, "1", "merge", lambda message: True)
        self.assertEqual(result["merge_commit_sha"], "c"*40)
        self.item.update(state="draft")
        self.comments = [dict(self.user, body=m) for m in
                         (w.receipt(self.pr), w.queue_key(self.env, self.pr))]
        def release_get(path, *args):
            if path == "/compare/" + "c"*40 + "...v1.1":
                return {"status":"identical"}
            return get(path, *args)
        self.assertTrue(w.ready("release", self.env, TARGET, release_get))
        self.env["LABEL"] = w.WAITS["release"]
        self.assertEqual(w.run("bind", TARGET, self.env, release_get), "resume-release")
        events.append(dict(event="merged", commit_id="d"*40))
        with self.assertRaisesRegex(w.Hold, "ambiguous-merge-event"):
            w.fix(get, TARGET, "1", "release", lambda message: True)
        self.assertFalse(self.writes)

    def test_compilation(self):
        index = json.loads((HERE / "index.json").read_text())
        ids = {k:index["workflows"]["advisory-"+k]["sourceId"] for k in CONFIG["workers"]}
        parent = supervisor(CONFIG, PLAN, ids)
        self.assertIn("result=remediation-prepared", parent["instructions"])
        self.assertIn("Never request", parent["instructions"])
        self.assertIn("Complete with outcome blocked", parent["instructions"])
        self.assertEqual(parent["entryTriggers"][0]["firstWorkflowId"], ids["bind"])
        for key, worker in definitions(CONFIG):
            code = worker["steps"][0]["params"]["script"].split("\n", 2)[2].rsplit("\nWORKER", 1)[0]
            compile(code, key, "exec")
            self.assertIn("TARGETS=", code)
            self.assertIn(worker["name"], parent["instructions"])


if __name__ == "__main__":
    unittest.main()
