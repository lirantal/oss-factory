"""Synthetic judgments and independently matched receipts. No models or service calls."""
from copy import deepcopy
import unittest

from compile_review import ROOT
from fac_ownership import read
from fac_severity import calibrate, canonical, ready_route, validate
from review_phase import READY
from review_worker import build


class Routing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = read(ROOT / "spec/review-severity.json")
        cls.graph = build(ROOT)[2]

    def setUp(self):
        self.identity = dict(kind="pr", repository="example/project", number=110, requester="maintainer",
                             eventId="event", requestId="request", instance="ready", attempt="one", head="a"*40)
        self.worker = dict(producer="code-review", success=True, final=True, identity=self.identity,
                           checkout=self.identity["head"], beforePost=self.identity["head"])
        self.receipt = dict(caller=READY, step="submit-review", identity=self.identity, success=True,
                            reviewId="review-1", findings=[], event="COMMENT")
        self.state = dict(identity=deepcopy(self.identity), authorized=True, inScope=True, openNonDraft=True, freshAttempt=True, directReview=True,
                          complete=True, liveHead="a"*40, greenHead="a"*40, combinedAttempts=0,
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
        self.route("check-ready-evidence")

    def test_mixed_batch_uses_one_combined_round(self):
        for level in ("MINOR", "major", "NIT", "BLOCKER"):
            self.add(level)
        self.receipt["event"] = "REQUEST_CHANGES"
        self.state["combinedAttempts"] = 4
        self.route("fix-review-comments", ["2", "4"])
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
                self.setUp()
                self.add("MAJOR", **{field: " "})
                self.route("hold")
        self.setUp()
        self.add("MAJOR")
        self.route("fix-review-comments", ["1"])
        for key in ("actionable", "scoped", "current", "unresolved", "reviewId", "head", "finding"):
            row = self.state["threads"]["1"]
            original = row.pop(key)
            self.route("hold")
            row[key] = original
        self.receipt["findings"].append(self.receipt["findings"][0])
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

    def test_no_broader_authority(self):
        for k, v in [("eligible", ["MAJOR", "MINOR"]), ("caller", "pr-to-merge"), ("combinedAttempts", 6)]:
            changed = deepcopy(self.policy)
            changed["autoFix"][k] = v
            with self.assertRaises(ValueError):
                validate(changed)


if __name__ == "__main__":
    unittest.main()
