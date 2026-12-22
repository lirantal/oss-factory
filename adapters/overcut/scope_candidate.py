"""Render the scope explanation policy and rebind the two dependent scripts offline."""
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
    decision["script"] = body[:body.index(start)] + start + "\n" + policy + "\n" + body[body.index(end):]
    return docs
