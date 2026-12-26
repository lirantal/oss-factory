const assert = require("node:assert/strict");
const { resolve } = require("node:path");

const out = resolve(process.argv[2] ?? "fac-out/issue-progress-explorer");
global.window = {};
require(resolve(out, "snapshot.js"));
require(resolve(out, "flows.js"));
require(resolve(out, "full-lanes.js"));
require(resolve(out, "swimlanes.js"));
const snapshot = window.FACTORY_SNAPSHOT;
assert.equal(snapshot.issueProgressPreview.mode, "shadow");
const { journey, ready, merge } = window.makeFactoryFlows(snapshot);
const edges = new Set(journey.edges.map(e => e.from + "/" + e.to));
for (const edge of [
  "validate-intake-security/issue-progress",
  "validate-intake-security/intake-security-hold",
  "issue-progress/scope",
  "issue-progress/bounded-triage",
  "issue-progress/bug",
  "scope/bounded-triage",
  "bounded-triage/triage",
  "bounded-triage/bug",
]) {
  assert(edges.has(edge), edge);
}
assert(!edges.has("validate-intake-security/scope"));
for (const view of [ready, merge]) {
  assert(!view.nodes.some(n => n.id === "issue-progress"));
}

const lanes = window.makeFullLanes("journey", journey);
assert(lanes.nodes.some(n => n.id === "issue-progress"));
assert(lanes.nodes.some(n => n.id === "bounded-triage"));
for (const key of ["resumeIssue", "resumeTriage"]) {
  const scene = window.deliveryExamples("journey")[key];
  scene.nodes.slice(1).forEach((step, i) => assert(edges.has(scene.nodes[i] + "/" + step)));
}
