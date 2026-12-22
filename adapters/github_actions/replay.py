"""Execute trusted candidate steps under a narrow local model of the Actions job."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .adapter import compact, require, workflow

RESULTS = {
    "entry": {"continue", "skip"},
    "intake": {"continue", "denied"},
    "scope": {"continue", "closed", "scope-blocked"},
    "worker": {"reviewed", "review-blocked", "triaged", "triage-blocked"},
}


def exercise(key, graph, candidate, inputs):
    """Require exact trusted programs before launching a subprocess. Never run an observation."""
    require(compact(candidate) == compact(workflow(key, graph)), "Candidate did not pass code review")
    results = {}
    with TemporaryDirectory() as folder:
        output = Path(folder) / "output"
        for name, case in inputs.items():
            visited, outcomes = [], {}
            for step in candidate["jobs"]["check"]["steps"]:
                stage = step["id"]
                if "if" in step:
                    predecessor = step["if"].split(".")[1]
                    if outcomes.get(predecessor) != "continue":
                        continue
                    visited.append(step["name"])
                output.write_text("")
                env = dict(FAC_CASE=compact(case), GITHUB_OUTPUT=os.fspath(output), **step["env"])
                process = subprocess.run([sys.executable, "-I", "-S", "-"], input=step["run"], env=env,
                                         cwd=folder, text=True, capture_output=True, timeout=5)
                require(process.returncode == 0 and not process.stdout and not process.stderr,
                        "Synthetic step failed or emitted unexpected output")
                line = output.read_text()
                require(line in {"result=" + value + "\n" for value in RESULTS[stage]}, "Invalid step output")
                outcomes[stage] = line.strip().split("=")[1]
            outcome = list(outcomes.values())[-1]
            require(outcome != "continue", "No terminal result")
            results[name] = dict(outcome=outcome, visited=visited)
    return results
