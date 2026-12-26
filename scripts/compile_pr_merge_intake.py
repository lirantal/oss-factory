"""Render a coordinated draft release for reassessing PR to Merge fixes."""
import argparse
import json
from pathlib import Path

from compile_intake_security import functions, replace, step_script, workflow
from compile_intake_security import ROOT, ADAPTER, read
from pr_delivery_candidate import MERGE, VERIFY, FORK, VALIDATE, SCOPE, REPAIR, FINAL, release_baseline
from review_phase import FIX, REVIEW
from review_severity_pins import rebind

COLLECT = "collect-intake-security"
ASSESS = "assess-intake-security"
RELEASE = (MERGE, VERIFY, FORK, FINAL)


def definitions(index, versions, baseline):
    ids = {key: row["sourceId"] for section in ("workflows", "orchestrations")
           for key, row in index[section].items()}
    steps = {VERIFY: "verify", FORK: "deliver", FINAL: "verify-and-merge"}
    workers = {key: workflow(index, key) for key in steps}
    params = {key: step_script(workers[key], step) for key, step in steps.items()}
    pins = rebind({key: params[key]["script"] for key in (VERIFY, FORK)}, ids, baseline,
                  baseline | {key: versions[key] for key in (MERGE, VERIFY, FORK)})
    shared = (ADAPTER / "scripts/pr_merge_intake.py").read_text()
    constants = dict(MERGE_INTAKE_WORKFLOWS=tuple(ids[k] for k in (COLLECT, ASSESS, VALIDATE)),
                     MERGE_PARENT=ids[MERGE], MERGE_PARENT_VERSION=versions[MERGE],
                     MERGE_VALIDATOR_VERSION=str(baseline[VALIDATE]),
                     MERGE_FORK_VERSION=str(versions[FORK]), MERGE_CI_VERSION=str(versions[VERIFY]),
                     MERGE_REVIEW_FIX_VERSION=str(baseline[FIX]),
                     MERGE_CI_FIX_VERSION=str(baseline[REPAIR]),
                     MERGE_FINAL_VERSION=str(versions[FINAL]), FINAL=ids[FINAL])
    bindings = "".join(f"{name} = {value!r}\n" for name, value in constants.items())

    verify = pins[VERIFY]
    # The first assessment is the receipt that authorized the original scope.
    verify = replace(verify, '    risk=one(s for s in steps if s["workflowId"]==',
                     '    risk=one(s for s in steps[:3] if s["workflowId"]==')
    verify = replace(verify, '    head = expected_head(reader, steps[-2], decision)\n',
        '''    if label == "pr-to-merge-authorized":
        require(assessed["repository"] == repo)
        selected = merge_intake(reader, steps, assessed)
        return label, selected["head"], selected["base"], decision["base"], (assessed, selected)
    head = expected_head(reader, steps[-2], decision)
''')
    verify = replace(verify, 'legacy=True), None, None', 'legacy=True), None, None, None')
    verify = replace(verify, 'return label, head, assessed["base"], decision["base"]',
                     'return label, head, assessed["base"], decision["base"], None')
    verify = replace(verify, 'label,sha,assessed_base,authorized_branch=authorize(reader)',
                     'label,sha,assessed_base,authorized_branch,assessment=authorize(reader)')
    verify = replace(verify, 'def check_current_risk():',
                     bindings + functions(shared, ("merge_target_binding", "merge_request", "merge_revision_matches", "merge_intake"))
                     + '\n\ndef check_current_risk():')
    verify = replace(verify, '    try:\n        risk = public_evidence(github, "pr", number, item)',
        '''    binding = {}
    if assessment is not None:
        request = merge_request(github, number)
        if not all(merge_revision_matches(item, receipt, repo, number, request) for receipt in assessment):
            raise IntakeReview("revision-changed")
        binding = dict(request=request, base=item["base"]["sha"], targetBinding=merge_target_binding(item))
    try:
        risk = public_evidence(github, "pr", number, item)''')
    verify = replace(verify, '        raise IntakeReview("suspicious-intake")',
                     '        raise IntakeReview("suspicious-intake")\n    return binding')
    verify = replace(verify, '    if decision["status"] == "green":\n        check_current_risk()',
                     '    binding = {}\n    if decision["status"] == "green":\n        binding = check_current_risk()')
    verify = replace(verify, '    result=dict(decision,head=sha)', '    result=dict(decision,head=sha,**binding)')
    params[VERIFY]["script"] = verify
    params[FORK]["script"] = pins[FORK]

    final = params[FINAL]["script"]
    ci_source = verify.split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    reader = ("import http.client, json, os, re, ssl\n"
              + ci_source[ci_source.index("PROJECT = "):ci_source.index("CALLERS = {")]
              + ci_source[ci_source.index("READS = {"):ci_source.index("\ndef require(")]
              + functions(ci_source, ("require", "one", "Reader", "output")) + "\n")
    final_ids = "".join(f"{key.upper()} = {ids[value]!r}\n" for key, value in (
        ("verify", VERIFY), ("review", REVIEW), ("fix", FIX), ("repair", REPAIR), ("fork", FORK), ("scope", SCOPE)))
    outcome = reader + bindings + final_ids
    outcome += "\n\n" + functions(shared, ("merge_outcome",))
    final = replace(final, """jq -e '.allow_merge_commit == true' <<< "$metadata" >/dev/null || finish blocked 'The repository does not allow merge commits.'
authorized=$(authorized_at "$pr") || finish blocked 'No current merge authorization by the configured GitHub identity.'""",
                    """authorized=$(authorized_at "$pr") || finish blocked 'No current merge authorization by the configured GitHub identity.'
jq -e '.allow_merge_commit == true' <<< "$metadata" >/dev/null || finish blocked 'The repository does not allow merge commits.'""")
    final = replace(final, "deadline=$((SECONDS + 1500))", '''# Report blocked predecessors with the same verified GitHub authorization as merge.
if ! receipt=$(INTAKE_EXPECTED_HEAD="$head" python3 -I - <<'LINEAGE'
''' + outcome + '''
try:
    reader = Reader(os.environ.pop("OVERCUT_FORK_DELIVERY_TOKEN"))
    reader.start()
    print(json.dumps(merge_outcome(reader)))
except Exception:
    raise SystemExit(1) from None
LINEAGE
); then
  finish blocked 'The factory could not verify CI, review, or orchestration lineage.'
fi
blocker=$(jq -er '.blocked // empty' <<< "$receipt") && finish blocked "$blocker"
intake_binding=$(jq -er '.targetBinding | select(test("^[a-f0-9]{64}$"))' <<< "$receipt") ||
  finish blocked 'Current intake security evidence is missing.'
intake_base=$(jq -er '.base | select(test("^[a-f0-9]{40}$"))' <<< "$receipt") ||
  finish blocked 'Current intake base evidence is missing.'
intake_request=$(jq -er '.request | select(test("^label-[1-9][0-9]*$"))' <<< "$receipt") ||
  finish blocked 'Current intake authorization evidence is missing.'

deadline=$((SECONDS + 1500))''')
    final = replace(final, 'INTAKE_EXPECTED_BRANCH="$target_branch" python3',
                    'INTAKE_EXPECTED_BRANCH="$target_branch" INTAKE_BINDING="$intake_binding" '
                    'INTAKE_BASE="$intake_base" INTAKE_REQUEST="$intake_request" python3')
    final = replace(final, '\ntry:\n    get = intake_getter(os.environ["PR_REPO"])',
                    '\n' + functions(shared, ("merge_target_binding", "merge_request")) +
                    '\n\ntry:\n    get = intake_getter(os.environ["PR_REPO"])')
    final = replace(final, '            or item["base"]["sha"] != os.environ["INTAKE_EXPECTED_BASE"]',
        '''            or item["base"]["sha"] != os.environ["INTAKE_BASE"]
            or merge_target_binding(item) != os.environ["INTAKE_BINDING"]
            or merge_request(get, number) != os.environ["INTAKE_REQUEST"]
            or item["base"]["sha"] != os.environ["INTAKE_EXPECTED_BASE"]''')
    params[FINAL]["script"] = final
    workers[FINAL]["workflow"]["definition"]["statusUpdateMethod"] = "none"
    return workers


