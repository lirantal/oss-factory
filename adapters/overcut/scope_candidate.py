"""Render the scope explanation policy and rebind the two dependent scripts offline."""
from fac_ownership import read
from review_severity_pins import FORK, SCOPE, VERIFY, qualify, rebind


def compose(root, index, versions, *, passage_ids=False):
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
    if passage_ids:
        bind_passages(steps[SCOPE], (adapter / "scripts/evidence_passages.py").read_text())
    return docs


def bind_passages(steps, source):
    from pr_delivery_candidate import replace

    by_id = {step["id"]: step for step in steps}
    snapshot, assessor, decision = (by_id[key] for key in ("snapshot", "assess", "decide"))
    for step in (snapshot, decision):
        params = step["params"]
        params["script"] = replace(params["script"], "\nbind()\n",
                                   "\n" + source.strip() + "\n\nPOLICY_DOC_LIMIT = 18000\n\nbind()\n")

    params = snapshot["params"]
    params["script"] = replace(params["script"], "documentation=doc[:18000]",
                               "passages=evidence_passages(doc, limit=POLICY_DOC_LIMIT)")
    params["script"] = replace(params["script"], "complete=len(doc)<=18000",
                               "complete=len(doc)<=POLICY_DOC_LIMIT")
    assessor["instruction"] = replace(
        assessor["instruction"],
        "evidence (exact 8 to 240 character quote from target documentation)",
        "passageId (copy the key of one supporting entry in cases[0].passages exactly, such as p3)",
    )
    assessor["instruction"] += (" Cite only a supplied passage ID. Explain the relationship in reason. "
                                "For an uncertain verdict cite the closest relevant passage.")

    params = decision["params"]
    del params["env"]["QUOTE"]
    params["env"]["PASSAGE_ID"] = "{{outputs.assess.passageId}}"
    body = replace(params["script"], "E['QUOTE'].strip()", "E.get('PASSAGE_ID','')")
    body = replace(body, "verdict,reason,evidence=", "verdict,reason,passage_id=")
    body = replace(body, "require(E['CASE']==E['REV'] and verdict in ('in_scope','out_of_scope','uncertain'),'Invalid decision')",
                   "require(E['CASE']==E['REV'],'Invalid scope case')\n"
                   "require(verdict in ('in_scope','out_of_scope','uncertain'),'Invalid scope verdict')")
    start, end = "# Begin scope evidence policy", "# End scope evidence policy"
    legacy = body[body.index(start):body.index(end) + len(end)]
    body = replace(body, legacy + "\nrequire(scope_evidence_matches(doc[:18000],evidence),'Missing target evidence')",
                   "passages=evidence_passages(doc, limit=POLICY_DOC_LIMIT)\n"
                   "require(passages,'Missing repository scope passages')\n"
                   "require(passage_id,'Missing scope passage ID')\n"
                   "require(passage_id in passages,'Unknown scope passage ID')\n"
                   "evidence=passages[passage_id]")
    params["script"] = replace(body, "reason=reason,evidence=evidence,proceed=False",
                               "reason=reason,evidence=evidence,passageId=passage_id,proceed=False")
