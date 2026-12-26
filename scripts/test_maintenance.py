"""Resource lifecycle, real process interruption, tamper and cold recovery tests."""
from contextlib import closing
from copy import deepcopy
import json
import multiprocessing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from rehearse_maintenance import ROOT, finish, proposal, report
import fac_maintenance as m
from fac_maintenance import CALLERS, CHECKS, JOB, NEXT, OTHER, READY, WORKER
from fac_ownership import read
from fac_plan import digest
from fac_simulation import Blocked, LocalTarget
from fac_writer import Journal, identity, run
from maintenance import inventory, restore
from review_transfer import Mirror
from test_writer import kill_writer, outside_edit, REVISION


class Maintenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.binding = inventory(ROOT)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.target = LocalTarget(self.folder, maintenance=self.rows, binding=self.binding)
        self.start = self.target.observe()

    def advance(self, goal):
        args = proposal(self.folder, goal, REVISION)
        run(*args)
        return self.target.observe()

    def drain(self):
        self.advance("draining")
        for key in (READY, JOB):
            finish(self.target, key)
        return self.target.observe()

    def test_display_name_and_stable_identity(self):
        _, states = m.transition(self.start, "draining")
        expected = deepcopy(self.start["rows"])
        expected[WORKER]["label"] = "Review fixture"
        self.assertEqual(states[1]["rows"], expected)
        self.assertEqual(states[1]["runs"], self.start["runs"])
        collision = deepcopy(self.start)
        collision["rows"][OTHER]["label"] = "Review fixture"
        with self.assertRaisesRegex(ValueError, "duplicate-label"):
            m.transition(collision, "draining")

    def test_drain_waits_for_exact_terminal_evidence(self):
        state = self.advance("draining")
        with self.assertRaisesRegex(ValueError, "entry-closed"):
            self.target.runner_event(state, admission=("late", JOB))
        for change in (dict(environment="other"), dict(result="running"), dict(snapshot="stale"), dict(run=READY)):
            with self.assertRaisesRegex(ValueError, "wrong-completion"):
                self.target.runner_event(state, completion=dict(m.completion(state, JOB), **change))
        finish(self.target, JOB)
        with self.assertRaisesRegex(ValueError, "awaiting-terminal-evidence"):
            self.advance("replaced")
        altered = m.finish(self.target.observe(), m.completion(self.target.observe(), READY))
        outside_edit(self.target, altered)
        with self.assertRaisesRegex(Blocked, "missing-runner-evidence"):
            self.target.observe()
        self.assertEqual(self.target.counts(), {"rename": 1, "pause": 4})

    def test_concurrent_admission_invalidates_the_plan(self):
        args = proposal(self.folder, "draining", REVISION)
        self.target.runner_event(self.start, admission=("late", READY))
        with self.assertRaisesRegex(Blocked, "stale"):
            run(*args)
        self.assertEqual(self.target.counts(), {})
        self.drain()
        with self.assertRaisesRegex(ValueError, "awaiting-terminal-evidence"):
            self.advance("replaced")
        finish(self.target, "late")
        self.assertEqual(self.advance("replaced")["runs"], {OTHER: self.start["runs"][OTHER]})

    def test_all_references_and_pins_before_reopening(self):
        before = self.drain()
        ops, states = m.transition(before, "replaced")
        self.assertEqual(len(ops), 13)
        self.assertEqual([o["resource"] for o in ops if o["action"] == "rebind"], list(CALLERS))
        for state in states:
            m.check(state)
            self.assertEqual(state["runs"], before["runs"])
            if set(CALLERS) - set(state["paused"]):
                self.assertNotIn(NEXT, state["rows"])
                self.assertEqual(state["retired"], [self.rows[WORKER]["object"]])
                self.assertEqual(m.callers(state["rows"], WORKER), sorted(CALLERS))
                for consumer in CHECKS:
                    for key, version in state["rows"][consumer]["pins"].items():
                        self.assertEqual(version, state["rows"][key]["version"])
        for parent in m.CI_PARENTS:
            mixed = deepcopy(states[6])
            mixed["paused"].remove(parent)
            with self.assertRaisesRegex(ValueError, "unsafe-version-pin"):
                m.check(mixed)
        self.assertEqual(states[-1]["rows"][READY]["version"], self.rows[READY]["version"] + 1)
        self.assertEqual(self.rows[READY]["version"], 10)

    def test_no_unplanned_caller_or_retirement(self):
        state = self.drain()
        state["rows"][OTHER]["refs"].append(state["rows"][WORKER]["object"])
        with self.assertRaisesRegex(ValueError, "orphaned-instance|changed-replacement-closure"):
            m.transition(state, "replaced")
        state = self.advance("replaced")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            m.transition(state, "decommissioned")
        gated = self.advance("retiring")
        gated["rows"][READY]["refs"].append(gated["rows"][JOB]["object"])
        with self.assertRaisesRegex(ValueError, "remaining-consumers"):
            m.transition(gated, "decommissioned")
        final = self.advance("decommissioned")
        self.assertNotIn(JOB, final["rows"])
        self.assertEqual(m.callers(final["rows"], WORKER), sorted(set(CALLERS) - {JOB}))
        self.assertEqual(final["rows"][OTHER], self.rows[OTHER])

    def test_missing_receipt_refuses_matching_target(self):
        self.drain()
        args = proposal(self.folder, "replaced", REVISION)
        run(*args)
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM effects WHERE token=?", (identity(args[2], 3),))
        before = self.target.observe()
        with self.assertRaisesRegex(Blocked, "missing-publication-evidence"):
            run(*args)
        self.assertEqual(before, self.target.observe())

    def test_hard_exit_after_every_operation_and_release(self):
        # Each new process reconciles the preceding crash before performing its own single step.
        total = 0
        for goal, actions in m.STAGES.values():
            if goal == "replaced":
                for key in (READY, JOB):
                    finish(self.target, key)
            if goal == "retiring":
                self.target.runner_event(self.target.observe(), admission=("new", JOB))
            if goal == "decommissioned":
                with self.assertRaisesRegex(ValueError, "awaiting-terminal-evidence"):
                    self.advance(goal)
                finish(self.target, "new")
            if goal == "frozen":
                finish(self.target, OTHER)
            if goal == "observed":
                prior = proposal(self.folder, "frozen", REVISION)
            args = proposal(self.folder, goal, REVISION)
            for i, (action, _) in enumerate(actions):
                with self.subTest(goal=goal, step=i):
                    process = multiprocessing.get_context("spawn").Process(
                        target=kill_writer, args=(self.folder, args[1], args[3], "after-" + action, i))
                    process.start()
                    process.join(20)
                    if process.is_alive():
                        process.kill()
                        process.join()
                        self.fail("fixture writer hung")
                    self.assertEqual(process.exitcode, 77)
                    total += 1
                    self.assertEqual(sum(self.target.counts().values()), total)
                    self.assertEqual(Journal(self.folder).history(identity(args[2], i)), ["planned", "attempted"])
            result = run(*args)
            self.assertEqual(result["recovered"], len(actions))
            self.assertEqual(result["effects"], 0)
            self.assertEqual(run(*proposal(self.folder, goal, REVISION))["effects"], 0)
        self.assertEqual(total, 22)
        with self.assertRaisesRegex(Blocked, "stale"):
            run(*prior)
        with self.assertRaisesRegex(ValueError, "released"):
            self.advance("managed")
        self.assertEqual(self.target.observe()["phase"], "observed")
        self.assertEqual(sum(self.target.counts().values()), total)


