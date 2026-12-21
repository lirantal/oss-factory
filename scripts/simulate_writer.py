"""Run a self-contained deployment and recovery drill in a temporary local directory."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from fac_plan import timestamp
from fac_simulation import LocalTarget, PARENT, propose
from fac_writer import run


def drill(directory, revision, fault, step):
    target = LocalTarget(directory)
    baseline = target.observe()
    forward = propose(baseline, 2, revision, timestamp())
    approval = forward["artifactDigest"]  # Simulated approval for this exact fixture only.

    def interrupt(stage, i):
        if stage == fault and i == step - 1:
            if stage == "after-publish":
                raise ConnectionError
            raise TimeoutError

    try:
        run(directory, forward, approval, baseline, revision, interrupt=interrupt)
    except (ConnectionError, TimeoutError):
        pass
    else:
        raise AssertionError("Fault was not reached")

    recovered = run(directory, forward, approval, baseline, revision)
    duplicate = run(directory, forward, approval, baseline, revision)
    current = target.observe()
    repeat = propose(current, 2, revision, timestamp())
    empty = run(directory, repeat, repeat["artifactDigest"], current, revision)
    rollback = propose(current, 1, revision, timestamp())
    restored = run(directory, rollback, rollback["artifactDigest"], current, revision)
    final = target.observe()
    if (duplicate["publications"] or empty["publications"] or repeat["content"]["operations"]
            or propose(final, 1, revision, timestamp())["content"]["operations"]):
        raise AssertionError("Unexpected residual changes")
    return dict(fault=fault, step=step, operations=[op["resource"] for op in forward["content"]["operations"]],
                recovery=recovered, duplicatePublications=duplicate["publications"], repeatOperations=len(repeat["content"]["operations"]),
                rollback=restored, restoredVersion=final["resources"][PARENT]["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=("before-publish", "after-publish", "during-verification"),
                        default="after-publish")
    parser.add_argument("--step", choices=range(1, 6), type=int, default=3)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                       cwd=Path(__file__).resolve().parent).strip()
    with TemporaryDirectory() as temporary:
        result = drill(Path(temporary), revision, args.fault, args.step)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Offline simulation · {revision[:12]}")
        print(" → ".join(result["operations"]))
        recovery = result["recovery"]
        print(f"Interrupted at step {args.step} ({args.fault}). Reconciled {recovery['recovered']} earlier "
              f"publications and completed {recovery['publications']} more.")
        print("Duplicate submission and fresh repeat plan produced zero publications.")
        print(f"Rollback restored policy 1 at version {result['restoredVersion']} with updated pins.")