def candidate_parent(index):
    parent = read(ADAPTER / index["orchestrations"][MERGE]["file"])
    d = parent["orchestration"]["definition"]
    # Each of the five possible repairs adds three intake workers, plus space
    # for the terminal outcome when the final merge checks cannot be reached.
    d["limits"]["maxSteps"] += 16
    text = d["instructions"]
    text = replace(text, "Run it again as the immediate successor of every verified push from either fixer or Deliver Fork Fix.",
                   "After a verified push, follow the reassessment route below before running Verify CI on that commit.")
    text = replace(text, "After a confirmed push run Verify CI on the new head before any further review.",
                   "After a confirmed push reassess intake, then verify CI on the new head before any further review.")
    text = replace(text, "confirm the new PR head equals commit and run Verify CI on that exact SHA.",
                   "confirm the new PR head equals commit and follow the reassessment route for that exact SHA.")
    text = replace(text, "If still pending, manual approval needed, missing, stale, blocked, failed execution or inconclusive, complete as blocked with the reason.",
                   "If still pending, manual approval needed, missing, stale, blocked, failed execution or inconclusive, follow the blocked reporting route below.")
    text = replace(text, "Only after a fresh approval with zero actionable findings and no active review threads on the current head, dispatch Verify and Merge PR to Main.",
                   "For a merge attempt, dispatch Verify and Merge PR to Main only after a fresh approval with zero actionable findings and no active review threads on the current head. The blocked route uses the same worker for reporting.")
    text = text[:text.index("Verify CI may return status=security-review.")]
    text = ("Use the blocked reporting route below whenever an authorized PR must stop without "
            "a merge. This takes precedence over directions to pause or complete without reporting. "
            "A verified out-of-scope closure remains a terminal outcome.\n\n" + text)
    d["instructions"] = text + '''Reassessment route: On the immediately preceding fixer's authenticated pushed receipt,
or on a verified non-dry-run fork delivery receipt, run Collect Intake Security Evidence,
Assess Intake Security, then Validate Intake Security Assessment as direct causal successors
under the original authorization. Route a clear semantic receipt for the delivered head
directly to Verify CI. Reuse the original scope only for the same PR metadata, base and
authorization. Never reassess to recover from an unexplained head or authorization change.
Verify CI independently proves the full receipt sequence before approving any Actions run.
After green CI, review the current head and follow the existing repair or merge route.

Blocked reporting: If assessment holds, a delivery cannot be verified, CI cannot proceed,
or fresh review cannot authorize a merge, run Verify and Merge PR to Main once as the direct
successor to report the blocker. The worker distinguishes a typed blocker from the approved
review route. It may only attempt a merge after a green exact-head CI receipt and live review
approval. Never retry a blocked report. When scope closes a PR successfully, end without a
merge report. A generic run completion signals termination only. The outcome comment on the
PR reports the blockage or the confirmed merge commit SHA.
'''
    return parent


