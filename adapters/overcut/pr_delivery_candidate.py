"""Compile the optional-CI and default-branch release from verified exports."""
from fac_ownership import read
import re
from review_severity_pins import FORK, MERGE, READY, REPAIR, SCOPE, VERIFY, qualify, rebind

AUTHORIZE = "authorize-pr-to-merge"
FINAL = "verify-and-merge-pr-to-main"
COLLECT = "collect-intake-security"
VALIDATE = "validate-intake-security"
VERSIONED = (READY, MERGE, SCOPE, VERIFY, FORK, REPAIR, VALIDATE)
WORKFLOWS = (AUTHORIZE, COLLECT, VALIDATE, SCOPE, VERIFY, REPAIR, FORK, FINAL)
POLICY = {"baseBranch": "repository-default", "requireReportedChecks": False}


def replace(text, old, new):
    old_count, new_count = text.count(old), text.count(new)
    if new_count == 1 and old_count == new.count(old):
        return text
    if old_count == 1 and (new_count == 0 or new in old):
        return text.replace(old, new)
    raise ValueError("Missing or ambiguous release patch: " + old)


def compose(root, index, versions):
    adapter = root / "adapters/overcut"
    if read(root / "spec/pr-delivery.json") != POLICY:
        raise ValueError("Unsupported PR delivery policy")
    before = release_baseline(root, index)
    if set(versions) != set(VERSIONED) or any(type(versions[k]) is not int or versions[k] <= before[k] for k in versions):
        raise ValueError("Supply new versions for the coordinated release")
    workflows = {k: read(adapter / index["workflows"][k]["file"]) for k in WORKFLOWS}
    parents = {k: read(adapter / index["orchestrations"][k]["file"]) for k in (READY, MERGE)}
    steps = {k: {step["id"]: step["params"] for step in doc["workflow"]["definition"]["steps"]}
             for k, doc in workflows.items()}
    scripts = {k: next(iter(steps[k].values()))["script"] for k in (VERIFY, FORK)}
    ids = {k: row["sourceId"] for section in ("workflows", "orchestrations") for k, row in index[section].items()}
    pins = rebind(scripts, ids, before, before | versions)

    item = steps[AUTHORIZE]["authorize-and-label"]
    item["script"] = replace(item["script"], '.base.ref == "main"',
        '(.base.repo.default_branch | type == "string" and length > 0) and .base.ref == .base.repo.default_branch')
    item["script"] = replace(item["script"], "PR to Merge requires an open, non-draft PR with an eligible source branch.",
        "PR to Merge requires an open, non-draft PR into the repository default branch with an eligible source branch.")

    for workflow, step in ((SCOPE, "snapshot"), (SCOPE, "decide"), (COLLECT, "collect"), (VALIDATE, "inspect")):
        item = steps[workflow][step]
        item["script"] = replace(item["script"], "label!='pr-to-merge-authorized' or v['base']['ref']=='main'",
            "label!='pr-to-merge-authorized' or (isinstance(v['base']['repo']['default_branch'],str) and "
            "bool(v['base']['repo']['default_branch']) and v['base']['ref']==v['base']['repo']['default_branch'])")
    decision = steps[SCOPE]["decide"]
    decision["script"] = replace(decision["script"], "result=dict(head=current()[0].get('head',{}).get('sha'),",
        "result_item=current()[0]\nrequire(revision(result_item)==E['REV'],'Stale scope decision')\n"
        "result=dict(head=result_item.get('head',{}).get('sha'),")
    decision["script"] = replace(decision["script"], "if verdict=='in_scope':",
        "if kind=='pr':\n    result['base']=result_item['base']['ref']\nif verdict=='in_scope':")

    for key, item in ((VERIFY, steps[VERIFY]["verify"]), (REPAIR, steps[REPAIR]["ci-evidence"])):
        text = pins[VERIFY] if key == VERIFY else item["script"]
        text = replace(text, '    require(label != "pr-to-merge-authorized" or p["base"]["ref"] == "main")',
            '    if label == "pr-to-merge-authorized":\n'
            '        default = p["base"]["repo"]["default_branch"]\n'
            '        require(isinstance(default, str) and default and p["base"]["ref"] == default)')
        if key == VERIFY:
            text = replace(text, f"""    assessed=output(reader,risk,'{before[VALIDATE]}',"inspect")""",
                           f"""    assessed=output(reader,risk,'{versions[VALIDATE]}',"inspect")""")
            text = render_ci(text, adapter)
        item["script"] = text
    item = steps[REPAIR]["deliver-fix"]
    item["script"] = replace(item["script"], '.base.ref=="main"',
        '(.base.repo.default_branch|type=="string" and length>0) and .base.ref==.base.repo.default_branch')
    steps[FORK]["deliver"]["script"] = replace(pins[FORK], "label != 'pr-to-merge-authorized' or b['ref'] == 'main'",
        "label != 'pr-to-merge-authorized' or (isinstance(b['repo']['default_branch'],str) and "
        "bool(b['repo']['default_branch']) and b['ref'] == b['repo']['default_branch'])")

    item = steps[FINAL]["verify-and-merge"]
    item["script"] = final_merge(item["script"])
    for key, archive in parents.items():
        parent = archive["orchestration"]["definition"]
        parent["instructions"] = replace(parent["instructions"], "For status green, run Code Review directly.",
            "For status green, run Code Review directly. If noChecks is true, report that GitHub reported no checks for this head.")
        if key == MERGE:
            for field, anchors in {
                "goal": (("PR to main in scope", "PR into the repository default branch in scope"),),
                "instructions": (
                    ("PR targeting main.", "PR targeting the repository default branch."),
                    ("main branch policy", "default branch policy"),
                    ("merge commit into main.", "merge commit into the repository default branch."),
                ),
            }.items():
                for old, new in anchors:
                    parent[field] = replace(parent[field], old, new)
    return workflows, parents


