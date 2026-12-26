"""Shared workflow loader for local, credential-free regression suites."""

import json
from pathlib import Path


def workflow(name):
    exports = Path(__file__).resolve().parents[1] / "adapters/overcut/workflows"
    return json.loads((exports / (name + ".json")).read_text())["workflow"][
        "definition"
    ]["steps"]

def reviewed_workflow_version(name):
    path = Path(__file__).resolve().parents[1] / "adapters/overcut/review-severity-observation.json"
    return str(json.loads(path.read_text())["versions"][name]["number"])
