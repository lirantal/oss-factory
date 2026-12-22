"""Build the three local Review candidates from reviewed files only."""
import argparse
import json
import sys
from pathlib import Path

from review_phase import resolve

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
sys.path.insert(0, str(ADAPTER))
from review import MODES, PATH, parse, render
from review_ownership import load as load_ownership


def inputs(*, model=None, root=None):
    adapter = ADAPTER if root is None else root / "adapters/overcut"
    root = ROOT if root is None else root
    spec, phases, index, register = [parse(p.read_bytes()) for p in (
        root / "spec/factory.json", root / "spec/phases.json",
        adapter / "index.json", adapter / "review-ownership.json")]
    graph = resolve(spec, phases if model is None else model)
    graph["severity"] = parse((root / "spec/review-severity.json").read_bytes())
    ownership = load_ownership(adapter, spec, index)
    graph["reviewOwnership"] = {resource[2]: modes for (resource, _), modes in ownership.slot_modes.items()}
    archives = {k: (adapter / f"orchestrations/{k}.json").read_bytes() for k in graph["parents"]}
    return graph, spec, index, register, archives


def build(root, mode="compatibility"):
    directory = root / "fac-out"
    if mode != "compatibility":
        if directory.is_symlink():
            raise ValueError("Unsafe output directory")
        directory = directory / mode
    graph, spec, index, register, archives = inputs()
    candidates, sources = render(graph, spec, index, register, archives, mode)
    directory.mkdir(parents=True, exist_ok=True)
    if directory.is_symlink():
        raise ValueError("Unsafe output directory")
    for key, value in {**candidates, "sources": sources, "graph": graph}.items():
        path = directory / (key + ".json")
        if path.is_symlink() or (path.exists() and path.stat().st_nlink != 1):
            raise ValueError("Unsafe output file")
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for key, candidate in candidates.items():
        baseline = parse(archives[key])
        before, after = [doc["orchestration"]["definition"]["instructions"] for doc in (baseline, candidate)]
        print(key, mode, "unchanged" if before == after else "changed")
        for span in sources[key][PATH]:
            old, new = before[slice(*span["baseline"])], after[slice(*span["candidate"])]
            if old != new:
                print(f"- {old}\n+ {new}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, default="compatibility")
    build(ROOT, parser.parse_args().mode)
