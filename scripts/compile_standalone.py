"""Compile standalone review against the committed snapshot and export portable cases."""
import argparse
import sys

from compile_review import ROOT
from fac_ownership import read
from fac_plan import digest, package, timestamp, verify
from plan_review import save, source
from review_standalone import build, encode


def summary(plan):
    lines = ["# Standalone review · offline comparison", "",
             f"Snapshot {plan['baselineDate']} · {len(plan['paths'])} changed paths · "
             f"{len(plan['cases'])} reference cases · {len(plan['dependencies'])} dependency checks",
             "", " → ".join(plan["workflows"]), "",
             "Scope can label, comment and close an out-of-scope PR. Review ends after one worker.",
             "Only intake and scope have the named intake credential. Inherited access remains unverified.",
             "All generated fields are shadow. No deployment is authorized.", "",
             "## Proposed changes", ""]
    for path in plan["paths"]:
        limit = plan["limitChanges"].get(path.split("/")[-1])
        detail = f" · {limit['before']} → {limit['after']}" if limit else ""
        lines.append(f"- `{path}`{detail}")
    if not plan["paths"]:
        lines.append("No JSON changes to the saved parent.")
    lines += ["", "## Runtime guarantees still to prove", ""]
    lines.extend(f"- **{key}** · {detail}" for key, detail in plan["capabilityGaps"].items())
    return "\n".join(lines) + "\n"


def report(root, check=False):
    folder = root / "fac-out" / "standalone-review"
    if folder.parent.is_symlink() or folder.is_symlink():
        raise ValueError("Unsafe output directory")
    candidate, plan, vectors = build(root)
    plan.update(source=source(), contractDigest=digest(vectors))
    files = {"candidate.json": encode(candidate), "contract.json": encode(vectors), "summary.md": summary(plan)}
    if check:
        verify(read(folder / "plan.json"), plan, None, timestamp())
        for name, expected in files.items():
            path = folder / name
            if path.is_symlink() or path.read_bytes() != expected.encode():
                raise ValueError("Stale or altered " + name)
    else:
        folder.parent.mkdir(mode=0o700, exist_ok=True)
        for name, content in files.items():
            save(folder, name, content)
        save(folder, "plan.json", encode(package(plan, timestamp())))
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing")
    args = parser.parse_args()
    try:
        plan = report(ROOT, args.verify)
        print(summary(plan))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        sys.exit(str(exc))
