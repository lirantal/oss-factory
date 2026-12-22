"""Build or verify the offline project settings comparison. No provider or vault access."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from environment import build
from fac_binding_fixture import rehearsal
from fac_ownership import read
from fac_plan import digest
from fac_environment import LABELS, ROUTE


def summary(graph, plan, drill):
    lines = ["# Project bindings · offline comparison", "",
             f"Snapshot {plan['captured']} · {len(plan['paths'])} changed paths · shadow only",
             "", "Selected by intent · " + (", ".join(graph["selected"]) or "none"),
             "Workspace only in the saved evidence · " + ", ".join(graph["inventoryOnly"]),
             f"Scan scope · {graph['scanScope']['repository']} · {graph['scanScope']['baseBranch']} · "
             f"{sum(graph['scanEntries'].values())} restricted entries",
             "", "## Activation", ""]
    for section, flags in graph["activation"].items():
        lines.append(f"- {section} · {sum(flags.values())} of {len(flags)} enabled")
    lines += [f"- Change · {k} → {v}" for k, v in plan["activationChanges"].items()]
    lines += [f"- Active dependent · {k}" for k in graph["affectedByDeactivation"]]
    lines += ["", "## Routing parameters", "", "| Context | Intake route | Parent manages labels |",
              "|---|---|---|"]
    for key, row in graph["effectiveParameters"].items():
        values = [f"{row[k]['value']} ({row[k]['source']})" for k in (ROUTE, LABELS)]
        lines.append(f"| {key} | {values[0]} | {values[1]} |")
    lines += ["", "## Credential references", "", "| Binding | Workflows | Affected parents |", "|---|---|---:|"]
    for alias, row in graph["credentials"].items():
        lines.append(f"| {alias} | {', '.join(row['workflows'])} | {len(row['parents'])} |")
    for key, change in plan["credentialChanges"].items():
        for delta in ("added", "removed"):
            lines.extend(f"- {key} · {delta} · {k}" for k in change[delta])
    if drill:
        lines += ["", "## Synthetic rehearsal", "",
                  "Recovered a failed credential switch, verified the replacement and retired the old generation.",
                  f"Scanner revocation affected {len(drill['blockedAfterScannerRevocation'])} resources.",
                  f"Final state · {drill['finalState']} · {drill['repeatedEffects']} repeat effects"]
    else:
        lines += ["", "Synthetic baseline rehearsal skipped for changed settings."]
    lines += ["", "Unknown · " + ", ".join(plan["unknown"]), "",
              "This comparison uses saved metadata. It cannot activate resources or authorize deployment.", ""]
    return "\n".join(lines)


def report(root, check=False):
    candidate, graph, plan = build(root)
    policy = {p["key"]: p for p in read(root / "spec/factory.json")["credentials"]}
    scopes = {alias: policy[name] for alias, name in plan["credentialNames"].items()}
    drill = None if plan["paths"] else rehearsal(graph, scopes)
    plan["rehearsalDigest"] = digest(drill)
    files = {"candidate.json": encode(candidate), "graph.json": encode(graph), "rehearsal.json": encode(drill),
             "summary.md": summary(graph, plan, drill)}
    return local_report(root, "environment", plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        plan = report(ROOT, args.verify)
        print(f"{len(plan['paths'])} binding changes · see fac-out/environment/summary.md")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
