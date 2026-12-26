const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { isDeepStrictEqual } = require("node:util");

const output = resolve(process.argv[2] ?? "explorer/dist");
global.window = {};
require(resolve(output, "snapshot.js"));
require(resolve(output, "flows.js"));
require(resolve(output, "relationships.js"));

const snapshot = window.FACTORY_SNAPSHOT;
const views = window.makeFactoryFlows(snapshot);

// Check the direct participants, distinct workflow members and reverse links independently.
for (const w of snapshot.workflows) {
  for (const step of w.steps) {
    if (step.action === "agent") assert.equal(step.agentIds.length, 1);
    else if (step.action === "agent-session") assert(step.agentIds.length > 0);
    else assert.deepEqual(step.agentIds, []);
    assert.equal(new Set(step.agentIds).size, step.agentIds.length);
  }
  assert.deepEqual([...new Set(w.steps.flatMap(s => s.agentIds))], w.agentIds, w.id);
  assert.deepEqual(w.agentIds.map(id => snapshot.agents[id].name), w.agents, w.id);
}
for (const [id, agent] of Object.entries(snapshot.agents)) {
  const consumers = snapshot.workflows.filter(w => w.agentIds.includes(id)).map(w => w.id);
  assert.deepEqual([...agent.usedBy].sort(), consumers.sort(), id);
}

const usage = window.factoryRelationships(snapshot).agents;
assert.deepEqual([...usage.keys()], Object.keys(snapshot.agents));
const reviewer = usage.get("code-reviewer");
assert.deepEqual(reviewer.assignments.map(a => a.workflow.id), ["code-review"]);
assert.deepEqual(reviewer.assignments[0].steps, [
  {number: 4, name: "code-review", session: true, peers: []},
  {number: 5, name: "optimize-review-item", session: false, peers: []},
  {number: 6, name: "submit-review", session: true, peers: ["senior-developer", "technical-writer"]}
]);
assert.deepEqual(reviewer.callers.map(c => c.orchestration.id).sort(),
  ["issue-to-pr-implementation", "pr-to-merge", "pr-to-ready", "standalone-review"]);
const senior = usage.get("senior-developer");
const issuePaths = senior.callers.filter(c => c.orchestration.id === "issue-to-pr-implementation");
assert.equal(issuePaths.length, 1);
assert.deepEqual(issuePaths[0].paths.map(p => p.workflow.id).sort(),
  ["break-down-ticket", "bug-verification", "code-review", "generate-requirements", "generate-technical-design-proposal"]);
assert.deepEqual(usage.get("devops-engineer").assignments, []);
assert.deepEqual(usage.get("devops-engineer").callers, []);

// Intake is currently a script. Simulate an agent on it to exercise both roles.
const fixture = structuredClone(snapshot);
const intake = fixture.workflows.find(w => w.id === "github-issue-intake");
intake.steps.push({name: "check", action: "agent", agentIds: ["code-reviewer"]});
fixture.agents["code-reviewer"].usedBy.push(intake.id);
const simulated = window.factoryRelationships(fixture).agents.get("code-reviewer");
const rolesFor = id => simulated.callers.find(c => c.orchestration.id === id).paths
  .map(p => [p.workflow.id, p.role]).sort();
assert.deepEqual(rolesFor("issue-to-pr-implementation"),
  [["code-review", "Allowed worker"], [intake.id, "Authorization handoff"]]);
assert.deepEqual(rolesFor("standalone-review"),
  [["code-review", "Allowed worker"], [intake.id, "Allowed worker"]]);

for (const [key, view] of Object.entries(views)) {
  const ids = new Set(view.nodes.map(node => node.id));
  assert.equal(ids.size, view.nodes.length, `Duplicate node in ${key}`);
  assert(ids.has(view.initial), `Missing initial node in ${key}`);
  for (const edge of view.edges) {
    assert(ids.has(edge.from) && ids.has(edge.to), `Dangling edge in ${key}`);
  }
}
// Leave room for the selection ring between adjacent routing cards.
const routingRegion = views.journey.regions.routing;
const routing = views.journey.nodes.filter(n => n.y >= routingRegion.y
  && n.y < routingRegion.y + routingRegion.height && n.layer !== "analysis-off");
