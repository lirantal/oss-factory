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
    # Recent Overcut exports store linear workflows in execution order.
    if "flow" not in definition:
        if any(definition.get(key) for key in ("onStart", "onFailure", "onEnd")):
            raise ValueError("Unsupported workflow lifecycle steps")
        return definition["steps"]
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
    if trigger["event"] == "scheduled":
        result["cron"] = trigger["schedule"]["cronExpression"]
    if slash := trigger.get("slashCommand"):
        result.update(command="/" + slash["command"].lstrip("/"), requireMention=slash["requireMention"])
    if conditions := trigger.get("conditions"):
        result["filter"] = project_filter(conditions)
        if trigger["event"] == "issue_unlabeled":
            def removed(node):
                if node.get("field") == "label.added":
                    node["field"] = "label.removed"
                for child in node.get("and", []) + node.get("or", []):
                    removed(child)
            removed(result["filter"])
    return result


def id_map(entries):
    return {row["sourceId"]: key for key, row in entries.items()}


def project_workflow(archive, settings, agent_ids):
    workflow = archive["workflow"]
    native = workflow["definition"]
    steps = ordered_steps(native)
    # Preserve session membership and ordering, even when two steps use the same agent.
    assignments = {}
    for step in steps:
        params = step["params"]
        if step["action"] == "agent.run":
            if params.get("agentIds"):
                raise ValueError("Unexpected session members on a single-agent step")
            members = [params["agentId"]]
        elif step["action"] == "agent.session":
            if params.get("agentId"):
                raise ValueError("Unexpected single agent on a session")
            members = params["agentIds"]
        else:
            if params.get("agentId") or params.get("agentIds"):
                raise ValueError("Unexpected agent assignment on a non-agent step")
            continue
        if not isinstance(members, list) or not members or len(members) != len(set(members)):
            raise ValueError("Missing or duplicate step participant")
        assignments[step["id"]] = members
    used_ids = dict.fromkeys(agent for members in assignments.values() for agent in members)
    if set(used_ids) != {row["id"] for row in archive["refs"]["agents"]}:
        raise ValueError("Exported agent references disagree with the workflow steps")
    triggers = native["triggers"]
    if settings.get("standaloneFilterIntentionallyImpossible"):
        rules = triggers[0]["conditions"]["rules"]
        if (len(triggers) != 1 or len(rules) != 2 or triggers[0]["conditions"]["combinator"] != "and"
                or rules[0]["field"] != rules[1]["field"] or rules[0]["value"] != rules[1]["value"]
                or {rule["operator"] for rule in rules} != {"equals", "notEquals"}):
            raise ValueError("Worker must remain orchestration-only")
        triggers = []
    return {
        "name": workflow["name"].strip(),
        "triggers": [project_trigger(trigger) for trigger in triggers],
        "executionOrder": [{"key": step["id"], "kind": STEP_KINDS[step["action"]]} for step in steps],
        "agents": [agent_ids[agent] for agent in used_ids],
        "stepAgents": {key: [agent_ids[agent] for agent in members] for key, members in assignments.items()},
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
