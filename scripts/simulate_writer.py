"""Run a self-contained deployment and recovery drill in a temporary local directory."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from fac_plan import timestamp
from fac_simulation import LocalTarget, PARENT, propose
from fac_writer import Journal, run, simulate_operator


def drill(directory, revision, fault, step, profile="atomic"):
    target = LocalTarget(directory, profile)
    baseline = target.observe()
    forward = propose(baseline, 2, revision, timestamp())
    ops = forward["content"]["operations"]
    action = "publish" if fault == "during-verification" else fault.split("-", 1)[1]
    selected = [i for i, op in enumerate(ops) if op["action"] == action][step - 1]
    handoffs = []

    def interrupt(stage, i):
        if stage == fault and i == selected:
            if stage.startswith("after-"):
                raise ConnectionError
            raise TimeoutError

    def complete(artifact, before, inject=False):
        # Only this drill plays the human. The writer returns after each requested action.
        args = (directory, artifact, artifact["artifactDigest"], before, revision)
        start = target.counts()
        for _ in range(len(artifact["content"]["operations"]) + 1):
            result = run(*args, interrupt=interrupt if inject else None)
            if result["status"] == "verified":
                end = target.counts()
                effects = sum(end.values()) - sum(start.values())
                return dict(result, recovered=result["verified"] - effects, effects=effects,
                            publications=end.get("publish", 0) - start.get("publish", 0))
            request = result["request"]
            i = request["step"] - 1
            if inject:
                interrupt("before-" + request["action"], i)
            simulate_operator(*args, request)
            if artifact is forward:
                handoffs.append(request)
            if inject:
                interrupt("after-" + request["action"], i)
                interrupt("during-verification", i)
        raise AssertionError("Repeated manual request")

    try:
        complete(forward, baseline, inject=True)
    except (ConnectionError, TimeoutError):
        checkpoint = Journal(directory).last_verified(forward["artifactDigest"])
    else:
        raise AssertionError("Fault was not reached")

    effects_before = sum(target.counts().values())
    recovered = complete(forward, baseline)
    completed = target.counts()
    duplicate = complete(forward, baseline)
    current = target.observe()
    repeat = propose(current, 2, revision, timestamp())
    empty = complete(repeat, current)
    if target.counts() != completed or completed.get("publish") != 5 or sum(completed.values()) != len(ops):
        raise AssertionError("Unexpected target effects")
    rollback = propose(current, 1, revision, timestamp())
    restored = complete(rollback, current)
    final = target.observe()
    if (duplicate["effects"] or empty["effects"] or repeat["content"]["operations"]
            or propose(final, 1, revision, timestamp())["content"]["operations"]):
        raise AssertionError("Unexpected residual changes")
    return dict(profile=profile, fault=fault, step=step, checkpoint=checkpoint, handoffs=handoffs,
                operations=[op["resource"] for op in ops if op["action"] == "publish"],
                completedAtFault=effects_before, remaining=sum(completed.values()) - effects_before,
                recovery=recovered, duplicatePublications=duplicate["publications"],
                duplicateEffects=duplicate["effects"], repeatOperations=len(repeat["content"]["operations"]),
                rollback=restored, restoredVersion=final["resources"][PARENT]["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("atomic", "staged", "assisted"), default="atomic")
    parser.add_argument("--fault", choices=("before-publish", "after-publish", "during-verification",
                                            "before-draft", "after-draft", "before-activate", "after-activate"),
                        default="after-publish")
    parser.add_argument("--step", choices=range(1, 6), type=int, default=3,
                        help="Which of the five resource changes to interrupt")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.profile == "atomic" and args.fault.endswith(("draft", "activate")):
        parser.error("Draft and activation faults require a staged or assisted profile.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                       cwd=Path(__file__).resolve().parent).strip()
    with TemporaryDirectory() as temporary:
        result = drill(Path(temporary), revision, args.fault, args.step, args.profile)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Offline simulation · {args.profile} · {revision[:12]}")
        print(" → ".join(result["operations"]))
        print(f"Interrupted at change {args.step} ({args.fault}). Reconciled {result['completedAtFault']} "
              f"actions and completed {result['remaining']} more.")
        if result["handoffs"]:
            print(f"Simulated operator performed {len(result['handoffs'])} actions during rollout.")
        print("Duplicate submission and fresh repeat plan produced zero writes.")
        print(f"Rollback restored policy 1 at version {result['restoredVersion']} with updated pins.")
