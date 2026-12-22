"""Rehearse Review document changes offline. No remote target, credential or input plan."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from compile_review import ROOT, inputs
import fac_documents
from fac_plan import digest, package, timestamp, verify
from fac_simulation import LocalTarget, propose
from fac_writer import Journal, run, simulate_operator
from plan_review import local_dependencies, save, source
from review import MODES, parse
from review_phase import READY
from review_plan import plan
from review_reader import PARENTS
from review_rehearsal import example, project


class LostReply(Exception):
    """Only the injected fault can initiate the expected recovery drill."""


def comparison(scenario, mode, selection):
    model, edit = example(parse((ROOT / "spec/phases.json").read_bytes()), scenario)
    args = inputs(model=model)
    content = plan(args, mode, selection, None, offline=True, local_changes=local_dependencies(args))
    content.update(source=source(), creator="offline-planner")
    if edit:
        content["source"]["example"] = dict(edit, model=digest(model))
    parents, documents = project(args, content)
    return content, parents, documents


def exercise(directory, documents, binding, revision, *, lose="publish"):
    """Each update uses the existing assisted writer, including restart and rollback."""
    target = LocalTarget(directory, documents=documents, binding=binding)
    before = target.observe()
    forward = propose(before, 2, revision, timestamp())
    args = directory, forward, forward["artifactDigest"], before, revision
    ops = forward["content"]["operations"]
    positions = [i for i, op in enumerate(ops) if op["action"] == lose]
    lost = next((i for i in positions if ops[i]["resource"] == READY), positions[-1] if positions else -1)
    history = []
    recovery = None

    def finish(call, record=False):
        for _ in range(len(call[1]["content"]["operations"]) + 1):
            result = run(*call)
            if result["status"] == "verified":
                return result
            request = result["request"]
            simulate_operator(*call, request)
            if record:
                history.append([request["resource"], request["action"]])
                if request["step"] == lost + 1:
                    # Discard the response and restart before the writer verifies this effect.
                    raise LostReply
        raise ValueError("Repeated operator request")

    try:
        finish(args, True)
    except LostReply:
        checkpoint = Journal(directory).last_verified(forward["artifactDigest"])
        restarted = run(*args)
        if restarted["recovered"] != lost + 1:
            raise ValueError("Unresolved simulation outcome")
        recovery = dict(resource=ops[lost]["resource"], lastVerified=checkpoint["step"] if checkpoint else 0,
                        recovered=restarted["recovered"], remaining=len(ops) - restarted["recovered"])
        finish(args, True)
    if ops and recovery is None:
        raise ValueError("Rehearsal missed recovery checkpoint")
    counts = target.counts()
    if history != [[op["resource"], op["action"]] for op in ops] or sum(counts.values()) != len(ops):
        raise ValueError("Unexpected simulated effect order or count")

    def readback(position):
        state = target.observe()
        for key, pair in documents.items():
            row = state["resources"][key]
            actual = fac_documents.read(directory, row["config"])
            if (row["draft"] is not None or row["triggers"] is not False or row["activeVersion"] is not None
                    or digest(actual) != digest(pair[position])):
                raise ValueError("Detached readback failed")
        return state

    current = readback(1)
    duplicate = run(*args)
    repeat = propose(current, 2, revision, timestamp())
    empty = run(directory, repeat, repeat["artifactDigest"], current, revision)
    if (duplicate["effects"] or repeat["content"]["operations"] or empty["effects"]
            or target.counts() != counts):
        raise ValueError("Unexpected repeat effects")
    rollback = propose(current, 1, revision, timestamp())
    finish((directory, rollback, rollback["artifactDigest"], current, revision))
    restored = readback(0)
    if (propose(restored, 1, revision, timestamp())["content"]["operations"]
            or target.counts() != {key: 2 * value for key, value in counts.items()}):
        raise ValueError("Incomplete rehearsal rollback")
    readbacks = {key: dict(committed=current["resources"][key]["config"]["document"],
                           restored=restored["resources"][key]["config"]["document"]) for key in documents}
    versions = {key: [state["resources"][key]["version"] for state in (before, current, restored)]
                for key in documents}
    return dict(readbacks=readbacks, versions=versions, status="verified", fixture="detached-documents", binding=binding, actions=history,
                counts=counts, recovery=recovery, duplicateEffects=duplicate["effects"],
                repeatOperations=len(repeat["content"]["operations"]), restored=True,
                content="matched-complete-exports", attribution="simulated-operator-only", triggers=False)


def rehearse(scenario="current", mode="compatibility", selection=PARENTS):
    now = timestamp()
    content, parents, documents = comparison(scenario, mode, selection)
    artifact = package(content, now)
    tools = ("fac_documents.py", "fac_simulation.py", "fac_writer.py", "rehearse_review.py")
    toolchain = digest({name: Path(__file__).with_name(name).read_text() for name in tools})
    binding = digest(dict(plan=artifact["fingerprint"], parents=parents, toolchain=toolchain))
    # Pin warnings prohibit a factory rollout. A detached copy has no consumers or execution.
    pins = {"review-version-pin/" + k for k in content["impact"]["pinnedConsumers"]}
    result = dict(status="skipped")
    if set(content["blockers"]) <= pins:
        with TemporaryDirectory() as temporary:
            result = exercise(Path(temporary), documents, binding, content["source"]["revision"])
    rebuilt, _, _ = comparison(scenario, mode, selection)
    verify(artifact, rebuilt, None, timestamp())
    return dict(formatVersion=1, scenario=scenario, mode=mode, source=content["source"], scope=content["scope"],
                toolchain=toolchain, planFingerprint=artifact["fingerprint"], baselineDate=content["baselineDate"],
                evidence=content["evidence"], externalSettings=content["externalSettings"],
                writable=False, liveObservation="unknown", liveAttribution="unknown", parents=parents,
                impact=content["impact"], blockers=content["blockers"], operations=content["operations"],
                dependencyChanges=content["dependencyChanges"], rehearsal=result)


def report(packet):
    source_info = packet["source"]
    lines = ["# FaC Review · maintainer change packet", "",
             "**Offline rehearsal only.** All three parents remain in shadow. No live change is authorized.",
             "", f"Revision `{source_info['revision']}` · {packet['scenario']} · {packet['mode']}",
             f"Snapshot {packet['baselineDate']} · Current state, external settings and live actor unknown.",
             f"Plan fingerprint `{packet['planFingerprint']}`", ""]
    if "example" in source_info:
        edit = source_info["example"]
        lines.extend([f"In-memory example at `{edit['path']}`", "", f"`{edit['before']}` → `{edit['after']}`", ""])
    if packet["scenario"] == "shared":
        lines.extend(["This example asks for reproduced findings before invoking the fixer. "
                      "It could leave more findings for manual review. It is a propagation test only.", ""])
    elif packet["scenario"] == "ready-report":
        lines.extend(["This example asks Ready to include check links in its outcome.", ""])
    lines.extend(["## Decision before any rollout", ""])
    lines.extend("- `" + reason + "`" for reason in packet["blockers"])
    if not packet["blockers"]:
        lines.append("No blockers in this offline comparison. Live eligibility remains unknown.")
    impact = packet["impact"]
    if impact["pinnedConsumers"] and any(op["resource"] == READY for op in packet["operations"]):
        lines.extend(["", "A new Ready version would fail existing consumer checks. Review the entire pin set together."])
    lines.extend(["", "### Version checks", ""])
    for consumer, pins in impact["pins"].items():
        lines.append(f"- {consumer} checks " + ", ".join(f"{key} v{v}" for key, v in pins.items()) + ".")
    lines.extend(["", "Affected resources · " + (", ".join(impact["affected"]) or "none"), "",
                  "## Exact instruction changes", ""])
    for key in PARENTS:
        row = packet["parents"][key]
        lines.extend([f"### {key}", "", f"{row['classification']} · Fix budget `{row['fixBudget']}`",
                      "", "Preserve " + ", ".join(row["checks"]) + ".", ""])
        for edit in row["edits"]:
            lines.extend([f"Slot `{edit['slot']}` · " + ", ".join(f"`{item}`" for item in edit["sources"]),
                          "", "```diff", "- " + edit["before"], "+ " + edit["after"], "```", ""])
        if row["risks"]:
            lines.extend(["Review risks · " + ", ".join(row["risks"]), ""])
    result = packet["rehearsal"]
    lines.extend(["## Detached local copies", ""])
    if result["status"] == "skipped":
        lines.append("Skipped due to scope or dependency changes. Reconcile the comparison first.")
    else:
        counts = result["counts"]
        lines.append(f"{counts.get('draft', 0)} draft saves and {counts.get('publish', 0)} publications in "
                     "temporary storage. Triggers stayed disabled. The simulation changed no dependency pins.")
        if result["recovery"]:
            fault = result["recovery"]
            lines.extend(["", f"Lost the reply after publishing the {fault['resource']} copy. "
                          f"The journal had verified {fault['lastVerified']} actions. "
                          f"Reconciled {fault['recovered']} and completed {fault['remaining']} more."])
        lines.extend(["", "Full exports matched. Duplicate and fresh repeat caused zero writes. "
                      "Rollback restored the original content. Only the simulated actor was verified."
                      if counts else "All three complete exports already match the snapshot. No recovery was needed.",
                      "", "| Local copy | Committed fingerprint | After rollback |",
                      "|---|---|---|"])
        for key in PARENTS:
            readback = result["readbacks"][key]
            lines.append(f"| {key} | `{readback['committed'][:12]}` | `{readback['restored'][:12]}` |")
    lines.extend(["", "## Maintainer follow-up", "",
                  "1. Review the exact spans and caller obligations. Resolve dependency pins before a rollout.",
                  "2. Recheck committed versions, drafts, credentials, triggers and active instances independently.",
                  "3. Establish exclusion of other editors and attributable evidence before an assisted change. "
                  "Verify the complete resulting export and actual traffic separately. Preserve unrelated drafts.",
                  "4. Replan rollback against current versions and compatible pins. A restore can replace a draft.", ""])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("current", "shared", "ready-report"), default="current")
    parser.add_argument("--mode", choices=MODES, default="compatibility")
    parser.add_argument("--select", choices=PARENTS, action="append")
    options = parser.parse_args(argv)
    packet = rehearse(options.scenario, options.mode, options.select or PARENTS)
    folder = ROOT / "fac-out"
    name = f"review-{options.scenario}-{options.mode}"
    save(folder, name + ".json", json.dumps(packet, indent=2, sort_keys=True) + "\n")
    save(folder, name + ".md", report(packet))
    print(f"Offline rehearsal {packet['rehearsal']['status']}. "
          f"{len(packet['blockers'])} planning blockers. See fac-out/{name}.md")
    return 2 if packet["blockers"] else int(bool(packet["operations"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, TypeError, KeyError, OSError, subprocess.CalledProcessError):
        print("Rehearsal failed. Disregard previous packets and check the reviewed inputs.", file=sys.stderr)
        sys.exit(3)
