"""Synthetic judgments and independently matched receipts. No models or service calls."""
import base64
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from unittest.mock import patch
import unittest

from compile_review import ROOT
from fac_ownership import read
from fac_severity import calibrate, canonical, ready_route, validate
from compile_review_severity import calibration_prompt, report
from overcut_projection import ordered_steps
from review_handoff import claim_application, fix_batch, issue_fix, receive_fix, same_batch
from review_receipt_canary import audience, receiver, relay
from review_phase import READY, ISSUE, MERGE, FIX, REVIEW
from review_severity import build as compile_candidates, compiled_skill
from review_severity_pins import FORK, VERIFY, rebind
from review_transfer import Mirror
from review_worker import build


def keys(folder, name="test"):
    private = Path(folder) / name
    public = private.with_suffix(".pub")
    subprocess.run(["openssl", "genrsa", "-out", str(private), "2048"], capture_output=True, check=True)
    subprocess.run(["openssl", "rsa", "-in", str(private), "-pubout", "-out", str(public)],
                   capture_output=True, check=True)
    return private, public


class Routing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = read(ROOT / "spec/review-severity.json")
        cls.graph = build(ROOT)[2]

    def setUp(self):
        self.reset_review()

    def reset_review(self):
        self.identity = dict(kind="pr", repository="example/project", number=110, requester="maintainer",
                             eventId="event", requestId="request", instance="ready", attempt="one", head="a"*40)
        self.worker = dict(producer="code-review", success=True, final=True, identity=self.identity,
                           checkout=self.identity["head"], beforePost=self.identity["head"])
        self.receipt = dict(caller=READY, step="submit-review", identity=self.identity, success=True,
                            reviewId="review-1", findings=[], event="COMMENT")
        self.state = dict(identity=deepcopy(self.identity), authorized=True, inScope=True, openNonDraft=True, freshAttempt=True, directReview=True,
                          verifiedBot=True, complete=True, liveHead="a"*40, greenHead="a"*40, combinedAttempts=0,
                          reviewId="review-1", threads={})

    def add(self, level, **changes):
        thread = str(len(self.receipt["findings"]) + 1)
        row = dict(importance=level, threadId=thread, scenario="An ordinary request skips page two",
                   userImpact="Results are missing", likelihood="ordinary")
        row.update(changes)
        self.receipt["findings"].append(row)
        self.state["threads"][thread] = dict(current=True, unresolved=True, scoped=True, actionable=True,
                                             reviewId="review-1", head="a"*40, finding=deepcopy(row))

    def route(self, name, targets=()):
        decision = ready_route(self.policy, self.graph, self.identity, self.worker, [self.receipt], self.state)
        self.assertEqual(decision, dict(next=name, threads=list(targets), attemptsUsed=int(bool(targets))))

    def test_calibration_vectors(self):
        cases = read(ROOT / "spec/review-severity-cases.json")
        self.assertEqual({c["case"]: calibrate(c) for c in cases},
                         {"optional-host": "MINOR", "padded-port": "MINOR", "lost-page": "MAJOR",
                          "private-record": "BLOCKER", "naming": "NIT"})
        for c in cases:
            self.assertEqual(calibrate(c), c["expected"])
        with self.assertRaises(ValueError):
            calibrate(dict(cases[2], scenario=""))

    def test_zero_and_advisory_only_after_last_attempt(self):
        self.state["combinedAttempts"] = 5
        self.receipt["event"] = "APPROVE"
        self.route("check-ready-evidence")
        for level in ("minor", "NIT", "Suggestion", "praise"):
            self.add(level)
        self.route("hold")  # An inconsistent approval cannot conceal comments.
        self.receipt["event"] = "COMMENT"
        self.route("hold")
        for row in self.state["threads"].values():
            row["actionable"] = False
        self.route("check-ready-evidence")

    def test_mixed_batch_uses_one_combined_round(self):
        for level in ("MINOR", "major", "NIT", "BLOCKER"):
            self.add(level)
        self.receipt["event"] = "REQUEST_CHANGES"
        self.state["combinedAttempts"] = 4
        self.route("fix-review-comments", ["1", "2", "3", "4"])
        self.state["combinedAttempts"] = 5
        self.route("hold")

    def test_legacy_and_unknown_labels(self):
        self.assertEqual(canonical(self.policy, "critical"), "BLOCKER")
        self.assertEqual(canonical(self.policy, "SUGGESTION"), "NIT")
        self.assertIsNone(canonical(self.policy, "PRAISE"))
        self.add("CRITICAL", likelihood="rare")
        self.receipt["event"] = "REQUEST_CHANGES"
        self.route("fix-review-comments", ["1"])
        self.add("IMPORTANT")
        self.route("hold")

    def test_no_invented_impact_or_unverified_targets(self):
        for field in ("scenario", "userImpact", "likelihood"):
            with self.subTest(field=field):
                self.reset_review()
                self.add("MAJOR", **{field: " "})
                self.route("hold")
        self.reset_review()
        self.add("MAJOR")
        self.route("fix-review-comments", ["1"])
        for key in ("actionable", "scoped", "current", "unresolved", "reviewId", "head", "finding"):
            row = self.state["threads"]["1"]
            original = row.pop(key)
            self.route("hold")
            row[key] = original
        self.receipt["findings"].append(self.receipt["findings"][0])
        self.route("hold")

    def test_labels_in_prose_and_unmatched_threads_do_not_authorize_fixes(self):
        self.add("MINOR", scenario="The comment quotes [BLOCKER] in an example.")
        self.route("fix-review-comments", ["1"])
        self.state["verifiedBot"] = False
        self.route("hold")
        self.state["verifiedBot"] = True
        self.state["threads"]["extra"] = deepcopy(self.state["threads"]["1"])
        self.route("hold")

    def test_preserve_existing_boundaries(self):
        self.add("MINOR")
        for key in self.state.copy():
            original = self.state.pop(key)
            self.route("hold")
            self.state[key] = original
        for k, v in [("greenHead", "b"*40), ("liveHead", "b"*40), ("combinedAttempts", True),
                     ("freshAttempt", False), ("directReview", False), ("authorized", False)]:
            original = self.state[k]
            self.state[k] = v
            self.route("hold")
            self.state[k] = original
        self.receipt["caller"] = "pr-to-merge"
        self.route("hold")

    def handoff(self):
        self.add("MINOR")
        self.state["threads"]["1"]["actionable"] = False
        self.add("MAJOR")
        self.index = read(ROOT / "adapters/overcut/index.json")
        self.release = {READY: 71, REVIEW: 72, FIX: 73}
        steps = [
            dict(id="review", workflowId=self.index["workflows"][REVIEW]["sourceId"],
                 runId="one", version="72", runStatus="Completed", causedByStepIds=["green"]),
            dict(id="fix", workflowId=self.index["workflows"][FIX]["sourceId"],
                 runId="two", version="73", causedByStepIds=["review"]),
        ]
        bot = dict(id="bot-node", kind="Bot", login="overcut-ai")
        target = ["example/project", 110]
        posted, live = [], []
        for row in self.receipt["findings"]:
            key = row["threadId"]
            body = "[" + row["importance"] + "] " + row["scenario"]
            posted.append(dict(id=key, runStepId="submit", target=target, success=True,
                               tool="add_pull_request_review_thread", body=body))
            live.append(dict(id=key, reviewId="review-1", author=deepcopy(bot), originalCommit="a"*40,
                             isResolved=False, isOutdated=False, body=body))
        return dict(scope="ready-high", fixRun="two", allToolPages=True, allThreadPages=True,
                    instance=dict(id="ready", orchestrationVersionNumber=71, orchestrationId=self.index["orchestrations"][READY]["sourceId"],
                                  itemKey="Github:pr:example/project#110", steps=steps),
                    submitStep=dict(runId="one", stepId="submit-review", status="Completed", id="submit"),
                    submissions=[dict(runStepId="submit", tool="submit_review", success=True, id="review-1",
                                      target=target, state="COMMENTED")], postedThreads=posted,
                    githubReview=dict(id="review-1", target=target, author=bot, commit="a"*40,
                                      state="COMMENTED", threads=live))

    def batch(self, proof):
        return fix_batch(self.policy, self.graph, self.index, self.release, self.identity, self.worker,
                         self.receipt, self.state, proof)

    def test_join_then_recheck_before_application(self):
        proof = self.handoff()
        first = self.batch(proof)
        self.assertEqual(first["threads"], ["2"])
        proof["githubReview"]["threads"].reverse()
        self.assertTrue(same_batch(first, self.batch(proof), ["2"]))
        for plan in ([], ["1"], ["1", "2"], ["2", "2"]):
            self.assertFalse(same_batch(first, self.batch(proof), plan))
        proof["githubReview"]["threads"][0]["isResolved"] = True
        self.assertFalse(same_batch(first, self.batch(proof), ["2"]))

    def test_handoff_denies_substitution_replay_and_partial_reads(self):
        proof = self.handoff()
        review = proof["githubReview"]
        instance = proof["instance"]
        current = instance["steps"][-1]
        thread = review["threads"][1]
        for obj, key, value in [
            (self.state, "complete", False), (instance, "orchestrationVersionNumber", 6),
            (current, "version", "6"), (instance["steps"][0], "version", "3"),
            (proof, "scope", "existing"), (proof, "allToolPages", False),
            (proof, "allThreadPages", False), (proof, "submissions", proof["submissions"] * 2),
            (instance, "id", "other"), (instance, "orchestrationId", "merge"),
            (instance, "itemKey", "Github:pr:other/project#110"), (current, "runId", "other"),
            (current, "causedByStepIds", ["unrelated"]), (proof["submitStep"], "runId", "old"),
            (proof["submissions"][0], "tool", "read_pull_request"),
            (proof["postedThreads"][1], "runStepId", "earlier"),
            (review, "target", ["example/project", 111]), (review, "commit", "b"*40),
            (review["author"], "kind", "User"), (review, "threads", [thread]),
            (thread, "author", dict(review["author"], id="other")), (thread, "isOutdated", True),
            (thread, "body", "[MAJOR] edited"), (thread, "reviewId", "other"),
            (thread, "originalCommit", "b"*40),
        ]:
            with self.subTest(field=key):
                old = obj[key]
                obj[key] = value
                self.assertIsNone(self.batch(proof))
                obj[key] = old
        self.assertIsNotNone(self.batch(proof))

    def test_signed_handoff_requires_current_proof_and_durable_one_time_claim(self):
        proof = self.handoff()
        with tempfile.TemporaryDirectory() as folder:
            private, public = keys(folder)
            _, wrong = keys(folder, "wrong")

            def sign():
                return issue_fix(private, "sandbox", self.policy, self.graph, self.index, self.release,
                                 self.identity, self.worker, self.receipt, self.state, proof)

            proof["allThreadPages"] = False
            self.assertIsNone(sign())
            proof["allThreadPages"] = True
            with patch("review_receipt.time.time", return_value=1000):
                token = sign()
            with patch("review_receipt.time.time", return_value=1010):
                planned = receive_fix(public, "sandbox", self.index, "two", token, self.batch(proof))
                self.assertEqual(planned["threads"], ["2"])
                for key, project, run in [(wrong, "sandbox", "two"), (public, "other", "two"),
                                          (public, "sandbox", "three")]:
                    self.assertIsNone(receive_fix(key, project, self.index, run, token, self.batch(proof)))
                body, signature = token.split(".")
                changed = base64.b64decode(body).replace(b'["2"]', b'["1","2"]')
                self.assertNotEqual(changed, base64.b64decode(body))
                tampered = base64.b64encode(changed).decode() + "." + signature
                for invalid in [None, "", "a.b", token + ".extra", "A" * 20000, tampered]:
                    self.assertIsNone(receive_fix(public, "sandbox", self.index, "two", invalid, planned))
                self.assertIsNone(receive_fix(public, "sandbox", self.index, "two", token,
                                              dict(planned, fingerprint="other")))

                def claim(threads, sent=token):
                    with closing(sqlite3.connect(Path(folder) / "claims.db")) as db:
                        return claim_application(db, public, "sandbox", self.index, "two", sent,
                                                 self.batch(proof), planned, threads)

                self.state["liveHead"] = "b" * 40
                self.assertFalse(claim(["2"]))
                self.state["liveHead"] = "a" * 40
                self.assertFalse(claim(["1", "2"]))
                self.assertFalse(claim(["2"], tampered))
                self.assertTrue(claim(["2"]))
                self.assertFalse(claim(["2"]))
                self.assertFalse(claim(["2"], sign()))
            for clock in (999, 1300):
                with patch("review_receipt.time.time", return_value=clock):
                    self.assertIsNone(receive_fix(public, "sandbox", self.index, "two", token, planned))

    def test_isolated_receiver_rejects_wrong_source_and_cannot_issue_a_fix(self):
        cases = read(ROOT / "spec/review-severity-holdout.json")
        target = audience("sandbox", "producer", "one", "receiver")
        step = dict(id="step", stepId="delegated", runId="one", action="agent.session", status="Completed",
                    output=dict(message="\n".join(row["case"] + ": " + row["expected"] for row in cases)))
        run = dict(runId="one", workflowId="producer", status="Completed", version="", eventType="manual",
                   steps=[dict(id="step", stepId="delegated", status="Completed")])
        with tempfile.TemporaryDirectory() as folder:
            private, public = keys(folder)
            for damaged in (dict(step, runId="other"), dict(step, status="Failed"),
                            dict(step, output=dict(message="A: MAJOR"))):
                with self.assertRaises(ValueError):
                    relay(private, target, run, damaged, cases)
            token, payload = relay(private, target, run, step, cases)
            self.assertEqual(payload["selected"], ["A", "C", "E", "H"])
            proof = self.handoff()
            self.assertIsNone(receive_fix(public, "sandbox", self.index, "two", bytes.fromhex(token).decode(), self.batch(proof)))
            script = receiver(public.read_bytes(), target)
            self.assertNotIn(token, script)
            self.assertNotIn("PRIVATE KEY", script)
            for sent in [token, token[:-8]]:
                out = Path(folder) / "output"
                subprocess.run(["bash", "-c", script], check=True,
                               env=dict(PATH=os.environ["PATH"], OC_OUTPUT_FILE=str(out), RECEIPT=sent))
                self.assertEqual(read(out), dict(accepted=True, **payload) if sent == token else dict(accepted=False))

    def test_no_broader_authority(self):
        for k, v in [("eligible", ["MAJOR", "MINOR"]), ("caller", "pr-to-merge"), ("combinedAttempts", 6)]:
            changed = deepcopy(self.policy)
            changed["autoFix"][k] = v
            with self.assertRaises(ValueError):
                validate(changed)


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs, cls.plan = compile_candidates(ROOT)

    def test_published_parent_parity(self):
        self.assertFalse(self.plan["deployable"])
        self.assertFalse(self.plan["writable"])
        self.assertEqual(self.plan["evidence"], "offline")
        self.assertEqual(self.plan["impact"]["pinnedConsumers"], [])
        for key in (ISSUE, MERGE, READY):
            saved = read(ROOT / f"adapters/overcut/orchestrations/{key}.json")
            if key != READY:
                self.assertEqual(self.docs[key], saved)
                continue
            before, after = [doc["orchestration"]["definition"]["instructions"] for doc in (saved, self.docs[key])]
            spans = self.plan["readySpans"]
            self.assertEqual([row["slot"] for row in spans if
                              before[slice(*row["baseline"])] != after[slice(*row["candidate"])]], [])
            for phrase in ("MAJOR", "BLOCKER", "MINOR and NIT", "combined five-attempt", "Never merge",
                           "Verify CI on the new head", "exact SHA", "direct successor", "openReviewThreads"):
                self.assertIn(phrase, after)
        self.assertFalse(any(self.plan["paths"].values()))
        self.assertEqual(self.plan["impact"]["affected"], [])

    def test_skill_and_worker_contract(self):
        profile = self.docs["code-reviewer"]
        self.assertEqual(self.plan["paths"]["code-reviewer"], [])
        self.assertEqual(profile["skills"], [])
        self.assertEqual(profile["availableTools"], [])
        self.assertNotIn("activate_skill", profile["additionalInstructions"])
        checks = self.plan["skillQualification"]
        self.assertEqual(checks["binding"], "compiled")
        self.assertEqual(checks["effectiveAccess"], "unknown")
        self.assertNotIn("activate_skill", checks["probes"][REVIEW])
        self.assertNotIn("submit_review", checks["probes"][REVIEW])
        self.assertIn("submit_review", checks["probes"]["submit-review"])
        self.assertEqual(profile["secrets"], [])
        before = read(ROOT / "adapters/overcut/workflows/code-review.json")
        steps = ordered_steps(self.docs[REVIEW]["workflow"]["definition"])
        saved = ordered_steps(before["workflow"]["definition"])
        self.assertEqual(steps[:3], saved[:3])
        analysis, prune, submit = [s["instruction"] for s in steps[3:]]
        source = (ROOT / "skills/oss-code-review/SKILL.md").read_text()
        body = source.split("\n---\n", 1)[1].strip()
        self.assertEqual(analysis.count(body), 1)
        self.assertLess(analysis.index("You are acting as a **Code Reviewer**"), analysis.index(body))
        self.assertLess(analysis.index(body), analysis.index("**Schema for each finding**"))
        self.assertNotIn("description: Calibrate", analysis)
        self.assertNotIn("activate_skill", analysis)
        self.assertNotIn(body, prune + submit)
        for step in (analysis, prune, submit):
            for phrase in ("BLOCKER, MAJOR, MINOR, NIT", "CRITICAL → BLOCKER", "SUGGESTION → NIT",
                           "PRAISE → exclude", "concrete failure scenario", "user impact"):
                self.assertIn(phrase, step)
        self.assertIn('"importance": "BLOCKER|MAJOR|MINOR|NIT"', analysis)
        self.assertIn("all three fields below as its message", analysis)
        self.assertEqual(prune.count("all four fields below as its message"), 2)
        self.assertNotIn("Skipping optimization", prune)
        self.assertNotIn("Keep the highest", prune)
        self.assertIn("Retain distinct supported MINOR", prune)
        self.assertIn("<!-- fac-review {{outputs.checkout-pr-head.output.receipt}} -->", submit)
        self.assertIn("Likelihood: <ordinary or rare>", submit)
        self.assertIn("BLOCKER → REQUEST_CHANGES", submit)
        self.assertIn("MAJOR → COMMENT", submit)
        self.assertIn("MINOR → COMMENT", submit)
        self.assertIn("empty → APPROVE", submit)
        self.assertIn("threadId, canonical importance, scenario, userImpact and likelihood", submit)
        self.assertNotIn("re-delegate that chunk", submit)
        self.assertNotIn("2 CRITICAL", submit)
        self.assertIn("both counts are zero", submit)

    def test_fixer_selection_and_delivery_boundaries(self):
        param = self.plan["parameter"]
        self.assertEqual(param["default"], "unbound")
        self.assertEqual(param["overrides"], {READY: "ready-high", ISSUE: "existing", MERGE: "existing",
                                                "standalone-fix-review": "existing"})
        before = read(ROOT / "adapters/overcut/workflows/fix-review-comments.json")
        saved = ordered_steps(before["workflow"]["definition"])
        steps = ordered_steps(self.docs[FIX]["workflow"]["definition"])
        self.assertEqual(steps, saved)
        guard = (ROOT / "adapters/overcut/scripts/ready-review.py").read_text()
        for step in (steps[1], steps[4]):
            self.assertEqual(step["params"]["script"].count(guard), 1)
            self.assertEqual(step["params"]["env"]["REVIEW_SCOPE"], "{{params.review_fix_scope}}")
        self.assertIn("{{outputs.checkout-pr-head.output.review.fingerprint}}", steps[4]["params"]["env"].values())
        for step in steps[2:4]:
            for phrase in ("{{outputs.checkout-pr-head.output.selection}}", "{{outputs.checkout-pr-head.output.fixPolicy}}",
                           "stop without edits", "mismatched"):
                self.assertIn(phrase, step["instruction"])
            self.assertEqual(step["instruction"].count("{{outputs.checkout-pr-head.output.fixPolicy}}"), 1)
            for phrase in ("ready-high", "MINOR", "NIT", "MAJOR", "BLOCKER"):
                self.assertNotIn(phrase, step["instruction"])
        self.assertEqual(self.plan["receiptQualification"]["mode"], "github-bot-review")
        self.assertFalse(self.plan["receiptQualification"]["writeAuthority"])
        self.assertIn("before grouping", steps[2]["instruction"])
        self.assertIn("leave the checkout unchanged", steps[3]["instruction"])

    def test_calibration_only_sends_cases_and_compiled_rubric(self):
        cases = read(ROOT / "spec/review-severity-holdout.json")
        prompt = calibration_prompt(self.docs[REVIEW], cases)
        trial = self.plan["canary"]["holdout"]
        self.assertEqual(sha256(prompt.encode()).hexdigest(), trial["promptSha256"])
        self.assertEqual([row["expected"] for row in cases], trial["expected"])
        for mode in ("direct", "delegated"):
            self.assertEqual(trial[mode], trial["expected"])
        for row in cases:
            self.assertEqual(prompt.count(row["change"]), 1)
            row["expected"] = "NEVER SEND"
        self.assertEqual(prompt, calibration_prompt(self.docs[REVIEW], cases))

    def test_hosted_controls_remain_historical(self):
        trial = self.plan["canary"]
        self.assertEqual(trial["evidence"], "historical")
        self.assertFalse(trial["deployable"])
        self.assertTrue(trial["sameRevision"])
        self.assertEqual(trial["nativeActivation"], dict.fromkeys(
            ["direct", "explicitTool", "session"], "tool-unavailable"))
        self.assertEqual(trial["inlineControl"], ["MINOR", "MINOR", "MAJOR", "BLOCKER"])
        self.assertIn("delegation-and-effective-tools", self.plan["unverified"])
        transfer = trial["assistedTransfer"]
        self.assertTrue(transfer["distinctWorkflows"] and transfer["accepted"] and transfer["digestMatched"])
        self.assertFalse(transfer["alteredAccepted"] or transfer["productionReceipts"])
        self.assertEqual(transfer["selected"], ["A", "C", "E", "H"])
        self.assertNotEqual(transfer["purpose"], self.plan["receiptQualification"]["purpose"])
        markers = trial["markerPublications"]
        self.assertEqual([(m["version"], m["runVersion"]) for m in markers], [(1, "1"), (2, "2")])
        self.assertTrue(all(m["matched"] is True for m in markers))
        self.assertEqual(len({m["exportSha256"] for m in markers}), 2)
        for consumer in (FORK, VERIFY):
            self.assertNotIn("review-version-pin/" + consumer, self.plan["blockers"])

    def test_rebind_real_operands_with_disjoint_synthetic_versions(self):
        report = self.plan["versionQualification"]
        self.assertEqual(report["evidence"], "historical")
        self.assertFalse(report["deployable"])
        self.assertEqual(report["recheck"], {
            VERIFY: sorted([READY, VERIFY, FORK, FIX]), FORK: sorted([READY, VERIFY, FIX])})
        adapter = ROOT / "adapters/overcut"
        rows = read(adapter / "review-severity-observation.json")["versions"]
        ids = {key: row["sourceId"] for key, row in rows.items()}
        scripts = {k: read(adapter / f"workflows/{k}.json")["workflow"]["definition"]
                   ["steps"][0]["params"]["script"] for k in (FORK, VERIFY)}
        before = report["versions"]
        after = dict(before)
        for i, key in enumerate((READY, FIX, VERIFY, FORK, REVIEW, MERGE)):
            after[key] = 9100 + i
        changed = rebind(scripts, ids, before, after)
        for consumer, keys in report["recheck"].items():
            for key in keys:
                self.assertEqual(changed[consumer].count(str(after[key])), 1)
            self.assertEqual(changed[consumer].count(str(after[MERGE])), 1)
            self.assertNotIn(str(after[REVIEW]), changed[consumer])
        self.assertEqual(rebind(changed, ids, after, before), scripts)
        for consumer in (VERIFY, FORK):
            with self.assertRaises(ValueError):
                rebind({**changed, consumer: scripts[consumer]}, ids, after, after)
        with self.assertRaises(ValueError):
            rebind({**scripts, FORK: scripts[FORK] * 2}, ids, before, after)

    def test_verified_artifacts_and_drift(self):
        with Mirror() as mirror:
            skill = "skills/oss-code-review/SKILL.md"
            target = mirror.root / skill
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / skill).read_bytes())
            report(mirror.root)
            report(mirror.root, check=True)
            output = mirror.root / "fac-out/review-severity/code-review.json"
            output.write_text("{}")
            with self.assertRaisesRegex(ValueError, "altered"):
                report(mirror.root, check=True)
            target.write_text("changed")
            with self.assertRaisesRegex(ValueError, "skill content"):
                compile_candidates(mirror.root)
            policy = read(ROOT / "spec/review-severity.json")
            original = (ROOT / skill).read_bytes()
            target.write_bytes(original + b"{{untrusted}}")
            policy["skill"]["sha256"] = sha256(target.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "skill body"):
                compiled_skill(mirror.root, policy)
            target.rename(target.with_suffix(".copy"))
            target.symlink_to(target.with_suffix(".copy"))
            with self.assertRaisesRegex(ValueError, "skill link"):
                compiled_skill(mirror.root, policy)
            target.unlink()
            target.write_bytes(original)
            mirror.archive.write_bytes(mirror.archive.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "snapshot"):
                compile_candidates(mirror.root)


if __name__ == "__main__":
    unittest.main()
