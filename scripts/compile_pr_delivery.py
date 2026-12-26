"""Compile the optional-CI and default-branch release into local drafts."""
import argparse
import json

from compile_review import ROOT, inputs
from pr_delivery_candidate import MERGE, READY, VERSIONED, WORKFLOWS, compose, release_baseline


def release_inputs():
    _, spec, index, *_ = inputs()
    current = release_baseline(ROOT, index)
    advance = int(not spec["merge"].get("reassessVerifiedFixes"))
    return index, {key: current[key] + advance for key in VERSIONED}


def candidates():
    _, spec, index, *_ = inputs()
    if spec["merge"].get("reassessVerifiedFixes"):
        def read_archive(section, key):
            path = ROOT / "adapters/overcut" / index[section][key]["file"]
            return json.loads(path.read_text())

        return ({key: read_archive("workflows", key) for key in WORKFLOWS},
                {key: read_archive("orchestrations", key) for key in (READY, MERGE)})
    return compose(ROOT, *release_inputs())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in VERSIONED:
        parser.add_argument("--" + key, dest=key, type=int)
    options = vars(parser.parse_args())
    if any(value is not None for value in options.values()):
        if any(value is None for value in options.values()):
            parser.error("supply all seven release version arguments together")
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
