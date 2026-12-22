"""Generate the optional candidate view from an in-memory plan, never from raw observations."""
from datetime import date
from html import escape
import re
from string import Template

from build import ROOT, TEMPLATES, build

CALLERS = {
    "issue-to-pr-implementation": ("Issue to PR", "journey"),
    "pr-to-ready": ("PR to Ready", "ready"),
    "pr-to-merge": ("PR to Merge", "merge"),
}


def page(artifact):
    plan = artifact["content"]
    revision = plan["source"]["revision"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid source revision")
    baseline = date.fromisoformat(plan["baselineDate"])
    rows = []
    for key, (name, view) in CALLERS.items():
        row = plan["resources"][key]
        count = row["baselineToDesired"]["count"]
        desired = "Matches baseline" if not count else "Instructions changed"
        observed = "Unknown"
        if row["observed"]:
            observed = "Matches baseline" if row["baseline"] == row["observedPayload"] else "Content differs"
            if row["observed"]["issues"]:
                observed += " · check version, draft or activation"
        dependencies = len(plan["impact"]["dependencies"][key])
        rows.append(f"""<tr><th scope="row"><a href="index.html?view={view}">{name} ↗</a></th>
          <td>{baseline}</td><td>{desired}</td><td>{observed}</td>
          <td><a href="index.html?view={view}&amp;mode=phases&amp;node=review">Review · {dependencies} jobs ↗</a></td></tr>""")
    message = "No differences in scope"
    if plan["blockers"]:
        message = "Requires review"
    elif plan["operations"]:
        message = "Proposed changes"
    pins = plan["impact"]["pinnedConsumers"]
    pin_note = ("This plan affects both version checks." if len(pins) == 2 else
                "Check the affected consumer." if pins else "No direct pin change proposed.")
    evidence = {"offline": "Offline comparison", "capture": "Captured observation",
                "operator-receipt": "Operator receipt · unverified",
                "historical": "Historical replay", "unknown": "Incomplete observation"}[plan["evidence"]]
    # Only fixed labels and typed scalar values enter the public preview.
    mode = {"compatibility": "Compatibility", "composed": "Composed"}[plan["mode"]]
    proposal = ""
    if plan.get("proposal") == "review-severity":
        mode = "Severity proposal"
        proposal = """<details open><summary>Proposed PR to Ready behavior</summary>
<p>Only actionable MAJOR or BLOCKER threads enter one scoped fix batch. MINOR and NIT remain
visible without spending a fix attempt. Required checks still apply on the exact reviewed head.</p>
<p>All four callers use the compiled review rubric. Only Ready changes its routing policy.
The role stays unchanged. Delegation, effective tools and trusted transfer of real thread IDs still need verification.</p></details>"""
    return Template((TEMPLATES / "review.html").read_text()).substitute(
        proposal=proposal, revision=revision[:12], rows="".join(rows), mode=mode, evidence=evidence,
        observed=escape(artifact["observedAt"] or "unknown"), created=escape(artifact["createdAt"]),
        message=message, blockers=len(plan["blockers"]), pin_note=pin_note)


def preview(artifact, folder):
    if folder.is_symlink():
        raise ValueError("Unsafe preview path")
    build(ROOT / "spec/factory.json", folder, review=page(artifact),
          severity=artifact["content"].get("proposal") == "review-severity")
