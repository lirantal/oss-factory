"""Build the coordinated scope release as local Overcut drafts."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
sys.path.insert(0, str(ADAPTER))

from scope_candidate import FORK, SCOPE, VERIFY, compose


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope-version", type=int, required=True)
    parser.add_argument("--verify-version", type=int, required=True)
    parser.add_argument("--fork-version", type=int, required=True)
    args = parser.parse_args()
    index = json.loads((ADAPTER / "index.json").read_text())
    versions = {SCOPE: args.scope_version, VERIFY: args.verify_version, FORK: args.fork_version}
    drafts = compose(ROOT, index, versions)
    destination = ROOT / "fac-out/scope"
    destination.mkdir(parents=True, exist_ok=True)
    for key, draft in drafts.items():
        (destination / (key + ".json")).write_text(json.dumps(draft, indent=2) + "\n")
    print(f"Built {len(drafts)} workflow drafts in {destination.relative_to(ROOT)}")
