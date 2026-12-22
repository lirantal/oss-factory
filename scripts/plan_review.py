"""Build or recheck a read-only Review plan. No network client or apply command."""
import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

from compile_review import ROOT, ADAPTER, inputs
from fac_plan import digest, instant, package, timestamp, verify
from review import MODES, parse
from review_plan import plan
from review_impact import dependency_changes, dependency_fingerprints
from review_reader import PARENTS, replay_pilot

CLEAN, DIFFERENCES, BLOCKED, ERROR = range(4)


def source():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    files = [*ROOT.joinpath("spec").glob("*.json"), *ADAPTER.glob("*.json"),
             *(ADAPTER / "scripts" / name for name in ("open-threads.py", "merge-outcome.sh", "ready-review.py", "fork-inspection.py")),
             *ADAPTER.glob("review*.py"), ADAPTER / "triage_workflow.py", ADAPTER / "workflow_shadow.py",
             ADAPTER / "role_inventory.py", ADAPTER / "environment.py", ADAPTER / "maintenance.py",
             *ADAPTER.glob("workflows/*.json"),
             *ADAPTER.glob("agents/*.json"), *ADAPTER.glob("orchestrations/*.json"),
             *(ROOT / "scripts" / name for name in (
                 "fac_plan.py", "fac_ownership.py", "fac_standalone.py", "compile_standalone.py",
                 "fac_severity.py", "fac_severity_prompts.py", "compile_review_severity.py",
                 "review_cycle_fixture.py", "rehearse_review_cycle.py",
                 "fac_workflow.py", "fac_review_worker.py", "compile_workflow.py", "fac_role.py",
                 "compile_role.py", "fac_environment.py", "fac_binding_fixture.py", "compile_environment.py",
                 "fac_github_tokens.py", "compile_github_tokens.py",
                 "fac_maintenance.py", "rehearse_maintenance.py", "fac_writer.py", "fac_simulation.py",
                 "review_phase.py", "overcut_projection.py", "compile_review.py", "plan_review.py"))]
    contents = {str(p.relative_to(ROOT)): p.read_text() for p in files}
    script = ADAPTER / "scripts/checkout-pr-head.sh"
    contents[str(script.relative_to(ROOT))] = script.read_bytes().decode("utf-8")
    return dict(revision=revision, inputs=digest(contents),
                python=platform.python_version(), planner=1)


def local_dependencies(args):
    current = dependency_fingerprints(args[0], args[2], args[1], ADAPTER)
    return dependency_changes(current, parse((ADAPTER / "review-dependencies.json").read_bytes()))


def summary(artifact):
    content = artifact["content"]
    lines = ["# FaC Review · read-only candidate", "",
             f"Source `{content['source']['revision']}` · {content['mode']} · {content['evidence']}",
             f"Baseline {content['baselineDate']} · Observed {artifact['observedAt'] or 'unknown'}",
             f"Created {artifact['createdAt']} · Expires {artifact['expiresAt']}", "",
             "| Parent | Review ownership | State | Proposed changes | Observed changes | Risks |",
             "|---|---|---|---|---|---|"]
    for key, row in content["resources"].items():
        proposed, actual = row["baselineToDesired"], row["baselineToObserved"]
        risk = sorted(set(proposed["risks"] + (actual["risks"] if actual else [])))
        lines.append(f"| {key} | {row['ownership']} | {row['classification']} | {proposed['count']} | "
                     f"{actual['count'] if actual else 'unknown'} | {', '.join(risk) or '—'} |")
    lines.extend(["", "## Review required", ""])
    if content["evidence"] in ("capture", "operator-receipt"):
        lines.extend(["The supplied file cannot prove who collected it or their permissions.", ""])
    lines.extend("- " + item for item in content["blockers"] or ["No blockers within this comparison scope."])
    flags = sorted({flag for group in content["dependencyChanges"].values() for flag in group})
    if flags:
        lines.append("- Check dependency changes for " + ", ".join(flags) + ".")
    lines.extend(["", "## Dependencies", ""])
    lines.extend(f"- {key} checks {', '.join(f'{k} v{v}' for k, v in pins.items())}."
                 for key, pins in content["impact"]["pins"].items())
    lines.extend(["", "External settings remain unknown. No publication or rollback is authorized.",
                  "", f"Report fingerprint `{artifact['fingerprint']}`", ""])
    return "\n".join(lines)


