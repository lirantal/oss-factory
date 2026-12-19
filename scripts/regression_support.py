"""Shared workflow loader for local, credential-free regression suites."""

import json
from pathlib import Path


def workflow(name):
    exports = Path(__file__).resolve().parents[1] / "adapters/overcut/workflows"
    return json.loads((exports / (name + ".json")).read_text())["workflow"][
        "definition"
    ]["steps"]
