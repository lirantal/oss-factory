"""Full worker parity, portable evidence and isolated checkout tests. No provider operations."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from compile_workflow import ROOT, report
from compile_issue_pr_handoff import SOURCE
from fac_ownership import read
from fac_review_worker import CALLERS, REVIEW, completed_review, resolve
from fac_standalone import KEY, cases, resolve as standalone, trace
from overcut_projection import ordered_steps
from review_compare import differences
from review_phase import ISSUE, READY, MERGE
from review_standalone import build as parent, encode
from review_transfer import Mirror
from review_worker import BINDINGS, SCRIPT, build
from triage_workflow import build as triage

ADAPTER = ROOT / "adapters/overcut"
# Execute only the independently reviewed script, even when an author edits the candidate.
CHECKOUT_SHA256 = "d367a8ef5732dc518aabc6debd65b8056a04257e107b1dd65e4faa6e5cc65c35"
PAGINATED_CHECKOUT_SHA256 = "9d745fc3dd61602c75e49377fa89542990d86a15b17f10ba68e4d7e62ab7c753"
HANDOFF_CHECKOUT_SHA256 = "84a5ba082f8b09ab2dde5f120960bebb050ae503e2be15db598d790b1deb972e"


def steps(doc):
    return ordered_steps(doc["workflow"]["definition"])


class ReviewWorker(unittest.TestCase):
    def test_complete_candidate(self):
        saved = ADAPTER / "workflows/code-review.json"
        candidate, plan, graph = build(ROOT)
        self.assertEqual(encode(candidate).encode(), saved.read_bytes())
        self.assertFalse(plan["deployable"])
        self.assertEqual(plan["paths"], [])
        self.assertEqual(plan["affected"], [])
        self.assertEqual(plan["credentials"], [])
        self.assertEqual(set(plan["callers"]), {KEY, ISSUE, READY, MERGE})
        self.assertEqual(graph["policies"][KEY]["completion"], "stop-after-worker")
        self.assertEqual(graph["policies"][ISSUE]["clean"], "check-issue-completion")
        self.assertEqual(graph["policies"][READY]["pushed"], "verify-ci")
        self.assertEqual(graph["policies"][MERGE]["clean"], "verify-and-merge-pr-to-main")
        self.assertEqual(len(plan["dependencies"]), 12)
        self.assertEqual(plan["scriptSha256"], CHECKOUT_SHA256)
        self.assertEqual([s["id"] for s in steps(candidate)], [s["key"] for s in graph["steps"]])
        self.assertNotIn("{{", encode(graph))
        for ref in candidate["refs"]["agents"]:
            self.assertNotIn(ref["id"], encode(graph))
        for old, new in zip(steps(read(saved)), steps(candidate)):
            self.assertEqual(old.get("instruction", "").encode(), new.get("instruction", "").encode())
        trigger, = candidate["workflow"]["definition"]["triggers"]
        self.assertEqual(trigger["event"], "pull_request_labeled")
        self.assertEqual(trigger["conditions"]["combinator"], "and")
        positive, negative = trigger["conditions"]["rules"]
        self.assertEqual(positive, dict(field="context.trigger.label", value=KEY, operator="equals"))
        self.assertEqual(negative, positive | dict(operator="notEquals"))

    def test_head_and_submission_bindings(self):
        clone, checkout, plan, review, optimize, submit = steps(build(ROOT)[0])
        self.assertEqual(clone["params"]["repoFullName"], "{{trigger.repository.fullName}}")
        expected = dict(PR_REPO="{{trigger.repository.fullName}}", PR_NUMBER="{{trigger.pullRequest.number}}")
        if "FAC_ISSUE_PR" in checkout["params"]["script"]:
            expected.update(SOURCE)
        self.assertEqual(checkout["params"]["env"], expected)
        self.assertEqual(checkout["params"]["cwd"], "{{trigger.repository.name}}")
        for task in (plan, review, submit):
            self.assertEqual(task["instruction"].count(BINDINGS["reviewed-head"]), 1)
            self.assertIn("report stale review context and stop", task["instruction"])
        self.assertTrue(plan["instruction"].endswith(BINDINGS["original-comment"]))
        self.assertIn(BINDINGS["review-findings"], optimize["instruction"])
        self.assertIn(BINDINGS["optimized-findings"], submit["instruction"])
        self.assertIn("do **NOT** call `submit_review`", review["instruction"])
        self.assertIn("Call `submit_review` tool **exactly once**", submit["instruction"])
        self.assertIn("Cannot submit review", submit["instruction"])
        for session, minutes, listen in ((review, 10, False), (submit, 30, True)):
            params = session["params"]
            self.assertEqual(params["exitCriteria"]["timeLimit"]["maxDurationMinutes"], minutes)
            self.assertIs(params["listenToComments"], listen)
            self.assertIs(params["keepSessionOpenForComments"], False)

    def test_shared_and_local_edits(self):
        with Mirror() as mirror:
            original, _, _ = build(mirror.root)
            path = mirror.root / "spec/review-prompts.json"
            saved = read(path)
            for key, changed in [("head-policy", [2, 3, 5]), ("optimize-review-item", [4])]:
                bundle = deepcopy(saved)
                lines = bundle["prompts"][key]["lines"]
                if key == "head-policy":
                    lines[0][-1] += " Fixture."
                else:
                    lines[0] += " Fixture."
                path.write_text(encode(bundle))
                candidate, plan, _ = build(mirror.root)
                self.assertEqual(plan["paths"], [f"/workflow/definition/steps/{i}/instruction" for i in changed])
                self.assertEqual(differences(original, candidate), plan["paths"])
                self.assertEqual(plan["risks"], ["prompt"])
                self.assertEqual(plan["affected"], sorted(CALLERS))
                self.assertEqual(triage(mirror.root)[1]["paths"], [])
                self.assertEqual(parent(mirror.root)[1]["paths"], [])
                mirror.verify("shadow")
            path.write_text(encode(saved))
            script = mirror.adapter / SCRIPT
            script.write_bytes(script.read_bytes() + b"# fixture only\n")
            _, plan, _ = build(mirror.root)
            self.assertEqual(plan["paths"], ["/workflow/definition/steps/1/params/script"])
            self.assertEqual(plan["risks"], ["checkout-script"])
            self.assertEqual(plan["affected"], sorted(CALLERS))
            script.write_bytes(b"if then\n")
            with self.assertRaisesRegex(ValueError, "Invalid review checkout"):
                build(mirror.root)

    def test_reject_unexpected_authority_or_flow(self):
        spec, model, prompts, phases, jobs = [read(ROOT / "spec" / name) for name in
            ("factory.json", "workflows.json", "review-prompts.json", "phases.json", "standalone.json")]
        for idx, change in [(0, {"depth": True}), (0, {"repositoryFrom": "comment"}),
                            (1, {"script": "other"}), (1, {"inputs": ["untrusted"]}), (1, {"outputs": []}),
                            (2, {"role": "technical-writer"}), (3, {"listenToComments": True}),
                            (3, {"effects": ["submit-review"]}), (4, {"inputs": ["original-comment"]}),
                            (5, {"roles": ["senior-developer"]}), (5, {"maxMinutes": 31}),
                            (5, {"keepOpen": True}), (5, {"effects": ["merge"]})]:
            copy = deepcopy(model)
            copy["workflows"][REVIEW]["steps"][idx].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                resolve(spec, copy, prompts, phases, jobs)
        for field, change in [("callers", {KEY: "standalone"}), ("credentials", ["added"]),
                              ("steps", model["workflows"][REVIEW]["steps"][::-1])]:
            copy = deepcopy(model)
            copy["workflows"][REVIEW][field] = change
            with self.assertRaises(ValueError):
                resolve(spec, copy, prompts, phases, jobs)
        for fragment in ["{{trigger.repository.name}}", [{"slot": "reviewed-head"}], [{"slot": "other"}]]:
            copy = deepcopy(prompts)
            copy["prompts"]["submit-review"]["lines"].append(fragment)
            with self.assertRaises(ValueError):
                resolve(spec, model, copy, phases, jobs)

    def test_drift_and_artifact_verification(self):
        with Mirror() as mirror:
            report(mirror.root, key=REVIEW)
            report(mirror.root, check=True, key=REVIEW)
            script = mirror.adapter / SCRIPT
            raw = script.read_bytes()
            script.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                report(mirror.root, check=True, key=REVIEW)
            script.write_bytes(raw)
            for path in [mirror.adapter / f"orchestrations/{k}.json" for k in CALLERS]:
                before = path.read_bytes()
                path.write_bytes(before + b"\n")
                with self.assertRaisesRegex(ValueError, "caller snapshot"):
                    build(mirror.root)
                path.write_bytes(before)
            index = mirror.adapter / "index.json"
            saved = read(index)
            for field, change in [("publishedVersionId", "other"), ("secrets", ["unexpected"])]:
                copy = deepcopy(saved)
                copy["workflows"][REVIEW][field] = change
                index.write_text(encode(copy))
                with self.assertRaisesRegex(ValueError, "snapshot changed"):
                    build(mirror.root)
            index.write_text(encode(saved))
            profile = mirror.adapter / "agents/code-reviewer.json"
            profile.write_text(encode(read(profile) | {"availableTools": ["new"]}))
            with self.assertRaisesRegex(ValueError, "agent/code-reviewer"):
                build(mirror.root)


class Checkout(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.remote = self.root / "demo" / "project.git"
        self.job = self.root / "project"
        self.job.mkdir()
        self.out = self.root / "output.json"
        candidate, _, self.graph = build(ROOT)
        self.script = steps(candidate)[1]["params"]["script"].encode()
        self.handoff = b"FAC_ISSUE_PR" in self.script
        expected = HANDOFF_CHECKOUT_SHA256 if self.handoff else CHECKOUT_SHA256
        self.paged = b"factoryAuthored" in self.script
        self.assertEqual(sha256(self.script).hexdigest(), PAGINATED_CHECKOUT_SHA256 if self.paged else expected)
        self.env = dict(HOME=str(self.root), PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
                        GIT_AUTHOR_EMAIL="demo@example.invalid", GIT_COMMITTER_EMAIL="demo@example.invalid",
                        PR_REPO="demo/project", PR_NUMBER="23", OC_OUTPUT_FILE=str(self.out))
        self.git("init", "-q", "-b", "main", str(self.remote))
        self.git("init", "-q", "-b", "main")
        self.git("config", "url." + self.root.as_uri() + "/.insteadOf", "https://github.com/")
        self.head = self.advance()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.job, env=self.env, text=True,
                                       stderr=subprocess.PIPE, timeout=15).strip()

    def advance(self):
        def upstream(*args):
            return self.git("-C", str(self.remote), *args)
        upstream("commit", "--allow-empty", "-qm", "fixture")
        upstream("update-ref", "refs/pull/23/head", "HEAD")
        return upstream("rev-parse", "HEAD")

    def checkout(self, **changes):
        return subprocess.run(["bash"], input=self.script, cwd=self.job, env=self.env | changes,
                              capture_output=True, timeout=15)

    def test_invalid_or_unavailable_target_produces_no_evidence(self):
        for changes in [dict(PR_REPO="demo/.."), dict(PR_REPO="other/project/path"), dict(PR_NUMBER="0"),
                        dict(PR_NUMBER="23/merge"), dict(PR_NUMBER="24"), dict(PR_REPO="other/repo")]:
            with self.subTest(changes=changes):
                self.assertNotEqual(self.checkout(**changes).returncode, 0)
                self.assertFalse(self.out.exists())
                self.assertEqual(self.git("for-each-ref"), "")

    def test_real_checkout_and_synthetic_review_receipts(self):
        self.assertEqual(self.checkout().returncode, 0)
        expected = {"head": self.head, "receipt": "standalone"}
        if self.handoff:
            expected.update(prRepo="demo/project", prNumber="23", issueHandoff=False)
        if self.paged:
            expected.update(factoryAuthored=False)
        self.assertEqual(read(self.out), expected)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.head)
        self.assertEqual(self.git("rev-parse", "refs/overcut/reviewed-head"), self.head)
        self.assertEqual(self.git("branch", "--show-current"), "")
        suite = read(ROOT / "spec/standalone-review-cases.json")
        _, inputs, _ = next(cases(suite))
        for stage in inputs.values():
            stage["identity"]["head"] = self.head
        worker = inputs["worker"]
        worker.update(checkout=read(self.out)["head"], beforePost=self.head)
        standalone_graph = standalone(read(ROOT / "spec/factory.json"), read(ROOT / "spec/standalone.json"))
        self.assertEqual(trace(standalone_graph, **inputs)["outcome"], "reviewed")
        target = inputs["request"]["identity"]
        receipts = {caller: dict(caller=caller, identity=target, step="submit-review", event="COMMENT", success=True)
                    for caller in CALLERS}
        for caller, receipt in receipts.items():
            for event in ("COMMENT", "REQUEST_CHANGES", "APPROVE"):
                self.assertTrue(completed_review(self.graph, caller, target, worker, [receipt | dict(event=event)]))
            for bad in [[], [receipt, receipt], [receipt | dict(step="code-review")], [receipt | dict(event="MERGE")],
                        [receipt | dict(success=False)], [receipt | dict(caller="unknown")],
                        [receipt | dict(identity=target | {"attempt": "earlier"})],
                        [receipt | dict(identity=target | {"repository": "another/project"})]]:
                self.assertFalse(completed_review(self.graph, caller, target, worker, bad))
            incomplete = target.copy()
            del incomplete["attempt"]
            self.assertFalse(completed_review(self.graph, caller, incomplete, worker | {"identity": incomplete},
                                              [receipt | {"identity": incomplete}]))
        # Changing the ref after checkout does not change the recorded SHA.
        newer = self.advance()
        self.assertNotEqual(newer, self.head)
        self.assertEqual(read(self.out)["head"], self.head)
        worker["beforePost"] = newer
        self.assertEqual(trace(standalone_graph, **inputs)["outcome"], "review-blocked")
        for caller, receipt in receipts.items():
            self.assertFalse(completed_review(self.graph, caller, target, worker, [receipt]))
        # The existing script accepts the new tip. It has no expected-SHA input.
        self.assertEqual(self.checkout().returncode, 0)
        worker["checkout"] = read(self.out)["head"]
        self.assertEqual(worker["checkout"], newer)
        self.assertEqual(trace(standalone_graph, **inputs)["outcome"], "review-blocked")
        for caller, receipt in receipts.items():
            self.assertFalse(completed_review(self.graph, caller, target, worker, [receipt]))


if __name__ == "__main__":
    unittest.main()
