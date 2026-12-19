const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { isDeepStrictEqual } = require("node:util");

const output = resolve(process.argv[2] ?? "explorer/dist");
global.window = {};
require(resolve(output, "snapshot.js"));
require(resolve(output, "flows.js"));

const snapshot = window.FACTORY_SNAPSHOT;
const views = window.makeFactoryFlows(snapshot);

for (const [key, view] of Object.entries(views)) {
  const ids = new Set(view.nodes.map(node => node.id));
  assert.equal(ids.size, view.nodes.length, `Duplicate node in ${key}`);
  assert(ids.has(view.initial), `Missing initial node in ${key}`);
  for (const edge of view.edges) {
    assert(ids.has(edge.from) && ids.has(edge.to), `Dangling edge in ${key}`);
  }
}
for (const workflow of snapshot.workflows) {
  assert(views.manual.nodes.some(node => node.id === workflow.id), workflow.id);
}
for (const row of Object.values(snapshot.orchestrations)) {
  const configured = views["routes-" + row.id];
  assert.equal(configured.edges.length, row.routes.length);
  for (const [index, route] of row.routes.entries()) {
    assert.equal(configured.nodes.find(node => node.id === "from-" + index).workflow.id, route.from);
    assert.equal(configured.nodes.find(node => node.id === "to-" + index).workflow.id, route.to);
  }
}
function checkGuidedViews(data, diagrams) {
  const keyFor = ({ from, to, when }) => JSON.stringify([from, to, when]);
  const nameFor = ({ from, to, when }) => `${from} -> ${to} (${when})`;
  const workflows = new Map(data.workflows.map(workflow => [workflow.id, workflow]));
  for (const name of ["journey", "ready", "merge"]) {
    const view = diagrams[name];
    const orchestration = data.orchestrations[view.orchestrationId];
    const context = `${view.title} guide in explorer/templates/flows.js`;
    const nodes = new Map(view.nodes.map(node => [node.id, node]));
    const entry = view.nodes.find(node => node.orchestration?.id === orchestration.id);
    const hasEdge = (from, to) => view.edges.some(edge => edge.from === from && edge.to === to);

    for (const id of orchestration.allowedWorkflowIds) {
      assert(view.nodes.some(node => node.workflow?.id === id), `${context} is missing workflow ${id}`);
    }

    const auth = workflows.get(view.entryWorkflowId);
    const authNode = view.nodes.find(node => node.workflow?.id === auth.id);
    assert(authNode && entry, `${context} is missing its authorization or orchestration node`);
    for (const trigger of auth.triggers) {
      assert(view.nodes.some(node => node.trigger === trigger && hasEdge(node.id, authNode.id)),
        `${context} is missing a trigger for ${auth.id}: ${JSON.stringify(trigger)}`);
    }
    assert.equal(nodes.get("scope")?.workflow?.id, "assess-repository-scope");
    assert(hasEdge("scope", "scope-stop") && !view.edges.some(edge => edge.from === "scope-stop"),
      `${context} needs a terminal scope stop`);
    assert.deepEqual(view.edges.filter(edge => edge.from === entry.id).map(edge => edge.to), ["scope"],
      `${context} must route through scope before any downstream work`);
    for (const trigger of orchestration.entryTriggers) {
      assert.equal(trigger.firstWorkflowId, "assess-repository-scope");
      assert(view.nodes.some(node => isDeepStrictEqual(node.trigger, trigger) && hasEdge(node.id, entry.id)),
        `${context} is missing an orchestration entry: ${JSON.stringify(trigger)}`);
      assert(view.nodes.some(node => node.workflow?.id === trigger.firstWorkflowId && hasEdge(entry.id, node.id)),
        `${context} must start with ${trigger.firstWorkflowId}`);
    }

    const declared = new Map(orchestration.routes.map(route => [keyFor(route), route]));
    for (const mapping of view.routeMappings) {
      const details = `${context}: ${nameFor(mapping)}`;
      assert(declared.delete(keyFor(mapping)), `${details} has a stale or duplicate route mapping`);
      assert(mapping.paths.length > 0, `${details} needs a path`);
      for (const path of mapping.paths) {
        assert(path.length > 1, `${details} needs a transition`);
        assert.equal(nodes.get(path[0])?.workflow?.id, mapping.from, `${details} starts on the wrong workflow`);
        assert.equal(nodes.get(path.at(-1))?.workflow?.id, mapping.to, `${details} ends on the wrong workflow`);
        for (const [i, from] of path.slice(0, -1).entries()) {
          const to = path[i + 1];
          assert(nodes.has(to) && (hasEdge(from, to) || nodes.get(from)?.choices?.includes(to)),
            `${details} is missing the connection ${from} -> ${to}`);
        }
      }
    }
    assert.equal(declared.size, 0,
      `${context} is missing spec routes:\n${Array.from(declared.values(), nameFor).join("\n")}`);
  }
}

checkGuidedViews(snapshot, views);

const changed = structuredClone(snapshot);
changed.orchestrations[changed.prToMerge.id].routes.push({
  from: "code-review", to: "verify-and-merge-pr-to-main", when: "fixture-new-branch",
});
const changedViews = window.makeFactoryFlows(changed);
assert(changedViews["routes-" + changed.prToMerge.id].edges.some(edge => edge.caption === "fixture new branch"));
assert.throws(() => checkGuidedViews(changed, changedViews), /missing spec routes:[\s\S]*fixture-new-branch/);

const disconnected = window.makeFactoryFlows(snapshot);
disconnected.merge.edges = disconnected.merge.edges.filter(edge => edge.from !== "merge-stale");
assert.throws(() => checkGuidedViews(snapshot, disconnected), /missing the connection merge-stale -> review/);

for (const view of ["ready", "merge"]) {
  const diagram = views[view];
  assert(diagram.nodes.some(node => node.type === "manual" && node.trigger));
  assert(diagram.nodes.some(node => node.trigger?.event === "pull_request_labeled"));
}
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-wait"));
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-done"));
console.log("Explorer graph, workflow catalog, declared routes, and guided view coverage passed.");
