"""Compile the triage and review workflows against their saved snapshots."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from fac_workflow import REVIEW, WORKER
from review_worker import build as build_review
from triage_workflow import build


def summary(plan, graph):
    review = plan["workflow"] == REVIEW
    title = "Code Review" if review else "Automated Ticket Triage"
    lines = [f"# {title} · offline comparison", "",
             f"Snapshot {plan['baselineDate']} · {len(plan['paths'])} changed paths · "
             f"{len(plan['dependencies'])} dependency checks", "",
             " → ".join(step["key"] for step in graph["steps"]), "",
             "## Consumers", ""]
    for key, row in plan["callers"].items():
        if review:
            policy = graph["policies"][key]
            lines.append(f"- `{key}` · {policy['entry']} → {policy.get('clean', policy.get('completion'))}")
        else:
            owner = "parent" if row["parameter"] == "true" else "worker"
            lines.append(f"- `{key}` · routing labels controlled by {owner}")
    lines += ["", "## Proposed changes", ""]
    lines.extend(f"- `{path}`" for path in plan["paths"])
    if not plan["paths"]:
        lines.append("No JSON changes to the saved worker.")
    else:
        lines.append(f"Review all {len(plan['affected'])} callers for " + ", ".join(plan["risks"]) + ".")
    lines += ["", "No direct worker trigger or attached credential. Inherited access remains unverified."]
    if review:
        lines += ["The checkout records the fetched head. Comparison with the caller and freshness at posting",
                  "depend on agent guidance. No live comments or submissions were tested."]
    else:
        lines.append("The agent can change labels. Actual repository selection and label behavior remain unverified.")
    lines += ["All generated fields are shadow. No deployment is authorized.", ""]
    return "\n".join(lines)


def report(root, check=False, key=WORKER):
    candidate, plan, graph = {WORKER: build, REVIEW: build_review}[key](root)
    files = {"candidate.json": encode(candidate), "graph.json": encode(graph), "summary.md": summary(plan, graph)}
    return local_report(root, key, plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        for key in (WORKER, REVIEW):
            plan = report(ROOT, args.verify, key)
            print(f"{key} · {len(plan['paths'])} changed paths · {len(plan['callers'])} callers · "
                  f"see fac-out/{key}/summary.md")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
