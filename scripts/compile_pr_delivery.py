"""Compile the optional-CI and default-branch release into local drafts."""
import argparse
import json

from compile_review import ROOT, inputs
from pr_delivery_candidate import VERSIONED, compose
from review_severity_pins import qualify


def release_inputs():
    _, _, index, *_ = inputs()
    current = qualify(ROOT, index)["versions"]
    return index, {key: current[key] + 1 for key in VERSIONED}


def candidates():
    return compose(ROOT, *release_inputs())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in VERSIONED:
        parser.add_argument("--" + key, type=int)
    options = vars(parser.parse_args())
    if any(value is not None for value in options.values()):
        if any(value is None for value in options.values()):
            parser.error("supply all six release version arguments together")
        _, _, index, *_ = inputs()
        workflows, parents = compose(ROOT, index, options)
    else:
        workflows, parents = candidates()
    for section, records in (("workflows", workflows), ("orchestrations", parents)):
        output = ROOT / "fac-out/pr-delivery" / section
        output.mkdir(parents=True, exist_ok=True)
        for name, value in records.items():
            (output / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")
    policy = json.loads((ROOT / "spec/pr-delivery.json").read_text())
    manifest = json.loads((ROOT / "spec/factory.json").read_text())
    manifest["merge"].update(policy)
    (output.parent / "factory.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Built PR delivery drafts in fac-out/pr-delivery")
