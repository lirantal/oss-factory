"""Convert a private Review capture to an owner-only metadata receipt. No network access."""
import argparse
import json
import os
from pathlib import Path
import sys

from compile_review import ROOT, inputs
from review import parse
from review_reader import receipt


def reduce_capture(source, destination):
    if any(ROOT in path.resolve().parents or path.is_symlink() for path in (source, destination)):
        raise ValueError("Use private paths outside the checkout")
    if not source.is_file() or source.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("Invalid capture file")
    result = receipt(parse(source.read_bytes()), inputs()[2])
    with open(destination, "x", encoding="utf-8", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
        json.dump(result, out, sort_keys=True)
        out.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        reduce_capture(args.source, args.destination)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, RecursionError, OverflowError):
        print("Receipt unavailable. Check private capture and output paths.", file=sys.stderr)
        sys.exit(2)
