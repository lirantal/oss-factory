"""Shared candidate construction and comparison for orchestration-only workers."""
from copy import deepcopy
from hashlib import sha256
import re

from fac_ownership import read
from fac_plan import digest
from overcut_projection import id_map, project_workflow
from review import PROJECT
from review_compare import differences
from review_impact import dependency_changes, dependency_fingerprints
from review_ownership import load as load_ownership
from review_standalone import encode

BASE = "/workflow/definition/"

def bind_prompt(lines, bindings, expected):
    text = "\n".join(line if isinstance(line, str) else "".join(
        part if isinstance(part, str) else bindings[part["slot"]] for part in line) for line in lines)
    # Adjacent literal fragments must not form an additional native expression.
    if (re.findall(r"{{.*?}}", text, re.DOTALL) != expected
            or text.count("{{") != len(expected) or text.count("}}") != len(expected)):
        raise ValueError("Unexpected native prompt binding")
    return text


def assemble(graph, baseline, agents, actions, event, label):
    steps, edges = {}, {}
    previous = ""
    for step in graph["steps"]:
        key = step["key"]
        action, params, instruction = actions[key]
        steps[key] = dict(id=key, name=step["name"], action=action, params=params)
        if instruction is not None:
            steps[key]["instruction"] = instruction
        edges[key] = {"to": key, "from": previous}
        previous = key
    candidate = deepcopy(baseline)
    definition = candidate["workflow"]["definition"]
    # Native arrays have a different storage order from execution order. Preserve both.
    if "flow" in definition:
        definition["steps"] = [steps[s["id"]] for s in definition["steps"]]
        definition["flow"] = [edges[e["to"]] for e in definition["flow"]]
    else:
        definition["steps"] = list(steps.values())
    rules = [dict(field="context.trigger.label", value=label, operator=op)
             for op in ("equals", "notEquals")]
    trigger = dict(event=event, conditions=dict(rules=rules, combinator="and"))
    if "flow" not in definition:
        saved, = definition["triggers"]
        for key in ("schedule", "settings", "customEvent", "slashCommand"):
            if key in saved and saved[key] is None:
                trigger[key] = None
        trigger = {key: trigger[key] for key in (*saved, *trigger) if key in trigger}
    definition["triggers"] = [trigger]
    candidate["refs"]["agents"] = agents
    return candidate


def callers(graph, index, adapter):
    result = {}
    for key in graph["callers"]:
        row = index["orchestrations"][key]
        archive = adapter / row["file"]
        refs = read(archive)["orchestration"]["definition"]["allowedWorkflows"]
        if sum(ref["id"] == index["workflows"][graph["key"]]["sourceId"] for ref in refs) != 1:
            raise ValueError("Missing or ambiguous workflow caller")
        result[key] = dict(binding=row, sha256=sha256(archive.read_bytes()).hexdigest())
    return result


def risk(path):
    if path.endswith("/script"):
        return "checkout-script"
    if path.endswith(("/instruction", "/goal")):
        return "prompt"
    if path.endswith(("/maxResults", "/minConfidence", "/identificationHints")):
        return "repository-selection"
    return "workflow-definition"


def build_shadow(root, spec, graph, sources, lockfile, render, unverified, *, parameters=None):
    adapter = root / "adapters/overcut"
    worker = graph["key"]
    index = read(adapter / "index.json")
    load_ownership(adapter, spec, index)
    rules = read(adapter / "field-ownership.json")["fields"]
    claims = {r["path"]: r.get("mode") for r in rules if r["key"] == worker and r["surface"] == "export"
              and r["section"] == "workflows"}
    if claims != dict.fromkeys(sources, "shadow"):
        raise ValueError("Unexpected workflow ownership")
    lock = read(adapter / lockfile)
    row = index["workflows"][worker]
    path = adapter / row["file"]
    if index["parameters"] != spec["parameters"]:
        raise ValueError("Project parameter drift")
    parents = callers(graph, index, adapter)
    if parameters is not None:
        for key, parent in parents.items():
            parent["parameter"] = parameters[key]
    if (type(lock["formatVersion"]) is not int or lock["projectId"] != PROJECT
            or lock["project"] != index["project"] or lock["workflow"] != row or lock["callers"] != parents
            or lock["sha256"] != sha256(path.read_bytes()).hexdigest()):
        raise ValueError("Workflow or caller snapshot changed. Review before rebinding")
    dependencies = dependency_fingerprints({"consumers": [worker]}, index, spec, adapter)
    changed = dependency_changes(dependencies, lock)
    if changed:
        raise ValueError("Reassess workflow dependencies: " + ", ".join(changed))
    baseline = read(path)
    if row.get("standaloneFilterIntentionallyImpossible") is not True:
        raise ValueError("Missing protected trigger binding")
    agents = []
    for role in spec["workflows"][worker]["agents"]:
        meta = index["agents"][role]
        name = spec["agents"][role]["name"]
        if name != read(adapter / meta["file"])["name"]:
            raise ValueError("Agent name drift")
        agents.append(dict(id=meta["sourceId"], name=name))
    candidate = render(graph, agents, baseline)
    for document in (baseline, candidate):
        projection = project_workflow(document, row, id_map(index["agents"]))
        if differences(projection, spec["workflows"][worker]):
            raise ValueError("Workflow projection changed")
    paths = differences(baseline, candidate)
    if any(not any(p == field or p.startswith(field + "/") for field in claims) for p in paths):
        raise ValueError("Unexpected change outside the workflow shadow fields")
    plan = dict(formatVersion=1, workflow=worker, mode="shadow", evidence="offline", deployable=False,
                baselineDate=index["captured"], binding=row, baselineSha256=lock["sha256"],
                candidateSha256=sha256(encode(candidate).encode()).hexdigest(), graphDigest=digest(graph),
                sources=sources, paths=paths, callers=parents, affected=sorted(parents) if paths else [],
                dependencies=dependencies, credentials=graph["credentials"],
                risks=sorted({risk(p) for p in paths}), unverified=unverified)
    return candidate, plan, graph
