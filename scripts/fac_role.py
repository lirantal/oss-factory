"""Portable role inventory. Explicit attachments and task settings cannot attest to runtime grants."""
import re

from fac_workflow import REVIEW, literal, prompt_slots

ROLE = "code-reviewer"
SECURE = "secure-coding"
SKILL = "snyk-evo-code-scan"
SCAN = "snyk-evo-scan-merged-code"
VERIFY = "snyk-evo-verify-security-fix"
EXPLICIT = ("tools", "skills", "integrations", "credentials")
UNVERIFIED = ("base-role-tools", "model-version", "shell", "files", "network", "environment",
              "memory", "scratchpads", "credentials", "delegation", "repository-access", "review-writes",
              "issue-writes", "skill-content")
SESSION = ("goal", "maxMinutes", "stopSignals", "listenToComments", "keepOpen")


def unique_strings(values):
    return (isinstance(values, list) and all(literal(v) and v.strip() for v in values)
            and len(set(values)) == len(values))


def definitions(spec, model):
    if (set(model) != {"formatVersion", "roles", "models", "tools", "skills"}
            or type(model["formatVersion"]) is not int or model["formatVersion"] != 2
            or set(model["roles"]) != set(spec["agents"])):
        raise ValueError("Unsupported or incomplete role inventory")
    models = {"project-default": {"selection": "project-default"}}
    if "advisory-private-designer" in model["roles"]:
        models["advisory-vision"] = {"selection": "advisory-vision"}
    if model["models"] != models:
        raise ValueError("Unbound role model selection")
    if not isinstance(model["tools"], dict) or not all(
            re.fullmatch("[a-z0-9-]+", key) and re.fullmatch("[a-z0-9-]+", group)
            for key, group in model["tools"].items()):
        raise ValueError("Invalid tool catalog")
    if set(model["skills"]) != {SKILL}:
        raise ValueError("Unexpected skill catalog")
    pin = model["skills"][SKILL]
    if (set(pin) != {"repository", "revision", "path"} or not re.fullmatch("[0-9a-f]{40}", pin["revision"])
            or pin["repository"] != "lirantal/evo-skills" or pin["path"] != "skills/" + SKILL):
        raise ValueError("Invalid pinned skill source")
    for key, role in model["roles"].items():
        if (set(role) != {"name", "description", "baseRole", "model", "instructions", "explicit"}
                or role["name"] != spec["agents"][key]["name"] or not literal(role["name"])
                or not (literal(role["description"]) or
                        (role["description"] is None and key == "repository-scope-assessor"))
                or role["description"] == ""):
            raise ValueError("Invalid role identity or description")
        if role["baseRole"] not in ("code-review", "senior-developer", "product-manager", "technical-writer", "custom") or (
                role["model"] not in model["models"]):
            raise ValueError("Unsupported base role or model selection")
        explicit = role["explicit"]
        private_integrations = {
            "advisory-private-designer": ["advisory-screenshot-reader"],
            "advisory-intake-security-assessor": ["advisory-intake-case-reader"],
        }.get(key, [])
        if role["model"] != ("advisory-vision" if private_integrations else "project-default"):
            raise ValueError("Unexpected role model assignment")
        if (not isinstance(explicit, dict) or set(explicit) != set(EXPLICIT)
                or not all(unique_strings(explicit[field]) for field in EXPLICIT)
                or set(explicit["tools"]) - model["tools"].keys()
                or explicit["integrations"] != private_integrations
                or explicit["credentials"]):
            raise ValueError("Missing, duplicate or unmapped role grant")
        if explicit["skills"] != ([SKILL] if key == SECURE else []):
            raise ValueError("Skill attachment drift")
        text = role["instructions"]
        if key == SECURE:
            if "activate-skill" not in explicit["tools"] or not isinstance(text, list):
                raise ValueError("Missing skill activation or instruction template")
            slots = prompt_slots(dict(formatVersion=1, key=key, lines=[text]), key)
            if slots != ["skill", "repository", "revision", "complete-task", "quit-workflow"]:
                raise ValueError("Invalid Secure Coding instruction bindings")
        elif not literal(text) or not text.strip():
            raise ValueError("Invalid role instructions")
    return model["roles"]


def assignments(worker, prompts, role):
    """Keep task configuration and prompt references on the consuming step."""
    uses = []
    for step in worker["steps"]:
        members = step.get("roles", [step.get("role")])
        if role not in members:
            continue
        key = step["key"]
        if step["kind"] not in ("agent", "agent-session") or members.count(role) != 1:
            raise ValueError("Ambiguous role assignment")
        # Only structured prompt slots are classified. An opaque prompt has unknown mentions.
        references = None
        if "prompt" in step:
            slots = prompt_slots(prompts[step["prompt"]], step["prompt"])
            references = sorted(set(slots) - set(step.get("inputs", [])) - {"runner", "parent-routes", "original-comment"})
        use = dict(step=key, kind=step["kind"], members=members, promptMentions=references,
                   stepEffects=step.get("effects", []))
        if step["kind"] == "agent-session":
            use["session"] = {k: step[k] for k in SESSION}
        uses.append(use)
    return uses