for (const upper of routing) {
  for (const lower of routing) {
    if (upper.y >= lower.y || upper.x + upper.width <= lower.x || lower.x + lower.width <= upper.x) continue;
    assert(lower.y - upper.y - upper.height >= 14, `Crowded routing cards: ${upper.id}, ${lower.id}`);
  }
}
for (const workflow of snapshot.workflows) {
  assert(views.manual.nodes.some(node => node.id === workflow.id), workflow.id);
}
for (const row of Object.values(snapshot.orchestrations)) {
  const configured = views["routes-" + row.id];
  const standalone = row.id.startsWith("standalone-");
  const scoped = row.id === "standalone-review";
  assert.equal(configured.edges.length, row.routes.length + (standalone ? row.entryTriggers.length + (scoped ? 3 : 2) : 0));
  if (standalone) {
    assert.equal(configured.standalone, true);
    assert.deepEqual(row.allowedWorkflowIds, ["github-issue-intake", ...row.routes.map(r => r.to)]);
    assert.equal(row.routes[0].from, "github-issue-intake");
    assert(row.entryTriggers.every(t => t.firstWorkflowId === row.routes[0].from));
    for (const t of row.entryTriggers) {
      const start = configured.nodes.find(n => isDeepStrictEqual(n.trigger, t));
      assert(start && configured.edges.some(e => e.from === start.id && e.to === "from-0"), row.id);
    }
    assert.deepEqual(configured.edges.filter(e => e.from === "from-0").map(e => e.to), ["to-0", "denied"]);
    if (scoped) {
      assert.deepEqual(row.allowedWorkflowIds, ["github-issue-intake", "assess-repository-scope", "code-review"]);
      assert.deepEqual(configured.edges.filter(e => e.from === "to-0").map(e => e.to), ["to-1", "scope-stop"]);
      assert(!configured.edges.some(e => e.from === "scope-stop"));
    }
    assert(configured.edges.some(e => e.from === (scoped ? "to-1" : "to-0") && e.to === "outcome"));
    assert(!configured.edges.some(e => e.from === "denied" || e.from === "outcome"));
    assert(configured.nodes.find(n => n.id === "outcome").title, row.id);
    const worker = snapshot.workflows.find(w => w.id === row.routes.at(-1).to);
    assert(worker.orchestrationOnly);
    assert(row.entryTriggers.every(t => worker.requestTriggers.some(x => isDeepStrictEqual(t, x))));
  }
  for (const [index, route] of row.routes.entries()) {
    assert.equal(configured.nodes.find(node => node.id === (scoped && index === 1 ? "to-0" : "from-" + index)).workflow.id, route.from);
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
    const first = orchestration.entryTriggers[0].firstWorkflowId;
    assert.deepEqual(view.edges.filter(edge => edge.from === entry.id).map(edge => edge.to),
      [first === "collect-intake-security" ? first : "scope"],
      `${context} must follow the registered intake entry`);
    if (first === "collect-intake-security") {
      assert(hasEdge(first, "assess-intake-security"));
      assert(hasEdge("assess-intake-security", "validate-intake-security"));
      const next = view.orchestrationId === snapshot.orchestration.id && snapshot.issueProgressPreview ? "issue-progress" : "scope";
      assert(hasEdge("validate-intake-security", next));
      if (next === "issue-progress") assert(hasEdge(next, "scope"));
      assert(hasEdge("validate-intake-security", "intake-security-hold"));
    }
    for (const trigger of orchestration.entryTriggers) {
      assert.equal(trigger.firstWorkflowId, first);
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
assert(views.ready.nodes.find(n => n.id === "pr-branch").detail.includes(snapshot.routing.patch));
assert(views.ready.edges.some(e => e.from === "pr-branch" && e.to === "pr-stale"));
assert(!views.ready.edges.some(e => e.from === "pr-stale"));
assert.equal(views.pr.nodes.find(n => n.id === "scan").detail, snapshot.routing.scan);
assert.equal(views.pr.nodes.find(n => n.id === "verify").detail, snapshot.routing.security);
assert.match(snapshot.intake.firstOpening, /event URL, creation time and actor/);
assert(views.journey.nodes.find(n => n.id === "opened").detail.includes(snapshot.intake.firstOpening));
assert.equal(snapshot.intake.reopen.automatic, "skip");
assert.equal(snapshot.intake.reopen.writeLabels, false);
assert(views.journey.edges.some(e => e.from === "intake" && e.to === "reopen-stop"));
assert(!views.journey.edges.some(e => e.from === "reopen-stop"));
assert(views.journey.edges.some(e => e.from === "intake" && e.to === "advisory-stop"));
assert(!views.journey.edges.some(e => e.from === "advisory-stop"));

const changed = structuredClone(snapshot);
changed.orchestrations[changed.prToMerge.id].routes.push({
  from: "code-review", to: "verify-and-merge-pr-to-main", when: "fixture-new-branch",
});
const changedViews = window.makeFactoryFlows(changed);
assert(changedViews["routes-" + changed.prToMerge.id].edges.some(edge => edge.caption === "fixture new branch"));
assert.throws(() => checkGuidedViews(changed, changedViews), /missing spec routes:[\s\S]*fixture-new-branch/);

const disconnected = window.makeFactoryFlows(snapshot);
disconnected.merge.edges = disconnected.merge.edges.filter(edge => edge.from !== "repair");
assert.throws(() => checkGuidedViews(snapshot, disconnected), /missing the connection repair -> pr-branch/);

for (const view of ["ready", "merge"]) {
  const diagram = views[view];
  assert(diagram.nodes.some(node => node.type === "manual" && node.trigger));
  assert(diagram.nodes.some(node => node.trigger?.event === "pull_request_labeled"));
}
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-wait"));
assert(views.merge.edges.some(edge => edge.from === "merge-ci" && edge.to === "merge-done"));
console.log("Explorer graph, workflow catalog, declared routes, and guided view coverage passed.");

for (const [event, check, worker] of [
  ["pr-open", "review-access", "review"], ["merge", "scan-access", "scan"],
]) {
  const { nodes, edges } = views.pr;
  assert(nodes.find(n => n.id === event)?.trigger);
  assert.equal(nodes.find(n => n.id === check)?.workflow.id, snapshot.intake.workflow);
  assert(edges.some(e => e.from === event && e.to === check));
  assert(edges.some(e => e.from === check && e.to === worker));
}

// Replay public event shapes against the portable projection of native filters.
const requests = Object.values(snapshot.orchestrations)
  .filter(q => q.id.startsWith("standalone-"))
  .flatMap(q => q.entryTriggers.map(trigger => ({ id: q.id, trigger })));
function select(event, fields) {
  return requests.filter(({ trigger }) => trigger.event === event &&
    trigger.conditions.join === "and" && trigger.conditions.rules.every(rule => {
      const value = fields[rule.field];
      if (rule.operator === "matches") return typeof value === "string" && new RegExp(rule.value).test(value);
      return rule.operator === "equals" && value === rule.value;
    })).map(row => row.id);
}
const user = { source: "Github", "actor.kind": "User", repository: "lirantal/paperlens" };
const commands = {
  issue: ["triage", "pr", "requirements", "bug-rca", "breakdown", "design", "security-verify"],
  pull_request: ["review", "fix-review", "security-verify", "security-scan"],
};
assert.equal(requests.length, 17);
for (const [kind, ops] of Object.entries(commands)) {
  for (const op of ops) {
    const match = (body, values = {}) => select(kind + "_commented", { ...user, "comment.body": body, ...values });
    for (const suffix of ["", " focus on error handling", "\nA & B\nC"]) {
      assert.deepEqual(match("/" + op + suffix), ["standalone-" + op]);
    }
    for (const body of ["/" + op + "-other", "text /" + op, "/" + op + "/review"]) {
      assert.deepEqual(match(body), []);
    }
    assert.deepEqual(match("/" + op, { "actor.kind": "Bot" }), []);
    assert.deepEqual(match("/" + op, { source: "Gitlab" }), []);
    if (op.startsWith("security-")) assert.deepEqual(match("/" + op, { repository: "other/project" }), []);
  }
}
for (const op of ["requirements", "bug-rca", "design", "breakdown"]) {
  const label = "needs-" + (op === "bug-rca" ? "rca" : op);
  const fields = { ...user, "label.added": label };
  assert.deepEqual(select("issue_labeled", fields), ["standalone-" + op]);
  assert.deepEqual(select("issue_labeled", { ...fields, "actor.kind": "Bot" }), []);
  assert.deepEqual(select("issue_unlabeled", fields), []);
}
assert.deepEqual(select("pull_request_opened", { ...user, "pr.draft": false }), ["standalone-review"]);
assert.deepEqual(select("pull_request_opened", { ...user, "pr.draft": true }), []);
for (const suite of [require("../../spec/standalone-review-cases.json"),
                     require("../../spec/standalone-triage-cases.json")]) {
  for (const example of suite.cases) {
    const fields = { ...suite.request, ...example.request };
    const matches = select(fields.event, fields).filter(id => id === suite.job);
    assert.deepEqual(matches, example.expect === "skip" ? [] : [suite.job], suite.job + "/" + example.name);
  }
}
const merged = { ...user, "pr.baseBranch": "main" };
assert.deepEqual(select("pull_request_merged", merged), ["standalone-security-scan-merged"]);
assert.deepEqual(select("pull_request_merged", { ...merged, "pr.baseBranch": "other" }), []);
assert.deepEqual(select("pull_request_merged", { ...merged, repository: "other/project" }), []);
console.log("Standalone command, label and automatic event filters passed.");

// Adding context must preserve the full guide, including route and inspector metadata.
require(resolve(output, "pr-layers.js"));
const tracks = ["factory", "ci", "governance", "post"];
for (const key of ["ready", "merge", "journey"]) {
  const guide = views[key];
  const issue = key === "journey";
  for (let mask = 1; mask < 16; mask++) {
    if (issue && !(mask & 1)) continue;
    const selected = tracks.filter((_, i) => mask & (1 << i));
    const flow = window.makePRLayers(snapshot, guide, selected);
    const ids = new Set(flow.nodes.map(n => n.id));
    assert.equal(ids.size, flow.nodes.length);
    assert(ids.has(flow.initial));
    if (mask === 1) {
      assert.equal(flow, guide);
      continue;
    }
    if (selected.includes("factory")) {
      for (const field of ["nodes", "edges", "bands"]) {
        assert.deepEqual(flow[field].slice(0, guide[field].length), guide[field]);
      }
    }
    for (const [i, id] of ["review", "ci", "rules", "landed"].entries()) {
      assert.equal(ids.has(id), selected.includes(tracks[i]));
    }
    for (const n of flow.nodes.filter(n => n.context)) {
      assert(n.title && n.detail, n.id);
      assert(n.x >= 0 && n.y >= 0 && n.x + n.width <= flow.width && n.y + n.height <= flow.height);
      for (const other of flow.nodes) {
        if (n === other) continue;
        assert(n.x + n.width + 12 <= other.x || other.x + other.width + 12 <= n.x ||
          n.y + n.height + 12 <= other.y || other.y + other.height + 12 <= n.y, n.id + "/" + other.id);
      }
    }
    for (const edge of flow.edges) {
      assert(ids.has(edge.from) && ids.has(edge.to));
      assert.notEqual(edge.to, "landed");
    }
    for (const scene of Object.values(flow.scenes)) {
      for (const id of scene.nodes) assert(ids.has(id), id);
    }
    const targets = id => flow.edges.filter(e => e.from === id).map(e => e.to);
    if (ids.has("ci")) {
      assert.deepEqual(targets("head"), ["ci", "checks"]);
      for (const id of targets("head")) assert.deepEqual(targets(id), ["results"]);
      assert.deepEqual(targets("results"), issue || !ids.has("review") ? [] :
        ["verifyCI"]);
      if (issue) assert(targets("create").includes("head"));
      const { nodes, restart } = flow.scenes.changed;
      for (const revision of [nodes.slice(0, restart), nodes.slice(restart)]) {
        for (const id of ["head", "ci", "checks", "results"]) assert(revision.includes(id));
        if (ids.has("review")) assert(revision.includes("review"));
      }
    }
    if (issue) assert.equal(flow.regions.delivery.y + flow.regions.delivery.height, flow.height);
    if (ids.has("landed")) assert.deepEqual(flow.scenes["scan-target"].nodes, ["landed", "scan-target"]);
  }
}
console.log("All 38 delivery layer selections passed.");

require(resolve(output, "swimlanes.js"));
require(resolve(output, "full-lanes.js"));
let selections = 0;
for (const key of ["journey", "ready", "merge"]) {
  const guide = views[key];
  for (let mask = 1; mask < 16; mask += 2) {
    const visible = tracks.filter((_, i) => mask & (1 << i));
    const full = window.makePRLayers(snapshot, guide, visible);
    const make = name => window.makeSwimlanes(key, full, name);
    const first = make("unknown");
    assert.equal(first.scenario, "normal");
    assert.equal(first.initial, { journey: "command", ready: "pr-command", merge: "merge-command" }[key]);
    for (const name of Object.keys(first.scenarios)) {
      const lanes = make(name);
      const ids = new Set(lanes.nodes.map(n => n.id));
      const has = (from, to) => lanes.edges.some(e => e.from === from && e.to === to);
      assert(ids.has(lanes.initial));
      assert.equal(ids.size, lanes.nodes.length);
      assert.equal(lanes.scenario, name);
      for (const [i, n] of lanes.nodes.entries()) {
        assert(n.title && n.kicker && n.note && n.type, key + "/" + name + "/" + n.id);
        assert(n.x >= 0 && n.y >= 0 && n.x + n.width <= lanes.width && n.y + n.height <= lanes.height);
        for (const other of lanes.nodes.slice(i + 1)) {
          if (n.y === other.y) assert(n.x + n.width < other.x, n.id + "/" + other.id);
        }
      }
      for (const e of lanes.edges) assert(ids.has(e.from) && ids.has(e.to) && e.caption);
      if (ids.has("head")) {
        assert(visible.includes("ci") && has("head", "ci") && has("ci", "results"));
        if (key === "journey") {
          assert.equal(has("create", "head"), ids.has("create"));
          assert(!lanes.edges.some(e => e.from === "results"));
        } else {
          assert(lanes.edges.some(e => e.from === "results" && e.type === "manual"));
        }
      }
      if (["denied", "outside", "unclear", "held", "reopened", "advisory"].includes(name)) {
        assert(!ids.has("review") && !ids.has("create"));
      }
      if (["stale", "patch", "limit", "pending", "blocked"].includes(name) && !(key === "merge" && name === "stale")) {
        assert(!ids.has("landed") && !ids.has("merge-done") && !ids.has("pr-done"));
      }
      if (key === "journey" && name === "normal") assert(has("reuse", "reuse-handoff") && has("reuse-handoff", "create") && has("create", "review"));
      if (key === "journey" && ["bug", "verified", "unverified"].includes(name)) {
        assert(has("decide", "bug"));
        if (name === "bug") assert(has("bug", "rca"));
        if (name === "verified") assert(has("bug", "reuse") && ids.has("create"));
        if (name === "unverified") assert(has("bug", "wait") && !ids.has("create") && !ids.has("rca"));
      }
      if (key === "journey" && ["alreadyFixed", "resolvedRca"].includes(name)) {
        assert(has(name === "alreadyFixed" ? "bug" : "rca", "resolved"));
        assert(!ids.has("create") && !ids.has("design") && !ids.has("review"));
      }
      if (name === "security") assert(has("review", "verify") && has("verify", "done"));
      if (name === "existing") assert(!ids.has("create"));
      if (key === "ready") assert(!ids.has("merge-done"));
      if (key === "merge" && ids.has("merge-done")) assert(lanes.edges.some(e => e.from.startsWith("merge-ci") && e.to === "merge-done"));
      selections++;
    }
  }
}
for (const from of ["design-handoff", "reuse-handoff", "rca-handoff"]) {
  assert(views.journey.edges.some(e => e.from === from && e.to === "create"));
}
console.log("Swimlane scenarios and layer combinations passed:", selections);

require(resolve(output, "components.js"));
const { kind, labels, contracts, matches, transition, relations, stepExpansion, edgePoints, edgeCaption } = window.factoryComponents;
let expansions = 0;
function checkRoutes(flow, visible, fold) {
  const sources = new Map(visible.map(n => [n.id, n]));
  for (const open of [null, ...visible.filter(n => n.workflow)]) {
    const change = open && stepExpansion(open);
    if (change) expansions++;
    const adjust = y => y + (change && y >= change.at ? change.extra : 0)
      - (fold && y >= fold.at ? fold.amount : 0);
    const nodes = visible.map(n => ({ ...n, y: adjust(n.y), baseHeight: n.height,
      height: n.height + (n === open ? change.extra : 0) }));
    const byId = new Map(nodes.map(n => [n.id, n]));
    const captions = [], segments = [], tips = [];
    for (const edge of flow.edges) {
      const a = byId.get(edge.from), b = byId.get(edge.to);
      if (!a || !b) continue; // Folded alternatives have no visible connectors.
      const name = (open?.id ?? "collapsed") + ": " + a.id + " → " + b.id;
      const points = edgePoints(edge, a, b, sources.get(a.id), adjust);
      const box = edgeCaption(transition(edge, a, b), points, adjust);
      if (box) captions.push({ ...box, edge, name });
      const [x, y] = points.at(-1);
      for (const tip of tips) {
        assert(Math.hypot(x - tip.x, y - tip.y) >= 11, name + " shares an arrowhead with " + tip.name);
      }
      tips.push({ x, y, name });
      for (let i = 1; i < points.length; i++) {
        const [u,v] = points[i-1], [w,z] = points[i];
        assert(u === w || v === z, name + " diagonal");
        if (u === w && v === z) continue;
        const left = Math.min(u,w), right = Math.max(u,w), top = Math.min(v,z), bottom = Math.max(v,z);
        for (const n of nodes) {
          assert(right <= n.x || left >= n.x+n.width || bottom <= n.y || top >= n.y+n.height,
            name + " crosses " + n.id);
        }
        // Perpendicular crossings are allowed. Stacked runs hide one route behind another.
        for (const s of segments) {
          if (s.edge === edge) continue;
          if (left === right && s.left === s.right && left === s.left)
            assert(bottom <= s.top || top >= s.bottom, name + " overlaps " + s.name);
          if (top === bottom && s.top === s.bottom && top === s.top)
            assert(right <= s.left || left >= s.right, name + " overlaps " + s.name);
        }
        segments.push({ left, right, top, bottom, name, edge });
      }
    }
    if (flow.branched && !flow.byActor && byId.has("pr-stale"))
      assert(captions.some(c => c.text === "Unverified"));
    for (const box of captions) {
      // Include the caption background and Pencil's offset stroke.
      const clear = (left, right, top, bottom) => right <= box.x - box.width/2 - 4 ||
        left >= box.x + box.width/2 + 4 || bottom <= box.y - 14 || top >= box.y + 14;
      for (const s of segments) {
        if (s.edge !== box.edge) assert(clear(s.left, s.right, s.top, s.bottom), s.name + " crosses " + box.text);
      }
      for (const n of nodes) assert(clear(n.x, n.x+n.width, n.y, n.y+n.height), box.name + " label crosses " + n.id);
      for (const other of captions) {
        if (other !== box) assert(clear(other.x - other.width/2, other.x + other.width/2, other.y - 10, other.y + 10),
          box.text + " overlaps " + other.text);
      }
    }
  }
}
function checkCardSpacing(nodes) {
  for (const [i, a] of nodes.entries()) {
    for (const b of nodes.slice(i + 1)) {
      assert(a.x + a.width + 40 <= b.x || b.x + b.width + 40 <= a.x ||
        a.y + a.height + 52 <= b.y || b.y + b.height + 52 <= a.y, a.id + " too close to " + b.id);
    }
  }
}
for (const key of ["journey", "ready", "merge"]) {
  for (let mask = 1; mask < 16; mask++) {
    if (key === "journey" && !(mask & 1)) continue;
    const base = window.makePRLayers(snapshot, views[key], tracks.filter((_, i) => mask & (1 << i)));
    const graph = window.makeFullLanes(key, base);
    checkCardSpacing(graph.nodes.filter(n => !n.layer?.endsWith("-off")));
    const byId = new Map(graph.nodes.map(n => [n.id, n]));
    assert.equal(byId.size, graph.nodes.length);
    for (const n of base.nodes) assert(byId.has(n.id), n.id);
    for (const e of base.edges) {
      const grouped = ["issue-progress", "bounded-triage"].includes(e.from)
        && ["bug", "design", "requirements", "breakdown"].includes(e.to);
      assert(graph.edges.some(x => x.from === e.from && x.to === (grouped ? "decide" : e.to)));
    }
    for (const n of graph.nodes) {
      const lane = graph.bands.find(b => b.text === n.lane);
      assert(lane && lane.tone && n.y >= lane.top && n.y + n.height <= lane.top + lane.height);
      assert(n.x >= 0 && n.x + n.width <= graph.width);
    }
    for (const analysis of key === "journey" ? [true, false] : [true]) {
      for (const review of key === "journey" ? [true, false] : [true]) {
        const layers = { analysis, review, "analysis-off": !analysis, "review-off": !review };
        checkRoutes(graph, graph.nodes.filter(n => !n.layer || layers[n.layer]), !analysis && graph.fold);
      }
    }
  }
}
console.log("Full swimlane routes, condition labels and connector clearance passed.");

// The two projections must describe the same visits, including repeated
// workflow invocations. Test narrow, intermediate and wide canvas layouts.
for (const worker of snapshot.workflows) {
  assert(contracts[worker.id], "Missing input/output description for " + worker.id);
  const card = { workflow: worker };
  assert.equal(matches(card, "agent"), worker.steps.some(s => s.action.startsWith("agent")));
  assert.equal(matches(card, "script"), worker.steps.some(s => s.action === "script"));
}
function checkLayout(flow) {
  const index = new Map(flow.nodes.map(n => [n.id,n]));
  assert.equal(index.size, flow.nodes.length);
  checkCardSpacing(flow.nodes);
  for (const n of flow.nodes) {
    assert(labels[kind(n)], n.id);
    assert(n.lane && n.x >= 0 && n.y >= 0 && n.x+n.width <= flow.width && n.y+n.height <= flow.height);
  }
  for (const edge of flow.edges) {
    const a = index.get(edge.from), b = index.get(edge.to);
    assert(a && b);
    const semantic = transition(edge, a, b);
    assert(relations[semantic.type]);
  }
  checkRoutes(flow, flow.nodes);
}
let layouts = 0;
for (const key of ["journey", "ready", "merge"]) {
  const guide = window.makePRLayers(snapshot, views[key], tracks);
  const full = window.makeFullLanes(key,guide);
  assert.equal(kind(full.nodes.find(n => n.id === "scope")), "mixed");
  assert.equal(kind(full.nodes.find(n => n.id === "review")), "mixed");
  assert.equal(kind(full.nodes.find(n => n.id === (key === "journey" ? "intake" : key === "ready" ? "prAuth" : "mergeAuth"))), "script");
  const examples = window.deliveryExamples(key);
  if (key === "ready") {
    const runs = examples.limit.nodes.filter(id => ["scope", "review", "fix", "deliver", "verifyCI", "collect-intake-security", "assess-intake-security", "validate-intake-security"].includes(id));
    const checks = runs.filter(id => id === "verifyCI").length;
    assert.equal(checks, 6);
    assert.equal(runs.length + checks, snapshot.prToReady.limits.steps); // one pending recheck per head
    assert.equal(checks * 2, snapshot.prToReady.limits.repeats);
    assert(runs.every((id,i) => id !== "review" || runs[i-1] === "verifyCI"));
    assert.equal(runs.filter(id => id === "review").length, 6);
    assert.equal(runs.filter(id => id === "fix").length, 5);
    assert.equal(runs.at(-1), "review");
  }
  const all = {...examples, ...guide.scenes};
  for (const columns of [1,2,3,4,5]) {
    const actors = window.byActor(full, columns);
    checkLayout(actors);
    const visible = full.nodes.filter(n => !n.layer?.endsWith("-off"));
    assert.deepEqual(new Set(actors.nodes.map(n => n.id)), new Set(visible.map(n => n.id)));
    for (const [id,example] of Object.entries(all)) {
      const single = window.makeSwimlanes(key, guide, id, columns);
      const grouped = window.byActor(single, columns);
      for (const flow of [single,grouped]) {
        checkLayout(flow);
        const ids = flow.visits.map(visit => flow.nodes.find(n => n.id === visit).ref);
        assert.deepEqual(ids, example.nodes, key + "/" + id);
        if (examples[id]) {
          for (let i = 1; i < ids.length; i++) {
            const grouped = ["issue-progress", "bounded-triage"].includes(ids[i-1])
              && ["bug", "design", "requirements", "breakdown"].includes(ids[i]);
            assert(full.edges.some(e => e.from === ids[i-1] && e.to === (grouped ? "decide" : ids[i])));
            assert(flow.edges.some(e => e.from === flow.visits[i-1] && e.to === flow.visits[i]));
          }
        }
        layouts++;
      }
    }
  }
}
console.log("Cross-mode routes, component roles and responsive layouts passed:", layouts);
console.log("Expanded workflow routing checks passed:", expansions);

// The phase canvas uses a curated layout. Fail on workflow drift or missing explanations.
require(resolve(output, "phase-model.js"));
{
  const { W, R } = window.phasePlan(snapshot);
  // The hand-drawn Issue route map uses these station positions.
  assert.deepEqual(W.map(w => w.id), [
    "github-issue-intake",
    ...["collect-intake-security", "assess-intake-security", "validate-intake-security"]
      .filter(id => snapshot.orchestration.allowedWorkflowIds.includes(id)),
    "assess-repository-scope", "automated-ticket-triage",
    ...["check-issue-progress", "assess-preclassified-issue"]
      .filter(id => snapshot.orchestration.allowedWorkflowIds.includes(id)),
    "bug-verification", "generate-requirements", "auto-root-cause-analysis", "break-down-ticket",
    "generate-technical-design-proposal", "create-pr-from-design", "code-review",
    "fix-review-comments", "snyk-evo-verify-security-fix"
  ]);
  assert.equal(W[0].id, snapshot.intake.workflow);
  assert.deepEqual(W.slice(1).map(w => w.id).sort(), [...snapshot.orchestration.allowedWorkflowIds].sort());
  assert.deepEqual(R.map(([from, to, when]) => ({from: W[from].id, to: W[to].id, when})), snapshot.orchestration.routes);
  for (const w of W) {
    assert.deepEqual(w.steps.map(({key, kind, agentIds}) => ({name: key, action: kind, agentIds})),
      snapshot.workflows.find(row => row.id === w.id).steps);
    for (const step of w.steps) assert(step.note && step.name, w.id + "/" + step.key);
  }
  console.log("Issue to PR phase membership, routes and step descriptions passed.");
}

{
  const seen = new Set();
  for (const q of Object.values(snapshot.orchestrations)) {
    const { W, groups, links, binding } = window.phasePlan(snapshot, q.id);
    const ids = W.map(w => w.id);
    for (const worker of W) {
      seen.add(worker.id);
      const source = snapshot.workflows.find(w => w.id === worker.id);
      assert.deepEqual(worker.steps.map(s => s.agentIds), source.steps.map(s => s.agentIds), worker.id);
    }
    assert.deepEqual(groups.flat(), ids.map((_,i)=>i));
    assert.deepEqual(ids.slice(binding ? 1 : 0).sort(), [...q.allowedWorkflowIds].sort(), q.id);
    assert.equal(links.length, q.routes.length + Number(Boolean(binding)));
    for (const [a,b] of links) assert(W[a] && W[b], q.id);
    if (q.id === "standalone-review") assert(!ids.includes("fix-review-comments"));
  }
  // The scheduler emits an entry event and cannot be invoked by the supervisor.
  const timers = snapshot.workflows.filter(w => w.triggers.some(t => t.event === "scheduled"));
  assert.deepEqual(timers.map(w => w.id), ["advisory-wake"]);
  assert.equal(timers[0].triggers[0].cron, "*/15 * * * *");
  assert(!seen.has(timers[0].id));
  assert.deepEqual(new Set([...seen, timers[0].id]), new Set(snapshot.workflows.map(w => w.id)));
}

require(resolve(output, "canvas-model.js"));
{
  const { initialMode, model, expansion } = window.factoryCanvas;
  for (const [query, expected] of [
    ["", "phases"], ["view=merge", "phases"], ["section=routing", "full"],
    ["mode=map&node=review", "map"], ["mode=swim&path=stale", "full"],
    ["mode=swim&experimental=1", "swim"], ["mode=phases&layers=ci", "phases"]
  ]) assert.equal(initialMode(new URLSearchParams(query)), expected);
  for (const q of Object.values(snapshot.orchestrations)) {
    const view = ({ "issue-to-pr-implementation":"journey", "pr-to-ready":"ready",
      "pr-to-merge":"merge" })[q.id] ?? "routes-" + q.id;
    const graph = views[view].standalone ? views[view] :
      window.makeFullLanes(view, window.makePRLayers(snapshot, views[view], ["factory"]));
    const plan = model(snapshot, q.id, graph);
    plan.workers.forEach((node, i) => {
      assert.equal(plan.station(node.id), i);
      assert.equal(node.workflow.id, plan.W[i].id);
    });
    const state = expansion(plan, new URLSearchParams("open=1,99&workers=0,99"));
    assert.deepEqual([...state.phases], [1]);
    assert.deepEqual([...state.workers], [0]);
    if (plan.binding) {
      const { numbers } = plan.visits(window.deliveryExamples(view).fix.nodes);
      assert.equal(numbers[plan.direct.get("review")].length, 2);
    }
  }
}

require(resolve(output,"phase-details.js"));
for (const [key,id] of [["journey",snapshot.orchestration.id], ["ready",snapshot.prToReady.id], ["merge",snapshot.prToMerge.id]]) {
  const graph = window.makeFullLanes(key,window.makePRLayers(snapshot,views[key],["factory","ci","governance","post"]));
  const plan = window.factoryCanvas.model(snapshot,id,graph);
  const details = window.phaseDetails(snapshot,plan);
  assert.equal(plan.layers.length,3);
  assert.deepEqual(new Set(plan.layers.flatMap(l => l.ids)),new Set(graph.nodes.filter(n => n.context).map(n => n.id)));
  for (const layer of plan.layers) {
    assert(layer.ids.includes(layer.id));
    for (const node of layer.ids) assert.equal(plan.owner(plan.station(node)),layer.phase);
  }
  for (const [i,worker] of plan.workers.entries()) {
    for (const [condition,destination] of details.edges(i)) {
      assert(condition && (plan.W[destination] || typeof destination === "string"));
    }
    for (const filter of ["script","agent","agent-session","repository"]) {
      const expected = plan.W[i].steps.some(s => window.factoryComponents.stepMatches(s.kind,filter));
      assert.equal(window.factoryComponents.matches(worker,filter),expected);
    }
  }
  for (const scenario of Object.values({...window.deliveryExamples(key), ...graph.scenes})) {
    const visits = plan.visits(scenario.nodes);
    assert.deepEqual(visits.route.map(i=>plan.workers[i].id),scenario.nodes.filter(node=>plan.direct.has(node)));
    visits.numbers.forEach((positions,i) => {
      for (const pos of positions) assert.equal(plan.workers[i].id,scenario.nodes[pos-1]);
    });
  }
}
console.log("Shared phase membership, layer placement, highlights and ordered visits passed.");

// Canvas shortcuts may include supervisor decisions, but every destination
// and every stop explanation must also exist in the shared inspector.
for (const id of Object.keys(snapshot.orchestrations)) {
  const plan = window.phasePlan(snapshot,id);
  const details = window.phaseDetails(snapshot,plan);
  for (const i of plan.W.keys()) {
    const actions = details.choices(i);
    assert.equal(new Set(actions.map(a => a.text)).size,actions.length,plan.W[i].id);
    for (const {matches,target} of actions) {
      assert(matches.length && (target === null || plan.W[target]),id);
      for (const [when,to] of matches) {
        assert(details.edges(i).some(([reason,end]) => reason === when && end === to));
        assert(target === null ? typeof to === "string" : to === target);
      }
    }
  }
  if (plan.issue) {
    const index = id => plan.W.findIndex(w => w.id === id);
    const targets = id => details.choices(index(id)).map(c => c.target === null ? null : plan.W[c.target].id);
    assert.deepEqual(targets("bug-verification"),
      ["auto-root-cause-analysis", "generate-technical-design-proposal", "create-pr-from-design", null]);
    assert.deepEqual(details.choices(index("automated-ticket-triage")).map(c => [c.text, c.target === null ? null : plan.W[c.target].id]),[
      ["Existing plan", "create-pr-from-design"], ["Existing PR", "code-review"], ["Wait or stop", null],
    ]);
    assert.deepEqual(targets("snyk-evo-verify-security-fix"),["fix-review-comments", "snyk-evo-verify-security-fix", null]);
    assert.equal(details.choices(index("fix-review-comments"))[0].text,"Patch pending");
  }
}
console.log("Phase shortcuts and wait explanations agree with the inspector.");
