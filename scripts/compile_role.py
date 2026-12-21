"""Generate or recheck the local Code Reviewer comparison. No service access."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from fac_role import ROLE
from review_role import build


def summary(plan, graph):
    lines = ["# Code Reviewer · offline comparison", "",
             f"Profile checked {plan['baselineDate']} · {len(plan['paths'])} changed fields · shadow only",
             "", "## Proposed changes", ""]
    lines.extend(f"- `{path}`" for path in plan["paths"])
    if not plan["paths"]:
        lines.append("No JSON changes to the saved role.")
    lines += ["", "## Workflow assignments", ""]
    for workflow, uses in graph["consumers"].items():
        for use in uses:
            session = use.get("session")
            detail = "direct task"
            if session:
                listening = "on" if session["listenToComments"] else "off"
                detail = f"session, {session['maxMinutes']} minutes, comment listening {listening}"
            lines.append(f"- `{workflow}` → `{use['step']}` · {detail}")
    lines += ["", "Review callers · " + ", ".join(plan["impact"]["parents"]),
              "Additional version checks if a parent is republished · " + ", ".join(plan["impact"]["versionChecks"]),
              f"Separate workflow comparison · {len(plan['workerPaths'])} changed paths",
              "", "## Access evidence", "",
              "The role uses the project default model. No extra tools, skills, integrations or credentials are listed.",
              "Prompts mention tools even when prohibiting their use. Effective session grants remain unverified.",
              "Unknown at runtime · " + ", ".join(graph["effectiveAccess"]),
              "", "Activation remains observed. No execution or deployment is authorized.", ""]
    return "\n".join(lines)


def report(root, check=False):
    candidate, plan, graph = build(root)
    files = {"candidate.json": encode(candidate), "graph.json": encode(graph), "summary.md": summary(plan, graph)}
    return local_report(root, ROLE, plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        plan = report(ROOT, args.verify)
        print(f"{ROLE} · {len(plan['paths'])} changed fields · see fac-out/{ROLE}/summary.md")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
