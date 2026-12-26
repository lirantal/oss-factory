"""Compile every saved role and agent assignment against the offline inventory."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from fac_role import ROLE
from overcut_projection import ordered_steps
from review_role import build, build_all


def summary(plan, graph):
    lines = [f"# {plan['role']} · offline comparison", "",
             f"Profile checked {plan['baselineDate']} · {len(plan['paths'])} changed fields · shadow only",
             "", "## Proposed changes", ""]
    lines.extend(f"- `{path}`" for path in plan["paths"])
    if not plan["paths"]:
        lines.append("No JSON changes to the saved role.")
    for action in ("added", "removed"):
        lines.extend(f"- Tool {action} · `{r['key']}` ({r['capability']})" for r in plan["toolChanges"][action])
    lines += ["", "## Workflow assignments", ""]
    for workflow, uses in graph["consumers"].items():
        for use in uses:
            session = use.get("session")
            detail = "direct task"
            if session:
                listening = "on" if session["listenToComments"] else "off"
                detail = f"session, {session['maxMinutes']} minutes, comment listening {listening}"
            lines.append(f"- `{workflow}` → `{use['step']}` · {detail}")
    if not graph["consumers"]:
        lines.append("Unused profile. No workflow assignment.")
    lines += ["", "Calling orchestrations · " + (", ".join(plan["impact"]["parents"]) or "none"),
              "Conditional version checks · " + (", ".join(plan["impact"]["versionChecks"]) or "none"),
              f"Separate workflow comparison · {len(plan['workerPaths'])} changed paths",
              "", "## Access evidence", "",
              f"Configured model · {graph['role']['model']}. Explicit role attachments", "",
              *[f"- {k.title()} · {len(v)}" for k, v in graph["role"]["explicit"].items()], "",
              "Workflow credential references are separate. Their availability to agents is unknown.",
              "Prompts can mention prohibited tools. Effective session grants remain unverified.",
              "Unknown at runtime · " + ", ".join(graph["effectiveAccess"])]
    if plan["skill"]:
        lines.append("Skill revision matches the recorded import and workflow references. Content and execution unverified.")
    lines += ["", "Activation remains observed. No execution or deployment is authorized.", ""]
    return "\n".join(lines)


def role_report(root, result, check):
    candidate, plan, graph = result
    files = {"candidate.json": encode(candidate), "graph.json": encode(graph), "summary.md": summary(plan, graph)}
    return local_report(root, graph["key"], plan, files, check)


def report(root, check=False, key=ROLE):
    return role_report(root, build(root, key), check)


def inventory(root, check=False):
    results, workers, settings = build_all(root)
    profiles = {}
    lines = ["# Agent inventory · offline comparison", "",
             "| Profile | Workflows | Callers | Tools | Skills | Changed fields |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, result in results.items():
        plan = role_report(root, result, check)
        graph = result[2]
        explicit = graph["role"]["explicit"]
        profiles[key] = dict(fingerprint=plan["candidateSha256"], paths=plan["paths"], impact=plan["impact"],
                             model=graph["role"]["model"], toolChanges=plan["toolChanges"], risks=plan["risks"])
        lines.append(f"| {key} | {len(graph['consumers'])} | {len(graph['callers'])} | "
                     f"{len(explicit['tools'])} | {len(explicit['skills'])} | {len(plan['paths'])} |")
    actions = [s["action"] for doc in workers.values() for s in ordered_steps(doc["workflow"]["definition"])]
    counts = dict(profiles=len(profiles), unused=sum(not p["impact"]["workflows"] for p in profiles.values()),
                  workflows=len(workers), tasks=actions.count("agent.run"), sessions=actions.count("agent.session"))
    lines += ["", f"{counts['workflows']} workflows · {counts['tasks']} direct tasks · {counts['sessions']} sessions",
              "", "## Workflow differences", ""]
    changed = [k for k, v in settings.items() if v["paths"]]
    lines.extend(f"- {key} · {len(settings[key]['paths'])} paths" for key in changed)
    if not changed:
        lines.append("All candidate workflows match their saved definitions.")
    lines += ["", "The model aliases, declared grants and skill revision are recorded.",
              "Actual model version, inherited access and skill content remain unverified.",
              "All comparisons are local. No activation or publication is authorized.", ""]
    models = {}
    for alias in sorted({p["model"] for p in profiles.values()}):
        roles = sorted(k for k, p in profiles.items() if p["model"] == alias)
        workflows = sorted({w for k in roles for w in profiles[k]["impact"]["workflows"]})
        callers = sorted({c for w in workflows for c in settings[w]["callers"]})
        models[alias] = dict(binding=results[roles[0]][1]["model"], versionVerified=False, roles=roles,
                             workflows=workflows, callers=callers)
        lines.append(f"Model `{alias}` · {len(roles)} profiles · {len(workflows)} workflows · {len(callers)} callers")
    plan = dict(formatVersion=1, mode="shadow", evidence="offline", deployable=False,
                counts=counts, roles=profiles, workflows=settings,
                models=models,
                skills={p["skill"]["key"]: p["skill"] for _, p, _ in results.values() if p["skill"]},
                callers=sorted({parent for w in settings.values() for parent in w["callers"]}),
                changedRoles=sorted(key for key, p in profiles.items() if p["paths"]),
                changedWorkflows=sorted(changed))
    files = {f"workflow-{key}.json": encode(doc) for key, doc in workers.items()}
    files["summary.md"] = "\n".join(lines)
    return local_report(root, "roles", plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        counts = inventory(ROOT, args.verify)["counts"]
        print(f"{counts['profiles']} roles · {counts['tasks']} tasks · {counts['sessions']} sessions · "
              "see fac-out/roles/summary.md")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
