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
    existing = step_script(workflow(index, VERIFY), "verify")["script"]
    if "def delivery_proof(reader" in existing:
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
    source = replace(source, '        args = {"name": name, "projectId": PROJECT, "arguments": {READS[name]: identifier}}',
        '''        return self.tool(name, {READS[name]: identifier})

    def tool(self, name, arguments):
        require(name in READS or name == "list_orchestration_instances")
        args = {"name": name, "projectId": PROJECT, "arguments": arguments}''')
    history = (ADAPTER / "scripts/review-fix-history.py").read_text()
    policy = f"HISTORY_FIX_VERSIONS = ('10', '11', '12', '{versions[FIX]}')\n"
    policy += f"HISTORY_FORK_VERSIONS = ('17', '18', '19', '20', '{versions[FORK]}')\n"
    source = replace(source, 'repo,number=os.environ["PR_REPO"],os.environ["PR_NUMBER"]',
                     policy + functions(guard, ("trusted_delivery_comment",)) + "\n" + history
                     + '\nrepo,number=os.environ["PR_REPO"],os.environ["PR_NUMBER"]')
    source = replace(source, '    del reader\n', '')
    source = replace(source, '        decision["openReviewThreads"]=open_threads(read_threads,repo,number,sha)',
        '''        decision["openReviewThreads"]=open_threads(read_threads,repo,number,sha)
        if decision["openReviewThreads"]:
            try:
                record_previous_fix(reader, github("/pulls/" + number),
                                    os.environ.get("GITHUB_ISSUE_AUTOMATION_TOKEN", ""))
            except Exception:
                print("Verified earlier delivery could not be recorded.")''')
    steps[VERIFY]["script"] = source
    source = steps[FINAL]["script"]
    outcome_start = source.index("def merge_outcome(reader):")
    outcome_end = source.index("\ntry:\n    reader = Reader(", outcome_start)
    final = (ADAPTER / "scripts/pr_merge_intake.py").read_text()
    source = source[:outcome_start] + functions(final, ("merge_outcome",)) + "\n" + source[outcome_end:]
    source = replace(source, '  local reviews\n  reviews=$(pages', """  local reviews marker
  marker=$(printf '%s/%s' "$ORCHESTRATION_INSTANCE_ID" "$head" | sha256sum)
  marker="<!-- fac-review ${marker%% *} -->"
  reviews=$(pages""")
    source = replace(source, 'jq -e --arg sha "$head" --arg since "$authorized"', 
                     'jq -e --arg sha "$head" --arg since "$authorized" --arg marker "$marker"')
    source = replace(source, '(.state == "APPROVED" or .state == "CHANGES_REQUESTED" or .state == "DISMISSED")',
                     '(.state == "APPROVED" or .state == "CHANGES_REQUESTED" or .state == "DISMISSED" or .state == "COMMENTED")')
    source = replace(source, '.state == "APPROVED" and .commit_id == $sha and .submitted_at >= $since',
                     '.state == "APPROVED" and .commit_id == $sha and .submitted_at >= $since and\n'
                     '    ((.body // "") | split("\\n") | index($marker)) != null')
    steps[FINAL]["script"] = source
    parent = read(ADAPTER / index["orchestrations"][MERGE]["file"])
    instructions = parent["orchestration"]["definition"]["instructions"]
    parent["orchestration"]["definition"]["instructions"] = replace(
        instructions, "Blocked reporting: If assessment holds,",
        """After Fix Review Comments reports no-changes, run the final verifier once. It may verify a
merge only if the immediately preceding review has a fresh exact-head approval, the CI gate was
green for that head, and GitHub confirms all current review threads are resolved. Otherwise it
posts the blocker. The fixer may reconcile an earlier factory fix without a new commit.

Blocked reporting: If assessment holds,""")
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