def role_graph(spec, model, key, workers, prompts):
    role = model["roles"][key]
    consumers = {k: assignments(worker, prompts, key) for k, worker in workers.items()}
    consumers = {k: uses for k, uses in consumers.items() if uses}
    expected = {k for k, row in spec["workflows"].items() if key in row["agents"]}
    if set(consumers) != expected or sorted(spec["agents"][key]["usedBy"]) != sorted(expected):
        raise ValueError("Unexpected role consumer")
    callers = sorted(k for k, row in spec["orchestrations"].items() if expected.intersection(row["workflows"]))
    return dict(formatVersion=1, key=key, role=role, consumers=consumers,
                toolCapabilities={t: model["tools"][t] for t in role["explicit"]["tools"]},
                skills={s: model["skills"][s] for s in role["explicit"]["skills"]},
                callers=callers, effectiveAccess=dict.fromkeys(UNVERIFIED, "unknown"))


def resolve(spec, model, worker, prompts):
    """The Review pilot also supports a focused contract check."""
    definitions(spec, model)
    return role_graph(spec, model, ROLE, {REVIEW: worker}, prompts["prompts"])


def resolve_all(spec, model, tasks, workers, prompts):
    roles = definitions(spec, model)
    expected = {k for k, row in spec["workflows"].items() if row["agents"]}
    if (set(tasks) != {"formatVersion", "workflows"} or type(tasks["formatVersion"]) is not int
            or tasks["formatVersion"] != 1 or workers.keys() & tasks["workflows"].keys()
            or workers.keys() | tasks["workflows"].keys() != expected):
        raise ValueError("Incomplete or duplicate workflow task coverage")
    combined = dict(workers)
    for key, steps in tasks["workflows"].items():
        recorded = spec["workflows"][key]
        order = [s for s in recorded["executionOrder"] if s["kind"] in ("agent", "agent-session")]
        if [dict(key=s["key"], kind=s["kind"]) for s in steps] != order:
            raise ValueError("Agent task order changed")
        used = []
        for step in steps:
            if step["kind"] == "agent":
                if set(step) != {"key", "kind", "role"}:
                    raise ValueError("Unexpected direct agent task")
                members = [step["role"]]
            else:
                if (set(step) != {"key", "kind", "roles", *SESSION}
                        or type(step["maxMinutes"]) is not int or step["maxMinutes"] <= 0
                        or not literal(step["goal"]) or not step["goal"].strip()
                        or not unique_strings(step["stopSignals"]) or not step["stopSignals"]
                        or type(step["listenToComments"]) is not bool or type(step["keepOpen"]) is not bool):
                    raise ValueError("Invalid agent session settings")
                members = step["roles"]
            if not members or not unique_strings(members) or set(members) - roles.keys():
                raise ValueError("Invalid agent assignment")
            used.extend(members)
        if list(dict.fromkeys(used)) != recorded["agents"]:
            raise ValueError("Workflow participant drift")
        combined[key] = dict(steps=steps)
    return {k: role_graph(spec, model, k, combined, prompts) for k in roles}


def compare_fixture(graph, fixture):
    """Compare a synthetic task's reported capabilities. Never update runtime evidence."""
    fields = {"role", "workflow", "step", "tools", "access", "model", "skills"}
    probes = {"shell", "files", "network", "environment", "memory", "scratchpads", "credentials"}
    if (set(fixture) != fields or fixture["role"] != graph["key"]
            or not any(u["step"] == fixture["step"]
                       for u in graph["consumers"].get(fixture["workflow"], []))):
        raise ValueError("Fixture does not describe this role assignment")
    access = fixture["access"]
    if (not isinstance(access, dict) or set(access) - probes
            or any(type(value) is not bool for value in access.values())):
        raise ValueError("Only presence checks are allowed")
    tools, skills = fixture["tools"], fixture["skills"]
    if (not unique_strings(tools) or not isinstance(skills, dict)
            or not all(re.fullmatch("[0-9a-f]{40}", ref) for ref in skills.values())):
        raise ValueError("Invalid fixture tool or skill inventory")
    explicit = set(graph["role"]["explicit"]["tools"])
    expected = {k: v["revision"] for k, v in graph["skills"].items()}
    return dict(evidence="synthetic", deployable=False,
                extraTools=sorted(set(tools) - explicit), missingTools=sorted(explicit - set(tools)),
                skillDifferences=sorted(k for k in expected.keys() | skills.keys() if expected.get(k) != skills.get(k)),
                modelMatches=fixture["model"] == graph["role"]["model"],
                access={k: "unknown" if k not in access else "available" if access[k] else "unavailable"
                        for k in sorted(probes)})
