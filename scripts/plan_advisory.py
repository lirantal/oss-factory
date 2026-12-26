"""Print a shadow Overcut binding without connecting to a provider."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters/overcut"))
from custom_events import candidate
from fac_events import load

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("repo_id", type=int)
    args = parser.parse_args()
    if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*", args.repo, re.ASCII) or args.repo_id <= 0:
        parser.error("Expected OWNER/REPO and positive repository ID")
    print(json.dumps(candidate(load(), args.repo_id, args.repo), indent=2))
