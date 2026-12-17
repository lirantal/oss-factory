"""Project the mechanical fields of native exports into the portable manifest."""

FIELDS = {
    "source": "source",
    "context.actor.type": "actor.kind",
    "context.actor.login": "actor.login",
    "context.trigger.commentBody": "comment.body",
    "context.trigger.label": "label.added",
    "context.pullRequest.draft": "pr.draft",
    "context.repository.fullName": "repository",
    "context.pullRequest.baseBranch": "pr.baseBranch",
}
STEP_KINDS = {
    "script.run": "script",
    "agent.run": "agent",
    "agent.session": "agent-session",
    "git.clone": "clone-repository",
    "repo.identify": "identify-repository",
}
LIMITS = (
    "maxSteps", "maxRepeatsPerWorkflow", "maxActiveInstances",
    "idleTimeoutHours", "maxParallelSteps", "maxIdleHours",
)


def ordered_steps(definition):
    steps = {step["id"]: step for step in definition["steps"]}
    if len(steps) != len(definition["steps"]):
        raise ValueError("Duplicate workflow step ID")
    outgoing = {}
    for edge in definition["flow"]:
        if edge["from"] in outgoing:
            raise ValueError("Unexpected workflow branch")
        outgoing[edge["from"]] = edge["to"]
    current = ""
    result = []
    while current in outgoing:
        current = outgoing.pop(current)
        if current not in steps:
            raise ValueError(f"Missing or cyclic step {current}")
        result.append(steps.pop(current))
    if steps or outgoing:
        raise ValueError("Workflow has unreachable steps or edges")
    return result


def project_filter(condition):
    if condition.get("combinator"):
        join = condition["combinator"]
        if join not in {"and", "or"}:
            raise ValueError(f"Unsupported condition group {join}")
        return {join: [project_filter(rule) for rule in condition["rules"]]}

    field = condition["field"]
    value = condition["value"]
    if field == "context.pullRequest.draft":
        if value not in (True, False, "true", "false"):
            raise ValueError("Expected a Boolean draft predicate")
        value = value is True or value == "true"
    return {"field": FIELDS[field], "operator": condition["operator"], "value": value}


def project_trigger(trigger):
    result = {"event": trigger["event"]}
    if slash := trigger.get("slashCommand"):
        result.update(command="/" + slash["command"].lstrip("/"), requireMention=slash["requireMention"])
    if conditions := trigger.get("conditions"):
        result["filter"] = project_filter(conditions)
    return result


def id_map(entries):
    return {row["sourceId"]: key for key, row in entries.items()}


def project_workflow(archive, settings, agent_ids):
    workflow = archive["workflow"]
    native = workflow["definition"]
    steps = ordered_steps(native)
    used_ids = dict.fromkeys(
        agent for step in steps for agent in
        [step["params"].get("agentId"), *(step["params"].get("agentIds") or [])] if agent
    )
    if set(used_ids) != {row["id"] for row in archive["refs"]["agents"]}:
        raise ValueError("Exported agent references disagree with the workflow steps")
    triggers = native["triggers"]
    if settings.get("standaloneFilterIntentionallyImpossible"):
        rules = triggers[0]["conditions"]["rules"]
        if (len(triggers) != 1 or len(rules) != 2 or triggers[0]["conditions"]["combinator"] != "and"
                or rules[0]["field"] != rules[1]["field"] or rules[0]["value"] != rules[1]["value"]
                or {rule["operator"] for rule in rules} != {"equals", "notEquals"}):
            raise ValueError("Merge worker must remain orchestration-only")
        triggers = []
    return {
        "name": workflow["name"].strip(),
        "triggers": [project_trigger(trigger) for trigger in triggers],
        "executionOrder": [{"key": step["id"], "kind": STEP_KINDS[step["action"]]} for step in steps],
        "agents": [agent_ids[agent] for agent in used_ids],
        "credentials": settings["secrets"],
    }


def project_orchestration(archive, workflow_ids):
    orchestration = archive["orchestration"]
    native = orchestration["definition"]
    return {
        "name": orchestration["name"],
        "entries": [dict(project_trigger(t), first=workflow_ids[t["firstWorkflowId"]])
                    for t in native["entryTriggers"]],
        "workflows": [workflow_ids[row["id"]] for row in native["allowedWorkflows"]],
        "limits": {key: native["limits"].get(key) for key in LIMITS},
        "autoApproveThreshold": (native.get("autoApprove") or {}).get("minConfidence"),
        "gates": [gate.get("name") or gate["id"] for gate in native["gates"]],
    }
