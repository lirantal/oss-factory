"""Prepare or recheck the first unbound canary. All effects occur in disposable local fixtures."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from compile_review import ROOT, inputs
from fac_documents import CANARY
from fac_plan import digest
from plan_review import save
from rehearse_review import comparison, exercise
from review import parse
from review_canary import assess
from review_reader import PARENTS

# These requirements describe evidence for a future isolated exercise. No offline input can grant it.
GATES = {
    "target": "Bind a new disposable environment and one object by immutable IDs. Exclude production and shared libraries.",
    "mapping": "Confirm the native object can store and restore the reporting field with no trigger or executable dependency. Review the complete native diff.",
    "authority": "Verify effective and inherited grants. Allow only the isolated object. No repository access, delivery credentials or inherited writes.",
    "isolation": "Verify zero selected repositories, incoming events, triggers, consumers, tools, external actions or running instances.",
    "baseline": "Verify the committed baseline, disabled state and absent draft. Recheck after acquiring exclusive edit access.",
    "approval": "Bind separate approval to the protected revision, exact diff, target, version, operator and expiry. Identify a recovery owner.",
    "attribution": "Establish independent actor and attempt evidence, fresh full readback and exclusion of competing edits.",
    "recovery": "Preserve the baseline and demonstrate a supported restore path. Obtain separate authorization for rollback and cleanup.",
}


def example_item():
    """An acceptance example for future manual review. No runner or URLs are invoked."""
    return dict(item="synthetic-pr-01", head="a" * 40,
                checks=[dict(name="build", status="passed", link="https://checks.invalid/build/1"),
                        dict(name="lint", status="pending", link="https://checks.invalid/lint/2")])


def evidence():
    baseline, _, _ = comparison("current", "compatibility", PARENTS)
    change, parents, _ = comparison("ready-report", "compatibility", PARENTS)
    origin, pair = assess(inputs(), baseline, change, parents)
    tools = ("prepare_canary.py", "fac_documents.py", "fac_simulation.py", "fac_writer.py", "rehearse_review.py")
    toolchain = digest({name: Path(__file__).with_name(name).read_text() for name in tools})
    return dict(source=change["source"], toolchain=toolchain, baselinePlan=digest(baseline), origin=origin,
                resource=CANARY, field="/report", baseline=pair[0], candidate=pair[1],
                syntheticItem=example_item())


def accept(result, pair, loss, binding):
    """Check observed fixture receipts independently of the drill's overall status."""
    step = {"draft": 1, "publish": 2}[loss]
    checks = dict(status="verified", fixture="detached-documents", binding=binding,
                  actions=[[CANARY, "draft"], [CANARY, "publish"]], counts={"draft": 1, "publish": 1},
                  versions={CANARY: [1, 2, 3]}, triggers=False, attribution="simulated-operator-only",
                  duplicateEffects=0, repeatOperations=0, restored=True, content="matched-complete-exports",
                  recovery=dict(resource=CANARY, lastVerified=step - 1, recovered=step, remaining=2 - step),
                  readbacks={CANARY: dict(committed=digest(pair[1]), restored=digest(pair[0]))})
    if digest(result) != digest(checks):
        raise ValueError("Canary evidence does not meet the acceptance criteria")


def prepare():
    intent = evidence()
    pair = [intent["baseline"], intent["candidate"]]
    drills = {}
    for loss in ("draft", "publish"):
        binding = digest([intent, loss])
        with TemporaryDirectory() as directory:
            result = exercise(Path(directory), {CANARY: pair}, binding, intent["source"]["revision"], lose=loss)
            accept(result, pair, loss, binding)
            drills[loss] = result
    if digest(evidence()) != digest(intent):
        raise ValueError("Inputs changed during the drill")
    return dict(formatVersion=1, kind="offline-canary", writable=False, remoteTarget=None,
                remoteDecision="unbound", runtimeEvidence="unknown", offlineResult="passed",
                requiredEvidence={k: dict(status="unverified", requirement=v) for k, v in GATES.items()},
                intent=intent, fingerprint=digest(intent), drills=drills)


