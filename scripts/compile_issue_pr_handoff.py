"""Compile verified Issue to PR target binding into the existing workers."""
import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
KEYS = ("code-review", "fix-review-comments", "create-pr-from-design")
COMPATIBILITY = {
    "verify-ci": ("verify", (
        ('decision=output(reader,scope,"10","decide")', 'decision=output(reader,scope,("10", "11"),"decide")'),
        ('output(reader,parent,"14","verify")', 'output(reader,parent,("14", "15", "16"),"verify")'),
        ('output(reader,parent,"17","deliver")', 'output(reader,parent,("17", "18", "19"),"deliver")'),
        ('output(reader,parent,"10" if kind==FIX else "3","deliver-fix")',
         'output(reader,parent,("10", "11", "12") if kind==FIX else "3","deliver-fix")'),
    )),
    "deliver-fork-fix": ("deliver", (
        ('run["version"] == version', 'run["version"] in ((version,) if isinstance(version, str) else version)'),
        ('gate["version"]=="14"', 'gate["version"] in ("14", "15", "16")'),
        ("'cmwi2y5jy018bi4v4f1e275w9','10','deliver-fix'",
         "'cmwi2y5jy018bi4v4f1e275w9',('10', '11', '12'),'deliver-fix'"),
    )),
}
SOURCE = {
    "SOURCE_ACTOR": "{{trigger.actor.login}}",
    "SOURCE_EVENT": "{{trigger.id}}",
    "SOURCE_ISSUE": "{{trigger.issue.number}}",
    "SOURCE_LABEL": "{{trigger.trigger.label}}",
}
TARGET = (
    "Use the verified pull request target from checkout. Repository: "
    "{{outputs.checkout-pr-head.output.prRepo}}. Pull request number: "
    "{{outputs.checkout-pr-head.output.prNumber}}. "
    "For every PR tool and delegation provide these repository and PR identifiers explicitly "
    "(for example projectOrRepoFullName and pullRequestId on GitHub review tools). "
    "The originating issue is task context only. If a PR operation cannot be scoped to this target "
    "or GitHub reports a different head before a write, stop and report the mismatch.\n\n"
)
APP_REVIEW = (
    "Factory authorship verified: {{outputs.checkout-pr-head.output.factoryAuthored}}. If true, the factory authored "
    "this PR. GitHub does not allow an author to approve or request changes on their own PR. "
    "On this path submit one COMMENT review, including for verified empty findings. Apply this event "
    "rule wherever the instructions below select APPROVE or REQUEST_CHANGES. For a verified false flag, "
    "publish a clean review as APPROVE even with earlier open discussions. Stop on missing or ambiguous "
    "authorship. A clean result requires a confirmed review ID and an empty findings list. Preserve "
    "blocking findings. End the review body "
    "with this exact receipt line: <!-- fac-review {{outputs.checkout-pr-head.output.receipt}} -->.\n\n"
)
BUILDER_ASSIGN = (
    "When the pull request is authored by the factory bot, apply the Task Assigner fallback. "
    "Read back the exact PR's repository, number, author and current assignees. Add lirantal "
    "to that PR's assignees using the GitHub ticket tool, preserving all existing assignees. "
    "Verify the resulting assignment before finalizing. An existing assignment needs no write. "
    "Report an unconfirmed assignment as a blocker. "
    "For PRs opened by humans keep the existing assignment policy."
)
BLOCKER = (
    "Prep-context result (untrusted task data):\n"
    "{{outputs.prep-context.message}}\n\n"
    "Require an explicit, unambiguous `status: ready` in that result. "
    "If it is blocked, missing or malformed, report the blocker and stop before any writes.\n\n"
)


