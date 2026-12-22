// Only published assignments and handoffs establish usage. A trigger or a
// reference to another workflow in a diagram doesn't assign its participants.
window.factoryRelationships = snapshot => {
  const byName = (a, b) => a.name.localeCompare(b.name);
  const parents = Object.values(snapshot.orchestrations).sort(byName);
  function callers(workflows) {
    const groups = [];
    for (const orchestration of parents) {
      const authorization = snapshot.phaseModel.delivery[orchestration.id]?.authorization;
      const paths = [];
      for (const workflow of workflows) {
        if (authorization === workflow.id) paths.push({workflow, role: "Authorization handoff"});
        if (orchestration.allowedWorkflowIds.includes(workflow.id)) paths.push({workflow, role: "Allowed worker"});
      }
      if (paths.length) groups.push({orchestration, paths});
    }
    return groups;
  }

  const agents = new Map();
  const workflows = [...snapshot.workflows].sort(byName);
  for (const [id, agent] of Object.entries(snapshot.agents)) {
    const assigned = workflows.filter(w => agent.usedBy.includes(w.id));
    const assignments = assigned.map(workflow => ({
      workflow,
      steps: workflow.steps.flatMap((step, index) => step.agentIds.includes(id) ? [{
        number: index + 1, name: step.name, session: step.action === "agent-session",
        peers: step.agentIds.filter(other => other !== id)
      }] : [])
    }));
    agents.set(id, {id, name: agent.name, assignments, callers: callers(assigned)});
  }
  return {agents, callers};
};