def refresh_final(workers, baseline, number):
    params = step_script(workers[FINAL], "verify-and-merge")
    script = params["script"]
    ci = step_script(workers[VERIFY], "verify")["script"]
    project = ci[ci.index("PROJECT = "):ci.index("CALLERS = {")]
    script = replace(script, "import http.client, json, os, re, ssl\n",
                     "import http.client, json, os, re, ssl\n" + project) if project not in script else script
    start = script.index("def review_resolution(" if "def review_resolution(" in script else "def merge_outcome(reader):")
    end = script.index("\ntry:\n    reader = Reader(", start)
    shared = (ADAPTER / "scripts/pr_merge_intake.py").read_text()
    script = script[:start] + functions(shared, ("review_resolution", "merge_outcome")) + "\n" + script[end:]
    params["script"] = replace(script, f"MERGE_FINAL_VERSION = '{baseline}'", f"MERGE_FINAL_VERSION = '{number}'")


def candidates(next_versions=None):
    index = read(ADAPTER / "index.json")
    baseline = release_baseline(ROOT, index)
    # The final workflow checks its own waiting receipts by the assigned release version.
    if read(ROOT / "spec/factory.json")["merge"].get("reassessVerifiedFixes"):
        workers = {key: workflow(index, key) for key in RELEASE if key != MERGE}
        parent = read(ADAPTER / index["orchestrations"][MERGE]["file"])
        version = workers[FINAL]["workflow"]["definition"]["steps"][0]["params"]["script"]
        baseline[FINAL] = int(version.split("MERGE_FINAL_VERSION = '", 1)[1].split("'", 1)[0])
        if next_versions is not None:
            if (set(next_versions) != {FINAL} or type(next_versions[FINAL]) is not int
                    or next_versions[FINAL] <= baseline[FINAL]):
                raise ValueError("Supply the next final verifier version")
            refresh_final(workers, baseline[FINAL], next_versions[FINAL])
            baseline[FINAL] = next_versions[FINAL]
        return workers, parent, {key: baseline[key] for key in RELEASE}
    expected = "cmy3dh89d004shx2k8mwpd5cx"
    if index["workflows"][FINAL]["publishedVersionId"] != expected:
        raise ValueError("Requalify the final verifier baseline")
    baseline[FINAL] = 5
    versions = next_versions if next_versions is not None else {k: baseline[k] + 1 for k in RELEASE}
    if set(versions) != set(RELEASE) or any(type(versions[k]) is not int or versions[k] <= baseline[k] for k in RELEASE):
        raise ValueError("Supply the assigned increasing versions for the coordinated release")
    return definitions(index, versions, baseline), candidate_parent(index), versions


def preview_manifest(parent):
    spec = read(ROOT / "spec/factory.json")
    if spec["merge"].get("reassessVerifiedFixes"):
        return spec
    spec["merge"]["reassessVerifiedFixes"] = True
    view = spec["orchestrations"][MERGE]
    view["limits"]["maxSteps"] = parent["orchestration"]["definition"]["limits"]["maxSteps"]
    for route in view["routes"]:
        if route["when"] in ("confirmed-push", "verified-fork-push"):
            route.update(to=COLLECT, when="verified-fix-delivery")
    view["routes"].extend([
        {"from": VALIDATE, "to": VERIFY, "when": "verified-fix-intake-clear"},
        {"from": VALIDATE, "to": FINAL, "when": "verified-fix-intake-blocked"},
    ])
    return spec


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--versions", type=Path)
    cli.add_argument("--output", type=Path, default=ROOT / "fac-out/pr-merge-intake")
    args = cli.parse_args()
    workers, parent, versions = candidates(read(args.versions) if args.versions else None)
    for section, docs in (("workflows", workers), ("orchestrations", {MERGE: parent})):
        for key, doc in docs.items():
            path = args.output / section / (key + ".json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(doc, indent=2) + "\n")
    manifest = preview_manifest(parent)
    (args.output / "factory.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.output / "release.json").write_text(json.dumps(dict(versions=versions, secretAttachments={
        FINAL: ["GITHUB_ISSUE_AUTOMATION_TOKEN", "OVERCUT_FORK_DELIVERY_TOKEN"],
    }), indent=2) + "\n")
