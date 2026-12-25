"""Render scope policies and rebind the two dependent scripts offline."""
from fac_ownership import read
from review_severity_pins import FORK, SCOPE, VERIFY, qualify, rebind


def compose(root, index, versions):
    adapter = root / "adapters/overcut"
    before = qualify(root, index)["versions"]
    if set(versions) != {SCOPE, VERIFY, FORK}:
        raise ValueError("Expected the entire scope release")
    rows = read(adapter / "review-severity-observation.json")["versions"]
    docs = {key: read(adapter / index["workflows"][key]["file"]) for key in versions}
    steps = {key: doc["workflow"]["definition"]["steps"] for key, doc in docs.items()}
    scripts = {key: steps[key][0]["params"]["script"] for key in (VERIFY, FORK)}
    ids = {key: row["sourceId"] for key, row in rows.items()}
    for key, script in rebind(scripts, ids, before, before | versions).items():
        steps[key][0]["params"]["script"] = script

    decision, = [step["params"] for step in steps[SCOPE] if step["id"] == "decide"]
    body = decision["script"]
    policy = (root / "scripts/scope_explanation.py").read_text().strip()
    start, end = "# Begin scope explanation policy", "# End scope explanation policy"
    if start not in body:
        # Upgrade the original guard once, keeping every decision check in place.
        guard, = [line for line in body.splitlines() if line.startswith("require(12<=len(reason)")
                  and line.endswith(",'Unsafe explanation')")]
        body = body.replace(guard, start + "\n" + end + "\nreason=scope_explanation(verdict,reason)")
        body = body.replace("E['REASON'].strip()", "E.get('REASON','')")
    if body.count(start) != 1 or body.count(end) != 1 or body.index(start) >= body.index(end):
        raise ValueError("Ambiguous scope explanation policy")
    body = body[:body.index(start)] + start + "\n" + policy + "\n" + body[body.index(end):]
    if versions[SCOPE] != before[SCOPE]:
        body = render_evidence(root, body)
        snapshot, = [step["params"] for step in steps[SCOPE] if step["id"] == "snapshot"]
        snapshot["script"] = render_patch_budget(snapshot["script"])
    decision["script"] = body
    return docs


def render_evidence(root, body):
    policy = (root / "scripts/scope_evidence.py").read_text().strip()
    start, end = "# Begin scope evidence policy", "# End scope evidence policy"
    exact = "require(8<=len(evidence)<=240 and evidence in doc[:18000],'Missing target evidence')"
    verified = "require(scope_evidence_matches(doc[:18000],evidence),'Missing target evidence')"
    block = start + "\n" + policy + "\n" + end + "\n" + verified
    if body.count(exact) == 1 and start not in body and end not in body:
        return body.replace(exact, block)
    if (body.count(start) == body.count(end) == body.count(verified) == 1
            and body.index(start) < body.index(end)
            and end + "\n" + verified in body):
        return body[:body.index(start)] + block + body[body.index(verified) + len(verified):]
    raise ValueError("Missing or ambiguous scope evidence check")


def render_patch_budget(body):
    source = """    complete=complete and len(files)==v['changed_files'] and bool(files) and all(f.get('patch') and '@@' in f['patch'] for f in files) and len(json.dumps(patches))<=24000
    case.update(head=v['head']['sha'],changes=json.dumps(patches)[:24000])"""
    candidate = """    patch_budget=32000
    changes=json.dumps(patches)
    complete=complete and len(files)==v['changed_files'] and bool(files) and all(f.get('patch') and '@@' in f['patch'] for f in files) and len(changes)<=patch_budget
    case.update(head=v['head']['sha'],changes=changes[:patch_budget])"""
    if body.count(source) == 1 and candidate not in body:
        return body.replace(source, candidate)
    if source not in body and body.count(candidate) == 1:
        return body
    raise ValueError("Missing or ambiguous scope patch budget")
