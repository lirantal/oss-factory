"""Validate the portable Merge outcome format and render its runbook table."""

import argparse
from pathlib import Path
import re

from fac_ownership import read

ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path("spec/pr-merge-outcomes.json")
RUNBOOK = Path("docs/ORCHESTRATIONS.md")
BEGIN = "<!-- BEGIN PR to Merge outcomes -->"
END = "<!-- END PR to Merge outcomes -->"

DISPOSITIONS = {
    "stop": "Stop",
    "maintainer": "Maintainer action",
    "fresh-request": "Fresh request",
    "retry": "Bounded retry",
    "continue": "Continue under the current request",
    "complete": "Complete",
}


def load(root, spec):
    catalog = read(root / CATALOG)
    if (set(catalog) != {"formatVersion", "orchestration", "outcomes"}
            or type(catalog["formatVersion"]) is not int or catalog["formatVersion"] != 1
            or catalog["orchestration"] != "pr-to-merge"):
        raise ValueError("Invalid PR to Merge outcome catalog")
    outcomes = catalog["outcomes"]
    if not isinstance(outcomes, list) or not outcomes:
        raise ValueError("Expected PR to Merge outcomes")
    merge = spec["orchestrations"]["pr-to-merge"]
    allowed = set(merge["workflows"]) | {"authorize-pr-to-merge"}
    seen = set()
    for row in outcomes:
        if not isinstance(row, dict) or set(row) != {"id", "label", "workflows", "disposition", "evidence", "next"}:
            raise ValueError("Invalid PR to Merge outcome row")
        key = row["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", key) or key in seen:
            raise ValueError("Invalid or duplicate PR to Merge outcome ID")
        seen.add(key)
        workers = row["workflows"]
        if (not isinstance(workers, list) or not workers
                or not all(isinstance(w, str) and w in allowed and w in spec["workflows"] for w in workers)
                or len(workers) != len(set(workers))):
            raise ValueError(f"{key}: invalid Merge workflow reference")
        if not isinstance(row["disposition"], str) or row["disposition"] not in DISPOSITIONS:
            raise ValueError(f"{key}: unknown Merge disposition")
        for field in ("label", "evidence", "next"):
            value = row[field]
            if not isinstance(value, str) or not value.strip() or any(c in value for c in "\n\r|"):
                raise ValueError(f"{key}: invalid {field}")
    return outcomes


def render(outcomes):
    lines = [
        "| Outcome | Evidence | Disposition and next step |",
        "| --- | --- | --- |",
    ]
    for row in outcomes:
        lines.append(f"| {row['label']} | {row['evidence']} | **{DISPOSITIONS[row['disposition']]}** · {row['next']} |")
    return "\n".join(lines)


def runbook(root, outcomes, *, write=False):
    path = root / RUNBOOK
    text = path.read_text(encoding="utf-8")
    before, begin, tail = text.partition(BEGIN)
    current, end, after = tail.partition(END)
    if not begin or not end or END in before or BEGIN in tail or END in after:
        raise ValueError("Expected one Merge outcomes table in the runbook")
    table = "\n\n" + render(outcomes) + "\n\n"
    if write:
        path.write_text(before + begin + table + end + after, encoding="utf-8")
    elif current != table:
        raise ValueError("Merge outcomes table drift. Run python3 scripts/pr_merge_outcomes.py --write")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the generated runbook table")
    args = parser.parse_args()
    runbook(ROOT, load(ROOT, read(ROOT / "spec/factory.json")), write=args.write)
