#!/usr/bin/env python3
import sys, json
from pathlib import Path

base = Path(__file__).resolve().parent
fake = json.loads((base / "response").read_text())
path = sys.argv[-1].split("/repos/lirantal/paperlens/")[1]
calls = base / "calls"
if path.startswith("pulls/"):
    with calls.open("a") as f:
        f.write("P")
    if len(calls.read_text()) == fake["move"]:
        pr = fake[path]
        pr["head"]["sha"] = pr["merge_commit_sha"] = "f" * 40
if fake["fail"]:
    sys.exit(22)
print(json.dumps(fake[path]))
