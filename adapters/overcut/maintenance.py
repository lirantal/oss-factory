"""Offline inventory and disabled reconstruction from reviewed Git files. No provider client."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from environment import build as environment
from fac_maintenance import WORKER, catalog, require, validate_backup
from fac_ownership import read
from fac_plan import digest
from overcut_projection import id_map, project_orchestration, project_workflow
from review_impact import PINS
from review_role import build_all


def inventory(root):
    adapter = root / "adapters/overcut"
    spec = read(root / "spec/factory.json")
    _, graph, plan = environment(root)
    roles, _, workers = build_all(root)
    require(not plan["paths"] and not any(p["paths"] for _, p, _ in roles.values())
            and not any(w["paths"] for w in workers.values()), "baseline-comparison-required")
    pins = read(adapter / "role-baseline.json")
    hashes = {s: {k: r["sha256"] for k, r in pins[s].items()} for s in graph["activation"]}
    rows = catalog(spec, graph, PINS, hashes)
    return rows, digest([rows, plan["baselineDigest"], plan["graphDigest"], plan["credentialNames"]])


def remap(doc, kind, ids, original, labels):
    """Map structured references. Never interpret strings inside scripts or prompts."""
    def ref(record):
        key = original[record["id"]]
        record["id"] = ids[key]
        if key == WORKER:
            record["name"] = labels[key]

    if kind == "agents":
        doc["active"] = False
        require(doc["secrets"] == [], "unexpected-agent-grant")
    elif kind == "workflows":
        for row in doc["refs"]["agents"]:
            ref(row)
        for step in doc["workflow"]["definition"]["steps"]:
            params = step["params"]
            if params.get("agentId"):
                params["agentId"] = ids[original[params["agentId"]]]
            if params.get("agentIds"):
                params["agentIds"] = [ids[original[i]] for i in params["agentIds"]]
    else:
        definition = doc["orchestration"]["definition"]
        for row in doc["refs"]["workflows"] + definition["allowedWorkflows"]:
            ref(row)
        for entry in definition["entryTriggers"]:
            entry["firstWorkflowId"] = ids[original[entry["firstWorkflowId"]]]


def documents(root, snapshot):
    """Rehydrate only the version-pinned inputs referenced by the portable backup."""
    adapter = root / "adapters/overcut"
    index = read(adapter / "index.json")
    rows = snapshot["resources"]
    labels = {k: r["label"] for k, r in rows.items()}
    ids = {k: f"restored-{n}" for n, k in enumerate(sorted(rows), 1)}
    reverse = {v: k for k, v in ids.items()}
    original = {i: k for kind in ("agents", "workflows", "orchestrations")
                for i, k in id_map(index[kind]).items()}
    require(not set(original).intersection(reverse), "destination-id-collision")
    result = {}
    for key, row in rows.items():
        kind = row["kind"]
        settings = index[kind][key]
        path = adapter / settings["file"]
        raw = path.read_bytes()
        require(not path.is_symlink() and sha256(raw).hexdigest() == row["definition"], "missing-or-changed-source")
        doc = json.loads(raw)
        remap(doc, kind, ids, original, labels)
        if kind == "workflows":
            if key == WORKER:
                doc["workflow"]["name"] = labels[key]
            deps = project_workflow(doc, settings, reverse)["agents"]
        elif kind == "orchestrations":
            deps = project_orchestration(doc, reverse)["workflows"]
            require({r["id"] for r in doc["refs"]["workflows"]} == {ids[k] for k in deps}, "stale-reference")
        else:
            deps = []
        require(deps == row["dependencies"], "restored-reference-mismatch")
        result[key + ".json"] = dict(id=ids[key], active=False, owner="observed", attachments=[],
                                    settings=row["settings"], document=doc)
    return result


def restore(root, directory, snapshot, checkpoint, interrupt=None):
    """A disposable, inert destination. Write the completion record last. Never overwrite drift."""
    rows, binding = inventory(root)
    validate_backup(snapshot, checkpoint, rows, binding)
    files = documents(root, snapshot)
    files["complete.json"] = dict(snapshot=digest(snapshot), content=digest(files), repositories=[],
                                  active=False, credentials=[], instances=[], deployable=False)
    require(not directory.is_symlink() and directory.is_dir(), "invalid-restore-directory")
    present = {p.name for p in directory.iterdir()}
    require(present <= files.keys() and ("complete.json" not in present or present == files.keys()),
            "unexpected-destination-state")
    for name in present:
        path = directory / name
        require(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1
                and digest(read(path)) == digest(files[name]), "restore-drift")
    for name, data in files.items():
        if name not in present:
            path = directory / name
            if name == "complete.json":
                require({p.name for p in directory.iterdir()} == files.keys() - {name}
                        and all(not (directory / key).is_symlink() and digest(read(directory / key)) == digest(files[key])
                                for key in files if key != name), "incomplete-restore")
            # Publish a complete file without replacing an existing destination.
            with TemporaryDirectory(dir=directory.parent) as temp:
                staged = Path(temp) / "record"
                staged.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                os.link(staged, path)
            require(digest(read(path)) == digest(data), "restore-readback")
            if interrupt:
                interrupt(name)
    return dict(resources=len(snapshot["resources"]), writes=len(files) - len(present), digest=files["complete.json"]["content"])