class Restore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.binding = inventory(ROOT)
        state = m.seed(cls.rows, cls.binding)
        for key in list(state["runs"]):
            state = m.finish(state, m.completion(state, key))
        for goal, _ in m.STAGES.values():
            state = m.transition(state, goal)[1][-1]
            if goal == "frozen":
                cls.frozen = m.backup(state, cls.rows)
        cls.final = state
        cls.snapshot = m.backup(state, cls.rows)
        cls.trusted = digest(cls.snapshot)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_no_secret_or_authority_material_in_backup(self):
        raw = json.dumps(self.snapshot)
        index = read(ROOT / "adapters/overcut/index.json")
        for section in ("workflows", "orchestrations", "agents"):
            for row in index[section].values():
                self.assertNotIn(row["sourceId"], raw)
        for credential in read(ROOT / "spec/factory.json")["credentials"]:
            self.assertNotIn(credential["key"], raw)
        for field in ("additionalInstructions", "script", "activeVersion", "held", "approval", "runs", "secrets"):
            self.assertNotIn('"' + field + '":', raw)
        expected = ["ci-approval", "fork-evidence"]
        intent = read(ROOT / "spec/environment.json")["credentials"]
        if "verify-ci" in intent["issue-automation"]:
            expected.append("issue-automation")
        self.assertEqual(self.snapshot["resources"]["verify-ci"]["credentials"], expected)
        state = deepcopy(self.final)
        state["rows"][OTHER]["dump"] = "sensitive-fixture"
        with self.assertRaisesRegex(ValueError, "unreviewed-backup") as error:
            m.backup(state, self.rows)
        self.assertNotIn("sensitive-fixture", str(error.exception))

    def test_stale_missing_and_tampered_backup(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            restore(ROOT, self.folder, self.frozen, self.trusted)
        for field, value in (("binding", "other"), ("retired", []), ("revision", 0), ("extra", "untrusted")):
            changed = dict(self.snapshot, **{field: value})
            with self.assertRaises(ValueError):
                restore(ROOT, self.folder, changed, digest(changed))
        changed = deepcopy(self.snapshot)
        del changed["resources"]["devops-engineer"]
        with self.assertRaises(ValueError):
            restore(ROOT, self.folder, changed, digest(changed))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_baseline_rebuild_and_retirement_are_separate_checkpoints(self):
        baseline = m.configuration(self.rows, self.binding)
        with self.assertRaisesRegex(ValueError, "stale"):
            restore(ROOT, self.folder, baseline, self.trusted)
        result = restore(ROOT, self.folder, baseline, digest(baseline))
        self.assertEqual(result["resources"], len(self.rows))
        self.assertFalse(read(self.folder / (JOB + ".json"))["active"])
        self.assertEqual(read(self.folder / (WORKER + ".json"))["document"]["workflow"]["name"], "Code Review")
        with self.assertRaisesRegex(ValueError, "destination-state"):
            restore(ROOT, self.folder, self.snapshot, self.trusted)

    def test_change_during_restore_prevents_completion(self):
        def concurrent(name):
            if name == READY + ".json":
                (self.folder / name).write_text("{}")
        with self.assertRaisesRegex(ValueError, "incomplete-restore"):
            restore(ROOT, self.folder, self.snapshot, self.trusted, concurrent)
        self.assertFalse((self.folder / "complete.json").exists())

    def test_relink_disabled_recovery_and_partial_retry(self):
        def stop(name):
            if name == READY + ".json":
                raise TimeoutError
        with self.assertRaises(TimeoutError):
            restore(ROOT, self.folder, self.snapshot, self.trusted, stop)
        self.assertFalse((self.folder / "complete.json").exists())
        count = len(list(self.folder.iterdir()))
        restored = restore(ROOT, self.folder, self.snapshot, self.trusted)
        self.assertEqual(restored["writes"], len(self.snapshot["resources"]) + 1 - count)
        self.assertEqual(restore(ROOT, self.folder, self.snapshot, self.trusted)["writes"], 0)
        self.assertFalse((self.folder / (JOB + ".json")).exists())
        copies = {k: read(self.folder / (k + ".json")) for k in self.snapshot["resources"]}
        self.assertEqual(len(copies), len(self.rows) - 1)
        self.assertEqual(len({v["id"] for v in copies.values()}), len(copies))
        for key, copy in copies.items():
            self.assertFalse(copy["active"])
            self.assertEqual(copy["owner"], "observed")
            self.assertEqual(copy["attachments"], [])
            if self.rows[key]["kind"] == "agents":
                self.assertFalse(copy["document"]["active"])
        for caller in set(CALLERS) - {JOB}:
            refs = copies[caller]["document"]["orchestration"]["definition"]["allowedWorkflows"]
            self.assertIn(dict(id=copies[WORKER]["id"], name="Review fixture"), refs)
        self.assertEqual(copies["automated-ticket-triage"]["document"]["workflow"]["name"],
                         "Automated Ticket Triage ")
        self.assertFalse(read(self.folder / "complete.json")["deployable"])

    def test_never_overwrite_destination_drift_or_skip_missing_files(self):
        restore(ROOT, self.folder, self.snapshot, self.trusted)
        path = self.folder / (READY + ".json")
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "restore-drift"):
            restore(ROOT, self.folder, self.snapshot, self.trusted)
        self.assertEqual(path.read_text(), "{}")
        path.unlink()
        with self.assertRaisesRegex(ValueError, "destination-state"):
            restore(ROOT, self.folder, self.snapshot, self.trusted)

    def test_saved_packet_requires_exact_inputs_and_evidence(self):
        with Mirror() as mirror:
            plan = report(mirror.root)
            self.assertFalse(plan["deployable"])
            self.assertEqual(plan["result"]["stages"][1]["recovered"], 4)
            for stage, count in [("baselineRestore", len(self.rows)), ("restore", len(self.rows) - 1)]:
                self.assertEqual(plan[stage]["resources"], count)
                self.assertEqual(plan[stage]["reused"], count // 2)
                self.assertEqual(plan[stage]["repeatWrites"], 0)
            path = mirror.root / "fac-out/maintenance/backup.json"
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "altered"):
                report(mirror.root, check=True)
            settings = mirror.root / "spec/environment.json"
            data = read(settings)
            data["activation"]["workflows"][WORKER] = False
            settings.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "baseline"):
                inventory(mirror.root)


if __name__ == "__main__":
    unittest.main()
