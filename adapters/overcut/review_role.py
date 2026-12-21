"""Offline comparison of the Code Reviewer profile, bindings and consumer graph."""
from hashlib import sha256

from fac_ownership import read
from fac_plan import digest
from fac_role import ROLE, resolve
from fac_workflow import REVIEW
from overcut_projection import id_map, project_workflow
from review import PROJECT
from review_compare import differences
from review_impact import impacts
from review_phase import resolve as delivery
from review_standalone import encode
from review_worker import build as build_worker

FIELDS = {
    "name": "name", "description": "description", "baseAgentType": "baseRole",
    "modelKey": "model", "additionalInstructions": "instructions", "availableTools": "explicit/tools",
    "skills": "explicit/skills", "mcpServers": "explicit/integrations", "secrets": "explicit/credentials",
}
SOURCES = {"/" + field: "spec/roles.json#/roles/" + ROLE + "/" + source for field, source in FIELDS.items()}
OBSERVED = ["/active", "/color"]
BASES = {"code-review": "CodeReview"}


def render(role, model, baseline):
    """Enumerate the entire profile. Activation and display color remain observed."""
    explicit = role["explicit"]
    return dict(name=role["name"], description=role["description"], active=baseline["active"],
                baseAgentType=BASES[role["baseRole"]], modelKey={"project-default": model["key"]}[role["model"]],
                additionalInstructions=role["instructions"], availableTools=explicit["tools"],
                color=baseline["color"], skills=explicit["skills"], mcpServers=explicit["integrations"],
                secrets=explicit["credentials"])


def check_inventory(adapter, index, spec, graph):
    """Find unrecorded uses, including a reference added outside the four expected parents."""
    ids = id_map(index["agents"])
    worker_id = index["workflows"][REVIEW]["sourceId"]
    if set(index["agents"]) != set(spec["agents"]):
        raise ValueError("Unexpected role inventory")
    for section in ("workflows", "orchestrations"):
        if set(index[section]) != set(spec[section]):
            raise ValueError("Unexpected consumer inventory")
        for key, row in index[section].items():
            archive = read(adapter / row["file"])
            if section == "workflows":
                agents = project_workflow(archive, row, ids)["agents"]
                if (agents != row["agents"] or agents != spec[section][key]["agents"]
                        or (ROLE in agents) != (key in graph["consumers"])):
                    raise ValueError("Unexpected Code Reviewer workflow reference")
            else:
                allowed = archive["orchestration"]["definition"]["allowedWorkflows"]
                if sum(ref["id"] == worker_id for ref in allowed) != int(key in graph["callers"]):
                    raise ValueError("Unexpected Code Review parent reference")


def build(root):
    adapter = root / "adapters/overcut"
    index = read(adapter / "index.json")
    spec = read(root / "spec/factory.json")
    lock = read(adapter / "review-role-baseline.json")
    row = index["agents"][ROLE]
    path = adapter / f"agents/{ROLE}.json"
    # Agent metadata has no published version ID. Pin raw bytes and the exact identity separately.
    if (type(lock["formatVersion"]) is not int or lock["formatVersion"] != 1
            or lock["projectId"] != PROJECT or lock["project"] != index["project"]
            or lock["agent"] != row or lock["sha256"] != sha256(path.read_bytes()).hexdigest()):
        raise ValueError("Code Reviewer profile or binding changed. Review before rebinding")
    if (lock["model"] != index["model"] or lock["reviewBot"] != index["identities"]["reviewBot"]
            or lock["customMcpServers"] != index["customMcpServers"]
            or lock["skillImports"] != [s for s in index["skillImports"] if s["agent"] == ROLE]):
        raise ValueError("Role model, identity, integration or skill dependency changed")
    # The worker comparison also validates the complete ownership map, the four pinned
    # caller versions, all three participating agents and the saved workflow settings.
    _, worker_plan, worker = build_worker(root)
    rules = read(adapter / "field-ownership.json")["fields"]
    claims = {r["path"]: r.get("mode") for r in rules if r["surface"] == "export"
              and r["section"] == "agents" and r["key"] == ROLE}
    if claims != dict.fromkeys(SOURCES, "shadow"):
        raise ValueError("Unexpected role ownership")
    graph = resolve(spec, read(root / "spec/roles.json"), worker, read(root / "spec/review-prompts.json"))
    check_inventory(adapter, index, spec, graph)
    baseline = read(path)
    candidate = render(graph["role"], index["model"], baseline)
    paths = differences(baseline, candidate)
    if set(paths) - {"/description", "/additionalInstructions"}:
        raise ValueError("Unexpected role identity, model or grant change")
    if row["usedBy"] != sorted(graph["consumers"]) or row["requiredForRebuild"] is not True:
        raise ValueError("Role usage binding mismatch")
    impact = impacts(delivery(spec, read(root / "spec/phases.json")), index, spec, ["agent/" + ROLE])
    direct = sorted(graph["consumers"])
    parents = graph["callers"]
    downstream = sorted(set(impact["affected"]) - {"agent/" + ROLE, *direct, *parents})
    plan = dict(formatVersion=1, mode="shadow", evidence="offline", deployable=False, role=ROLE,
                binding=row, baselineSha256=lock["sha256"], candidateSha256=sha256(encode(candidate).encode()).hexdigest(),
                baselineDate=lock["profileChecked"], graphDigest=digest(graph), sources=SOURCES, observed=OBSERVED,
                model=index["model"], recordedActive=baseline["active"], paths=paths,
                risks=["role-instructions" if p == "/additionalInstructions" else "role-description" for p in paths],
                workflow=worker_plan["binding"], workerPaths=worker_plan["paths"],
                callers=worker_plan["callers"], dependencies=worker_plan["dependencies"],
                impact=dict(workflows=direct, parents=parents, versionChecks=downstream),
                affected=direct + parents if paths else [], effectiveAccess=graph["effectiveAccess"])
    return candidate, plan, graph
