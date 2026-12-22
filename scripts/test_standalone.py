"""Portable conformance cases, plus separate checks against saved implementations."""
from copy import deepcopy
import unittest

from compile_standalone import ROOT, report
from fac_ownership import read
from fac_standalone import KEY, REQUIRED, STAGES, TRIAGE, cases, compare, contract, gaps, resolve, trace
import test_intake

from review_compare import differences
from review_standalone import BASE, build, encode
from review_transfer import Mirror

SUITE = read(ROOT / "spec/standalone-review-cases.json")


class Contract(unittest.TestCase):
    def setUp(self):
        self.spec = read(ROOT / "spec/factory.json")
        self.model = read(ROOT / "spec/standalone.json")
        self.graph = resolve(self.spec, self.model)

    def test_portable_traces(self):
        observed = set()
        for name, inputs, expected in cases(SUITE):
            with self.subTest(name=name):
                self.assertEqual(trace(self.graph, **inputs), expected)
                observed.add(expected["outcome"])
        self.assertEqual(observed, {"skip", "denied", "scope-blocked", "closed", "review-blocked", "reviewed"})

    def test_identity_must_survive_every_stage(self):
        _, sample, _ = next(cases(SUITE))
        for stage, stop in zip(STAGES, ["denied", "scope-blocked", "review-blocked"]):
            for field in sample["request"]["identity"]:
                with self.subTest(stage=stage, field=field):
                    inputs = deepcopy(sample)
                    del inputs[stage]["identity"][field]
                    self.assertEqual(trace(self.graph, **inputs)["outcome"], stop)
            for field in ["final", "success"]:
                inputs = deepcopy(sample)
                inputs[stage][field] = 1
                self.assertEqual(trace(self.graph, **inputs)["outcome"], stop)

    def test_boundary_edits(self):
        for key, value in [("worker", "fix-review-comments"), ("scope", "code-review"),
                           ("completion", "loop"), ("extra", True), ("policy", "anyone")]:
            model = deepcopy(self.model)
            model["jobs"][KEY][key] = value
            with self.assertRaises(ValueError):
                resolve(self.spec, model)
        for field, value in [("maxSteps", 4), ("maxRepeatsPerWorkflow", 2),
                             ("maxParallelSteps", True), ("maxActiveInstances", 0)]:
            model = deepcopy(self.model)
            model["jobs"][KEY]["limits"][field] = value
            with self.assertRaises(ValueError):
                resolve(self.spec, model)

    def test_existing_bindings(self):
        for path, value in [
            (("orchestrations", KEY, "routes", 0, "when"), "always"),
            (("access", "pr", "effectiveRoles"), ["read"]),
            (("workflows", "code-review", "credentials"), ["unexpected"]),
            (("workflows", "code-review", "triggers"), ["direct"]),
        ]:
            spec = deepcopy(self.spec)
            obj = spec
            for field in path[:-1]:
                obj = obj[field]
            obj[path[-1]] = value
            with self.assertRaises(ValueError):
                resolve(spec, self.model)

    def test_saved_intake_with_synthetic_api(self):
        for name, inputs, expected in cases(SUITE):
            if name not in {"command", "draft-command", "untrusted-context", "opening", "read-only",
                            "triage", "sender-changed", "edited", "closed-pr"}:
                continue
            with self.subTest(name=name):
                event, proof = inputs["request"], inputs["intake"]
                identity = event["identity"]
                via = "open" if event["event"] == "pull_request_opened" else "comment"
                f = test_intake.sample("review", "pr", via, proof["role"])
                f.e.update(ACTOR=event["sender"], COMMAND=event["comment.body"])
                f.comment["body"] = event["comment.body"] if proof["unchanged"] else "/review different"
                f.item.update(draft=event["pr.draft"], state="open" if event["open"] else "closed")
                if expected["outcome"] == "denied":
                    test_intake.expect_stop(lambda: test_intake.intake(f.e, f.api))
                else:
                    first = test_intake.intake(f.e, f.api)
                    f.e.update(PRIOR_BINDING=first["binding"], PRIOR_DECISION=first["decision"])
                    result = test_intake.dispatch(f.e, f.api, f.api)
                    for key, value in dict(repository=identity["repository"], number=str(identity["number"]),
                                           requester=identity["requester"], event=identity["eventId"],
                                           requestId=identity["requestId"], head=identity["head"],
                                           itemType="pr", intakeRoute="review", effectivePermission=proof["role"],
                                           dispatch="standalone", operation="review", authorized=True,
                                           policy=proof["policy"]).items():
                        self.assertEqual(result[key], value)
                self.assertFalse(f.posts)

    def test_independent_adapter_traces(self):
        vectors = contract(self.graph, SUITE)
        results = {name: deepcopy(case["expected"]) for name, case in vectors["cases"].items()}
        self.assertEqual(compare(vectors, results, {})["mismatches"], {})
        del results["read-only"]
        results["command"]["visited"].append("fix-review-comments")
        results["out-of-scope"]["outcome"] = "reviewed"
        results["unknown"] = {}
        self.assertEqual(compare(vectors, results, {})["mismatches"], {
            "read-only": "missing case", "unknown": "unexpected case",
            "command": "outcome or workflow order differs",
            "out-of-scope": "outcome or workflow order differs"})

    def test_capability_gaps(self):
        self.assertEqual(set(gaps({})), set(REQUIRED))
        evidence = dict.fromkeys(REQUIRED, "verified")
        evidence["same-head-through-post"] = "guidance"
        del evidence["final-result-provenance"]
        self.assertEqual(gaps(evidence), {"same-head-through-post": "guidance",
                                          "final-result-provenance": "missing"})


