"""Rehearse resource maintenance in temporary directories. No remote inputs or apply mode."""
import argparse
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from compile_standalone import ROOT, encode, local_report
import fac_maintenance as model
from fac_maintenance import CALLERS, CHECKS, JOB, OTHER, READY, WORKER, require
from fac_ownership import read
from fac_plan import digest, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import Journal, identity, receipt, run
from maintenance import inventory, restore
from plan_review import source


def proposal(directory, goal, revision):
    before = LocalTarget(directory).observe()
    plan = propose(before, goal, revision, timestamp())
    return directory, plan, plan["artifactDigest"], before, revision


def stage(directory, goal, revision, loss=None):
    args = proposal(directory, goal, revision)
    actions = args[1]["content"]["operations"]

    def interrupt(point, step):
        if (point, step) == loss:
            raise TimeoutError("simulated lost reply")

    if loss:
        try:
            run(*args, interrupt=interrupt)
        except TimeoutError:
            pass
        else:
            raise ValueError("expected-interruption")
    result = run(*args)
    target = LocalTarget(directory)
    require(result["recovered"] == (loss[1] + 1 if loss else 0)
            and result["verified"] == len(actions), "incomplete-recovery")
    counts = target.counts()
    require(run(*args)["effects"] == 0 and run(*proposal(directory, goal, revision))["effects"] == 0
            and target.counts() == counts, "nonempty-repeat")
    journal = Journal(directory)
    for i, op in enumerate(actions):
        token = identity(args[2], i)
        require(journal.history(token)[-1] == "verified" and target.receipt(token) == receipt(op),
                "unverified-maintenance-receipt")
    return dict(goal=goal, actions=[a["action"] for a in actions], recovered=result["recovered"],
                remaining=result["effects"], repeatEffects=0), args


def finish(target, key):
    before = target.observe()
    target.runner_event(before, completion=model.completion(before, key))


def exercise(directory, rows, binding, revision):
    target = LocalTarget(directory, maintenance=rows, binding=binding)
    unaffected = target.observe()["runs"][OTHER]
    stages = []

    def perform(goal, loss=None):
        proof, args = stage(directory, goal, revision, loss)
        stages.append(proof)
        return args

    def waiting(goal):
        try:
            proposal(directory, goal, revision)
        except ValueError as exc:
            if str(exc) != "awaiting-terminal-evidence":
                raise
        else:
            raise ValueError("missing-drain")

    perform("draining")
    waiting("replaced")
    finish(target, READY)
    waiting("replaced")
    finish(target, JOB)
    perform("replaced", ("after-rebind", 3))
    current = target.observe()
    require(model.callers(current["rows"], WORKER) == sorted(CALLERS)
            and current["rows"][WORKER]["object"] != rows[WORKER]["object"], "incomplete-remap")
    target.runner_event(current, admission=("new-review", JOB))
    perform("retiring")
    waiting("decommissioned")
    finish(target, "new-review")
    perform("decommissioned", ("after-decommission", 0))
    require(target.observe()["runs"] == {OTHER: unaffected}, "unrelated-run-changed")
    finish(target, OTHER)
    perform("frozen")
    frozen = model.backup(target.observe(), rows)
    previous = proposal(directory, "frozen", revision)
    release = perform("observed", ("after-handback", 0))
    final = target.observe()
    require(final["phase"] == "observed" and not final["runs"]
            and digest(final) == release[1]["content"]["desired"], "unverified-handback")
    try:
        run(*previous)
    except Blocked as exc:
        if str(exc) != "stale-or-ambiguous-state":
            raise
    else:
        raise ValueError("old-approval-accepted")
    snapshot = model.backup(final, rows)
    require(frozen["resources"] == snapshot["resources"] and digest(frozen) != digest(snapshot),
            "handback-content-or-authority-drift")
    return snapshot, dict(stages=stages, effects=target.counts(), completed=len(final["completed"]),
                          active=len(final["runs"]), unrelatedPreserved=True, staleApproval="refused",
                          callers=sorted(CALLERS), pins={k: final["rows"][k]["pins"] for k in CHECKS})


