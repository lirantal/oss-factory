"""Generate the shadow private advisory configuration for the shared intake gate."""
import argparse
import json
from pathlib import Path
import re

from compile_intake_security import (
    ADAPTER, ADVISORY, ROOT, advisory_status_candidate, apply_advisory_hold_status, assessor,
    asset_source, guard_advisory_script, read, replace, scanner, step_script, workflow,
)
from native_advisory import PRIVATE_DESIGNER, PRIVATE_DESIGNER_MODEL, definitions


def advisory_policy(policy):
    private = policy["privateAdvisory"]
    return policy | {
        "assessor": policy["assessor"] | private["assessor"],
        "workflows": {phase: row | private["workflows"][phase] for phase, row in policy["workflows"].items()},
    }


def bind_parent(definition, policy, old_ids, new_ids):
    private = advisory_policy(policy)
    replacements = {old_ids[phase]: dict(id=new_ids[phase], name=row["name"])
                    for phase, row in private["workflows"].items()}
    allowed = definition["allowedWorkflows"]
    if not replacements.keys() <= {row["id"] for row in allowed}:
        raise ValueError("Expected legacy advisory intake workers")
    for trigger in definition["entryTriggers"]:
        if trigger["firstWorkflowId"] != old_ids["collect"]:
            raise ValueError("Unexpected advisory intake entry workflow")
        trigger["firstWorkflowId"] = new_ids["collect"]
    definition["allowedWorkflows"] = [replacements.get(row["id"], row) for row in allowed]
    for phase, row in policy["workflows"].items():
        definition["instructions"] = definition["instructions"].replace(row["name"],
                                                                       private["workflows"][phase]["name"])
    apply_advisory_hold_status(definition)


def guard_design(params, policy):
    check = "check_report(ASSET)\n"
    if "require_advisory_design(os.environ," in params["script"]:
        return params
    binding = """try:
    require_advisory_design(os.environ, json.loads(checked_bytes(ASSET, 8192)), check_report(ASSET))
except (OSError, ValueError, KeyError, TypeError):
    raise SystemExit('Private advisory intake receipt is absent or stale') from None
"""
    script = replace(params["script"], check, binding)
    return params | {"script": replace(script, "<<'CHECK'\n", "<<'CHECK'\n" + asset_source(policy))}


def build(bindings=None):
    policy = read(ROOT / "spec/intake-security.json")
    private = advisory_policy(policy)
    index = read(ADAPTER / "index.json")
    old = read(ADAPTER / "intake-registration.json")["workflowIds"]
    published = {phase: index["workflows"][row["key"]]["sourceId"]
                 for phase, row in private["workflows"].items() if row["key"] in index["workflows"]}
    if published:
        if published.keys() != old.keys():
            raise ValueError("Partial private intake registration")
        role_meta = index["agents"][private["assessor"]["key"]]
        server_id, = read(ADAPTER / role_meta["file"])["mcpServers"]
        registered = {"workflowIds": published, "agentId": role_meta["sourceId"], "serverId": server_id}
        if bindings is not None and bindings != registered:
            raise ValueError("Explicit bindings differ from the published private intake registration")
        bindings = registered
    if bindings is None:
        bindings = {"agentId": "candidate-advisory-assessor", "serverId": "candidate-advisory-reader",
                    "workflowIds": {phase: "candidate-advisory-" + phase for phase in old}}
    else:
        if set(bindings) != {"agentId", "serverId", "workflowIds"} or set(bindings["workflowIds"]) != set(old):
            raise ValueError("Supply the private agent, case reader and all three workflow IDs")
        ids = [bindings["agentId"], bindings["serverId"], *bindings["workflowIds"].values()]
        existing = {row["sourceId"] for section in ("workflows", "agents", "orchestrations")
                    for row in index[section].values()}
        if (len(set(ids)) != len(ids) or (not published and set(ids) & existing)
                or not all(re.fullmatch(r"[A-Za-z0-9]{8,80}", identifier) for identifier in ids)):
            raise ValueError("Expected distinct new Overcut bindings")
    docs = {f"workflows/{key}": value
            for key, value in scanner(private, index, bindings["agentId"], private=True).items()}
    native = read(ROOT / "spec/advisory-native.json")
    for stage, definition in definitions(native, private_report=PRIVATE_DESIGNER in index["agents"]):
        key = f"advisory-{stage}"
        export = workflow(index, key)
        script = definition["steps"][0]["params"]["script"]
        step_script(export, "receipt")["script"] = guard_advisory_script(script, policy)
        docs[f"workflows/{key}"] = export
    role = assessor(private)
    role.update(description="Review the current private advisory for intake security.",
                modelKey=PRIVATE_DESIGNER_MODEL,
                mcpServers=[bindings["serverId"]])
    docs[f"agents/{private['assessor']['key']}"] = role
    source = asset_source(private) + (ADAPTER / "advisory_intake_mcp.py").read_text()
    docs["mcp/advisory-intake-case-reader"] = {
        "name": policy["privateAdvisory"]["server"], "active": True, "allowedTools": ["read_advisory_intake_case"],
        "config": {"command": "python3", "args": ["-I", "-c", source]}, "secretIds": [],
    }
    parent = advisory_status_candidate()[f"orchestrations/{ADVISORY}"]
    definition = parent["orchestration"]["definition"]
    if not published:
        bind_parent(definition, policy, old, bindings["workflowIds"])
    elif {t["firstWorkflowId"] for t in definition["entryTriggers"]} != {published["collect"]}:
        raise ValueError("Unexpected published private intake entry workflow")
    parent["refs"]["workflows"] = definition["allowedWorkflows"].copy()
    docs[f"orchestrations/{ADVISORY}"] = parent
    design_key = native["implementation"]
    design = read(ADAPTER / index["workflows"][design_key]["file"])
    params = step_script(design, "validate")
    params.update(guard_design(params, policy))
    docs[f"workflows/{design_key}"] = design
    return docs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindings", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "fac-out/advisory-intake-security")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    for key, document in build(read(args.bindings) if args.bindings else None).items():
        path = args.output / (key + ".json")
        if args.verify:
            if read(path) != document:
                raise SystemExit(f"Advisory intake candidate differs: {key}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(document, indent=2) + "\n")