class Triage(unittest.TestCase):
    def setUp(self):
        self.spec = read(ROOT / "spec/factory.json")
        self.model = read(ROOT / "spec/standalone.json")
        self.suite = read(ROOT / "spec/standalone-triage-cases.json")

    def test_saved_job_and_evidence(self):
        candidate, plan, vectors = build(ROOT, TRIAGE)
        saved = ROOT / "adapters/overcut/orchestrations/standalone-triage.json"
        self.assertEqual(encode(candidate).encode(), saved.read_bytes())
        self.assertEqual(plan["paths"], [])
        self.assertFalse(plan["deployable"])
        self.assertEqual(len(plan["cases"]), 24)
        self.assertEqual(plan["workflows"], ["github-issue-intake", "automated-ticket-triage"])
        self.assertEqual(set(vectors["required"]), set(plan["capabilityGaps"]))
        self.assertIn("same-issue-revision", vectors["required"])
        self.assertNotIn("same-head-through-post", vectors["required"])
        self.assertNotIn("scope-decision", vectors["required"])
        for case in vectors["cases"].values():
            self.assertNotIn("scope", case["inputs"])
            self.assertNotIn("head", case["inputs"]["request"]["identity"])
        with self.assertRaises(ValueError):
            contract(resolve(self.spec, self.model), self.suite)

    def test_intake_and_revision_recheck(self):
        for name, inputs, expected in cases(self.suite):
            if name not in {"command", "untrusted-context", "admin", "read-only", "triage-role",
                            "closed", "edited", "sender-changed", "changed-issue"}:
                continue
            with self.subTest(name=name):
                event, proof = inputs["request"], inputs["intake"]
                f = test_intake.sample("triage", "issue", "comment", proof["role"])
                f.e.update(ACTOR=event["sender"], COMMAND=event["comment.body"])
                f.comment["body"] = event["comment.body"] if proof["unchanged"] else "/triage edited"
                f.item.update(state="open" if event["open"] else "closed")
                if expected["outcome"] == "denied" and name != "changed-issue":
                    test_intake.expect_stop(lambda: test_intake.intake(f.e, f.api))
                else:
                    first = test_intake.intake(f.e, f.api)
                    f.e.update(PRIOR_BINDING=first["binding"], PRIOR_DECISION=first["decision"])
                    if name == "changed-issue":
                        f.item["body"] = "edited after authorization"
                        test_intake.expect_stop(lambda: test_intake.dispatch(f.e, f.api, f.api))
                    else:
                        result = test_intake.dispatch(f.e, f.api, f.api)
                        self.assertIsNone(result["head"])
                        identity = event["identity"]
                        for key, value in dict(itemType="issue", requestId=identity["requestId"],
                                               event=identity["eventId"], requester=identity["requester"],
                                               number=str(identity["number"]), repository=identity["repository"],
                                               revision=identity["revision"], operation="triage", intakeRoute="triage",
                                               dispatch="standalone", authorized=True).items():
                            self.assertEqual(result[key], value)
                self.assertFalse(f.posts)

    def test_distinct_boundaries(self):
        for edit in ({"scope": "assess-repository-scope"}, {"worker": "code-review"},
                     {"entry": self.model["jobs"][KEY]["entry"]}, {"operation": "review"}):
            model = deepcopy(self.model)
            model["jobs"][TRIAGE].update(edit)
            with self.assertRaises(ValueError):
                resolve(self.spec, model, TRIAGE)
        self.spec["access"]["issue"]["effectiveRoles"].append("triage")
        with self.assertRaises(ValueError):
            resolve(self.spec, self.model, TRIAGE)

    def test_isolated_edits_both_directions(self):
        with Mirror() as mirror:
            model = mirror.root / "spec/standalone.json"
            for edited, other in ((TRIAGE, KEY), (KEY, TRIAGE)):
                change = deepcopy(self.model)
                change["jobs"][edited]["limits"]["maxActiveInstances"] = 9
                model.write_text(encode(change))
                self.assertEqual(build(mirror.root, edited)[1]["paths"], [BASE + "limits/maxActiveInstances"])
                self.assertEqual(build(mirror.root, other)[1]["paths"], [])
            mirror.verify("shadow")


