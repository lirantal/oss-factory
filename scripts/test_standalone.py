"""Portable conformance cases, plus separate checks against saved implementations."""
from copy import deepcopy
from pathlib import Path
import unittest

from fac_ownership import read
from fac_standalone import KEY, STAGES, cases, resolve, trace
import test_intake

ROOT = Path(__file__).resolve().parents[1]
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


if __name__ == "__main__":
    unittest.main()