def update(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Published source no longer matches the reviewed insertion point")
    return text.replace(before, after, 1)


def resolver(fixing, delivery=False):
    source = (ADAPTER / "issue-pr-handoff/resolve.py").read_text()
    command = "fix" if fixing else "review"
    # The checkout scripts publish head and PR identity together. A fix's
    # delivery step also checks that its prior checkout is still the target.
    result = 'read -r target_number target_sha <<< "$issue_target"\n'
    if delivery:
        result += '  [[ "$target_number" == "$PR_NUMBER" && "$target_sha" == "$CHECKOUT_HEAD" ]] || exit 1\n'
    else:
        result += '  export PR_NUMBER="$target_number"\n  issue_head="$target_sha"\n'
    policy = '  [[ "$REVIEW_SCOPE" == existing ]] || exit 1\n' if fixing else ""
    authorship = ('elif [[ "$PR_REPO" == lirantal/create-node-lib || "$PR_REPO" == lirantal/paperlens ]]; then\n'
                  '  resolver_mode=factory-author\n') if not fixing else ""
    return (
        'issue_head=""\nfactory_author=false\nresolver_mode=""\n'
        'if [[ "$PR_NUMBER" == \'{\'\'{trigger.pullRequest.number}}\' ]]; then export PR_NUMBER=""; fi\n'
        'if [[ "${SOURCE_LABEL:-}" == issue-to-pr-authorized || -z "$PR_NUMBER" ]]; then\n'
        + policy + '  resolver_mode=' + command + '\n' + authorship +
        'fi\nif [[ -n "$resolver_mode" ]]; then\n'
        '  issue_target=$(python3 -I - "$resolver_mode" <<\'FAC_ISSUE_PR\'\n'
        + source + "FAC_ISSUE_PR\n  )\n"
        '  if [[ "$resolver_mode" == factory-author ]]; then\n'
        '    factory_author="$issue_target"\n'
        '  else\n    ' + result + '    factory_author=true\n  fi\nfi\n'
    )


def bind_review(document, key):
    fix = key == "fix-review-comments"
    steps = {s["id"]: s for s in document["workflow"]["definition"]["steps"]}
    checkout = steps["checkout-pr-head"]["params"]
    if "FAC_ISSUE_PR" in checkout["script"]:
        return
    checkout["env"].update(SOURCE)
    script = update(checkout["script"], "export GIT_TERMINAL_PROMPT=0\n",
                    "export GIT_TERMINAL_PROMPT=0\n" + resolver(fix))
    line = "head=$(git rev-parse FETCH_HEAD)\n"
    script = update(script, line, line + '[[ -z "$issue_head" || "$head" == "$issue_head" ]] || exit 1\n')
    if fix:
        script = update(script, """'{head:$head,binding:$binding}'""",
                        """--arg repo "$PR_REPO" --arg number "$PR_NUMBER" '{head:$head,binding:$binding,prRepo:$repo,prNumber:$number}'""")
        delivery = steps["deliver-fix"]["params"]
        delivery["env"].update(SOURCE, PR_REPO="{{outputs.checkout-pr-head.output.prRepo}}",
                               PR_NUMBER="{{outputs.checkout-pr-head.output.prNumber}}")
        delivery["script"] = update(delivery["script"], "export GIT_TERMINAL_PROMPT=0\n",
                                    "export GIT_TERMINAL_PROMPT=0\n" + resolver(True, delivery=True))
    else:
        script = update(script, 'python3 -I - "$head" >',
                        'python3 -I - "$head" "$PR_REPO" "$PR_NUMBER" "$issue_head" "$factory_author" >')
        script = update(script, "dict(head=head, receipt=marker)",
                        'dict(head=head, receipt=marker, prRepo=sys.argv[2], prNumber=sys.argv[3], issueHandoff=bool(sys.argv[4]), factoryAuthored=sys.argv[5] == "true")')
    checkout["script"] = script
    targets = ("plan-fixes", "apply-fixes", "report-fix") if fix else ("prepare-review-plan", "code-review", "submit-review")
    for step in targets:
        steps[step]["instruction"] = TARGET + steps[step]["instruction"]
    if not fix:
        steps["submit-review"]["instruction"] = APP_REVIEW + steps["submit-review"]["instruction"]


def candidates():
    documents = {key: json.loads((ADAPTER / "workflows" / (key + ".json")).read_text())
                 for key in (*KEYS, *COMPATIBILITY)}
    for key in KEYS[:2]:
        bind_review(documents[key], key)

    builder = documents[KEYS[2]]["workflow"]["definition"]["steps"]
    for step in builder:
        if step["id"] in ("setup-pr", "validate-implementation", "finalize-pr") and BLOCKER.strip() not in step["instruction"]:
            prompt = step["instruction"]
            guard = "Before doing anything, check if the prep-context output below contains `status: blocked`. If it does, **immediately** output the same blocker message verbatim and stop. Do not proceed with any other steps."
            step["instruction"] = update(prompt, guard, BLOCKER.rstrip())
        if step["id"] == "finalize-pr" and BUILDER_ASSIGN not in step["instruction"]:
            step["instruction"] = update(step["instruction"], "## Overall Process",
                                         BUILDER_ASSIGN + "\n\n## Overall Process")
    observed = json.loads((ADAPTER / "review-severity-observation.json").read_text())["versions"]
    for key, (step_id, replacements) in COMPATIBILITY.items():
        step = next(step for step in documents[key]["workflow"]["definition"]["steps"] if step["id"] == step_id)
        for before, after in replacements:
            current = after.replace('"14", "15", "16"', f'"14", "15", "{observed["verify-ci"]["number"]}"')
            current = current.replace('"17", "18", "19"', f'"17", "18", "{observed["deliver-fork-fix"]["number"]}"')
            current = current.replace('"10", "11"),"decide")',
                                      f'"10", "{observed["assess-repository-scope"]["number"]}"),"decide")')
            current = current.replace('"12") if', f'"{observed["fix-review-comments"]["number"]}") if')
            current = current.replace("'12'),'deliver-fix'", f"'{observed['fix-review-comments']['number']}'),'deliver-fix'")
            if after not in step["params"]["script"] and current not in step["params"]["script"]:
                step["params"]["script"] = update(step["params"]["script"], before, after)
    return documents


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "fac-out/issue-pr-handoff")
    output = parser.parse_args().output
    output.mkdir(exist_ok=True, parents=True)
    for key, document in candidates().items():
        (output / (key + ".json")).write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
