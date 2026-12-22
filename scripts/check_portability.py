"""Compare both standalone profiles on two targets and rehearse a clean local fork."""
import argparse
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
import sys

from compile_standalone import ROOT, build, encode, local_report
from fac_plan import digest
from plan_review import source
from portable_jobs import UnsupportedGate, contracts

sys.path.insert(0, str(ROOT / "adapters"))
from github_actions.adapter import KEYS, ROOT as ACTIONS, require
from github_actions.isolation import kit, rehearse
from github_actions.planning import plan as actions_plan


def inputs():
    paths = [*ACTIONS.glob("*.py"), ACTIONS / "KIT.md", ACTIONS / "baseline.json", *(ACTIONS / "snapshots").glob("*"),
             Path(__file__), ROOT / "scripts/portable_jobs.py"]
    return digest([source(), {str(p.relative_to(ROOT)): p.read_text() for p in paths}])


def summary(packet):
    lines = ["# Portability · two offline targets", "",
             "Overcut uses saved exports and the portable reference evaluator. GitHub Actions uses parsed YAML",
             "and local execution of its own generated Python steps. Neither target ran a hosted workflow.", "",
             "| Job | Shared cases | Overcut paths changed | Actions observation | Trace differences |",
             "|---|---:|---:|---|---:|"]
    for key, row in packet["jobs"].items():
        lines.append(f"| {key} | {row['cases']} | {len(row['overcutPaths'])} | {row['comparison']} | 0 |")
    jobs = packet["jobs"]
    lines += ["", "## What transferred", "",
              f"{len(jobs)} job definitions · {sum(r['entryRules'] for r in jobs.values())} entry rules · "
              f"{sum(r['assignments'] for r in jobs.values())} ordered workflow assignments",
              "The Actions adapter models one serial request per call. Worker outcomes are synthetic evidence.",
              "No model inference, label, closure, checkout or review submission occurs.", "",
              "## Compatibility gaps", ""]
    for key, message in packet["gaps"].items():
        lines.append(f"- `{key}` · {message}")
    if packet["issues"]:
        lines += ["", "## Reconciliation required", ""]
        for job, issues in packet["issues"].items():
            lines.extend(f"- {job} · {name} · {message}" for name, message in issues.items())
    else:
        lines += ["", "## Fork rehearsal", "",
                  "A fresh local clone reproduced both contracts and traces with no source adapter or account.",
                  "The disabled staging copy kept one verified workflow, completed the second and repeated with zero writes.",
                  "Extract `fac-standalone-kit.zip` and follow its README to reproduce the Actions check."]
    lines += ["", "All live guarantees remain unverified. No deployment or second writer is authorized.", ""]
    return "\n".join(lines)


def report(root=ROOT, check=False):
    binding = inputs()
    jobs, files, plans, gaps, issues = {}, {}, {}, {}, {}
    portable = contracts(root)
    for key in KEYS:
        candidate, first, vectors = build(root, key)
        require(digest(portable[key]) == digest(vectors), "Account-free projection changed a contract")
        native, second = actions_plan(portable[key])
        require(first["cases"] == second["cases"], "Target traces disagree")
        first["contractDigest"] = digest(vectors)
        plans[key] = second
        gaps.update(second["capabilityGaps"])
        if second["issues"]:
            issues[key] = second["issues"]
        jobs[key] = dict(contractDigest=digest(vectors), cases=len(vectors["cases"]), overcutPaths=first["paths"],
                         comparison=second["comparison"], resultsDigest=digest(second["cases"]),
                         entryRules=len(vectors["graph"]["entries"]), assignments=len(vectors["graph"]["workflows"]))
        files.update({key + ".actions.yml": native, key + ".actions.json": encode(second),
                      key + ".overcut.json": encode(first), key + ".overcut-candidate.json": encode(candidate),
                      key + ".contract.json": encode(vectors)})
    archive = None if issues else kit(root)
    fork = None if issues else rehearse(root, plans, archive)
    require(binding == inputs(), "Portability inputs changed during verification")
    packet = dict(formatVersion=1, mode="shadow", evidence="offline", deployable=False, binding=binding,
                  jobs=jobs, issues=issues, gaps=gaps, fork=fork,
                  kitSha256=sha256(archive).hexdigest() if archive else None)
    files["summary.md"] = summary(packet)
    report = local_report(root, "portability", packet, files, check)
    if archive is not None:
        output = root / "fac-out/portability/fac-standalone-kit.zip"
        require(not output.is_symlink(), "Unsafe archive path")
        if not check:
            with TemporaryDirectory(dir=output.parent) as temporary:
                staging = Path(temporary) / "kit.zip"
                staging.write_bytes(archive)
                staging.replace(output)
        require(output.read_bytes() == archive, "Changed reproduction kit")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without replacing saved files")
    try:
        proof = report(check=parser.parse_args().verify)
        print(f"{sum(j['cases'] for j in proof['jobs'].values())} shared traces · see fac-out/portability/summary.md")
        if proof["issues"]:
            sys.exit(2)
    except UnsupportedGate as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        sys.exit("Portability check failed. Check the job boundaries, source pins and local prerequisites.")