class Compilation(unittest.TestCase):
    def test_full_parent_and_portable_bundle(self):
        candidate, plan, vectors = build(ROOT)
        self.assertEqual(encode(candidate).encode(), (ROOT / "adapters/overcut/orchestrations/standalone-review.json").read_bytes())
        self.assertFalse(plan["deployable"])
        self.assertEqual(plan["paths"], [])
        self.assertEqual(plan["candidateSha256"], plan["baselineSha256"])
        self.assertEqual(len(plan["sources"]), 6)
        self.assertEqual(set(plan["capabilityGaps"]), set(REQUIRED))
        self.assertEqual(plan["cases"], {k: v["expected"] for k, v in vectors["cases"].items()})
        self.assertEqual(len(plan["cases"]), 30)
        self.assertEqual(plan["credentials"]["code-review"], [])
        self.assertEqual(set(vectors), {"formatVersion", "job", "graph", "cases", "required"})
        index = read(ROOT / "adapters/overcut/index.json")
        for key in [KEY, *plan["workflows"]]:
            row = index["orchestrations" if key == KEY else "workflows"][key]
            self.assertNotIn(row["sourceId"], encode(vectors))
            self.assertNotIn(row["publishedVersionId"], encode(vectors))

    def test_authored_limit_only(self):
        with Mirror() as mirror:
            original, _, _ = build(mirror.root)
            spec = mirror.root / "spec/standalone.json"
            model = read(spec)
            model["jobs"][KEY]["limits"]["maxActiveInstances"] = 10
            spec.write_text(encode(model))
            candidate, plan, _ = build(mirror.root)
            self.assertEqual(plan["paths"], [BASE + "limits/maxActiveInstances"])
            self.assertEqual(differences(original, candidate), plan["paths"])
            self.assertEqual(candidate["orchestration"]["definition"]["limits"]["maxActiveInstances"], 10)
            self.assertEqual(plan["risks"], ["checks"])
            self.assertEqual(plan["limitChanges"], {"maxActiveInstances": {"before": 25, "after": 10}})
            mirror.verify("shadow")

    def test_binding_and_dependency_drift(self):
        with Mirror() as mirror:
            claim = next(i for i, r in enumerate(read(mirror.policy)["fields"]) if r["key"] == KEY)
            for file, path, value, reason in [
                ("index.json", ["orchestrations", KEY, "publishedVersionId"], "other", "binding"),
                ("orchestrations/standalone-review.json", ["orchestration", "definition", "goal"], "edited", "export"),
                ("index.json", ["workflows", "code-review", "secrets"], ["added"], "code-review"),
                ("workflows/code-review.json", ["workflow", "name"], "edited", "code-review"),
                ("agents/code-reviewer.json", ["name"], "other", "agent/code-reviewer"),
                ("field-ownership.json", ["fields", claim, "mode"], "managed", "shadow fields"),
            ]:
                with self.subTest(path=path):
                    target = mirror.adapter / file
                    original = target.read_bytes()
                    data = read(target)
                    node = data
                    for key in path[:-1]:
                        node = node[key]
                    node[path[-1]] = value
                    target.write_text(encode(data))
                    with self.assertRaisesRegex(ValueError, reason):
                        build(mirror.root)
                    target.write_bytes(original)

    def test_recheck_detects_changed_files(self):
        with Mirror() as mirror:
            report(mirror.root)
            report(mirror.root, check=True)
            for name in ("contract.json", "candidate.json", "summary.md", "plan.json"):
                target = mirror.root / "fac-out/standalone-review" / name
                original = target.read_bytes()
                target.write_text('{"changed":true}')
                with self.assertRaises((ValueError, KeyError)):
                    report(mirror.root, check=True)
                target.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
