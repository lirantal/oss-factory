"""Compile Automated Ticket Triage locally and check both of its callers."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from fac_workflow import WORKER
from triage_workflow import build


def summary(plan):
    lines = ["# Automated Ticket Triage · offline comparison", "",
             f"Snapshot {plan['baselineDate']} · {len(plan['paths'])} changed paths · "
             f"{len(plan['dependencies'])} dependency checks", "",
             "Identify repositories → shallow clone → Product Manager triage", "",
             "## Consumers", ""]
    for key, row in plan["callers"].items():
        owner = "parent" if row["parameter"] == "true" else "worker"
        lines.append(f"- `{key}` · routing labels controlled by {owner}")
    lines += ["", "## Proposed changes", ""]
    lines.extend(f"- `{path}`" for path in plan["paths"])
    if not plan["paths"]:
        lines.append("No JSON changes to the saved worker.")
    else:
        lines.append("Review both callers for " + ", ".join(plan["risks"]) + ".")
    lines += ["", "No direct worker trigger or attached credential. The agent can change labels.",
              "Inherited access, actual repository selection and label behavior remain unverified.",
              "All generated fields are shadow. No deployment is authorized.", ""]
    return "\n".join(lines)


def report(root, check=False):
    candidate, plan, graph = build(root)
    files = {"candidate.json": encode(candidate), "graph.json": encode(graph), "summary.md": summary(plan)}
    return local_report(root, WORKER, plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        print(summary(report(ROOT, args.verify)))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