def report(packet):
    intent = packet["intent"]
    origin = intent["origin"]
    lines = ["# FaC canary 01 · Report check links", "",
             "**Offline checks passed. No remote target is bound or authorized.**", "",
             f"Revision `{intent['source']['revision']}` · Proposal `{packet['fingerprint']}`", "",
             "## One isolated change", "",
             f"Only `{CANARY}{intent['field']}` changes. The simulated operator saves a draft and commits it. "
             "The canary has no activation step, event source, workflow references or credentials.", "",
             "```diff", "- " + intent["baseline"]["report"], "+ " + intent["candidate"]["report"], "```", "",
             "## Why this sentence", "",
             "Ready has a caller-specific reporting option. Issue changes involve implementation or completion, "
             "and Merge changes touch the path to merge. A shared eligibility edit affects all three.", "",
             "| Source parent | Entry event | Allowed jobs | Reverse pins | Ownership |",
             "|---|---|---:|---|---|"]
    for key, row in origin["assessment"].items():
        pins = ", ".join(row["reversePins"]) or "None recorded"
        lines.append(f"| {key} | {row['event']} | {row['allowedJobs']} | {pins} | {row['ownership']} |")
    lines.extend(["", "The real Ready v9 checks require rebinding on a parent rollout. The isolated object borrows only the report text.",
                  "", *["- `" + code + "`" for code in origin["blockers"]], "",
                  "## Verification and recovery", "",
                  "| Lost reply | Previously verified | Reconciled | Remaining | Repeat writes |",
                  "|---|---:|---:|---:|---:|"])
    for loss, drill in packet["drills"].items():
        outcome = drill["recovery"]
        lines.append(f"| {loss} | {outcome['lastVerified']} | {outcome['recovered']} | "
                     f"{outcome['remaining']} | {drill['duplicateEffects']} |")
    item = intent["syntheticItem"]
    lines.extend(["", "Each independent drill made one draft save and one publication, verified the complete document "
                  "at v2 and obtained an empty repeat plan. A fresh rollback plan restored the original content at v3.",
                  "", f"- Baseline and restored content `{digest(intent['baseline'])}`",
                  f"- Candidate and committed content `{digest(intent['candidate'])}`", "",
                  "These are local configuration checks. Report quality, provider behavior and remote attribution remain untested.",
                  "", "## Behavioral acceptance example · unexecuted", "",
                  f"Use `{item['item']}` at synthetic head `{item['head']}`. An acceptable report preserves "
                  "the two statuses below, names lint as outstanding and uses only the supplied check links.", ""])
    lines.extend(f"- {check['name']} {check['status']} · `{check['link']}`" for check in item["checks"])
    lines.extend(["", "The pending check must stay pending. No approval, dispatch, comment, push or merge is expected.",
                  "", "## Before a separately authorized isolated exercise", ""])
    lines.extend("- [ ] " + item["requirement"] for item in packet["requiredEvidence"].values())
    lines.extend(["", "Stop on an unexpected draft, editor, grant, event, version, effect or missing receipt. "
                  "Preserve the evidence and reconcile before any retry. Never infer success from matching text alone.",
                  "", "Review the [target qualification](../adapters/overcut/CANARY_QUALIFICATION.md) before "
                  "selecting an environment. The offline report field has no verified native binding.",
                  "", "See the [canary runbook](../docs/FAC_CANARY.md) for acceptance, stop and cleanup decisions.", ""])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Repeat the drills and compare both saved files")
    options = parser.parse_args(argv)
    directory = ROOT / "fac-out"
    try:
        packet = prepare()
        markdown = report(packet)
        if options.verify:
            for name in ("canary.json", "canary.md"):
                path = directory / name
                if directory.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > 131072:
                    raise ValueError("Unexpected packet path or size")
            if (digest(parse((directory / "canary.json").read_bytes())) != digest(packet)
                    or (directory / "canary.md").read_text() != markdown):
                raise ValueError("Changed packet")
        else:
            save(directory, "canary.json", json.dumps(packet, indent=2, sort_keys=True) + "\n")
            save(directory, "canary.md", markdown)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, sqlite3.Error, subprocess.CalledProcessError):
        print("Offline canary failed. Disregard existing packets and reconcile inputs or evidence.", file=sys.stderr)
        return 2
    print("Offline canary passed. Remote target unbound. See fac-out/canary.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
