"""Resolve role intent independently of the runner and of effective runtime grants."""
from fac_workflow import REVIEW, literal, prompt_slots

ROLE = "code-reviewer"
EXPLICIT = ("tools", "skills", "integrations", "credentials")
# A profile cannot attest to any of these in a running task or shared session.
UNVERIFIED = ("base-role-tools", "model-version", "shell", "files", "network", "environment",
              "memory", "scratchpads", "credentials", "delegation", "repository-access", "review-writes")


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
        slots = prompt_slots(prompts[step["prompt"]], step["prompt"])
        references = sorted(set(slots) - set(step["inputs"]) - {"runner"})
        use = dict(step=key, kind=step["kind"], members=members, promptMentions=references,
                   stepEffects=step.get("effects", []))
        if step["kind"] == "agent-session":
            use["session"] = {k: step[k] for k in ("maxMinutes", "stopSignals", "listenToComments", "keepOpen")}
        uses.append(use)
    return uses


def resolve(spec, model, worker, prompts):
    """The initial profile supports the recorded default model and no extra grants."""
    if (set(model) != {"formatVersion", "roles"} or type(model["formatVersion"]) is not int
            or model["formatVersion"] != 1 or set(model["roles"]) != {ROLE}):
        raise ValueError("Unsupported role model")
    role = model["roles"][ROLE]
    if (set(role) != {"name", "description", "baseRole", "model", "instructions", "explicit"}
            or role["name"] != spec["agents"][ROLE]["name"]
            or not all(literal(role[k]) and role[k].strip() for k in ("name", "description", "instructions"))):
        raise ValueError("Invalid role identity or text")
    if role["baseRole"] != "code-review" or role["model"] != "project-default":
        raise ValueError("Unsupported base role or model selection")
    if not isinstance(role["explicit"], dict) or set(role["explicit"]) != set(EXPLICIT):
        raise ValueError("Incomplete role access declaration")
    for field in EXPLICIT:
        if role["explicit"][field] != []:
            raise ValueError(f"Unmapped explicit role {field} require a reviewed binding")
    consumers = sorted(k for k, row in spec["workflows"].items() if ROLE in row["agents"])
    if (consumers != [REVIEW] or spec["agents"][ROLE]["usedBy"] != consumers or worker["key"] != REVIEW):
        raise ValueError("Unexpected role consumer")
    uses = assignments(worker, prompts["prompts"], ROLE)
    if [(u["step"], u["kind"]) for u in uses] != [
            (REVIEW, "agent-session"), ("optimize-review-item", "agent"), ("submit-review", "agent-session")]:
        raise ValueError("Code Reviewer use changed")
    return dict(formatVersion=1, key=ROLE, role=role, consumers={REVIEW: uses},
                callers=sorted(worker["callers"]), effectiveAccess=dict.fromkeys(UNVERIFIED, "unknown"))
