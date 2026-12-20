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
// Leave room for the selection ring between adjacent routing cards.
const routing = views.journey.nodes.filter(n => n.y >= 254 && n.y < 870 && n.layer !== "analysis-off");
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
  assert.equal(configured.edges.length, row.routes.length + (standalone ? row.entryTriggers.length + 2 : 0));
  if (standalone) {
    assert.equal(configured.standalone, true);
    assert.deepEqual(row.allowedWorkflowIds, ["github-issue-intake", row.routes[0].to]);
    assert.equal(row.routes[0].from, "github-issue-intake");
    assert(row.entryTriggers.every(t => t.firstWorkflowId === row.routes[0].from));
    for (const t of row.entryTriggers) {
      const start = configured.nodes.find(n => isDeepStrictEqual(n.trigger, t));
      assert(start && configured.edges.some(e => e.from === start.id && e.to === "from-0"), row.id);
    }
    assert.deepEqual(configured.edges.filter(e => e.from === "from-0").map(e => e.to), ["to-0", "denied"]);
    assert(configured.edges.some(e => e.from === "to-0" && e.to === "outcome"));
    assert(!configured.edges.some(e => e.from === "denied" || e.from === "outcome"));
    assert(configured.nodes.find(n => n.id === "outcome").title, row.id);
    const worker = snapshot.workflows.find(w => w.id === row.routes[0].to);
    assert(worker.orchestrationOnly);
    assert(row.entryTriggers.every(t => worker.requestTriggers.some(x => isDeepStrictEqual(t, x))));
  }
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
assert.deepEqual(select("pull_request_opened", { ...user, "pr.draft": false }), ["standalone-review-opened"]);
assert.deepEqual(select("pull_request_opened", { ...user, "pr.draft": true }), []);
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
        [key === "merge" ? "mergeVerify" : "pr-checks"]);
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
          assert(has("create", "head"));
          assert(!lanes.edges.some(e => e.from === "results"));
        } else {
          assert(lanes.edges.some(e => e.from === "results" && e.type === "manual"));
        }
      }
      if (["denied", "outside", "unclear", "held", "reopened"].includes(name)) {
        assert(!ids.has("review") && !ids.has("create"));
      }
      if (["stale", "patch", "limit", "pending", "blocked"].includes(name) && !(key === "merge" && name === "stale")) {
        assert(!ids.has("landed") && !ids.has("merge-done") && !ids.has("pr-done"));
      }
      if (key === "journey" && name === "normal") assert(has("reuse", "create") && has("create", "implement") && has("implement", "review"));
      if (name === "security") assert(has("review", "verify") && has("verify", "done"));
      if (name === "existing") assert(!ids.has("create"));
      if (key === "ready") assert(!ids.has("merge-done"));
      if (key === "merge" && ids.has("merge-done")) assert(has("mergeVerify", "merge-done") || has("retry", "merge-done"));
      selections++;
    }
  }
}
for (const from of ["design-handoff", "reuse-handoff", "rca-handoff"]) {
  assert(views.journey.edges.some(e => e.from === from && e.to === "create"));
}
console.log("Swimlane scenarios and layer combinations passed:", selections);

require(resolve(output, "full-lanes.js"));
function port(n, side) {
  const { x, y, width: w, height: h } = n;
  return { left: [x, y+h/2], right: [x+w, y+h/2], top: [x+w/2, y], bottom: [x+w/2, y+h] }[side];
}
for (const key of ["journey", "ready", "merge"]) {
  for (let mask = 1; mask < 16; mask++) {
    if (key === "journey" && !(mask & 1)) continue;
    const base = window.makePRLayers(snapshot, views[key], tracks.filter((_, i) => mask & (1 << i)));
    const graph = window.makeFullLanes(key, base);
    const byId = new Map(graph.nodes.map(n => [n.id, n]));
    assert.equal(byId.size, graph.nodes.length);
    for (const n of base.nodes) assert(byId.has(n.id), n.id);
    for (const e of base.edges) assert(graph.edges.some(x => x.from === e.from && x.to === e.to));
    for (const n of graph.nodes) {
      const lane = graph.bands.find(b => b.text === n.lane);
      assert(lane && lane.tone && n.y >= lane.top && n.y + n.height <= lane.top + lane.height);
      assert(n.x >= 0 && n.x + n.width <= graph.width);
    }
    for (const e of graph.edges) {
      const a = byId.get(e.from), b = byId.get(e.to);
      const start = e.start ?? port(a, e.out ?? "right");
      const end = port(b, e.input ?? "left").map((v,i) => v + (e.toOffset?.[i] ?? 0));
      const points = [start, ...(e.points ?? []), end];
      for (let i = 1; i < points.length; i++) {
        const [x,y] = points[i-1], [u,v] = points[i];
        const context = key + " " + e.from + " → " + e.to;
        assert(x === u || y === v, context + " diagonal");
        for (const n of graph.nodes) {
          if (n === a || n === b || n.layer?.endsWith("-off") || a.layer?.endsWith("-off") || b.layer?.endsWith("-off")) continue;
          assert(Math.max(x,u) <= n.x || Math.min(x,u) >= n.x+n.width ||
            Math.max(y,v) <= n.y || Math.min(y,v) >= n.y+n.height, context + " crosses " + n.id);
        }
      }
    }
  }
}
console.log("Full swimlane routes and connector clearance passed.");