def release_baseline(root, index):
    adapter = root / "adapters/overcut"
    versions = qualify(root, index)["versions"]
    verify, = read(adapter / index["workflows"][VERIFY]["file"])["workflow"]["definition"]["steps"]
    version, = re.findall(r"""^    assessed=output\(reader,risk,'(\d+)',"inspect"\)$""",
                          verify["params"]["script"], re.MULTILINE)
    return versions | {VALIDATE: int(version)}


def render_ci(text, adapter):
    if "def merge_intake(reader, steps, initial):" in text:
        return text
    start_marker, end_marker = "# Begin PR CI policy\n", "# End PR CI policy\n"
    start = text.index(start_marker) if start_marker in text else text.index("def gate():")
    if start_marker in text:
        end = text.index(end_marker, start) + len(end_marker)
    else:
        end = text.index('repo,number=os.environ["PR_REPO"]', start)
    block = start_marker + (adapter / "scripts/pr_ci.py").read_text().strip() + "\n" + end_marker
    text = text[:start] + block + "\n" + text[end:].lstrip("\n")
    text = replace(text, '    require(len({r["id"] for r in rows})==len(rows))',
        '    require(rows or not data["workflow_runs"])\n    require(len({r["id"] for r in rows})==len(rows))')
    text = replace(text, '    return label, head, assessed["base"]',
        '    return label, head, assessed["base"], decision["base"]')
    text = replace(text, '    label,sha,assessed_base=authorize(reader)', '    label,sha,assessed_base,authorized_branch=authorize(reader)')
    text = replace(text, 'legacy=True), None', 'legacy=True), None, None')
    text = replace(text, '    identity=target()\n    check_current_risk()',
        '    identity=target()\n    require(authorized_branch is None or identity[2]==authorized_branch)\n    check_current_risk()')
    text = replace(text, '    if decision["status"] == "green":\n        result=',
        '    if decision["status"] == "green":\n        check_current_risk()\n        result=')
    text = replace(text, '    return (p["id"],', '    global public_repo\n    public_repo = p["base"]["repo"].get("private") is False\n    return (p["id"],')
    text = replace(text, 'def github(path, post=False):', 'def github(path, post=False, authenticated=True):')
    text = replace(text, '    if token:\n        headers', '    if token and authenticated:\n        headers')
    text = replace(text, '        require(response.status == (201 if post else 200))',
        '''        if (response.status in (403, 404) and authenticated and not post and public_repo
                and re.fullmatch(r"/commits/[a-f0-9]{40}/(?:check-runs|status)\\?.*", path)):
            return github(path, authenticated=False)
        require(response.status == (201 if post else 200))''')
    return text


