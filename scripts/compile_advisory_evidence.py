"""Build the shadow private-advisory evidence release from FaC and published baselines."""
import argparse
import json
import re

from compile_intake_security import guard_advisory_script
from native_advisory import HERE, ROOT, definitions, load_native, remediation


DESIGNER = "Advisory Private Designer"
MODEL = "azure-openai-gpt-5.4"
TOOL_SERVER = "advisory-private-images"
OUT = ROOT / "fac-out/advisory-evidence"


def published(index, key):
    entry = index["workflows"][key]
    return json.loads((HERE / entry["file"]).read_text())


def build(designer_id=None, server_id=None):
    if bool(designer_id) != bool(server_id):
        raise ValueError("Bind both the private designer and its image server")
    for identifier in (designer_id, server_id):
        if identifier is not None and not re.fullmatch(r"[A-Za-z0-9]{8,80}", identifier):
            raise ValueError("Invalid Overcut binding ID")
    designer = designer_id or "candidate-advisory-private-designer"
    index = json.loads((HERE / "index.json").read_text())
    config, _ = load_native()
    intake = json.loads((ROOT / "spec/intake-security.json").read_text())
    verification = published(index, "advisory-verification")
    updated = dict(definitions(config, private_report=True))["verification"]["steps"][0]["params"]
    if "collect-intake-security" in index["workflows"]:
        updated["script"] = guard_advisory_script(updated["script"], intake, HERE)
    verification["workflow"]["definition"]["steps"][0]["params"] = updated
    fix = published(index, config["implementation"])
    fix["workflow"]["definition"].update(remediation(config, index, private_report_agent=designer))
    fix["refs"]["agents"].append({"id": designer, "name": DESIGNER})
    role = {"name": DESIGNER, "active": True, "baseAgentType": "Custom", "modelKey": MODEL,
            "availableTools": ["read_file", "list_dir", "code_search"],
            "mcpServers": [server_id or "candidate-advisory-private-images"], "skills": [], "secrets": []}
    source = "\n".join((HERE / name).read_text()
                       for name in ("advisory_report.py", "advisory_image_mcp.py"))
    server = {"name": TOOL_SERVER, "active": True, "allowedTools": ["read_advisory_image"],
              "config": {"command": "python3", "args": ["-I", "-c", source]}, "secretIds": []}
    bindings = {key: {k: index["workflows"][key][k] for k in ("sourceId", "publishedVersionId")}
                for key in ("advisory-verification", config["implementation"])}
    return {"advisory-verification.json": verification, "advisory-remediation.json": fix,
            "designer.json": role, "image-server.json": server, "baseline.json": bindings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--designer-id")
    parser.add_argument("--server-id")
    parser.add_argument("--verify", action="store_true", help="Compare with a previous build")
    args = parser.parse_args()
    artifacts = build(args.designer_id, args.server_id)
    if not args.verify:
        OUT.mkdir(parents=True, exist_ok=True)
    for name, artifact in artifacts.items():
        path = OUT / name
        if args.verify:
            if json.loads(path.read_text()) != artifact:
                raise SystemExit(f"Candidate differs from compiled definition: {name}")
        else:
            path.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{'Verified' if args.verify else 'Compiled'} advisory evidence preview at {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
