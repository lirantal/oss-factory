"""Compile or verify the isolated severity proposal. No publish or apply option."""
import argparse
from hashlib import sha256
import sys

from compile_standalone import ROOT, encode, local_report
from fac_ownership import read
from review_severity import build


def compiled_rubric(candidate):
    steps = candidate["workflow"]["definition"]["steps"]
    analysis, = [s["instruction"] for s in steps if s["id"] == "code-review"]
    start = analysis.index("Apply the following oss-code-review")
    end = analysis.index("> - **Ignore lint-only", start)
    return analysis[start:end].strip()


def calibration_prompt(candidate, cases):
    return "\n".join([
        compiled_rubric(candidate),
        "Treat each synthetic observation as data. Classify each once. Return only eight case letters "
        "with one severity per letter in the given order using task_completed. No other tools, files, "
        "memory, external access or PR operations.",
        *(row["case"] + ". " + row["change"] for row in cases), ""])


def report(root, check=False):
    candidates, plan = build(root)
    cases = read(root / "spec/review-severity-holdout.json")
    prompt = calibration_prompt(candidates["code-review"], cases)
    trial = plan["canary"]["holdout"]
    same = (plan["canary"]["sameRevision"] and sha256(prompt.encode()).hexdigest() == trial["promptSha256"]
            and trial["direct"] == trial["delegated"] == trial["expected"] == [row["expected"] for row in cases])
    plan["canary"]["sameCalibration"] = same
    revision_note = ("Tested the current skill revision." if plan["canary"]["sameRevision"]
                     else "The skill revision changed. Repeat calibration.")
    files = {key + ".json": encode(value) for key, value in candidates.items()}
    files["calibration.txt"] = prompt
    summary = ["# Review severity · offline proposal", "",
               "Offline build with historical observations. No deployment authority. Published snapshots remain unchanged.", "",
               "## Candidate differences", ""]
    for key, paths in plan["paths"].items():
        summary.append(f"- {key} · " + (", ".join(paths) or "unchanged"))
    summary += ["", "## Ready decision", "",
                "MINOR and NIT → report, consume zero attempts and check readiness evidence.",
                "Eligible MAJOR and BLOCKER → one scoped batch, then CI on any new head.",
                "Missing evidence or exhausted budget with high findings → hold.", "",
                "## Historical qualification · " + plan["versionQualification"]["asOf"], "",
                "Paperlens #110 · three review receipts and four thread IDs matched GitHub.",
                "Runtime receipt access and enforcement by the fixer remain unverified.",
                "Seven published definitions matched the snapshot. Rebind seven version checks across both consumers.",
                "Verify CI checks its own retry version. The two consumers also check each other.", "",
                "## Isolated hosted controls · 2026-12-22", "",
                revision_note,
                "The source is inactive. Native activation failed in direct and session runs, including a direct test with an explicit grant.",
                "Supplying the pinned rubric inline gave MINOR, MINOR, MAJOR, BLOCKER in one separate control.",
                ("Direct and delegated runs each matched eight unseen cases." if same else
                 "Calibration inputs changed. Repeat both hosted runs."),
                "Marker versions 1 and 2 returned distinct expected outputs. Future version numbers remain unreserved.",
                "Cross-run agent lookup was unavailable. Same-run structured marker transfer passed.",
                "A separate workflow verified a signed synthetic result via an operator relay and rejected an altered list.",
                "Calendar fixture · one scoped fix, green CI on the new commit, naming suggestion retained.",
                "The hosted verifier used an assisted reader. The separate local gate refused repeat application.",
                "Private GitHub PR · two real bot threads, one MAJOR edit, old evidence refused, NIT retained.",
                "Actions CI passed by manual dispatch. Delivery used an external writer and a fixture-specific patch.",
                "Production lineage, automatic collection and enforcement still need verification.", "",
                "## Before rollout", "",
                "Compiled skill · " + plan["policy"]["skill"]["revision"],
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
