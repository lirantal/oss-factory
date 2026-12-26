"""Render the coordinated review approval and earlier-fix reconciliation release."""
import argparse
import json
from pathlib import Path

from compile_intake_security import ROOT, ADAPTER, functions, read, replace, step_script, workflow
from compile_pr_merge_intake import candidates as merge_candidates
from pr_delivery_candidate import FINAL, FORK, MERGE, VERIFY, release_baseline
from review_fix import compile_fixer
from review_phase import FIX, REVIEW
from review_severity_pins import rebind
from review_worker import build

RELEASE = (REVIEW, FIX, VERIFY, FORK, FINAL, MERGE)


def build_release():
    index = read(ADAPTER / "index.json")
    current = release_baseline(ROOT, index) | {
        FINAL: merge_candidates()[2][FINAL],
    }
    existing = step_script(workflow(index, FINAL), "verify-and-merge")["script"]
    if "reconcile_review_threads()" in existing:
        return ({key: workflow(index, key) for key in RELEASE if key != MERGE},
                read(ADAPTER / index["orchestrations"][MERGE]["file"]),
                {key: current[key] for key in RELEASE})
    versions = {key: current[key] + 1 for key in RELEASE}
    docs = {key: workflow(index, key) for key in RELEASE if key != MERGE}
    docs[REVIEW], _, _ = build(ROOT)
    guard = (ADAPTER / "scripts/ready-review.py").read_text()
    docs[FIX] = compile_fixer(docs[FIX], guard)
    ids = {key: row["sourceId"] for section in ("workflows", "orchestrations")
           for key, row in index[section].items()}
    steps = {key: step_script(docs[key], step) for key, step in
             ((VERIFY, "verify"), (FORK, "deliver"), (FINAL, "verify-and-merge"))}
    pins = rebind({k: steps[k]["script"] for k in (VERIFY, FORK)}, ids, current, current | versions)
    for key, text in pins.items():
        steps[key]["script"] = text
    updates = {name: key for name, key in (("MERGE_PARENT_VERSION", MERGE), ("MERGE_FORK_VERSION", FORK),
                                          ("MERGE_CI_VERSION", VERIFY), ("MERGE_REVIEW_FIX_VERSION", FIX),
                                          ("MERGE_FINAL_VERSION", FINAL))}
    for key in (VERIFY, FINAL):
        source = steps[key]["script"]
        for constant, dependency in updates.items():
            if key == VERIFY and dependency == FINAL:
                continue
            old = current[dependency]
            new = versions[dependency]
            if dependency != MERGE:
                old, new = repr(str(old)), repr(str(new))
            source = replace(source, f"{constant} = {old}\n", f"{constant} = {new}\n")
        steps[key]["script"] = source
    source = steps[VERIFY]["script"]
    for name in ("HISTORY_FIX_VERSIONS", "HISTORY_FORK_VERSIONS"):
        line, = [line for line in source.splitlines() if line.startswith(name + " = ")]
        dependency = FIX if name == "HISTORY_FIX_VERSIONS" else FORK
        source = replace(source, line, line[:-1] + ", " + repr(str(versions[dependency])) + ")")
    steps[VERIFY]["script"] = source

    source = steps[FINAL]["script"]
    outcome_start = source.index("def merge_outcome(reader):")
    outcome_end = source.index("\ntry:\n    reader = Reader(", outcome_start)
    final = (ADAPTER / "scripts/pr_merge_intake.py").read_text()
    outcome = functions(final, ("review_resolution", "merge_outcome"))
    source = source[:outcome_start] + outcome + "\n" + source[outcome_end:]
    reconcile = (ADAPTER / "scripts/reconcile-review-threads.sh").read_text()
    source = replace(source, "review_clear() {", reconcile + "\nreview_clear() {")
    source = replace(source, 'deadline=$((SECONDS + 1500))',
                     """resolution_ids=$(jq -ce '.reviewResolution // []' <<< "$receipt") ||
  finish blocked 'The review reconciliation evidence is unavailable.'
deadline=$((SECONDS + 1500))""")
    guard = """  review_reason='Review evidence unavailable. Recheck GitHub reviews.'
  review_clear || finish blocked "$review_reason"
"""
    source = replace(source, guard, "")
    source = replace(source, """  [[ "$check" != unknown ]] || finish blocked 'GitHub check results could not be matched to the exact head.'""",
                     """  [[ "$check" != unknown ]] || finish blocked 'GitHub check results could not be matched to the exact head.'
  if [[ "$check" == green && "$resolution_ids" != '[]' ]]; then
    reconcile_review_threads "$resolution_ids" ||
      finish blocked 'The verifier could not confirm resolution of a previously addressed review thread.'
    resolution_ids='[]'
  fi
""" + guard.rstrip())
    steps[FINAL]["script"] = source
    parent = read(ADAPTER / index["orchestrations"][MERGE]["file"])
    instructions = parent["orchestration"]["definition"]["instructions"]
    parent["orchestration"]["definition"]["instructions"] = replace(
        instructions, "posts the blocker. The fixer may reconcile an earlier factory fix without a new commit.",
        """posts the blocker. The fixer may identify an earlier factory fix without a new commit.
The final verifier can resolve the verified and addressed bot threads after rechecking current
approval, checks and comment state. Let GitHub confirm each resolution before merging.""")
    return docs, parent, versions


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=ROOT / "fac-out/review-reconciliation")
    output = cli.parse_args().output
    workers, parent, versions = build_release()
    for section, entries in (("workflows", workers), ("orchestrations", {MERGE: parent})):
        (output / section).mkdir(parents=True, exist_ok=True)
        for key, value in entries.items():
            (output / section / (key + ".json")).write_text(json.dumps(value, indent=2) + "\n")
    (output / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")
