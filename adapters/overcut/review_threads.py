"""Compile the isolated CI inventory and final merge outcome from bounded sources."""


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected review script boundary")
    return text.replace(old, new)


def inventory(script, source):
    if "def open_threads(" in script:
        start = script.index('"""Read-only supplement')
        script = script[:start] + script[script.index("def pr():", start):]
    else:
        script = replace_once(script, "    decision=gate()",
                              '    decision=gate()\n    if decision["status"] == "green":\n'
                              '        result=dict(status="blocked",head=sha,reason="Incomplete review thread inventory")\n'
                              '        decision["openReviewThreads"]=open_threads(read_threads,repo,number,sha)')
    return replace_once(script, "def pr():", source + "\ndef pr():")


def reporting(script, source):
    if "report_outcome()" in script:
        script = script[:script.index("# Post only after")] + script[script.index("finish() {"):]
    else:
        script = replace_once(script, '  exit 0\n}', '''  report_outcome "$1" "$2" "${3:-}" || printf '%s\\n' 'Outcome comment unconfirmed. Check GitHub before retrying.' >&2
  exit 0
}''')
        script = replace_once(script, "# This is the only write.", "# This is the only merge write.")
        script = replace_once(script, '  review_clear || finish blocked \'An active review thread or review block remains, or review evidence is unavailable.\'',
                              '''  review_reason='Review evidence unavailable. Recheck GitHub reviews.'
  review_clear || finish blocked "$review_reason"''')
        script = replace_once(script, """    jq -e '.reviewDecision != "CHANGES_REQUESTED" and .reviewDecision != "REVIEW_REQUIRED" and
      all(.reviewThreads.nodes[]; .isResolved == true or .isOutdated == true)' <<< "$graph" >/dev/null || return 1""",
                              """    jq -e 'all(.reviewThreads.nodes[]; (.isResolved|type) == "boolean" and (.isOutdated|type) == "boolean")' <<< "$graph" >/dev/null || return 1
    if ! jq -e 'all(.reviewThreads.nodes[]; .isResolved or .isOutdated)' <<< "$graph" >/dev/null; then
      review_reason='An unresolved current review thread remains. Address the discussion before retrying.'
      return 1
    fi
    if ! jq -e '.reviewDecision != "CHANGES_REQUESTED" and .reviewDecision != "REVIEW_REQUIRED"' <<< "$graph" >/dev/null; then
      review_reason='GitHub requires further review. Obtain the required approval.'
      return 1
    fi""")
    return replace_once(script, "finish() {", source + "\nfinish() {")


def inspection_guard(adapter):
    """Assemble the unpublished checkout and delivery guard for an offline rehearsal."""
    script = (adapter / "scripts/ready-review.py").read_text()
    extension = (adapter / "scripts/fork-inspection.py").read_text()
    helpers, marker, main = extension.partition("def main():")
    if not marker or "def main():" in main:
        raise ValueError("Unexpected inspection guard entrypoint")
    script = replace_once(script, "from hashlib import sha256", "from hashlib import sha256\nfrom functools import lru_cache")
    script = replace_once(script, "def scope(repo, number, head, instance, run, get=github):",
                          helpers + "def scope(repo, number, head, instance, run, get=github, inspection=False):")
    script = replace_once(script, "require(allowed and review[\"state\"] == event)",
                          'require((allowed or (inspection and event == "APPROVED")) and review["state"] == event)')
    prefix, marker, _ = script.partition("def main():")
    if not marker:
        raise ValueError("Unexpected inspection guard entrypoint")
    return prefix + marker + main


def compose(root, versions, *, fork_inspection=False):
    from compile_review import inputs
    from fac_ownership import read
    from review import render
    from review_fix import compile_fixer
    from review_severity_pins import READY, MERGE, FIX, VERIFY, FORK, qualify, rebind

    args = inputs(root=root)
    index = args[2]
    adapter = root / "adapters/overcut"
    verifier = "verify-and-merge-pr-to-main"
    if set(versions) != {READY, MERGE, VERIFY, FORK, FIX}:
        raise ValueError("Expected the complete set of affected pins")
    before = qualify(root, index)["versions"]
    parents, _ = render(*args)
    docs = {k: parents[k] for k in (READY, MERGE)}
    for k in (FIX, VERIFY, FORK, verifier):
        docs[k] = read(adapter / index["workflows"][k]["file"])
    params = {k: docs[k]["workflow"]["definition"]["steps"][0]["params"] for k in (VERIFY, FORK, verifier)}
    ids = {k: row["sourceId"] for k, row in read(adapter / "review-severity-observation.json")["versions"].items()}
    scripts = {k: params[k]["script"] for k in (VERIFY, FORK)}
    for k, script in rebind(scripts, ids, before, before | versions).items():
        params[k]["script"] = script
    for k, compile_script, name in ((VERIFY, inventory, "open-threads.py"), (verifier, reporting, "merge-outcome.sh")):
        source = (adapter / "scripts" / name).read_text()
        if "{{" in source or "\nPY\n" in source:
            raise ValueError("Unexpected script interpolation")
        params[k]["script"] = compile_script(params[k]["script"], source)
    guard = inspection_guard(adapter) if fork_inspection else (adapter / "scripts/ready-review.py").read_text()
    docs[FIX] = compile_fixer(docs[FIX], guard, fork_inspection=fork_inspection)
    return docs
