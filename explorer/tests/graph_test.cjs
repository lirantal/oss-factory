const assert = require("node:assert/strict");
const { resolve } = require("node:path");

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
for (const view of ["ready", "merge"]) {
  const diagram = views[view];
  assert(diagram.nodes.some(node => node.type === "manual" && node.trigger));
  assert(diagram.nodes.some(node => node.trigger?.event === "pull_request_labeled"));
}
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-wait"));
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-done"));
console.log("Explorer graph, workflow catalog, and declared routes passed.");