def save(folder, name, data):
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / name
    if folder.is_symlink() or path.is_symlink() or (path.exists() and path.stat().st_nlink != 1):
        raise ValueError("Unsafe output path")
    path.write_text(data, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    evidence = parser.add_mutually_exclusive_group()
    evidence.add_argument("--offline", action="store_true", help="Compare Git inputs only")
    evidence.add_argument("--observation", type=Path, help="Private reader capture outside Git")
    evidence.add_argument("--receipt", type=Path, help="Private metadata-only operator receipt outside Git")
    evidence.add_argument("--replay-pilot", type=Path, help="Historical zero-diff receipt only")
    parser.add_argument("--mode", choices=MODES, default="compatibility")
    parser.add_argument("--select", choices=PARENTS, action="append")
    parser.add_argument("--preview", action="store_true", help="Build a candidate Explorer in fac-out/explorer")
    parser.add_argument("--verify", type=Path, help="Rebuild against the same inputs without writing files")
    options = parser.parse_args(argv)
    now = timestamp()
    args = inputs()
    local_changes = local_dependencies(args)
    capture = None
    path = options.observation or options.receipt or options.replay_pilot

    def build_plan(observation):
        return plan(args, options.mode, options.select or PARENTS, observation,
                    historical=bool(options.replay_pilot and observation), offline=options.offline,
                    local_changes=local_changes)

    if path:
        try:
            if ROOT in path.resolve().parents:
                raise ValueError("Private capture required")
            if options.receipt and (not path.is_file() or path.stat().st_size > 64 * 1024):
                raise ValueError("Invalid receipt size")
            capture = parse(path.read_bytes())
            if options.replay_pilot:
                capture = replay_pilot(capture, args[2], args[-1])
            elif (not isinstance(capture, dict) or capture["formatVersion"] != (2 if options.receipt else 1)
                  or not 0 <= (now - instant(capture["observedAt"])).total_seconds() < 3600):
                raise ValueError("Observation outside freshness budget")
            content = build_plan(capture)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
            capture = None
            content = build_plan(None)
            content["blockers"].append("invalid-or-stale-observation")
    else:
        content = build_plan(None)
    content["source"] = source()
    content["creator"] = "local-reader" if capture else "offline-planner"
    if capture and options.receipt:
        content["creator"] = "operator-assisted"
    observed_at = capture["observedAt"] if capture else None
    if options.verify:
        try:
            verify(parse(options.verify.read_bytes()), content, observed_at, now)
        except (OSError, KeyError, ValueError, TypeError, AttributeError):
            print("Blocked. Plan expired, damaged or different from the current build.")
            return BLOCKED
        print("Verified the plan against current inputs.")
    else:
        artifact = package(content, now, observed_at)
        folder = ROOT / "fac-out"
        save(folder, "plan.json", json.dumps(artifact, indent=2, sort_keys=True) + "\n")
        save(folder, "summary.md", summary(artifact))
        if options.preview:
            sys.path.insert(0, str(ROOT / "explorer"))
            from preview import preview
            preview(artifact, folder / "explorer")
        print(summary(artifact))
    if content["blockers"]:
        return BLOCKED
    return DIFFERENCES if content["operations"] else CLEAN


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, TypeError, AttributeError, subprocess.CalledProcessError):
        print("Planning failed. Check the reviewed bindings, input formats and output paths.", file=sys.stderr)
        sys.exit(ERROR)
