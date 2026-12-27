"""Bind portable role and session intent to the saved inventory. No external reads."""
from copy import deepcopy
from hashlib import sha256

from fac_ownership import read
from fac_plan import digest
from fac_role import SCAN, SECURE, SKILL, VERIFY
from overcut_projection import id_map, ordered_steps, project_workflow
from review import PROJECT
from review_compare import differences
from review_ownership import load as load_ownership

FIELDS = {
    "name": "name", "description": "description", "baseAgentType": "baseRole",
    "modelKey": "model", "additionalInstructions": "instructions", "availableTools": "explicit/tools",
    "skills": "explicit/skills", "mcpServers": "explicit/integrations", "secrets": "explicit/credentials",
}
STEPS = "/workflow/definition/steps"


def check_skill(model, index, documents):
    """The same revision appears in the skill import, two helper URLs and the issue evidence prompt."""
    pin = model["skills"][SKILL]
    source = dict(key=SKILL, agent=SECURE, repository=pin["repository"], ref=pin["revision"], path=pin["path"])
    if index["skillImports"] != [source]:
        raise ValueError("Skill pin disagrees with the recorded import")
    url = f"https://raw.githubusercontent.com/{pin['repository']}/{pin['revision']}/{pin['path']}"
    for key in (SCAN, VERIFY):
        steps = {s["id"]: s for s in documents["workflows"][key]["workflow"]["definition"]["steps"]}
        script = steps["run-evo"]["params"]["script"]
        prompt = steps["report-findings"]["instruction"]
        if (script.count("skill_base=") != 1 or f"skill_base='{url}'" not in script.splitlines()
                or f"{SKILL} Skill from {pin['repository']}" not in prompt
                or (key == SCAN and "pinned skill ref " + pin["revision"] not in prompt)):
            raise ValueError("Scanner helper or reporting skill pin drift")
    return dict(**source, workflows=[SCAN, VERIFY], contentVerified=False, runtimeVerified=False)


def inspect(adapter, spec, index, model, tasks):
    load_ownership(adapter, spec, index)
    lock = read(adapter / "role-baseline.json")
    bindings = read(adapter / "role-bindings.json")
    bound_models = {"project-default": index["model"]["key"]}
    bound_integrations = {}
    if "advisory-private-designer" in index["agents"]:
        from native_advisory import PRIVATE_DESIGNER_MODEL
        bound_models["advisory-vision"] = PRIVATE_DESIGNER_MODEL
        role = read(adapter / index["agents"]["advisory-private-designer"]["file"])
        image_server, = role["mcpServers"]
        bound_integrations["advisory-screenshot-reader"] = image_server
    if "advisory-intake-security-assessor" in index["agents"]:
        role = read(adapter / index["agents"]["advisory-intake-security-assessor"]["file"])
        case_reader, = role["mcpServers"]
        bound_integrations["advisory-intake-case-reader"] = case_reader
    if (type(lock["formatVersion"]) is not int or lock["formatVersion"] != 2
            or lock["projectId"] != PROJECT or lock["project"] != index["project"]
            or lock["bindings"] != digest(bindings) or lock["tools"] != digest(model["tools"])
            or lock["model"] != index["model"] or lock["reviewBot"] != index["identities"]["reviewBot"]
            or lock["customMcpServers"] != index["customMcpServers"]
            or bindings["models"] != bound_models or bindings.get("integrations", {}) != bound_integrations
            or bindings["tools"].keys() != model["tools"].keys()
            or len(set(bindings["tools"].values())) != len(bindings["tools"])):
        raise ValueError("Role catalog, project, model or tool binding drift")
    rules = read(adapter / "field-ownership.json")["fields"]
    def claims(section, key):
        return {r["path"]: r.get("mode") for r in rules if r["surface"] == "export"
                and r["section"] == section and r["key"] == key}
    for key in model["roles"]:
        if claims("agents", key) != {"/" + field: "shadow" for field in FIELDS}:
            raise ValueError("Unexpected role ownership")
    for key in tasks["workflows"]:
        if claims("workflows", key) != {STEPS: "shadow"}:
            raise ValueError("Unexpected agent task ownership")
    documents = {}
    ids = id_map(index["agents"])
    for section in ("agents", "workflows", "orchestrations"):
        rows = index[section]
        if rows.keys() != spec[section].keys() or rows.keys() != lock[section].keys():
            raise ValueError("Unexpected role or consumer inventory")
        documents[section] = {k: read(adapter / row["file"]) for k, row in rows.items()}
    if any(lock["agents"][key]["binding"] != digest(row) for key, row in index["agents"].items()):
        raise ValueError("Agent identity or usage snapshot changed")
    for key, doc in documents["workflows"].items():
        row = index["workflows"][key]
        agents = project_workflow(doc, row, ids)["agents"]
        if agents != row["agents"] or agents != spec["workflows"][key]["agents"]:
            raise ValueError("Unexpected workflow reference")
        if row["secrets"] != spec["workflows"][key]["credentials"]:
            raise ValueError("Workflow credential reference drift")
    for key, doc in documents["orchestrations"].items():
        allowed = doc["orchestration"]["definition"]["allowedWorkflows"]
        expected = spec["orchestrations"][key]["workflows"]
        if [r["id"] for r in allowed] != [index["workflows"][w]["sourceId"] for w in expected]:
            raise ValueError("Unexpected parent reference")
    skill = check_skill(model, index, documents)
    for section in documents:
        for key, row in index[section].items():
            path = adapter / row["file"]
            expected = lock[section][key]
            if (expected["binding"] != digest(row) or path.is_symlink()
                    or expected["sha256"] != sha256(path.read_bytes()).hexdigest()):
                raise ValueError(f"{section}/{key} snapshot changed. Review before rebinding")
    return lock, bindings, documents, skill


def task_candidate(steps, index, baseline):
    """Compile only the agent parameters. Preserve all other step data and native storage order."""
    candidate = deepcopy(baseline)
    by_key = {s["id"]: s for s in ordered_steps(candidate["workflow"]["definition"])}
    ids = {key: row["sourceId"] for key, row in index["agents"].items()}
    for task in steps:
        step = by_key[task["key"]]
        if task["kind"] == "agent":
            action = "agent.run"
            params = dict(agentId=ids[task["role"]], agentEngine="overcut")
        else:
            action = "agent.session"
            params = dict(goal=task["goal"], agentIds=[ids[k] for k in task["roles"]], agentEngine="overcut",
                          exitCriteria=dict(timeLimit=dict(maxDurationMinutes=task["maxMinutes"]),
                                            userSignals=dict(explicit=task["stopSignals"])),
                          listenToComments=task["listenToComments"], keepSessionOpenForComments=task["keepOpen"])
        if action != step["action"] or params.keys() != step["params"].keys():
            raise ValueError("Unexpected agent action or execution setting")
        if differences(step["params"].get("agentIds"), params.get("agentIds")) or (
                step["params"].get("agentId") != params.get("agentId")):
            raise ValueError("Unreviewed task participant change")
        step["params"] = params
    return candidate
