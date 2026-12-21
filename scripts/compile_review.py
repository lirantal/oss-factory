"""Build the three local Review candidates from reviewed files only."""
import json
import sys
from pathlib import Path

from review_phase import resolve

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "adapters/overcut"
sys.path.insert(0, str(ADAPTER))
from review import PATH, parse, render


def inputs():
    spec, phases, index, register = [parse(p.read_bytes()) for p in (
        ROOT / "spec/factory.json", ROOT / "spec/phases.json",
        ADAPTER / "index.json", ADAPTER / "review-ownership.json")]
    graph = resolve(spec, phases)
    archives = {k: (ADAPTER / f"orchestrations/{k}.json").read_bytes() for k in graph["parents"]}
    return graph, spec, index, register, archives


def build(root):
    directory = root / "fac-out"
    graph, spec, index, register, archives = inputs()
    candidates, sources = render(graph, spec, index, register, archives)
    directory.mkdir(exist_ok=True)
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
        print(key)
        for span in sources[key][PATH]:
            old, new = before[slice(*span["baseline"])], after[slice(*span["candidate"])]
            if old != new:
                print(f"- {old}\n+ {new}")


if __name__ == "__main__":
    build(ROOT)
