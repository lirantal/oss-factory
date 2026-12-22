"""Apply verified published Overcut exports and regenerate the portable projection."""

import argparse
import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

from fac_plan import digest
from overcut_projection import id_map, project_orchestration, project_workflow
from validate import ROOT, check, read, require
from review_ownership import load as load_ownership, resources


# A new projection field needs review before sync can write it into authored policy.
GENERATED = {
    "workflows": {"name", "triggers", "executionOrder", "agents", "stepAgents"},
    "orchestrations": {"name", "entries", "workflows", "limits", "autoApproveThreshold", "gates"},
}


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def snapshot(root, file):
    path = root / file
    require(path.resolve() == path and path.stat().st_nlink == 1, f"Unsafe snapshot path {file}")
    return path.read_bytes()


def sync(bundle, root=ROOT):
    root = root.resolve()
    require(set(bundle) == {"verifiedDate", "workflows", "orchestrations"}, "Invalid sync bundle")
    verified_date = date.fromisoformat(bundle["verifiedDate"]).isoformat()
    adapter = Path("adapters/overcut")
    index_file = adapter / "index.json"
    spec_file = Path("spec/factory.json")
    originals = {file: snapshot(root, file) for file in (
        index_file, spec_file, adapter / "field-ownership.json", adapter / "review-ownership.json")}
    index = read(root / index_file)
    spec = read(root / spec_file)
    for section in GENERATED:
        for key in bundle[section]:
            require(key in index[section], f"Register {section}/{key} and review its policy first")
            file = adapter / section / f"{key}.json"
            originals[file] = snapshot(root, file)
    ownership = load_ownership(root / adapter, spec, index)
    agent_ids = id_map(index["agents"])
    workflow_ids = id_map(index["workflows"])
    changes = {}

    for section in ("workflows", "orchestrations"):
        for key, update in bundle[section].items():
            meta = index[section][key]
            archive = update["export"]
            version = update["publishedVersionId"]
            require(update["sourceId"] == meta["sourceId"], f"{key}: wrong source object")
            require(isinstance(version, str) and version.strip(), f"{key}: missing published version")
            file = adapter / meta["file"]
            if meta["publishedVersionId"] == version:
                require(digest(archive) == digest(read(root / file)), f"{key}: content changed without a new version")
                continue
            require(update["previousPublishedVersionId"] == meta["publishedVersionId"],
                    f"{key}: repository snapshot changed, recapture the bundle")
            if section == "workflows":
                projected = project_workflow(archive, meta, agent_ids)
                require(projected.pop("credentials") == spec[section][key]["credentials"],
                        f"{key}: review authored credentials before sync")
                meta["agents"] = projected["agents"]
                meta["exportedName"] = archive["workflow"]["name"]
            else:
                projected = project_orchestration(archive, workflow_ids)
                meta["defaultModelKey"] = archive["orchestration"]["definition"].get("defaultModelKey")
            require(projected.keys() == GENERATED[section], f"{key}: unreviewed projection fields")
            spec[section][key].update(projected)
            meta["publishedVersionId"] = version
            changes[file] = archive

    if not changes:
        print("No published versions changed.")
        return

    for key, row in spec["agents"].items():
        used_by = [flow for flow, spec_row in spec["workflows"].items() if key in spec_row["agents"]]
        row["usedBy"] = used_by
        index["agents"][key].update(usedBy=used_by, requiredForRebuild=bool(used_by))
    index["captured"] = verified_date
    spec["verifiedDate"] = verified_date
    changes[index_file] = index
    changes[spec_file] = spec

    # Check the entire candidate before modifying any worktree file.
    with tempfile.TemporaryDirectory() as directory:
        candidate = Path(directory)
        shutil.copytree(root / "adapters", candidate / "adapters")
        shutil.copytree(root / "spec", candidate / "spec")
        for file, value in changes.items():
            write(candidate / file, value)
        ownership.enforce(resources(candidate / adapter, read(candidate / spec_file), read(candidate / index_file)))
        check(candidate)
        require(all(snapshot(root, file) == original for file, original in originals.items()),
                "Snapshot or ownership changed during validation, retry with a fresh bundle")
        for file in changes:
            shutil.copyfile(candidate / file, root / file)
    for file in changes:
        print(f"Updated {file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="verified committed exports and published versions")
    try:
        sync(read(parser.parse_args().bundle))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
