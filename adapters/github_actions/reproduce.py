"""Run without the source account, its adapter, a remote or credentials."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "adapters")]

from fac_plan import digest
from github_actions.planning import plan
from portable_jobs import contracts


def reproduce(root):
    jobs = {}
    for key, vectors in contracts(root).items():
        _, evidence = plan(vectors)
        if evidence["issues"] or evidence["comparison"] != "unchanged":
            raise ValueError("Unreviewed workflow drift in isolated template")
        jobs[key] = dict(contract=digest(vectors), workflow=evidence["desired"]["sha256"],
                         cases=len(evidence["cases"]), results=digest(evidence["cases"]))
    return dict(jobs=jobs, deployable=False, bound=False)


if __name__ == "__main__":
    print(json.dumps(reproduce(ROOT), sort_keys=True))
