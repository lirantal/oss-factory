"""Compile or verify the isolated severity proposal. No publish or apply option."""
import argparse
import sys

from compile_standalone import ROOT, encode, local_report
from fac_ownership import read
from review_severity import build


def report(root, check=False):
    candidates, plan = build(root)
    files = {key + ".json": encode(value) for key, value in candidates.items()}
    summary = ["# Review severity · offline proposal", "",
               "No live evidence or deployment authority. Published snapshots remain unchanged.", "",
               "## Candidate differences", ""]
    for key, paths in plan["paths"].items():
        summary.append(f"- {key} · " + (", ".join(paths) or "unchanged"))
    summary += ["", "## Ready decision", "",
                "MINOR and NIT → report, consume zero attempts and check readiness evidence.",
                "Eligible MAJOR and BLOCKER → one scoped batch, then CI on any new head.",
                "Missing evidence or exhausted budget with high findings → hold.", "",
                "## Before rollout", "",
                "Skill · " + plan["policy"]["skill"]["revision"],
                "Fix scope · " + plan["parameter"]["key"] + " with explicit caller overrides",
                "Affected resources · " + ", ".join(plan["impact"]["affected"]),
                "Planner blockers · " + ", ".join(plan["blockers"]),
                "Unverified · " + ", ".join(plan["unverified"]), ""]
    files["summary.md"] = "\n".join(summary)
    return local_report(root, "review-severity", plan, files, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--preview", action="store_true", help="Build a separate, public-safe candidate guide")
    try:
        args = parser.parse_args()
        report(ROOT, args.verify)
        if args.preview:
            sys.path.insert(0, str(ROOT / "explorer"))
            from preview import preview
            folder = ROOT / "fac-out/review-severity"
            preview(read(folder / "plan.json"), folder / "explorer")
        print("Offline severity proposal verified. See fac-out/review-severity/summary.md")
    except (KeyError, TypeError, ValueError, OSError) as exc:
        sys.exit(str(exc))
