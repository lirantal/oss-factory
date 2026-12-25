"""Compile all saved profiles and trace their consumers offline."""
from hashlib import sha256

from fac_ownership import read
from fac_plan import digest
from fac_role import ROLE, SECURE, SKILL, resolve_all
from fac_workflow import REVIEW, WORKER
from overcut_projection import id_map, project_workflow
from review_compare import differences
from review_impact import impacts
from review_phase import resolve as delivery
from review_standalone import encode
from review_worker import build as review_worker
from role_inventory import FIELDS, inspect, task_candidate
from triage_workflow import build as triage_worker

OBSERVED = ["/active", "/color"]


def render(role, bindings, pin, baseline):
    """Only activation and display color come from the saved profile."""
    explicit = role["explicit"]
    instructions = role["instructions"]
    if isinstance(instructions, list):
        slots = dict(skill=SKILL, repository=pin["repository"], revision=pin["revision"])
        slots.update({"complete-task": bindings["tools"]["complete-task"], "quit-workflow": "quitWorkflow"})
        instructions = "".join(part if isinstance(part, str) else slots[part["slot"]] for part in instructions)
        if "{{" in instructions or "}}" in instructions:
            raise ValueError("Unexpected instruction binding")
    return dict(name=role["name"], description=role["description"], active=baseline["active"],
                baseAgentType=bindings["baseRoles"][role["baseRole"]], modelKey=bindings["models"][role["model"]],
                additionalInstructions=instructions,
                availableTools=[bindings["tools"][tool] for tool in explicit["tools"]],
                color=baseline["color"], skills=explicit["skills"],
                mcpServers=[bindings["integrations"][key] for key in explicit["integrations"]],
                secrets=explicit["credentials"])


def tool_diff(before, after, bindings, catalog):
    reverse = {v: k for k, v in bindings["tools"].items()}
    def delta(left, right):
        return [dict(key=reverse[t], capability=catalog[reverse[t]]) for t in left if t not in right]
    return dict(added=delta(after, before), removed=delta(before, after),
                reordered=[t for t in before if t in after] != [t for t in after if t in before])


def build_all(root):
    adapter = root / "adapters/overcut"
    index = read(adapter / "index.json")
    spec, model, tasks, phases = [read(root / "spec" / name) for name in
                                  ("factory.json", "roles.json", "role-tasks.json", "phases.json")]
    lock, bindings, docs, skill = inspect(adapter, spec, index, model, tasks)
    # Reuse the two full compilers. Other workers supply only their role and session settings.
    full = {REVIEW: review_worker(root), WORKER: triage_worker(root)}
    prompts = read(root / "spec/review-prompts.json")["prompts"]
    triage = read(root / "spec/triage-prompt.json")
    prompts[triage["key"]] = triage
    graphs = resolve_all(spec, model, tasks, {k: result[2] for k, result in full.items()}, prompts)
    workers = {k: result[0] for k, result in full.items()}
    for key, steps in tasks["workflows"].items():
        workers[key] = task_candidate(steps, index, docs["workflows"][key])
    worker_plans = {}
    for key, candidate in workers.items():
        row = index["workflows"][key]
        if differences(project_workflow(candidate, row, id_map(index["agents"])), spec["workflows"][key]):
            raise ValueError("Workflow role projection drift")
        paths = differences(docs["workflows"][key], candidate)
        worker_plans[key] = dict(binding=row, paths=paths, credentials=row["secrets"],
            risks=full[key][1]["risks"] if key in full else (["execution-settings"] if paths else []),
            source=("spec/workflows.json" if key in full else "spec/role-tasks.json") + "#/workflows/" + key,
            candidateSha256=sha256(encode(candidate).encode()).hexdigest(),
            callers=sorted(k for k, p in spec["orchestrations"].items() if key in p["workflows"]))
    results = {}
    phase_graph = delivery(spec, phases)
    for key, graph in graphs.items():
        row = index["agents"][key]
        direct, parents = sorted(graph["consumers"]), graph["callers"]
        if sorted(row["usedBy"]) != direct or row["requiredForRebuild"] is not bool(direct):
            raise ValueError("Agent use or rebuild status drift")
        baseline = docs["agents"][key]
        candidate = render(graph["role"], bindings, model["skills"][SKILL], baseline)
        paths = differences(baseline, candidate)
        if any(p not in ("/description", "/additionalInstructions", "/availableTools")
               and not p.startswith("/availableTools/") for p in paths):
            raise ValueError("Unexpected role identity, model or attachment change")
        tools = tool_diff(baseline["availableTools"], candidate["availableTools"], bindings, model["tools"])
        risks = set()
        if "/additionalInstructions" in paths:
            risks.add("role-instructions")
        if "/description" in paths:
            risks.add("role-description")
        for change, values in tools.items():
            if values:
                risks.add("tools-" + change)
        impact = impacts(phase_graph, index, spec, ["agent/" + key])
        downstream = sorted(set(impact["affected"]) - {"agent/" + key, *direct, *parents})
        sources = {"/" + f: f"spec/roles.json#/roles/{key}/{s}" for f, s in FIELDS.items()}
        model_binding = index["model"]
        if graph["role"]["model"] == "advisory-vision":
            model_binding = dict(key=candidate["modelKey"], provider="AzureOpenAI", displayName="GPT-5.4")
        plan = dict(formatVersion=2, mode="shadow", evidence="offline", deployable=False, role=key,
                    binding=row, baselineSha256=lock["agents"][key]["sha256"],
                    candidateSha256=sha256(encode(candidate).encode()).hexdigest(),
                    baselineDate=lock["profileChecked"], graphDigest=digest(graph), sources=sources,
                    observed=OBSERVED, model=model_binding, recordedActive=baseline["active"], paths=paths,
                    risks=sorted(risks), toolChanges=tools, skill=skill if key == SECURE else None,
                    workflows={k: worker_plans[k] for k in direct},
                    workerPaths=[path for k in direct for path in worker_plans[k]["paths"]],
                    callers={k: index["orchestrations"][k] for k in parents},
                    impact=dict(workflows=direct, parents=parents, versionChecks=downstream),
                    affected=direct + parents if paths else [], effectiveAccess=graph["effectiveAccess"])
        results[key] = (candidate, plan, graph)
    return results, workers, worker_plans


def build(root, key=ROLE):
    return build_all(root)[0][key]