def recover(root, directory, snapshot):
    checkpoint = digest(snapshot)
    archive = directory / "archive.json"
    archive.write_text(encode(snapshot))
    folder = directory / "disabled"
    folder.mkdir()

    def interrupt(name):
        if len(list(folder.iterdir())) == len(snapshot["resources"]) // 2:
            raise TimeoutError("lost restore response")

    try:
        restore(root, folder, read(archive), checkpoint, interrupt)
    except TimeoutError:
        require(not (folder / "complete.json").exists(), "premature-restore-marker")
    else:
        raise ValueError("expected-restore-interruption")
    partial = len(list(folder.iterdir()))
    recovered = restore(root, folder, read(archive), checkpoint)
    repeat = restore(root, folder, read(archive), checkpoint)
    require(0 < partial < recovered["resources"] and partial + recovered["writes"] == recovered["resources"] + 1
            and repeat["writes"] == 0 and repeat["digest"] == recovered["digest"]
            and (folder / (JOB + ".json")).exists() == (JOB in snapshot["resources"]),
            "incomplete-or-duplicate-restore")
    return dict(recovered, reused=partial, repeatWrites=repeat["writes"], active=0, attached=0)


def summary(plan):
    result = plan["result"]
    lines = ["# Resource maintenance · offline rehearsal", "",
             "All resources and instances are detached copies. No deployment is authorized.", "",
             "| Stage | Effects | Already applied at restart | Remaining | Repeat effects |",
             "|---|---:|---:|---:|---:|"]
    for stage in result["stages"]:
        lines.append(f"| {stage['goal']} | {len(stage['actions'])} | {stage['recovered']} | "
                     f"{stage['remaining']} | {stage['repeatEffects']} |")
    recovery = plan["restore"]
    lines += ["", "## Cutover", "",
              "Code Review kept its stable key. The replacement received a fresh identity.",
              "Callers · " + ", ".join(result["callers"]),
              "Ready moved from fixture version 9 to 10. Both cyclic version checks agreed before reopening.",
              "Triage continued through the replacement and the retirement of the standalone Review copy.",
              "Handback preserved configuration and invalidated the earlier approval.", "",
              "## Inactive restore", "",
              f"Saved inventory · {plan['baselineRestore']['resources']} resources, "
              f"resumed after {plan['baselineRestore']['reused']} verified files.",
              f"Post-retirement copy · {recovery['resources']} resources, "
              f"resumed after {recovery['reused']} verified files.",
              "Zero activations, attached credentials or repeated writes. No running instances were replayed.",
              "Recovery requires the matching reviewed Git files. Embedded script pins still need target-specific review.",
              ""]
    return "\n".join(lines)


def report(root, check=False):
    inputs = source()
    rows, binding = inventory(root)
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        baseline = model.configuration(rows, binding)
        original = directory / "original"
        original.mkdir()
        initial = recover(root, original, baseline)
        snapshot, result = exercise(directory, rows, binding, inputs["revision"])
        restored = recover(root, directory, snapshot)
    require(inputs == source(), "maintenance-inputs-changed")
    plan = dict(formatVersion=1, evidence="synthetic", deployable=False, mode="shadow",
                baselineCheckpoint=digest(baseline), baselineRestore=initial,
                checkpoint=digest(snapshot), binding=binding, result=result, restore=restored)
    files = {"summary.md": summary(plan), "baseline.json": encode(baseline), "backup.json": encode(snapshot)}
    return local_report(root, "maintenance", plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare the saved rehearsal")
    try:
        report(ROOT, parser.parse_args().verify)
        print("Offline lifecycle verified. See fac-out/maintenance/summary.md.")
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        sys.exit("Offline lifecycle rehearsal failed. Check inputs and disregard previous results.")