def final_merge(text):
    if "def merge_outcome(reader):" in text:
        return text
    edits = (
        ('Merged into main at $commit.', 'Merged into $target_branch at $commit.'),
        ('$repo/rules/branches/main', '$repo/rules/branches/$target_path'),
        ('$repo/branches/main/protection', '$repo/branches/$target_path/protection'),
        ("""jq -ce 'select(type == "array")') || return 1""", """jq -ce '
    select(type == "array" and all(.[]; (.type | type) == "string")) |
    select(all(.[] | select(.type == "required_status_checks");
      (.parameters.required_status_checks | type) == "array" and
      all(.parameters.required_status_checks[]; (.context | type == "string" and length > 0))))
  ') || return 1"""),
        ('elif (($runs | length) + ($statuses | length)) == 0 or\n'
         '         any($runs[]; .status != "completed") or any($statuses[]; .state != "success") then "pending"',
         'elif any($runs[]; .status != "completed") or any($statuses[]; .state != "success") then "pending"'),
        ('eligible() {', '''metadata=$(get "$repo") || finish blocked 'Repository settings could not be read.'
target_branch=$(jq -er --arg repo "$target_repo" '
  select((.full_name | ascii_downcase) == $repo) |
  .default_branch | select(type == "string" and length > 0)
' <<< "$metadata") || finish blocked 'The repository default branch could not be verified.'
git check-ref-format "refs/heads/$target_branch" || finish blocked 'Invalid repository default branch.'
target_path=$(jq -nr --arg branch "$target_branch" '$branch | @uri')
eligible() {'''),
        ('jq -e --arg sha "$head" --arg repo "$target_repo"',
         'jq -e --arg sha "$head" --arg repo "$target_repo" --arg branch "$target_branch"'),
        ('.base.ref == "main" and', '.base.ref == $branch and .base.repo.default_branch == $branch and'),
        ("PR into main in the triggering repository.", "PR into the default branch in the triggering repository."),
        ('\nmetadata=$(get "$repo")\npublic_repo=', '\npublic_repo='),
        ('verifiable main branch protection and rules', 'verifiable protection and rules for the target branch'),
        ("""payload=$(jq -c --arg sha "$head" '""", """# Recheck repository settings, requirements, and exact-head evidence at the write boundary.
latest_metadata=$(get "$repo") || finish blocked 'Repository settings could not be read again.'
jq -e --arg branch "$target_branch" --arg repo "$target_repo" '
  (.full_name | ascii_downcase) == $repo and .default_branch == $branch and .allow_merge_commit == true
' <<< "$latest_metadata" >/dev/null || finish stale 'The repository default branch or merge settings changed.'
required=$(requirements) || finish blocked 'Branch rules could not be verified again.'
[[ "$(check_state "$required")" == green ]] || finish waiting 'Current checks no longer permit merging.'
latest=$(get "$pull") || finish blocked 'The PR could not be read again.'
eligible "$latest" && jq -e --arg base "$base" '
  .base.sha == $base and .mergeable == true and .mergeable_state == "clean"
' <<< "$latest" >/dev/null && [[ "$(authorized_at "$latest" || true)" == "$authorized" ]] ||
  finish stale 'The PR head, target, mergeability, or authorization changed.'
approval && review_clear || finish blocked 'Approval or review evidence changed.'
pr=$latest

payload=$(jq -c --arg sha "$head" '"""),
        ("GitHub created the merge commit on main.", "GitHub created the merge commit on the repository default branch."),
        ('if ! INTAKE_EXPECTED_HEAD="$head" python3', 'if ! INTAKE_EXPECTED_HEAD="$head" INTAKE_EXPECTED_BASE="$base" INTAKE_EXPECTED_BRANCH="$target_branch" python3'),
        ('if (item["head"]["sha"] != os.environ["INTAKE_EXPECTED_HEAD"] or item["state"] != "open"',
         'if (item["head"]["sha"] != os.environ["INTAKE_EXPECTED_HEAD"] or item["state"] != "open"\n'
         '            or item["base"]["sha"] != os.environ["INTAKE_EXPECTED_BASE"]\n'
         '            or item["base"]["ref"] != os.environ["INTAKE_EXPECTED_BRANCH"]\n'
         '            or item["base"]["repo"]["default_branch"] != os.environ["INTAKE_EXPECTED_BRANCH"]'),
    )
    for old, new in edits:
        text = replace(text, old, new)
    return text
