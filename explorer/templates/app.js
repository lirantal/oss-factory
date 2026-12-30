(() => {
  "use strict";

  const data = window.FACTORY_SNAPSHOT;
  const el = id => document.getElementById(id);
  const relationships = window.factoryRelationships(data);
  const guidesByView = window.makeFactoryFlows(data);
  const flows = { ...guidesByView };
  const prView = key => key === "ready" || key === "merge" || key === "journey";
  const trackButtons = [...document.querySelectorAll("[data-track]")];
  const trackNames = trackButtons.map(button => button.dataset.track);
  let tracks = ["factory", "ci"];
  const paths = { journey: "normal", ready: "normal", merge: "normal" };
  const { kind, labels, contracts, stepHeight, stepExpansion, edgePoints, edgeCaption } = window.factoryComponents;
  const laneMinScale = .88;
  function columnCount() {
    const available = viewport.clientWidth - 28;
    return [5, 4, 3, 2].find(count => window.laneWidth(count) * laneMinScale <= available) ?? 1;
  }
  let columns = 4, byActor = false;
  const inLanes = () => !!flows[view].swim;
  const issueGraph = () => view === "journey" && !projected() && !inLanes() && !byActor;
  function configureLayers(requested) {
    columns = columnCount();
    tracks = trackNames.filter(name => requested.includes(name));
    if (!tracks.length) tracks = ["factory"];
    for (const key of ["ready", "merge", "journey"]) {
      const graph = window.makePRLayers(data, guidesByView[key], tracks);
      flows[key] = mode !== "swim" ? window.makeFullLanes(key, graph) : window.makeSwimlanes(key, graph, paths[key], columns);
      if (byActor) {
        // Dense actor views may need wider side gutters than a single path.
        const phase = flows[key];
        let count = columns;
        do {
          flows[key] = window.byActor(phase, count--);
        } while (count && flows[key].width * laneMinScale > viewport.clientWidth - 28);
      }
      if (mode === "swim") paths[key] = flows[key].scenario;
    }
  }
  const guides = new Map([[data.orchestration.id, "journey"], [data.prToReady.id, "ready"], [data.prToMerge.id, "merge"]]);
  const orchestrationView = q => guides.get(q.id) ?? "routes-" + q.id;
  const viewport = el("viewport"), graph = el("graph"), world = el("world");
  // Carry the site font stack into standalone SVG exports as well.
  const uiFont = getComputedStyle(document.documentElement).fontFamily;
  const ns = "http://www.w3.org/2000/svg";
  const palette = {
    event: ["#ecfdf5", "#77cbb0", "#056047", "#123f32", "EVENT / LABEL"],
    workflow: ["#ffffff", "#94b6f9", "#2457c4", "#142b52", "WORKFLOW"],
    orchestration: ["#20375b", "#20375b", "#b4d4ff", "#ffffff", "ORCHESTRATION"],
    manual: ["#eefaf8", "#72c5b8", "#087265", "#10423e", "MANUAL ENTRY"],
    decision: ["#f4f0ff", "#bcabed", "#6941b6", "#302052", "DECISION"],
    handoff: ["#ecfafb", "#7bcbd1", "#096672", "#11424f", "HANDOFF"],
    hold: ["#fffaec", "#efbd62", "#945505", "#613b0c", "WAIT / STOP"],
    done: ["#ecfdf5", "#77cbb0", "#056047", "#123f32", "STATE"],
  };
  Object.assign(palette, {
    script: ["#f6faff","#8db4ed","#1759ad","#123565"],
    mixed: ["#fbf9ff","#af94e6","#582299","#32205b"],
    agent: ["#f5efff","#b69ae8","#52218d","#37215c"],
    trigger: palette.event, label: ["#ecfdf5","#6dbca0","#086e50","#103e31"],
    ci: ["#effcfc","#71bcbd","#066c72","#11424f"], artifact: palette.handoff,
    human: ["#fff6e9","#e6a05b","#924409","#643610"],
    stop: ["#fff1f1","#df9393","#a33138","#771e28"]
  });
  const colorLines = { call: "#385d99", evidence: "#087f83", reject: "#b83842", human: "#a05d15", next: "#617899", choice: "#8195b3", manual: "#258b84", hold: "#c4852b", loop: "#245fe5" };
  const sketch = window.makePencil(svg);
  const graphite = Object.fromEntries(Object.keys(colorLines).map(key => [key, sketch.ink]));
  let pencil = false, lineColors = colorLines;
  let sketchDefs;
  const icons = {
    script: "M3 4h18v16H3zM6 9l3 3-3 3m6 0h5",
    agent: "M12 2v4M4 7h16v13H4zM8 12v2m8-2v2M1 12h3m16 0h3M9 17h6",
    label: "M3 3h9l9 9-9 9-9-9zM8 7v2",
    human: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 8 0 0 1 16 0",
    artifact: "M5 2h10l4 4v16H5zM8 12h8m-8 4h6M14 2v6h5",
    ci: "M9 5h6M9 19h6M4 9v6m16-6v6M2 3h5v5H2zM17 3h5v5h-5zM2 16h5v5H2zM17 16h5v5h-5z",
    stop: "M8 2h8l6 6v8l-6 6H8l-6-6V8zM8 8l8 8m0-8-8 8",
    journey: "M9 2h6v6H9zM2 16h6v6H2zM16 16h6v6h-6zM12 8v4M5 16v-4h14v4",
    panel: "M3 4h18v16H3zM15 4v16",
    done: "M5 12l5 5L20 6",
    ready: "M9 12l2 2 5-5M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
    merge: "M6 4v16M18 4v3c0 6-12 4-12 10M3 4h6M15 4h6M3 20h6",
    manual: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    pr: "M12 2 3 6v5q0 7 9 11 9-4 9-11V6zM8 12l3 3 5-6",
    workflow: "M3 3h7v7H3zM14 14h7v7h-7zM6 10v7h8",
    decision: "M12 2 22 12 12 22 2 12zM12 8v5m0 3v.1",
    handoff: "M3 12h18m-7-7 7 7-7 7",
    hold: "M8 5v14m8-14v14",
    event: "M14 2 4 14h7l-1 8 10-12h-7z",
    export: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
    trace: "M6 3v18l14-9z",
  };
  Object.assign(icons, { trigger: icons.event, mixed: icons.agent, orchestration: icons.journey, done: icons.ready });
  function icon(key, size = 18) {
    const mark = svg("svg", { width: size, height: size, viewBox: "0 0 24 24", fill: "none",
      stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": true });
    mark.append(svg("path", { d: icons[key] ?? icons.workflow }));
    return mark;
  }
  const narration = {
    opened: "GitHub sends an opening event. Intake checks for a reopen first. " + data.intake.firstOpening,
    entry: "A matching GitHub event starts one standalone request.",
    "from-0": "Authorize Intake checks the original request and rechecks the current target. Stop if verification fails. Task Assigner runs before scope or worker dispatch.",
    "to-0": "After a verified pass the supervisor can invoke the selected worker once.",
    intake: "Intake checks for a reopen, verifies a new issue’s author or checks a fresh request’s sender.",
    pass: "The verified request is handed off through the issue-to-pr-authorized label.",
    orchestrate: "The runner opens an Issue to PR Implementation instance and starts its first workflow.",
    scope: "Task Assigner assigns the issue to lirantal or the PR to its opener after authorization. Check repository purpose and exclusions. Record the evidence and reason for this revision.",
    "issue-progress": "After fresh security intake, compare trusted earlier results with current issue evidence.",
    "bounded-triage": "Assess a preclassified issue from bounded evidence, or fall back to full triage.",
    "scope-stop": "End the instance on failure or missing decision. Close a clear conflict with a label and explanation. Pause for human review when uncertain.",
    triage: "Automated Ticket Triage runs inside the instance and checks the issue for work already posted.",
    decide: "The supervisor reads the result, selects the next job, or waits if more information is needed.",
    requirements: "The outcome or acceptance criteria need clarification. Requirements posts its findings on the issue.",
    "requirements-handoff": "The supervisor checks the new scope. This example is one deliverable, so Design comes next.",
    bug: "Check the reported behavior on unchanged default branch HEAD. Continue only with reproduction or a documented source trace.",
    resolved: "Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels.",
    rca: "RCA investigates the behavior and reports the cause or the information still needed.",
    "rca-handoff": "The cause is understood. This example still needs a design before implementation.",
    breakdown: "Breakdown splits an oversized issue into independently deliverable work.",
    "breakdown-handoff": "The parent records the sub-issues and can complete. Working each child issue is a separate route.",
    design: "The issue is scoped and still needs a technical plan. The workflow posts a design.",
    "design-handoff": "The design is ready. The supervisor calls Create PR from Design.",
    reuse: "Triage found a current design in the issue discussion. The supervisor can reuse it.",
    "reuse-handoff": "The prior design is actionable. The supervisor can start implementation.",
    create: "The supervisor can proceed when it has an actionable design, including a prior standalone design.",
    review: "Code Review checks the current PR changes. The supervisor uses the result to choose what follows.",
    fix: "Actionable review findings go to Fix Review Comments, then the supervisor can call Code Review again.",
    verify: data.routing.security,
    wait: "The parent stops after a successful breakdown, or the instance waits when it still needs input.",
    done: "The orchestration records its outcome when the completion criteria are satisfied.",
    command: "A maintainer requests implementation. Intake checks the commenter’s access.",
    "reopen-stop": "Intake leaves labels unchanged and starts no implementation. " + data.intake.reopen.explicitRequest,
    "advisory-stop": "Ordinary intake skips issues marked security-advisory-tracking and leaves labels and assignees untouched.",
    "review-hold": "Intake applies intake-needs-review. The issue waits for maintainer action.",
    "pr-command": "The exact /pr-to-ready comment reaches the authorization workflow.",
    "pr-label": "The pr-to-ready label reaches the same authorization workflow.",
    prAuth: "GitHub confirms the requester’s current permission on the target repository.",
    "pr-handoff": "The verified automation identity applies the internal label to start the orchestration.",
    "pr-ready": "PR to Ready checks scope and CI before Code Review. The authorized request is the approval to run.",
    "pr-denied": "The requester’s access is insufficient. No review or fix work starts.",
    "pr-branch": "The runner checks the exact source branch and whether it can push there.",
    "deliver": "Verify the direct fixer run and unchanged editable fork before one isolated push.",
    "pr-push": "GitHub accepts the commit. The new head must pass CI before review.",
    "pr-stale": "GitHub could not confirm the current PR and checkout. Stop without pushing or posting a patch.",
    "pr-patch": "The verified head is still current. The runner can post a patch or suggestions on the original PR.",
    "pr-wait": "The contributor or maintainer needs to apply the fix before re-review.",
    "pr-checks": "Reconcile earlier open threads before checking readiness. Required GitHub checks must pass on the exact head that was reviewed.",
    "pr-done": "The PR is ready for maintainer action. Merge remains manual.",
    "merge-command": "GitHub sends the exact /pr-to-merge comment to authorization.",
    "merge-label": "GitHub sends the pr-to-merge label event to the same authorization workflow.",
    mergeAuth: "The runner checks the sender's write access on the destination repository and verifies the PR targets " + data.prToMerge.baseBranch + ".",
    "merge-handoff": "The automation identity applies pr-to-merge-authorized.",
    "merge-orchestration": "The internal label starts the orchestration. Scope and CI must pass before review.",
    mergeVerify: "The merge workflow verifies the exact commit, an approval from this run, open threads, branch rules, and CI. A verified earlier fix can clear an addressed thread without another push.",
    "merge-reassess": "A verified factory push goes through intake security again. Clear evidence leads to CI on that commit. A hold posts a blocker on the PR.",
    "merge-ci": "The exact-head review, green checks, and GitHub mergeability determine whether the workflow can merge.",
    "merge-done": "GitHub confirms a merge commit on " + data.prToMerge.baseBranch + ". The run records the merge commit SHA.",
    "merge-wait": "Pending, failed, or missing checks can clear on a later poll. The runner waits and checks again.",
    "merge-stale": "The head changed after review. Stop and request fresh authorization for the new head.",
  };

  let expanded = null, highlight = "all";
  let view = "journey", scope = "routing", selected = flows.journey.initial, scene = "none", step = 0;
  let layers = { analysis: true, review: true };
  const phaseStartScale = .85;
  let phaseView;
  let scale = 1, pan = { x: 0, y: 0 }, minScale = 0.16;
  let drag = null;
  const pointers = new Map();
  let pinch = null;
  let clickSuppressed = 0, hoverAfter = 0;
  let toastTimer;
  let visibleEdges = [];
  let hoveredEdge = null, pinnedEdge = null;
  let inspectTransition = false, followedHandoff = null;

  const params = new URLSearchParams(location.search);
  let selectedAgent = relationships.agents.get(params.get("agent"));
  const experimental = params.get("experimental") === "1";
  const flowIndex = new Map(Object.values(data.orchestrations).map(q => [orchestrationView(q),q]));
  const currentFlow = () => flowIndex.get(view);
  let mode = window.factoryCanvas.initialMode(params);
  const projected = () => (mode === "phases" || mode === "map") && !!currentFlow();
  const canvases = new Map();
  let layout;
  function canvas() {
    const graph = flows[view], cached = canvases.get(view);
    if (cached?.graph === graph) return cached;
    const plan = window.factoryCanvas.model(data, currentFlow().id, graph);
    const state = cached?.state ?? window.factoryCanvas.expansion(plan, canvases.size ? new URLSearchParams() : params);
    const result = { graph, plan, state, details:window.phaseDetails(data,plan) };
    canvases.set(view, result);
    return result;
  }
  function focusWorker(id) {
    if (!currentFlow() || inLanes()) return;
    const { plan, state } = canvas();
    state.phase = state.detail = state.outcome = null;
    if (mode === "phases") state.phases.add(plan.owner(plan.station(id)));
  }
  function pick(part, i, detail) {
    const { plan, state } = canvas();
    const toggle = (set,key) => set.has(key) ? set.delete(key) : set.add(key);
    if (part === "layer") return setMode("full", i);
    if (part === "node") return selectNode(i);
    state.phase = state.detail = state.outcome = null;
    if (part === "phase") {
      toggle(state.phases, i);
      state.phase = i;
      selectNode(plan.workers[plan.groups[i][0]].id, true);
      return;
    }
    state.phases.add(plan.owner(i));
    if (part === "worker") toggle(state.workers,i);
    if (part === "step") state.detail = detail;
    if (part === "outcome") state.outcome = detail;
    selectNode(plan.workers[i].id, true);
    if (part === "step" || part === "inspect" || part === "outcome") {
      if (!mobile.matches && el("focus").getAttribute("aria-pressed") !== "true" &&
          panelToggle.getAttribute("aria-expanded") === "false") setInspector(true);
    }
  }
  for (const key of ["collapse","open-phases","open-steps"]) {
    el(key).addEventListener("click", () => {
      const {plan,state} = canvas();
      state.detail = state.outcome = null;
      state.phases = new Set(key === "collapse" ? [] : plan.groups.keys());
      state.workers = new Set(key === "open-steps" ? plan.W.keys() : []);
      // Opening every step can create a very tall drawing. Keep it legible
      // and let Fit remain an explicit way to see the entire expanded tree.
      render(false);
      clampScroll(); updateTransform(); revealSelection();
    });
  }
  function drawProjection() {
    const { plan, state, details } = canvas();
    const nodes = activeNodes();
    const sequence = examplesForView()[scene]?.nodes ?? [];
    layout = window.drawFactoryCanvas({ root:world, svg, plan, state, details, selected, sequence,
      pencil, mode, nodes, highlight, match:matchesHighlight, pick, layers:plan.layers,
      suppressed:() => Date.now() < clickSuppressed,
      stepMatch:s => window.factoryComponents.stepMatches(s.kind,highlight),
    });
    visibleEdges = [];
    el("route-tip").hidden = true;
    const legend = document.querySelector(".legend");
    if (mode === "map") legend.textContent = "Select a station for workflow details";
    else legend.replaceChildren(el("phase-legend").content.cloneNode(true));
    document.querySelector(".edge-key").replaceChildren();
    el("match-count").hidden = highlight === "all";
    el("match-count").textContent = nodes.filter(matchesHighlight).length + " matches";
    if (!el("outline").hidden) {
      const rows = plan.groups.flatMap((group, phase) => {
        const workers = group.map(i => ({ ...plan.workers[i], lane:plan.names[phase] }));
        if (mode === "map") return workers;
        const related = nodes.filter(n => !plan.direct.has(n.id) && plan.owner(plan.station(n.id)) === phase);
        const entries = related.filter(n => n.trigger && kind(n) !== "label");
        const context = related.filter(n => !entries.includes(n) &&
          (n.context || n.id === selected || (highlight !== "all" && matchesHighlight(n))));
        return [...entries,...workers,...context].map(n => ({...n,lane:plan.names[phase]}));
      });
      renderOutline(rows);
    }
  }

  function html(tag, label, classes) {
    const x = document.createElement(tag);
    if (label !== undefined) x.textContent = label;
    if (classes) x.className = classes;
    return x;
  }
  function svg(tag, attrs = {}, label) {
    const x = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) x.setAttribute(k, v);
    if (label !== undefined) x.textContent = label;
    return x;
  }
  function action(label, handler, css = "button") {
    const b = html("button", label, css);
    b.type = "button";
    b.addEventListener("click", handler);
    return b;
  }
  function wrappedText(parent, label, x, y, options) {
    const lines = [];
    let line = "";
    for (const word of label.split(/\s+/)) {
      if (line && (line + " " + word).length > options.max) {
        lines.push(line);
        line = word;
      } else line = (line ? line + " " : "") + word;
    }
    if (line) lines.push(line);
    const t = svg("text", { x, y, fill: options.color, "font-size": options.size,
      "font-weight": options.weight ?? 500, "pointer-events": "none" });
    lines.forEach((piece, i) => t.append(svg("tspan", { x, dy: i ? options.size * 1.12 : 0 }, piece)));
    parent.append(t);
    return lines.length;
  }
  function journeyRegion(node) { return node.region; }
  // Keep horizontal ports fixed when an execution list extends below a card.
  // Shift subsequent rows, their rails and band boundaries together.
  function expansion() {
    const n = !projected() && expanded && expanded === selected && prView(view) && flowNode(expanded);
    if (!n?.workflow || (n.layer && !layers[n.layer]) || (issueGraph() && scope !== "all" && n.region !== scope)) return null;
    return stepExpansion(n);
  }
  function applyFold(y) {
    const open = expansion(), fold = flows[view].fold;
    return y + (open && y >= open.at ? open.extra : 0)
      - (fold && !layers.analysis && y >= fold.at ? fold.amount : 0);
  }
  function bounds() {
    if (projected() && layout) return {x:0,y:0,width:layout.width,height:layout.height};
    const f = flows[view], r = issueGraph() ? f.regions[scope] : { y: 0, height: f.height };
    const y = applyFold(r.y);
    return { x: 0, y, width: r.width ?? f.width, height: applyFold(r.y + r.height) - y };
  }
  function activeNodes() {
    return flows[view].nodes
      .filter(n => !issueGraph() || scope === "all" || journeyRegion(n) === scope)
      .filter(n => !n.layer || (n.layer.endsWith("-off") ? !layers[n.layer.slice(0, -4)] : layers[n.layer]))
      .map(n => ({ ...n, y: applyFold(n.y), baseHeight: n.height,
        height: n.height + (n.id === expanded ? expansion()?.extra ?? 0 : 0) }));
  }
  function route(points) {
    let d = "M " + points[0].join(" ");
    for (let i = 1; i < points.length - 1; i++) {
      const a = points[i - 1], b = points[i], c = points[i + 1];
      const d1 = Math.hypot(b[0] - a[0], b[1] - a[1]), d2 = Math.hypot(c[0] - b[0], c[1] - b[1]);
      if (d1 < 1 || d2 < 1) continue;
      const r = Math.min(9, d1 / 2, d2 / 2);
      const u = b.map((v, j) => v + (a[j] - v) * r / d1);
      const v = b.map((n, j) => n + (c[j] - n) * r / d2);
      d += " L " + u.join(" ") + " Q " + b.join(" ") + " " + v.join(" ");
    }
    return d + " L " + points.at(-1).join(" ");
  }
  function edgeId(e) { return e.from + "--" + e.to; }
  function pathKey(e) { return e.path ?? edgeId(e); }
  function edgeTitle(e) { return e.caption ?? (e.label || "Starts workflow"); }
  function examplesForView() {
    if (inLanes()) {
      const f = flows[view];
      return Object.fromEntries(Object.entries(f.scenarios).map(([id, name]) => [id, { name, nodes: id === f.scenario ? f.visits : [] }]));
    }
    if (flows[view].standalone) {
      const entries = flows[view].nodes.filter(n => n.trigger);
      const examples = { none: { name: "All branches" } };
      entries.forEach((n, i) => {
        const suffix = entries.length > 1 ? " · " + (namesForEvents[n.trigger.event] ?? n.title) : "";
        const scoped = view === "routes-standalone-review";
        const start = [n.id, "from-0", "to-0"];
        examples["allow" + i] = { name: (scoped ? "In scope" : "Authorized") + suffix,
          nodes: scoped ? [...start, "to-1", "outcome"] : [...start, "outcome"] };
        if (scoped) examples["stop" + i] = { name: "Stop after scope" + suffix, nodes: [...start, "scope-stop"] };
        examples["deny" + i] = { name: "Denied" + suffix, nodes: [n.id, "from-0", "denied"] };
      });
      return examples;
    }
    const examples = prView(view) ? { none: { name: "All branches" }, ...window.deliveryExamples(view) } : {};
    const nodes = new Set(flows[view].nodes.map(node => node.id));
    return Object.fromEntries(Object.entries({ ...examples, ...flows[view].scenes }).filter(([, example]) =>
      !example.nodes || example.nodes.every(id => nodes.has(id))));
  }
  function traceNodes() {
    if (inLanes()) return [];
    const example = examplesForView()[scene];
    if (example?.restart !== undefined) {
      return step < example.restart ? example.nodes.slice(0, example.restart) : example.nodes.slice(example.restart);
    }
    return example?.nodes ?? [];
  }
  function flowNode(id) { return flows[view].nodes.find(n => n.id === id); }
  function pinnedTransition() { return flows[view].edges.find(e => edgeId(e) === pinnedEdge); }
  function pinnedRoute() {
    const pinned = pinnedTransition();
    if (!pinned) return [];
    const continuation = followedHandoff && flowNode(followedHandoff.to)?.continuationPath;
    return flows[view].edges.filter(e => pathKey(e) === pathKey(pinned) ||
      (continuation && pathKey(e) === continuation));
  }
  function followsPin(id) {
    return followedHandoff?.to === id || pinnedRoute().some(e => e.from === id || e.to === id);
  }
  function handoffOrigin() {
    const origin = pinnedRoute().find(e => e.to === followedHandoff.from);
    const node = origin && flowNode(origin.from);
    return node?.workflow?.name ?? node?.title ?? flowNode(followedHandoff.from).title;
  }
  function resetRoute() {
    hoveredEdge = null; pinnedEdge = null; inspectTransition = false; followedHandoff = null;
  }

  function paintEdge(edge, from, to) {
    const points = edgePoints(edge, from, to, flowNode(edge.from), applyFold);
    const d = route(points), color = lineColors[edge.type], id = edgeId(edge);
    const g = svg("g", { class: "map-edge", tabindex: "0", role: "button", "data-edge": id,
      "aria-label": from.title + " to " + to.title + ". " + edgeTitle(edge),
      "aria-pressed": String(pinnedEdge === id) });
    g.append(svg("path", { d, fill: "none", stroke: color, class: "edge-visible",
      "stroke-width": edge.type === "loop" ? 3 : 2.2,
      "stroke-dasharray": ({manual: "8 5", evidence: "2 5", hold: "5 4", human: "9 4 2 4", reject: "5 3", choice: "5 4"})[edge.type] ?? "",
      "stroke-linecap": "round", "marker-end": `url(#arrow-${edge.type})` }));
    if (pencil) {
      const echo = g.firstElementChild.cloneNode();
      echo.removeAttribute("marker-end");
      echo.setAttribute("class", "pencil-echo");
      echo.setAttribute("transform", "translate(1.1 1.25)");
      echo.setAttribute("opacity", ".33");
      echo.setAttribute("stroke-width", "1");
      g.append(echo);
    }
    g.append(svg("path", { d, fill: "none", stroke: "transparent", "stroke-width": 21, class: "edge-hit" }));
    const box = edgeCaption(edge, points, applyFold);
    if (box) {
      const { x, y, width, text } = box;
      g.append(svg("rect", { x: x - width / 2, y: y - 10, width, height: 20, rx: 6,
        fill: pencil ? sketch.paper : edge.label ? "#f8fafe" : "#fff" }),
        svg("text", { x, y: y + 4, "text-anchor": "middle", "font-weight": 600, "font-size": 12, fill: color }, text));
    }
    const show = () => { if (!drag?.moved && !pinch) { hoveredEdge = id; updateHighlight(); } };
    const hide = () => { if (hoveredEdge === id) { hoveredEdge = null; updateHighlight(); } };
    g.addEventListener("pointerenter", () => { if (Date.now() >= hoverAfter) show(); });
    g.addEventListener("pointerleave", hide);
    g.addEventListener("focus", show);
    g.addEventListener("blur", hide);
    g.addEventListener("click", () => { if (Date.now() >= clickSuppressed) toggleEdge(id); });
    g.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleEdge(id); }
    });
    world.append(g);
  }
  function visitLabel(n) {
    if (!currentFlow()) return "";
    if (n.visit !== undefined) return String(n.visit + 1);
    const path = examplesForView()[scene]?.nodes;
    if (!path || flows[view].scenes?.[scene]) return "";
    return path.flatMap((id, i) => id === n.id ? [i+1] : []).join("·");
  }
  function paintNode(n) {
    const component = kind(n);
    const [fill, stroke, accent, titleColor] = palette[component];
    const note = component === "label" ? "Starts the supervisor" : n.note;
    const kicker = pencil ? "#444444" : accent, ink = pencil ? "#202020" : titleColor;
    const group = svg("g", { transform: `translate(${n.x} ${n.y})`, class: "map-node", "data-node": n.id,
      tabindex: "0", role: "button", "aria-label": n.title + ". " + labels[component] + ". " + n.note,
      "aria-pressed": String(n.id === selected) });
    group.style.cursor = "pointer";
    if (n.workflow?.agents.length) group.append(svg("title", {}, n.workflow.agents.join(" · ")));
    if (pencil) {
      sketch.box(group, n, n.id === selected);
    } else {
      if (n.id === selected) group.append(svg("rect", { x: -3, y: -3, width: n.width + 6, height: n.height + 6,
        rx: 12, fill: "none", stroke: "#d0dfff", "stroke-width": 4 }));
      group.append(svg("rect", { x: 0, y: 0, width: n.width, height: n.height, rx: 9, fill, stroke: n.id === selected ? "#2f64df" : stroke, "stroke-width": n.id === selected ? 2.2 : 1.3 }));
    }
    const mark = icon(component, 16);
    mark.setAttribute("x", 13);
    mark.setAttribute("y", n.height >= 78 ? 10 : 7);
    mark.setAttribute("color", kicker);
    group.append(mark);
    const handTitle = pencil && prView(view);
    group.append(svg("text", { x: 34, y: handTitle ? 20 : n.height >= 78 ? 22 : 19, fill: kicker, "font-size": pencil ? 13 : 12, "font-weight": pencil ? 400 : 500, "letter-spacing": pencil ? ".065em" : ".04em" }, prView(view) ? labels[component].toUpperCase() : n.kicker ?? labels[component].toUpperCase()));
    const size = handTitle ? 19 : pencil ? (n.height >= 78 ? 20 : 18) : n.title.length > 30 ? 15 : 17;
    const displayTitle = prView(view) ? ({
      "Generate Technical Design Proposal": "Technical design", "Verify and Merge PR to Main": "Verify and merge",
      "Issue to PR Implementation": "Issue to PR", "Patch or suggestions posted": "Patch posted",
      "Auto Root Cause Analysis": "Root cause analysis"
    }[n.title] ?? n.title) : n.title;
    const max = Math.floor((n.width - 24) / (size * (pencil ? .415 : .49)));
    // Long single-line titles reach under the expand button. Use the spare
    // line space to clear it, keeping wrapped titles above the step list.
    const singleLine = prView(view) && n.workflow && displayTitle.length <= max;
    const baseline = singleLine ? 51 : handTitle ? 46 : n.height >= 78 ? 45 : 39;
    const lines = wrappedText(group, displayTitle, 14, baseline, { size, color: ink, weight: pencil ? 400 : 500, max });
    const bottom = baseline + (lines - 1) * size * 1.12 + (handTitle ? 23 : n.height >= 78 ? 21 : 17);
    if (bottom <= n.baseHeight - 7) group.append(svg("text", { x: 14, y: bottom, fill: !pencil && n.type === "workflow" ? "#344762" : kicker, "font-size": pencil ? 15 : 13, "font-weight": 400 }, note));
    if (prView(view) && n.workflow) {
      const open = n.height > n.baseHeight;
      const toggle = svg("g", { role: "button", tabindex: "0", "aria-expanded": String(open),
        "aria-label": (open ? "Collapse " : "Expand ") + n.title + " steps", class: "step-toggle" });
      toggle.append(svg("rect", { x:n.width-32, y:4, width:28, height:25, rx:6, fill:pencil ? sketch.paper : "#edf2fc" }),
        svg("path", { d:"M" + (n.width-24) + " 16h12" + (open ? "" : "m-6-6v12"), stroke:kicker, "stroke-width":1.9 }));
      const toggleSteps = e => {
        e.stopPropagation();
        if (Date.now() < clickSuppressed) return;
        expanded = open ? null : n.id;
        selectNode(n.id);
        if (e.type === "keydown") world.querySelector('[data-node="' + n.id + '"] .step-toggle')?.focus({preventScroll:true});
      };
      toggle.addEventListener("click", toggleSteps);
      toggle.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleSteps(e); }
      });
      group.append(toggle);
      if (open) n.workflow.steps.forEach((s, i) => {
        const y = n.baseHeight + i * stepHeight;
        const type = { "agent-session":"Agent session", agent:"AI agent", script:"Script",
          "clone-repository":"Repository", "identify-repository":"Repository" }[s.action] ?? s.action;
        group.append(svg("path", { d:"M11 " + y + "h" + (n.width-22), stroke:pencil ? "#777" : stroke }),
          svg("text", { x:13, y:y+17, fill:kicker, "font-size":12, "font-weight":600 }, (i+1) + " · " + type),
          svg("text", { x:13, y:y+38, fill:ink, "font-size":14 }, s.name.replaceAll("-", " ")));
      });
    }
    const number = visitLabel(n);
    if (number) {
      const width = Math.max(22, number.length * 7 + 10);
      group.append(svg("rect",{x:-5,y:-10,width,height:18,rx:6,fill:pencil ? "#343434" : n.id === selected ? "#235ddd" : "#314968"}),
        svg("text",{x:width/2-5,y:3,"text-anchor":"middle",fill:"white","font-size":11,"font-weight":600},number));
    }
    const inspect = () => { if (Date.now() >= clickSuppressed) selectNode(n.id); };
    group.addEventListener("click", inspect);
    group.addEventListener("keydown", e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inspect(); }
    });
    world.append(group);
    for (const line of group.querySelectorAll("text:not(:has(tspan)), tspan")) {
      const available = n.width - Number(line.getAttribute("x")) - 9;
      if (line.getComputedTextLength() > available) {
        line.setAttribute("textLength", available);
        line.setAttribute("lengthAdjust", "spacingAndGlyphs");
      }
    }
  }
  function matchesHighlight(n) {
    return !currentFlow() || mode === "map" || window.factoryComponents.matches(n, highlight);
  }
  el("highlight").addEventListener("change", e => {
    highlight = e.target.value;
    renderGraph();
    if (highlight !== "all") {
      const match = activeNodes().find(matchesHighlight);
      if (match) revealSelection(match.id);
    }
  });
  function renderOutline(nodes) {
    const list = el("outline");
    list.replaceChildren();
    if (list.hidden) return;
    const trace = traceNodes();
    let lane;
    for (const n of nodes) {
      const title = n.lane;
      if (title && lane !== title) {
        lane = title;
        list.append(html("h3", title, "outline-lane"));
      }
      const row = action(undefined, () => selectNode(n.id), "outline-row");
      const colors = palette[kind(n)];
      row.style.setProperty("--tone", colors[2]);
      row.style.setProperty("--tint", colors[0]);
      row.setAttribute("aria-pressed", String(n.id === selected));
      if (!matchesHighlight(n) || (highlight === "all" && trace.length && !trace.includes(n.id))) row.classList.add("outside");
      const label = html("span", [visitLabel(n), labels[kind(n)]].filter(Boolean).join(" · "), "node-label");
      const description = html("span", n.title, "node-title");
      row.append(label, description);
      if (n.note) row.append(html("span", kind(n) === "label" ? "Starts the supervisor" : n.note, "node-note"));
      list.append(row);
    }
    const current = list.querySelector('[aria-pressed="true"]');
    if (current) list.scrollTop = Math.max(0, current.offsetTop - list.clientHeight / 3);
  }
  function renderGraph() {
    // Only entering Phases or changing orchestration resets the zoom.
    // Short diagrams should never enlarge automatically.
    const nextPhaseView = mode === "phases" && currentFlow() ? view : null;
    if (nextPhaseView && phaseView !== nextPhaseView) scale = phaseStartScale;
    phaseView = nextPhaseView;
    world.replaceChildren();
    world.setAttribute("font-family", pencil ? "FactoryHand, cursive" : uiFont);
    viewport.classList.toggle("route-view", projected() && mode === "map" && !pencil);
    if (projected()) {
      drawProjection();
      syncLink();
      updateTransform();
      return;
    }
    const defs = svg("defs");
    for (const [id, color] of Object.entries({ ...lineColors, trace: lineColors.loop })) {
      const marker = svg("marker", { id: "arrow-" + id, markerWidth: 11, markerHeight: 11, refX: 10, refY: 5.5, orient: "auto", markerUnits: "userSpaceOnUse" });
      marker.append(pencil ? sketch.arrow() : svg("path", { d: "M0 0.5 L10 5.5 L0 10.5 L2.5 5.5 Z", fill: color }));
      defs.append(marker);
    }
    world.append(defs);
    const nodes = activeNodes(), index = Object.fromEntries(nodes.map(n => [n.id, n]));
    for (const band of flows[view].bands) {
      if (issueGraph() && scope !== "all" && band.region !== scope) continue;
      if (band.tone) {
        const [tint, ink] = { blue: ["#edf4ff", "#204a8b"], teal: ["#e7f8f5", "#086959"], purple: ["#f3efff", "#51358b"] }[band.tone];
        const top = applyFold(band.at[1] - 22);
        const height = band.height ? applyFold(band.top + band.height) - top : 157;
        world.append(svg("rect", { x: 3, y: top, width: flows[view].width - 6, height, rx: 12,
          fill: pencil ? "none" : tint, "fill-opacity": .76, stroke: pencil ? "#aaa" : "none" }));
        world.append(svg("text", { x: band.at[0], y: applyFold(band.at[1]), fill: pencil ? sketch.ink : ink,
          "font-size": pencil ? 17 : 13, "font-weight": pencil ? 400 : 500, "letter-spacing": pencil ? ".075em" : ".055em" }, band.text));
        continue;
      }
      world.append(svg("text", { x: band.at[0], y: applyFold(band.at[1]), fill: pencil ? sketch.ink : "#293c56",
        "font-size": pencil ? 15 : 13, "font-weight": pencil ? 400 : 500, "letter-spacing": pencil ? ".12em" : ".055em" }, band.text));
    }
    for (const title of world.querySelectorAll(":scope > text")) {
      const space = flows[view].width - Number(title.getAttribute("x")) - 15;
      if (title.getComputedTextLength() > space) {
        title.setAttribute("textLength",space);
        title.setAttribute("lengthAdjust","spacingAndGlyphs");
      }
    }
    for (const rail of flows[view].rails ?? []) {
      if (scope !== "all" && rail.region !== scope) continue;
      world.append(svg("path", { d: route(rail.points.map(([x,y]) => [x, applyFold(y)])), fill: "none",
        stroke: pencil ? "#555555" : "#c7d4e7", "stroke-width": 2.5, class: "route-rail" }));
    }
    visibleEdges = flows[view].edges.filter(e => index[e.from] && index[e.to])
      .map(e => prView(view) ? window.factoryComponents.transition(e, index[e.from], index[e.to]) : e);
    if (!visibleEdges.some(e => edgeId(e) === hoveredEdge)) hoveredEdge = null;
    for (const e of visibleEdges) paintEdge(e, index[e.from], index[e.to]);
    for (const n of nodes) paintNode(n);
    renderOutline(nodes);
    const legend = document.querySelector(".legend");
    legend.replaceChildren();
    for (const k of new Set(nodes.map(kind))) {
      const item = html("span", labels[k]);
      const symbol = icon(k, 15);
      symbol.style.color = pencil ? "#333" : k === "orchestration" ? palette[k][0] : palette[k][2];
      item.prepend(symbol);
      legend.append(item);
    }
    const key = document.querySelector(".edge-key");
    key.replaceChildren();
    for (const type of new Set(visibleEdges.filter(e => e.relation).map(e => e.type))) {
      const item = html("span", window.factoryComponents.relations[type]);
      const sample = svg("svg",{ width:24, height:8, "aria-hidden":true });
      const edge = visibleEdges.findIndex(e => e.type === type);
      const dash = world.querySelectorAll(".edge-visible")[edge].getAttribute("stroke-dasharray");
      sample.append(svg("path", { d:"M1 4H23", stroke:lineColors[type], "stroke-width":2, "stroke-dasharray":dash }));
      item.prepend(sample); key.append(item);
    }
    syncLink();
    updateHighlight();
    updateTransform();
  }
  let pushNavigation = false;
  function syncLink() {
    const url = new URL(location.href);
    for (const k of ["open","workers","phase","detail","outcome","review"]) url.searchParams.delete(k);
    if (currentFlow() && !inLanes()) {
      const {state} = canvas();
      url.searchParams.set("open",[...state.phases].join(","));
      if (state.workers.size) url.searchParams.set("workers",[...state.workers].join(","));
      if (state.phase !== null) url.searchParams.set("phase",state.phase);
      if (state.detail) url.searchParams.set("detail",state.detail);
      if (state.outcome) url.searchParams.set("outcome",state.outcome);
    }
    if (prView(view) && byActor) url.searchParams.set("group","actor");
    else url.searchParams.delete("group");
    if (currentFlow() && highlight !== "all") url.searchParams.set("highlight",highlight);
    else url.searchParams.delete("highlight");
    if (expansion()) url.searchParams.set("expand","1");
    else url.searchParams.delete("expand");
    if (selectedAgent) url.searchParams.set("agent", selectedAgent.id);
    else url.searchParams.delete("agent");
    url.searchParams.set("view", view);
    if (pencil) url.searchParams.set("style", "pencil");
    else url.searchParams.delete("style");
    url.searchParams.set("node", selected);
    if (currentFlow()) url.searchParams.set("mode", mode);
    else url.searchParams.delete("mode");
    if (inLanes()) url.searchParams.set("path", paths[view]);
    else url.searchParams.delete("path");
    if (prView(view)) url.searchParams.set("layers", tracks.join(","));
    else url.searchParams.delete("layers");
    if (issueGraph()) url.searchParams.set("section", scope);
    else url.searchParams.delete("section");
    if (currentFlow() && scene !== "none") {
      url.searchParams.set("example", scene);
      url.searchParams.set("step", String(step + 1));
    } else {
      url.searchParams.delete("example");
      url.searchParams.delete("step");
    }
    if (url.href !== location.href) {
      try { history[pushNavigation ? "pushState" : "replaceState"](null, "", url); }
      catch { /* Some browsers restrict local file history updates. */ }
    }
    pushNavigation = false;
  }
  window.addEventListener("popstate", () => location.reload());
  function updateHighlight() {
    if (projected()) return;
    const picked = pinnedTransition() ?? visibleEdges.find(e => edgeId(e) === hoveredEdge);
    const trace = traceNodes();
    const fullPath = pinnedEdge ? pinnedRoute() : picked ? visibleEdges.filter(e => pathKey(e) === pathKey(picked)) : [];
    const activeIds = new Set(activeNodes().map(n => n.id));
    const pathEdges = fullPath.filter(e => activeIds.has(e.from) && activeIds.has(e.to));
    const ids = new Set(pathEdges.map(edgeId));
    const nodes = new Set(pathEdges.flatMap(e => [e.from, e.to]));
    if (followedHandoff && activeIds.has(followedHandoff.to)) nodes.add(followedHandoff.to);
    const isolate = nodes.size > 0;
    const traced = new Set(trace);
    const hits = new Set(activeNodes().filter(n => matchesHighlight(n)).map(n => n.id));
    const filtering = currentFlow() && highlight !== "all";
    el("match-count").hidden = !filtering;
    el("match-count").textContent = hits.size + " visible";
    for (const n of world.querySelectorAll(".map-node")) {
      const id = n.dataset.node;
      n.setAttribute("opacity", isolate ? nodes.has(id) ? 1 : .20 : filtering ? hits.has(id) ? 1 : .23 : traced.size && !traced.has(id) && id !== selected ? .36 : 1);
    }
    world.querySelectorAll(".map-edge").forEach((g, i) => {
      const e = visibleEdges[i], id = edgeId(e);
      const tracedEdge = flows[view].scenes?.[scene] ? traced.has(e.from) && traced.has(e.to)
        : trace.some((value, at) => at && value === e.to && trace[at - 1] === e.from);
      const vivid = isolate ? ids.has(id) : !filtering && tracedEdge;
      const dim = isolate ? !vivid : filtering ? !hits.has(e.to) && !hits.has(e.from) : trace.length && !vivid;
      const line = g.querySelector(".edge-visible");
      g.setAttribute("opacity", dim ? .15 : 1);
      g.setAttribute("aria-pressed", String(id === pinnedEdge));
      line.setAttribute("stroke", vivid ? lineColors.loop : lineColors[e.type]);
      line.setAttribute("stroke-width", vivid ? 3 : e.type === "loop" ? 2.4 : 1.8);
      line.setAttribute("marker-end", `url(#arrow-${vivid ? "trace" : e.type})`);
    });
    el("route-tip").hidden = !picked;
    el("clear-route").hidden = !pinnedEdge;
    el("back-to-routing").hidden = !followedHandoff || scope === "routing";
    if (picked) {
      el("route-tip-text").textContent = followedHandoff
        ? "Pinned · " + handoffOrigin() + " to " + flowNode(followedHandoff.to).title
        : (pinnedEdge ? "Pinned · " : "") + edgeTitle(picked);
    }
  }
  function toggleEdge(id) {
    if (selectedAgent) {
      leaveAgent();
      syncLink();
    }
    const previous = pinnedEdge;
    resetRoute();
    if (previous !== id) {
      pinnedEdge = id;
      inspectTransition = true;
    }
    updateHighlight(); renderInspector();
  }
  function clearRoute() {
    resetRoute();
    updateHighlight(); renderInspector();
  }
  function returnToRouting() {
    if (!followedHandoff) return;
    scope = "routing";
    layers.analysis = true;
    selected = followedHandoff.from;
    inspectTransition = false;
    hoveredEdge = null;
    render(true);
    requestAnimationFrame(() => world.querySelector('[data-node="' + selected + '"]')?.focus({ preventScroll: true }));
  }
  function updateTransform() {
    world.setAttribute("transform", `translate(${pan.x} ${pan.y}) scale(${scale})`);
    const percent = Math.round(scale * 100) + "%";
    if (el("zoom-level").textContent !== percent) el("zoom-level").textContent = percent;
    renderMinimap();
  }
  function renderMinimap() {
    const mini = el("minimap"), f = bounds(), ratio = Math.min(151 / f.width, 85 / f.height);
    const ox = (160 - f.width * ratio) / 2, oy = (94 - f.height * ratio) / 2 - f.y * ratio;
    mini.replaceChildren(svg("rect", { x: 0, y: 0, width: 160, height: 94, rx: 5, fill: "#f6f8fc" }));
    for (const n of projected() ? layout.boxes : activeNodes()) {
      mini.append(svg("rect", { x: ox + n.x * ratio, y: oy + n.y * ratio, width: n.width * ratio, height: n.height * ratio,
        rx: 1.5, fill: n.active || n.id === selected ? "#2365ed" : projected() ? "#a4b9d8" : palette[kind(n)][1] }));
    }
    const x = Math.max(0, ox - pan.x / scale * ratio), y = Math.max(0, oy - pan.y / scale * ratio);
    const xr = Math.min(160, ox + (viewport.clientWidth - pan.x) / scale * ratio);
    const yr = Math.min(94, oy + (viewport.clientHeight - pan.y) / scale * ratio);
    if (xr > x && yr > y) mini.append(svg("rect", { x, y, width: xr - x, height: yr - y, rx: 3, fill: "none", stroke: "#375abb", "stroke-width": 1.5 }));
  }
  function revealSelection(id = selected) {
    if (!currentFlow() || !viewport.clientWidth) return;
    let n;
    if (projected()) {
      const { plan, state } = canvas();
      const key = mode === "phases" && state.phase !== null && id === selected ? "phase-" + state.phase : id;
      n = layout.anchors.get(key) ?? layout.anchors.get(plan.workers[plan.station(id)].id);
    } else n = activeNodes().find(n => n.id === id);
    if (!n) return;
    const left = n.x * scale + pan.x, right = left + n.width * scale;
    if (left < 10 || right > viewport.clientWidth - 10) {
      pan.x += (viewport.clientWidth - left - right) / 2;
      clampScroll();
      updateTransform();
    }
    // Bring the body of a newly opened phase or workflow into view.
    // Tall cards start at the top and keep the reader's chosen zoom.
    const available = viewport.clientHeight - 98;
    const height = n.contentHeight ?? n.height;
    const top = n.y * scale + pan.y, bottom = top + height * scale;
    if (n.contentHeight && (top < 0 || bottom > viewport.clientHeight - 80)) {
      pan.y = 14 + Math.max(0, (available - height*scale)/2) - n.y*scale;
      clampScroll();
      updateTransform();
      return;
    }
    if (top < 0 || bottom > viewport.clientHeight - 80) {
      pan.y += Math.max(14 - top, (viewport.clientHeight - 80 - top - bottom) / 2);
      clampScroll();
      updateTransform();
    }
  }
  function clampScroll() {
    const f = bounds(), max = 14 - f.y * scale;
    const min = Math.min(max, viewport.clientHeight - 90 - (f.y + f.height) * scale);
    pan.y = Math.max(min, Math.min(max, pan.y));
    const gap = viewport.clientWidth - f.width * scale;
    pan.x = gap >= 28 ? gap / 2 : Math.min(14, Math.max(gap - 14, pan.x));
  }
  function fitWidth() {
    if (!viewport.clientWidth) return;
    const f = bounds();
    scale = Math.min(1.5, (viewport.clientWidth - 28) / f.width);
    pan = { x: (viewport.clientWidth - f.width * scale) / 2, y: 14 - f.y * scale };
    updateTransform();
  }
  function frameGuide() {
    if (!viewport.clientWidth) return;
    if (phaseView) {
      pan = {x:(viewport.clientWidth-layout.width*scale)/2, y:14};
      updateTransform();
      revealSelection();
      return;
    }
    if (projected() || !prView(view)) return fit();
    fitWidth();
    // The six-column overview needs a little more room than wrapping paths.
    const min = mode === "full" && !byActor ? .84 : laneMinScale;
    scale = Math.max(min, Math.min(scale, 1.12));
    clampScroll();
    updateTransform();
    revealSelection();
  }
  function fit() {
    if (!viewport.clientWidth) return;
    const f = bounds(), pad = viewport.clientWidth < 600 ? 18 : 24;
    const actual = Math.min((viewport.clientWidth - pad) / f.width, (viewport.clientHeight - pad - 76) / f.height, 1.25);
    minScale = Math.min(.20, Math.max(projected() ? .02 : .08, actual * .68));
    scale = Math.max(minScale, actual);
    const freeHeight = viewport.clientHeight - f.height * scale - 76;
    pan = { x: (viewport.clientWidth - f.width * scale) / 2,
      y: Math.max(12, freeHeight / 2) - f.y * scale };
    updateTransform();
  }
  function fitPhase(phase) {
    const box = layout.anchors.get("phase-"+phase);
    const padding = 36;
    const available = graph.clientHeight - 2*padding;
    scale = Math.min(1.35, (viewport.clientWidth-32)/layout.width, available/box.contentHeight);
    pan = {x:(viewport.clientWidth-layout.width*scale)/2, y:padding+(available-box.contentHeight*scale)/2-box.y*scale};
    updateTransform();
  }
  function zoom(factor, anchorX = viewport.clientWidth / 2, anchorY = viewport.clientHeight / 2) {
    const value = Math.min(2.6, Math.max(minScale, scale * factor)), ratio = value / scale;
    pan = { x: anchorX - (anchorX - pan.x) * ratio, y: anchorY - (anchorY - pan.y) * ratio };
    scale = value;
    updateTransform();
  }

  const namesForEvents = { issue_opened: "Issue opened", issue_labeled: "Issue labeled", issue_commented: "Issue comment",
    pull_request_commented: "Pull request comment", pull_request_labeled: "Pull request labeled",
    pull_request_opened: "Pull request opened", pull_request_merged: "Pull request merged" };
  function code(value) { return html("code", value); }
  function stringifyValue(value) { return typeof value === "string" ? JSON.stringify(value) : String(value); }
  function ruleView(rule) {
    if (rule.rules) {
      const group = html("div", undefined, "filter");
      if (rule.rules.length > 1) group.append(html("div", rule.join === "or" ? "Any condition" : "All conditions", "meta-text"));
      rule.rules.forEach(r => group.append(ruleView(r)));
      return group;
    }
    const row = html("div", undefined, "filter");
    row.append(code(rule.field), document.createTextNode(" " + rule.operator + " "), code(stringifyValue(rule.value)));
    return row;
  }
  function triggerView(t) {
    const box = html("div", undefined, "trigger");
    if (t.event === "manual") {
      box.append(html("div", "Slash command", "event-name"), code(t.command ?? "Manual"));
      if (t.requireMention) box.append(html("p", "Requires @overcut."));
    } else {
      box.append(html("div", namesForEvents[t.event] ?? t.event, "event-name"));
      if (t.conditions) box.append(ruleView(t.conditions));
      if (t.customEvent?.name) box.append(code(t.customEvent.name));
    }
    return box;
  }
  function section(parent, name) {
    const s = html("section");
    s.append(html("h3", name)); parent.append(s);
    return s;
  }
  function list(parent, rows, ordered = false) {
    const l = html(ordered ? "ol" : "ul");
    rows.forEach(value => l.append(html("li", value)));
    parent.append(l);
  }
  function accessSummary(parent, w) {
    if (data.runPolicy?.workflows.includes(w.id)) {
      const policy = section(parent, "Before workflow steps");
      policy.append(html("p", "Snyk Dependency Firewall · Project-wide npm default"));
      policy.append(html("p", `On start guardrail verified on ${data.runPolicy.workflows.length} workflows · ${data.runPolicy.verified}. Later steps can read the firewall credentials and override the registry.`, "meta-text"));
    }
    const grant = html("details");
    grant.append(html("summary", "Permissions and access"));
    if (!w.declaredAccess.length) {
      grant.append(html("p", "No explicit credential binding in the snapshot. Runner integrations may still grant access."));
    }
    for (const access of w.declaredAccess) {
      grant.append(html("p", "Declared scope · " + access.scope));
      if (access.readWrite) grant.append(html("p", "Read and write · " + access.readWrite.join(", ")));
      if (access.read) grant.append(html("p", "Read · " + access.read.join(", ")));
    }
    grant.append(html("p", "Verify effective access on the target repository before enabling writes.", "meta-text"));
    parent.append(grant);
  }
  const overview = el("architecture-dialog");
  el("architecture").addEventListener("click", () => {
    const nodes = activeNodes(), target = el("inventory");
    const workers = [...new Map(nodes.filter(n => n.workflow).map(n => [n.workflow.id,n])).values()];
    const roles = [...new Set(workers.flatMap(n => n.workflow.agents))];
    el("architecture-title").textContent = flows[view].title + " · Architecture";
    target.replaceChildren(html("p", "Orchestration · " + el(mode).textContent +
      ". Repeated workflows and roles count once. Examples describe the snapshot, not live runs.", "summary"));
    const stats = html("div", undefined, "totals");
    for (const [name,value] of [["Triggers",nodes.filter(n => kind(n) === "trigger").length],
      ["Workflows",workers.length],["AI roles",roles.length],["Decisions",nodes.filter(n => kind(n) === "decision").length]]) {
      const item = html("div");
      item.append(html("strong",value),name);
      stats.append(item);
    }
    target.append(stats);
    if (roles.length) section(target,"AI roles").append(html("p", roles.join(" · ")));
    const systems = new Set(["GitHub"]);
    if (nodes.some(n => kind(n) === "ci")) systems.add("GitHub Actions");
    if (nodes.some(n => n.scan || n.workflow?.id.startsWith("snyk-"))) systems.add("Snyk Evo");
    section(target,"External systems").append(html("p",[...systems].join(" · ")));
    const outcomes = nodes.filter(n => ["done","hold","stop","human"].includes(kind(n)) ||
      (!n.context && !flows[view].edges.some(e => e.from === n.id)));
    if (outcomes.length) section(target,"Outcomes and waits").append(html("p",outcomes.map(n => n.title).join(" · ")));
    if (workers.length) {
      const changes = section(target,"Possible GitHub writes");
      changes.append(html("p","Select a workflow to inspect its role and permissions. These are possible effects, not proof of access."));
      for (const n of workers) {
        const item = html("div",undefined,"effect");
        item.append(action(n.workflow.name, () => {
          overview.close();
          revealNode(n.id);
          if (el("focus").getAttribute("aria-pressed") === "true") el("focus").click();
          if (!mobile.matches) setInspector(true);
          else el("inspector").scrollIntoView();
        }), html("p", contracts[n.workflow.id]?.[1] ?? "Review the workflow definition."));
        changes.append(item);
        accessSummary(changes,n.workflow);
      }
    }
    overview.showModal();
  });
  function compareReview(target, { plan, details }) {
    const policy = plan.binding?.review;
    if (!policy) return;
    const rules = section(target, "Review in this orchestration");
    list(rules, [details.clean[policy.clean], "After a push, run " +
      plan.W.find(w => w.id === policy.pushed).name + " on the new head.", details.budget[policy.fixBudget]]);
    for (const [id,key] of guides) {
      if (key !== view) rules.append(action("Compare · " + data.orchestrations[id].name, () => setView(key,"review")));
    }
  }
  function inspectPart(target) {
    const current = canvas(), { plan, state, details } = current;
    const i = plan.direct.get(selected);
    if (i === undefined) return false;
    const w = plan.W[i];
    if (mode === "phases" && state.phase !== null) {
      const phase = state.phase, group = plan.groups[phase];
      el("node-kind").textContent = "Phase " + (phase+1);
      target.append(html("h2",plan.names[phase]));
      if (details.summary[phase]) target.append(html("p",details.summary[phase],"summary"));
      if (state.phases.has(phase) && !viewport.hidden) {
        target.append(action("Fit this phase", () => fitPhase(phase)));
      }
      const members = section(target,"Workflows");
      for (const j of group) members.append(action(plan.W[j].name,() => selectNode(plan.workers[j].id)));
      if (group.some(j => plan.W[j].id === "code-review")) compareReview(target,current);
      return true;
    }
    if (mode === "phases" && state.outcome) {
      const choice = details.choices(i).find(c => c.text === state.outcome && c.target === null);
      if (choice) {
        el("node-kind").textContent = "Wait or stop";
        target.append(html("h2",choice.text), html("p",w.name,"summary"));
        for (const [reason, result] of choice.matches) section(target,reason).append(html("p",result));
        target.append(action("Back to " + w.name, () => selectNode(selected)));
        return true;
      }
    }
    const part = mode === "phases" && w.steps.find(s => s.key === state.detail);
    if (!part) return false;
    el("node-kind").textContent = "Step " + (w.steps.indexOf(part)+1) + " · " + part.kind.replaceAll("-"," ");
    target.append(html("h2",part.name),html("p",part.note,"summary"));
    if (part.agentIds.length) section(target,"Participating agents").append(agentLinks(part.agentIds));
    target.append(action("Back to " + w.name, () => selectNode(selected)));
    return true;
  }
  function inspectWorker(target) {
    const current = canvas(), { plan, state, details } = current;
    const i = plan.direct.get(selected);
    if (i === undefined) {
      target.append(action("Locate in Full graph", () => setMode("full")));
      return;
    }
    if (mode === "map") target.append(action("Open in Phases", () => setMode("phases")));
    else if (!viewport.hidden) target.append(action(state.workers.has(i) ? "Collapse steps" : "Show steps",
      () => pick("worker",i)));
    if (plan.W[i].id === "code-review") compareReview(target,current);
    const exits = details.edges(i);
    if (exits.length) {
      const routes = section(target, "Conditions and outcomes");
      for (const [when, to] of exits) {
        const row = html("p", undefined, "outcome");
        row.append(html("strong",when + " · "),typeof to === "number" ?
          action(plan.W[to].name, () => selectNode(plan.workers[to].id)) : to);
        routes.append(row);
      }
    }
  }

  function kindBadge(component) {
    const badge = html("div", undefined, "kind-icon");
    badge.append(icon(component, 23));
    badge.style.background = palette[component][0];
    badge.style.color = palette[component][2];
    badge.style.borderColor = palette[component][1];
    return badge;
  }
  function agentLinks(ids) {
    const row = html("span", undefined, "roles");
    for (const id of ids) {
      if (row.childElementCount) row.append(" · ");
      const agent = relationships.agents.get(id);
      row.append(action(agent.name, () => selectAgent(agent), "agent-link"));
    }
    return row;
  }
  function openPath(orchestration, workflow) {
    const key = orchestrationView(orchestration);
    const node = guidesByView[key].nodes.find(n => !n.triggerEntry && n.workflow?.id === workflow.id);
    if (key === "journey") layers = { analysis: true, review: true };
    setView(key, node?.id);
  }
  function inspectAgent(target, agent) {
    el("node-kind").textContent = "Agent";
    target.append(kindBadge("agent"), html("h2", agent.name));
    const back = action("← Back to selection", () => {
      leaveAgent();
      syncLink();
      renderInspector();
    }, "agent-back");
    target.append(back);
    if (!agent.assignments.length) {
      target.append(html("p", "No workflows are assigned to this agent. No orchestrations use it in this snapshot.", "summary"));
      return;
    }
    const count = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
    const stepCount = agent.assignments.reduce((sum, a) => sum + a.steps.length, 0);
    target.append(html("p", count(stepCount, "configured step") + " across " +
      count(agent.assignments.length, "workflow") + " · " + count(agent.callers.length, "orchestration"), "summary"));
    const direct = section(target, "Workflows · " + agent.assignments.length);
    for (const {workflow, steps} of agent.assignments) {
      const card = html("div", undefined, "usage-card");
      const link = action(workflow.name, () => selectWorkflow(workflow), "usage-title");
      link.prepend(icon("workflow", 16));
      const list = html("ol", undefined, "agent-steps");
      for (const step of steps) {
        const row = html("li", step.name);
        row.value = step.number;
        const membership = html("div", undefined, "membership");
        if (step.peers.length) membership.append("Shared with ", agentLinks(step.peers));
        else membership.append(step.session ? "Solo session" : "Solo");
        row.append(membership);
        list.append(row);
      }
      card.append(link, list);
      direct.append(card);
    }
    const indirect = section(target, "Orchestrations · " + agent.callers.length);
    if (!agent.callers.length) indirect.append(html("p", "No orchestration uses these workflows."));
    for (const {orchestration, paths} of agent.callers) {
      const card = html("div", undefined, "usage-card");
      const link = action(orchestration.name, () => setView(orchestrationView(orchestration)), "usage-title usage-parent");
      link.prepend(icon("journey", 16));
      card.append(link);
      for (const {workflow, role} of paths) {
        const path = action(undefined, () => openPath(orchestration, workflow), "usage-path");
        path.append(html("span", role), workflow.name);
        card.append(path);
      }
      indirect.append(card);
    }
  }
  function renderInspector() {
    const target = el("detail");
    target.parentElement.scrollTop = 0;
    target.replaceChildren();
    if (selectedAgent) return inspectAgent(target, selectedAgent);
    if (projected() && inspectPart(target)) return;
    const pinned = pinnedTransition();
    if (pinned && inspectTransition) {
      const [from, to] = [pinned.from, pinned.to].map(flowNode);
      el("node-kind").textContent = visibleEdges.find(e => edgeId(e) === pinnedEdge)?.relation ?? "Transition";
      target.append(html("h2", edgeTitle(pinned)), html("p", pinned.detail ?? "This line shows how the factory can move between the two states.", "summary"));
      const ends = section(target, "Connected states");
      list(ends, [from.title, to.title]);
      const related = section(target, "Inspect this route"), row = html("div", undefined, "related");
      for (const n of [from, to]) row.append(action(n.title, () => revealNode(n.id)));
      related.append(row, action("Clear pinned route", clearRoute));
      const handoffs = new Set(pinnedRoute().map(e => flowNode(e.to)).filter(n => n?.type === "handoff"));
      for (const handoff of handoffs) {
        const delivery = view === "journey" && handoff.choices?.map(flowNode).find(n => n && journeyRegion(n) === "delivery");
        if (delivery) section(target, "Handoff to Delivery").append(action(delivery.title, () => revealNode(delivery.id, handoff.id)));
      }
      return;
    }
    const current = activeNodes().find(n => n.id === selected);
    if (!current) {
      el("node-kind").textContent = "Flow";
      target.append(html("h2", flows[view].title), html("p", "Select a node to inspect its exact triggers and what happens next.", "summary"));
      return;
    }
    const w = current.workflow, q = current.orchestration, stage = current.stage;
    const component = kind(current);
    el("node-kind").textContent = labels[component];
    target.append(kindBadge(component));
    target.append(html("h2", current.triggerEntry ? current.title : w?.name ?? current.title));
    if (w && !current.triggerEntry) {
      target.append(w.agentIds.length ? agentLinks(w.agentIds) : html("p", "Deterministic script", "roles"));
    }
    target.append(html("p", current.detail ?? w?.summary ?? current.note, "summary"));
    if (q?.id === data.prToMerge.id || (view === "merge" && w)) {
      const outcomes = data.prToMerge.outcomes.filter(row => q || row.workflows.includes(w.id));
      if (outcomes.length) {
        const panel = section(target, "Merge outcomes");
        for (const row of outcomes) {
          const item = html("details");
          item.append(html("summary", row.label + " · " + row.dispositionLabel));
          if (q) item.append(html("p", row.workflows.map(id => data.workflows.find(worker => worker.id === id).name).join(" · "), "meta"));
          item.append(html("p", row.evidence), html("p", row.next));
          panel.append(item);
        }
      }
    }
    if (projected()) inspectWorker(target);
    if (w && !current.triggerEntry && contracts[w.id]) {
      const [input, output] = contracts[w.id];
      if (!projected() && prView(view) && !viewport.hidden) target.append(action(expanded === current.id ? "Collapse steps" : "Show " + w.steps.length + " steps on canvas", () => {
        expanded = expanded === current.id ? null : current.id;
        selectNode(current.id);
      }));
      section(target, "Uses").append(html("p", input));
      section(target, "Actions and output").append(html("p", output));
    }
    if (followedHandoff && journeyRegion(current) === "delivery" && followsPin(current.id)) {
      const handoff = section(target, "Pinned handoff");
      handoff.append(html("p", "Continued from " + handoffOrigin() + "."));
      handoff.append(action("Back to Routing", returnToRouting));
    }
    const incoming = flows[view].edges.filter(e => e.to === current.id && !flowNode(e.from)?.layer?.endsWith("-off"));
    if (inLanes() || (flows[view].branched && incoming.length)) {
      const start = section(target, "What starts it");
      if (current.id === "create" && !inLanes()) {
        start.append(html("p", "After triage, verify bugs before reusing or requesting a design. A separate /pr request starts with Authorize Intake."));
      } else if (incoming.length) {
        list(start, incoming.map(e => flowNode(e.from).title + " → " + edgeTitle(e)));
      } else {
        start.append(html("p", current.id === "head" ? "GitHub can start CI before the factory receives a request." :
          namesForEvents[current.trigger?.event] ?? current.note));
      }
    }
    const nextAnchor = target.lastElementChild;
    if (inLanes() && current.ref) {
      target.append(action("See in full graph", () => setMode("full")));
    }
    if (current.context) {
      if (current.scan) {
        target.append(action("Inspect scan intake", () => setView("routes-standalone-security-scan-merged")));
      }
      if (current.steps) list(section(target, current.id === "ci" ? "Job steps" : "Evidence and policy"), current.steps, current.id === "ci");
      if (current.sources) {
        const ref = data.lifecycle.reference;
        const source = section(target, "Reference files");
        for (const file of current.sources ?? []) {
          const link = html("a", file.split("/").pop() + " ↗", "source-link");
          link.href = "https://github.com/" + ref.repository + "/blob/" + ref.revision + "/.github/" + file;
          link.target = "_blank";
          link.rel = "noopener";
          source.append(link);
        }
      }
    }
    if (q) {
      const s = section(target, "Entry triggers");
      (current.trigger ? [current.trigger] : q.entryTriggers).forEach(t => s.append(triggerView(t)));
      const next = section(target, "How the orchestration runs");
      const first = data.workflows.find(w => w.id === q.entryTriggers[0]?.firstWorkflowId)?.name;
      list(next, [
        "Tracks the GitHub item that matched this entry.",
        first ? "Immediately calls " + first + "." : "Starts the configured first workflow.",
        "The supervisor chooses subsequent workflows from the allowed set.",
        `Up to ${q.limits.steps} steps, ${q.limits.parallel} active step at a time, and ${q.limits.repeats} ${q.limits.repeats === 1 ? "run" : "runs"} per workflow.`,
      ]);
      const allowed = html("details");
      allowed.append(html("summary", `Allowed workflows (${q.allowedWorkflowIds.length})`));
      const links = html("div", undefined, "related");
      for (const id of q.allowedWorkflowIds) {
        const worker = data.workflows.find(w => w.id === id);
        if (worker) links.append(action(worker.name, () => selectWorkflow(worker)));
      }
      allowed.append(links);
      target.append(allowed);
      if (!flows[view].routeDetail) {
        target.append(action("View declared routes", () => setView("routes-" + q.id)));
      } else {
        if (guides.has(q.id)) target.append(action("Back to diagram", () => setView(guides.get(q.id))));
      }
    } else if (w) {
      const more = html("details");
      more.append(html("summary", "Other entry points and uses"));
      const s = section(more, w.orchestrationOnly ? "How it starts" : "Exact standalone triggers");
      if (w.orchestrationOnly) {
        s.append(html("p", w.requestTriggers.length ? "Standalone requests start with Authorize Intake. The supervisor selects the worker after a pass." : "Only called by an orchestration."));
        for (const q of Object.values(data.orchestrations)) {
          if (!q.id.startsWith("standalone-") || q.routes.at(-1).to !== w.id) continue;
          (current.trigger ? [current.trigger] : q.entryTriggers).forEach(t => s.append(triggerView(t)));
          s.append(action("Trace " + q.name, () => setView("routes-" + q.id)));
        }
      } else {
        w.triggers.forEach(t => s.append(triggerView(t)));
      }
      const parents = relationships.callers([w]);
      if (parents.length) {
        const related = html("div", undefined, "related");
        for (const {orchestration, paths} of parents) {
          const prefix = paths.some(p => p.role === "Authorization handoff") ? "Authorizes " : "";
          related.append(action(prefix + orchestration.name, () => openPath(orchestration, w)));
        }
        section(more, "Used by orchestrations").append(related);
      }

      if (data.orchestration.allowedWorkflowIds.includes(w.id)) {
        const o = section(more, "Inside Issue to PR");
        o.append(html("p", w.name === "Assess Repository Scope" ? "Runs first after intake." : w.name === "Automated Ticket Triage" ? "Runs after scope passes. Its standalone /triage trigger is a separate entry." :
          stage ? "The supervisor can call this workflow directly. On an orchestrated issue, its routing label shows the active step." :
          "The supervisor can call this workflow directly without its standalone trigger firing."));
      }
      if (data.prToReady.allowedWorkflowIds.includes(w.id)) {
        const o = section(more, "Inside PR to Ready");
        o.append(html("p", w.name === "Assess Repository Scope" ? "Runs first after authorization." : w.name === "Code Review" ? "Reviews the exact head after CI passes, including forks. Check earlier unresolved threads even after an empty approval." :
          w.id === "verify-ci" ? "Check the exact head after scope and every push. A pending approval with .github/ changes needs a maintainer." :
          w.id === "fix-ci-failures" ? "Reproduce and fix a failed job before review, sharing the five-round budget." :
          w.id === "deliver-fork-fix" ? "Only an explicit fork permission failure qualifies. Verify the exact patch and destination, then recheck CI." :
          "Batch actionable MAJOR and BLOCKER findings with safe MINOR and NIT fixes. After fork delivery, recheck bot-only threads against the approved change and green CI. If a push is unavailable and the head is current, it posts a patch or suggestions."));
      }
      if (data.prToMerge.allowedWorkflowIds.includes(w.id)) {
        const o = section(more, "Inside PR to Merge");
        const role = {
          "Assess Repository Scope": "Runs first after authorization.",
          "Code Review": "Reused after scope passes and after any pushed fix. The merge workflow requires a fresh approval on the current head.",
          "Fix Review Comments": "Check both new and earlier open threads at all severities. Verified delivery returns to CI and review. A no-change pass can resolve a fully addressed bot-only thread after a fork push.",
          "Verify and Merge PR to Main": "Verify authorization, approval, open threads, CI and mergeability. Report the merge SHA or the reason the PR remains open.",
        };
        o.append(html("p", role[w.name]));
      }
      if (stage) {
        const phases = section(target, "State and outcome");
        list(phases, [`Active: ${stage.label}`, `Waiting for input: ${stage.waiting}`, `Output: ${stage.result}`, "The workflow clears its routing label when it finishes."]);
      }
      if (w.id === data.intake.workflow) {
        const s = section(target, "Requester policy");
        list(s, [...data.intake.rules, `External contributor rule ${data.intake.externalRuleEnabled ? "enabled" : "disabled"}.`]);
      }
      const steps = html("details");
      steps.append(html("summary", `Execution steps (${w.steps.length})`));
      list(steps, w.steps.map(s => [s.name, s.action, ...s.agentIds.map(id => data.agents[id].name)].join(" · ")), true);
      target.append(steps);
      accessSummary(target,w);
      target.append(more);
    } else if (current.trigger) {
      section(target, "Exact trigger").append(triggerView(current.trigger));
    }
    const relatedIds = new Set([...(current.choices ?? []), ...flows[view].edges
      .filter(e => e.from === current.id && !flowNode(e.to)?.layer?.endsWith("-off")).map(e => e.to)]);
    const nextNodes = [...relatedIds].map(id => flows[view].nodes.find(n => n.id === id)).filter(Boolean);
    if (nextNodes.length) {
      const next = section(target, "What happens next"), row = html("div", undefined, "related");
      nextNodes.forEach(n => {
        const edge = flows[view].edges.find(e => e.from === current.id && e.to === n.id);
        const reason = edge && prView(view) && window.factoryComponents.transition(edge, current, n).condition;
        const b = action(n.title, () => revealNode(n.id));
        if (reason) {
          const copy = html("span");
          copy.append(html("small", reason), document.createTextNode(n.title));
          b.replaceChildren(copy);
        }
        row.append(b);
      });
      next.append(row);
      nextAnchor.after(next);
    }
  }
  function matchesSearch(...values) {
    const query = el("finder").value.trim().toLowerCase();
    return !query || values.flat().some(value => String(value ?? "").toLowerCase().includes(query));
  }
  function triggerTerms(triggers) {
    const terms = [];
    function collect(condition) {
      if (condition?.rules) condition.rules.forEach(collect);
      else if (condition?.value) terms.push(condition.value);
    }
    for (const t of triggers) {
      terms.push(t.event, namesForEvents[t.event], t.command);
      collect(t.conditions);
    }
    return terms;
  }
  function renderNav() {
    const views = el("views");
    views.replaceChildren();
    const standalone = Object.values(data.orchestrations)
      .filter(q => !guides.has(q.id))
      .sort((a, b) => a.name.localeCompare(b.name));
    const delivery = Array.from(guides.keys(), id => data.orchestrations[id]);
    let lastGroup;
    for (const q of [...delivery, ...standalone]) {
      const key = orchestrationView(q), f = guidesByView[key];
      const triggers = [...q.entryTriggers, ...f.nodes.flatMap(n => n.trigger ? [n.trigger] : [])];
      if (!matchesSearch(q.name, f.title, triggerTerms(triggers))) continue;
      const query = el("finder").value.trim().toLowerCase();
      const match = query && (f.nodes.find(n => n.trigger && n.title.toLowerCase() === query)
        || f.nodes.find(n => n.trigger && matchesSearch(triggerTerms([n.trigger]))));
      const button = action(undefined, () => setView(key, match?.id), "nav-item");
      button.setAttribute("aria-current", String(key === view || "routes-" + q.id === view));
      button.title = q.name;
      const group = f.standalone ? "Standalone" : "Delivery";
      if (group !== lastGroup) {
        views.append(html("h2", group));
        lastGroup = group;
      }
      const title = f.standalone ? f.title.replace(/^Standalone /, "") : f.title;
      button.append(icon("journey", 16), html("span", title));
      views.append(button);
    }
    el("orchestration-count").textContent = views.querySelectorAll("button").length;
    if (!views.children.length) views.append(html("p", "No orchestrations match.", "nav-empty"));
    const reference = el("reference");
    reference.replaceChildren();
    for (const key of ["manual", "pr"]) {
      const button = action(undefined, () => setView(key), "nav-item");
      button.setAttribute("aria-current", String(key === view));
      button.append(icon(key, 16), html("span", flows[key].title));
      reference.append(button);
    }
    renderWorkflowList();
    renderAgentList();
  }
  function markAgent() {
    for (const button of el("agent-list").querySelectorAll("button")) {
      button.setAttribute("aria-current", String(selectedAgent?.id === button.dataset.agent));
    }
  }
  function renderAgentList() {
    const dest = el("agent-list");
    dest.replaceChildren();
    for (const agent of [...relationships.agents.values()].sort((a,b) => a.name.localeCompare(b.name))) {
      if (!matchesSearch(agent.name, agent.id)) continue;
      const button = action(undefined, () => selectAgent(agent), "agent-item");
      button.dataset.agent = agent.id;
      const count = agent.assignments.length;
      button.title = agent.name + " · " + count + (count === 1 ? " workflow" : " workflows");
      const total = html("span", count, "assignment-count");
      total.setAttribute("aria-hidden","true");
      button.append(icon("agent",16), html("span",agent.name), total);
      dest.append(button);
    }
    el("agent-count").textContent = dest.children.length;
    if (!dest.children.length) dest.append(html("p", "No agents match.", "nav-empty"));
    markAgent();
  }
  function selectAgent(agent) {
    selectedAgent = agent;
    el("agent-group").open = true;
    markAgent();
    if (!mobile.matches) el("agent-list").querySelector('[aria-current=true]')?.scrollIntoView({block: "nearest"});
    pushNavigation = true;
    syncLink();
    renderInspector();
    if (panelToggle.getAttribute("aria-expanded") === "false") setInspector(true);
  }
  function leaveAgent() {
    if (!selectedAgent) return;
    selectedAgent = undefined;
    pushNavigation = true;
    markAgent();
  }
  function renderWorkflowList() {
    const dest = el("workflow-list");
    const current = activeNodes().find(n => n.id === selected);
    dest.replaceChildren();
    for (const w of [...data.workflows].sort((a, b) => a.name.localeCompare(b.name))) {
      if (!matchesSearch(w.name, triggerTerms([...w.triggers, ...w.requestTriggers]))) continue;
      const b = action(undefined, () => selectWorkflow(w), "workflow-item");
      b.append(icon("workflow", 16), html("span", w.name));
      b.setAttribute("aria-current", String(current?.workflow?.id === w.id));
      dest.append(b);
    }
    el("workflow-count").textContent = dest.children.length;
    if (!dest.children.length) dest.append(html("p", "No workflows match.", "nav-empty"));
  }
  function selectWorkflow(w) {
    const inCurrent = activeNodes().find(n => n.workflow?.id === w.id && !n.triggerEntry);
    if (inCurrent) { selectNode(inCurrent.id); return; }
    const target = Object.keys(guidesByView).find(key => guidesByView[key].nodes.some(n => n.workflow?.id === w.id && !n.triggerEntry));
    if (target) {
      if (target === "journey") layers = { analysis: true, review: true };
      const node = guidesByView[target].nodes.find(n => n.workflow?.id === w.id && !n.triggerEntry);
      setView(target, node.id);
    }
  }
  function selectNode(id, keep = false) {
    leaveAgent();
    if (!keep) focusWorker(id);
    if (expanded !== id) expanded = null;
    if (!followsPin(id)) resetRoute();
    hoveredEdge = null; inspectTransition = false;
    selected = id;
    const sequence = examplesForView()[scene]?.nodes;
    const inspectingPhase = keep && canvas().state.phase !== null;
    if (!inspectingPhase && sequence && sequence[step] !== id && sequence.includes(id)) {
      const next = sequence.indexOf(id, step);
      step = next < 0 ? sequence.indexOf(id) : next;
    }
    renderControls();
    renderGraph();
    revealSelection();
    renderInspector();
    renderWorkflowList();
  }
  function revealNode(id, fromId = selected) {
    const node = flowNode(id), from = flowNode(fromId);
    if (!node) return;
    leaveAgent();
    const handoff = issueGraph() && pinnedEdge && from?.type === "handoff" &&
      from.choices?.includes(id) && followsPin(from.id) && journeyRegion(node) === "delivery";
    if (handoff) followedHandoff = { from: fromId, to: id };
    if (issueGraph() && scope !== "all" && scope !== journeyRegion(node)) {
      const sequence = examplesForView()[scene]?.nodes;
      if (sequence?.includes(id) && sequence[step] !== id) step = sequence.indexOf(id);
      scope = journeyRegion(node);
      if (node.layer && !node.layer.endsWith("-off")) layers[node.layer] = true;
      selected = id; hoveredEdge = null; inspectTransition = false;
      if (!followsPin(id)) resetRoute();
      render(true);
      return;
    }
    if (!activeNodes().some(n => n.id === id) && node.layer) {
      layers[node.layer] = true;
      selected = id; hoveredEdge = null; inspectTransition = false;
      if (!followsPin(id)) resetRoute();
      render(true);
      return;
    }
    selectNode(id);
    revealSelection();
  }
  function renderRevision(steps) {
    const line = el("revision");
    line.hidden = true;
    if (!steps || !prView(view)) return;
    const refs = steps.map(id => flowNode(id)?.ref ?? id);
    const review = refs.indexOf("review");
    const nextReview = refs.indexOf("review", review + 1);
    const changed = refs.indexOf("merge-stale");
    const push = refs.indexOf("pr-push");
    const restart = flows[view].scenes?.[scene]?.restart ?? (changed >= 0 ? changed : push >= 0 ? push : nextReview);
    if (restart < 0 || review < 0) return;
    const revised = step >= restart;
    const round = scene === "limit" ? Math.max(1, refs.slice(0, step + 1).filter(id => id === "pr-push").length) : 1;
    const version = String.fromCharCode(65 + round);
    const verified = ["merge-done","pr-done"].includes(refs[step]);
    const message = verified ? "review and checks passed" : scene === "limit" && refs[step] === "limit" ?
      "findings remain" : view === "journey" ? "review again · CI runs separately" : "fresh review and checks needed";
    const before = String.fromCharCode(64 + round);
    line.hidden = false;
    line.replaceChildren(html("strong", "Example revisions"),
      html("span", "Head " + before + (revised ? " · stale" : " · first review"), revised ? "stale" : "fresh"),
      "→", html("span", "Head " + version + " · " + message, revised ? "fresh" : ""));
  }
  function renderControls() {
    el("view-title").textContent = flows[view].title;
    el("view-description").textContent = flows[view].description;
    const delivery = issueGraph(), swim = inLanes();
    el("swim").hidden = !experimental || !prView(view);
    el("grouping").hidden = !experimental || !prView(view) || projected();
    el("phase-actions").hidden = !projected() || mode !== "phases" || viewport.hidden;
    for (const key of ["swim","full","phases","map"]) el(key).setAttribute("aria-pressed",String(key === mode));
    el("architecture").hidden = !currentFlow();
    el("actor").setAttribute("aria-pressed", String(byActor));
    el("phase").setAttribute("aria-pressed", String(!byActor));
    viewport.classList.toggle("branched", !!flows[view].branched);
    const available = flows[view].available ?? trackNames;
    document.querySelector(".tools-row").hidden = !currentFlow() || mode === "map";
    el("layer-menu").hidden = !prView(view) || (delivery && !["all", "delivery"].includes(scope));
    el("layer-label").textContent = "Layers · " + available.filter(name => tracks.includes(name)).length;
    for (const button of trackButtons) {
      button.hidden = button.dataset.track === "factory";
      const enabled = tracks.includes(button.dataset.track);
      button.setAttribute("aria-pressed", String(enabled));
      button.disabled = !available.includes(button.dataset.track) || (!delivery && !swim && enabled && tracks.length === 1);
      button.title = !available.includes(button.dataset.track) ? "Outside this scenario" : "";
    }
    el("all-tracks").hidden = available.length === 1;
    el("all-tracks").textContent = available.every(name => tracks.includes(name)) ? "Factory only" : "Show all";
    document.querySelector(".gesture").textContent = projected() ? "Drag to pan · Ctrl/⌘ + scroll to zoom" : flows[view].branched
      ? "Scroll through lanes · click a line to pin" : "Hover a line to trace it · click to pin";
    el("fit-width").hidden = !currentFlow();
    const controls = el("layer-controls"); controls.replaceChildren();
    const scopes = el("scope-controls"); scopes.replaceChildren();
    scopes.hidden = !delivery;
    const examples = examplesForView(), scenario = el("scenario");
    el("trace-bar").hidden = !Object.keys(examples).length;
    el("delivery-mode").hidden = !currentFlow();
    el("trace-label").replaceChildren(icon("trace", 14), "Scenario");
    const scenarioKey = view + ":" + mode + ":" + tracks.join(",") + ":" + Object.keys(examples).join(",");
    if (scenario.dataset.view !== scenarioKey) {
      scenario.replaceChildren();
      for (const [value, example] of Object.entries(examples)) {
        const option = html("option", example.name);
        option.value = value;
        scenario.append(option);
      }
      scenario.dataset.view = scenarioKey;
    }
    scenario.value = scene;
    document.querySelector(".toolbar").hidden = !delivery;
    if (delivery) {
      for (const [key, region] of Object.entries(flows.journey.regions)) {
        const button = action(region.title, () => {
          scope = key; hoveredEdge = null; inspectTransition = false;
          const visible = activeNodes();
          if (!visible.some(n => n.id === selected)) selected = { entry: "orchestrate", routing: "decide", delivery: "review" }[key] ?? "decide";
          if (!visible.some(n => n.id === selected)) selected = visible[0]?.id;
          render(true);
        }, "button scope-button");
        button.setAttribute("aria-pressed", String(scope === key)); scopes.append(button);
      }
      for (const [key, label] of [["analysis","Analysis"], ["review","Review loop"]]) {
        if (scope !== "all" && scope !== (key === "analysis" ? "routing" : "delivery")) continue;
        const b = action((layers[key] ? "− " : "+ ") + label, () => {
          layers[key] = !layers[key];
          if (!activeNodes().some(n => n.id === selected)) selected = key + "-summary";
          if (scene !== "none") { scene = "none"; step = 0; el("scenario").value = "none"; }
          render(true);
        }, "button layer-button");
        b.setAttribute("aria-pressed", String(layers[key])); controls.append(b);
      }
    }
    const steps = examples[scene]?.nodes;
    renderRevision(steps);
    el("trace-controls").hidden = !steps;
    el("trace-summary").hidden = !steps;
    if (steps) {
      const visited = steps[step];
      el("trace-count").textContent = (step + 1) + " of " + steps.length;
      el("trace-prev").disabled = step === 0; el("trace-next").disabled = step === steps.length - 1;
      const card = flowNode(visited);
      const ref = card.ref ?? visited;
      const stepText = ref === "review" && steps.slice(0, step).includes("review")
        ? "Review the new head. Earlier approval and check results cannot establish readiness for this commit."
        : ref === "pr-branch" && scene === "fork" ? "The contributor allows maintainer edits and the runner can push to the fork branch."
        : ref === "scope-stop" && ["outside","unclear"].includes(scene) ? (scene === "outside" ? "A verified conflict allows closure with an explanation." : "The evidence is uncertain. Pause for a maintainer.")
        : ref === "outcome" ? "Expected result · " + card.title
        : narration[ref];
      if (visited !== selected && flowNode(selected)) {
        const resume = action("Resume at " + card.title, () => revealNode(visited), "resume-example");
        el("trace-summary").replaceChildren(html("strong", "Inspecting " + flowNode(selected).title + "  ·  "), resume);
      } else if (flows[view].scenes?.[scene]) {
        const restart = flows[view].scenes[scene].restart;
        const revision = restart === undefined ? "" : step < restart ? "Head A · " : "Head B · ";
        const message = step === restart ? "New commit. Previous approval and CI evidence no longer apply."
          : flowNode(visited).detail ?? flowNode(visited).note;
        el("trace-summary").textContent = revision + message;
      } else {
        el("trace-summary").replaceChildren(html("strong", card.title + "  ·  "), stepText ?? card.detail ?? card.note);
      }
    }
  }
  function render(shouldFit) {
    renderNav(); renderControls(); renderGraph(); renderInspector();
    if (shouldFit) requestAnimationFrame(frameGuide);
  }
  function rebuildDelivery(next, id) {
    configureLayers(["factory", ...next]);
    const examples = examplesForView();
    if (inLanes()) scene = paths[view];
    if (!Object.hasOwn(examples, scene)) scene = "none";
    const sequence = examples[scene]?.nodes;
    if (!sequence?.[step]) step = 0;
    if (inLanes() && id && sequence?.includes(id) && sequence[step] !== id) step = sequence.indexOf(id);
    const visible = activeNodes();
    selected = visible.find(n => n.id === id)?.id ?? visible.find(n => n.id === sequence?.[step])?.id
      ?? visible.find(n => n.id === flows[view].initial)?.id ?? visible[0].id;
    if (mode === "phases") {
      const {plan,state} = canvas();
      if (state.phase !== null && state.phase !== plan.owner(plan.station(selected))) state.phase = null;
      if (state.phase === null) state.phases.add(plan.owner(plan.station(selected)));
    }
    resetRoute();
    render(true);
  }
  function setMode(next, id = selected) {
    if (mode === next) return;
    pushNavigation = true;
    if (inLanes()) id = flowNode(id)?.ref ?? id;
    if (id !== selected && projected()) focusWorker(id);
    const onVisit = examplesForView()[scene]?.nodes?.[step] === selected;
    if (next === "swim" && onVisit) id = undefined;
    mode = next;
    byActor = false;
    expanded = null;
    scope = "all";
    layers = {analysis:true, review:true};
    rebuildDelivery(tracks,id);
  }
  for (const key of ["phases","full","swim","map"]) el(key).addEventListener("click", () => setMode(key));
  for (const id of ["phase","actor"]) el(id).addEventListener("click", () => {
    byActor = id === "actor";
    scope = "all";
    layers = {analysis:true,review:true};
    rebuildDelivery(tracks,selected);
  });
  function changeLayers(next) {
    const previous = scene;
    rebuildDelivery(next, selected);
    if (scene !== previous) {
      const toast = el("toast");
      toast.textContent = "Scenario cleared because its layer is hidden";
      toast.hidden = false;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { toast.hidden = true; }, 3000);
    }
  }
  for (const button of trackButtons) {
    button.addEventListener("click", () => {
      const name = button.dataset.track;
      changeLayers(tracks.includes(name) ? tracks.filter(t => t !== name) : [...tracks, name]);
    });
  }
  el("all-tracks").addEventListener("click", () => {
    const available = flows[view].available ?? trackNames;
    changeLayers(available.every(name => tracks.includes(name)) ? ["factory"] : available);
  });
  function setView(key, n) {
    pushNavigation = key !== view;
    leaveAgent();
    if ((!prView(key) && (mode === "swim" || byActor)) ||
        (prView(key) && n && !flows[key].nodes.some(node => node.id === n))) {
      mode = "full";
      byActor = false;
      configureLayers(tracks);
    }
    expanded = null;
    view = key; scene = inLanes() ? paths[key] : "none"; step = 0; el("scenario").value = "none";
    selected = n ?? (projected() ? canvas().plan.workers[0].id : flows[key].initial);
    focusWorker(selected);
    if (inLanes()) step = Math.max(0, flows[key].visits.indexOf(selected));
    if (issueGraph()) {
      const node = flows[key].nodes.find(x => x.id === selected);
      scope = n && node ? journeyRegion(node) : "all";
    }
    resetRoute();
    render(true);
  }

  el("scenario").addEventListener("change", e => {
    leaveAgent();
    scene = e.target.value; step = 0;
    expanded = null;
    if (prView(view) && scene !== "none") {
      paths[view] = scene;
      if (inLanes()) return rebuildDelivery(tracks);
    }
    if (scene !== "none") {
      layers = { analysis: true, review: true };
      selected = examplesForView()[scene].nodes[0];
      focusWorker(selected);
      if (issueGraph() && scope !== "all") scope = journeyRegion(flowNode(selected));
    }
    resetRoute();
    render(true);
  });
  const moveTrace = amount => {
    const options = examplesForView()[scene]?.nodes;
    if (!options) return;
    step = Math.max(0, Math.min(options.length - 1, step + amount));
    revealNode(options[step]); renderControls();
  };
  el("restart").addEventListener("click", () => moveTrace(-step));
  el("trace-prev").addEventListener("click", () => moveTrace(-1));
  el("trace-next").addEventListener("click", () => moveTrace(1));
  const navGroups = [el("orchestration-group"), el("workflow-group"), el("agent-group")];
  let previousGroups;
  el("finder").addEventListener("input", () => {
    if (el("finder").value.trim()) {
      previousGroups ??= navGroups.map(group => group.open);
      navGroups.forEach(group => { group.open = true; });
    } else if (previousGroups) {
      navGroups.forEach((group, i) => { group.open = previousGroups[i]; });
      previousGroups = null;
    }
    renderNav();
  });
  el("zoom-out").addEventListener("click", () => zoom(1 / 1.2));
  el("zoom-in").addEventListener("click", () => zoom(1.2));
  el("fit").addEventListener("click", fit);
  el("fit-width").addEventListener("click", fitWidth);
  el("mini-button").addEventListener("click", event => {
    if (!event.detail) return fit();
    const rect = el("minimap").getBoundingClientRect();
    const f = bounds(), ratio = Math.min(151 / f.width, 85 / f.height);
    const x = f.width/2 + ((event.clientX-rect.left)/rect.width - .5)*160/ratio;
    const y = f.y + f.height/2 + ((event.clientY-rect.top)/rect.height - .5)*94/ratio;
    pan = { x:viewport.clientWidth/2 - x*scale, y:(viewport.clientHeight-62)/2 - y*scale };
    clampScroll();
    updateTransform();
  });
  el("clear-route").addEventListener("click", clearRoute);
  el("back-to-routing").addEventListener("click", returnToRouting);
  el("focus").addEventListener("click", () => {
    const focused = document.querySelector(".workspace").classList.toggle("focused");
    el("focus").setAttribute("aria-pressed", String(focused));
    el("focus").textContent = focused ? "Show panels" : "Focus canvas";
    requestAnimationFrame(frameGuide);
  });
  viewport.addEventListener("wheel", event => {
    if (event.target.closest("button")) return;
    if (currentFlow() && !event.ctrlKey && !event.metaKey) {
      hoverAfter = Date.now() + 160;
      if (hoveredEdge) { hoveredEdge = null; updateHighlight(); }
      const before = pan.y, left = pan.x;
      pan.x -= event.deltaX;
      pan.y -= event.deltaY * (event.deltaMode === 1 ? 16 : 1);
      clampScroll();
      if (pan.y !== before || pan.x !== left) { event.preventDefault(); updateTransform(); }
      return;
    }
    event.preventDefault();
    const r = viewport.getBoundingClientRect();
    zoom(Math.exp(-event.deltaY * .0013), event.clientX - r.left, event.clientY - r.top);
  }, { passive: false });
  viewport.addEventListener("keydown", e => {
    if (e.key === "Escape") { clearRoute(); return; }
    if (e.target !== viewport) return;
    if (["+", "=", "-", "0", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
      e.preventDefault();
      if (e.key === "0") fit();
      else if (e.key === "-" || e.key === "+" || e.key === "=") zoom(e.key === "-" ? 1 / 1.2 : 1.2);
      else {
        pan.x += { ArrowLeft: 32, ArrowRight: -32 }[e.key] ?? 0;
        pan.y += { ArrowUp: 32, ArrowDown: -32 }[e.key] ?? 0;
        updateTransform();
      }
    }
  });
  function pair() {
    const [a, b] = pointers.values(), r = viewport.getBoundingClientRect();
    return { distance: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2 - r.left, y: (a.y + b.y) / 2 - r.top };
  }
  viewport.addEventListener("pointerdown", e => {
    if (e.button !== 0 || e.target.closest("button")) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) { pinch = pair(); drag = null; return; }
    if (pointers.size > 2) return;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, start: { ...pan }, moved: false };
  });
  viewport.addEventListener("pointermove", e => {
    if (!pointers.has(e.pointerId)) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pointers.size >= 2) {
      const current = pair();
      if (pinch.distance) zoom(current.distance / pinch.distance, current.x, current.y);
      pinch = current; clickSuppressed = Date.now() + 250; return;
    }
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    if (!drag.moved) viewport.setPointerCapture(e.pointerId);
    drag.moved = true; viewport.classList.add("dragging");
    pan = { x: drag.start.x + dx, y: drag.start.y + dy };
    updateTransform();
  });
  function endPointer(e) {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = null;
    if (!drag || drag.id !== e.pointerId) return;
    if (drag.moved) clickSuppressed = Date.now() + 250;
    drag = null; viewport.classList.remove("dragging");
  }
  viewport.addEventListener("pointerup", endPointer);
  viewport.addEventListener("pointercancel", endPointer);
  viewport.addEventListener("lostpointercapture", endPointer);
  viewport.addEventListener("pointerleave", e => { if (!viewport.hasPointerCapture(e.pointerId)) endPointer(e); });

  el("export").addEventListener("click", async () => {
    if (pencil) await document.fonts.ready;
    // Measure SVG labels even when the list is currently visible.
    if (viewport.hidden) {
      viewport.hidden = false;
      renderGraph();
      viewport.hidden = true;
    }
    const f = bounds(), margin = pencil ? 16 : 0;
    const x = -margin, y = f.y - margin;
    const width = f.width + 2 * margin, height = f.height + 2 * margin;
    const exported = svg("svg", { width, height, viewBox: `${x} ${y} ${width} ${height}` });
    exported.append(svg("title", {}, flows[view].title + " · OSS Maintainer Factory"));
    if (pencil) exported.append(sketchDefs.cloneNode(true));
    exported.append(svg("rect", { x, y, width, height, fill: pencil ? sketch.paper : "#f8fafe" }));
    const content = world.cloneNode(true); content.removeAttribute("transform");
    for (const n of content.querySelectorAll("[tabindex]")) {
      for (const attr of ["tabindex","role","aria-pressed","aria-expanded","cursor"]) n.removeAttribute(attr);
    }
    exported.append(content);
    const blob = new Blob([new XMLSerializer().serializeToString(exported)], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob), a = html("a");
    a.href = url; a.download = "factory-" + view + (projected() ? "-" + mode : "") + (inLanes() ? "-swim-" + paths[view] : issueGraph() ? "-" + scope : "") + (flows[view].layered ? "-" + tracks.join("-") : "") + (pencil ? "-pencil" : "") + ".svg"; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    const toast = el("toast"); toast.textContent = "SVG exported"; toast.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { toast.hidden = true; }, 2600);
  });

  function setDrawingStyle(enabled) {
    pencil = enabled;
    lineColors = pencil ? graphite : colorLines;
    document.querySelector(".center").classList.toggle("pencil", pencil);
    el("pencil").setAttribute("aria-pressed", String(pencil));
    el("color").setAttribute("aria-pressed", String(!pencil));
    if (pencil && !sketchDefs) {
      sketchDefs = sketch.definitions();
      graph.prepend(sketchDefs, svg("rect", { class: "paper", width: "100%", height: "100%",
        fill: sketch.paper, "pointer-events": "none" }));
      // Re-measure labels once the embedded typeface replaces the fallback.
      document.fonts.load("21px FactoryHand").then(() => { if (pencil) renderGraph(); });
    }
  }
  for (const id of ["color", "pencil"]) {
    el(id).addEventListener("click", () => {
      setDrawingStyle(id === "pencil");
      renderGraph();
    });
  }
  const compact = matchMedia("(min-width: 761px) and (max-width: 1150px)");
  const mobile = matchMedia("(max-width: 760px)");
  function showList(enabled) {
    if (enabled && el("focus").getAttribute("aria-pressed") === "true") el("focus").click();
    el("outline").hidden = !enabled;
    viewport.hidden = enabled;
    document.querySelector(".canvas-foot").hidden = enabled;
    el("layout").textContent = enabled ? "Diagram" : "List view";
    render(true);
  }
  el("layout").addEventListener("click", () => showList(el("outline").hidden));
  mobile.addEventListener("change", () => {
    toggleMenu(false);
    showList(mobile.matches);
  });
  const menu = el("menu");
  function toggleMenu(open) {
    if (open && el("focus").getAttribute("aria-pressed") === "true") el("focus").click();
    menu.setAttribute("aria-expanded", String(open));
    el("navigation").classList.toggle("open", open);
    menu.textContent = open ? "Close" : "Browse";
  }
  menu.addEventListener("click", () => toggleMenu(menu.getAttribute("aria-expanded") !== "true"));
  for (const button of el("walkthroughs").querySelectorAll("button")) button.prepend(icon("trace", 16));
  document.addEventListener("keydown", event => {
    if (document.querySelector(".walkthrough-dialog[open]")) return;
    if (event.key === "Escape") {
      toggleMenu(false);
      el("layer-menu").open = false;
      if (compact.matches && !overview.open) setInspector(false);
    }
    if (event.target === el("finder") && event.key === "Enter") {
      document.querySelector("#views button, #workflow-list button, #agent-list button")?.click();
      return;
    }
    if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey ||
        event.target.closest("input,select,textarea") || el("focus").getAttribute("aria-pressed") === "true") return;
    event.preventDefault();
    if (mobile.matches) toggleMenu(true);
    else setNavigation(true);

    el("finder").focus();
  });
  document.addEventListener("click", event => {
    if (event.composedPath().some(item => item instanceof Element &&
      item.matches(".walkthrough-dialog, #walkthroughs button"))) return;
    if (!event.target.closest("#layer-menu")) el("layer-menu").open = false;
    if (event.target.closest("#menu")) return;
    const usage = event.composedPath().find(item => item instanceof Element &&
      item.matches(".agent-link,.agent-back,.usage-title,.usage-path"));
    if (usage?.matches(".usage-parent") && compact.matches) setInspector(false);
    if (usage && mobile.matches) {
      document.querySelector(usage.matches(".usage-parent") ? ".center" : ".inspector").scrollIntoView();
    }
    const target = event.composedPath().find(item => item instanceof Element && item.matches(".workflow-item,.agent-item,.nav-item,.map-node,.map-edge,.outline-row,.canvas-item:not([aria-expanded])"));
    if (target || !event.target.closest("#navigation")) toggleMenu(false);
    if (target?.matches(".workflow-item,.agent-item,.outline-row") && panelToggle.getAttribute("aria-expanded") === "false") setInspector(true);
    if (!target || !matchMedia("(max-width: 1150px)").matches ||
        el("focus").getAttribute("aria-pressed") === "true") return;
    if (compact.matches) {
      setInspector(!target.matches(".nav-item"));
      return;
    }
    const panel = target.matches(".nav-item") ? ".center" : ".inspector";
    document.querySelector(panel).scrollIntoView({ block: "start" });
  });
  el("jump").addEventListener("click", () => document.querySelector(".center").scrollIntoView());
  el("export").prepend(icon("export", 16));
  const navToggle = el("toggle-nav");
  navToggle.append(icon("panel"));
  function setNavigation(open) {
    document.querySelector(".workspace").classList.toggle("without-nav", !open);
    navToggle.setAttribute("aria-expanded", String(open));
  }
  navToggle.addEventListener("click", () => setNavigation(navToggle.getAttribute("aria-expanded") !== "true"));
  el("verification").textContent = (data.issueProgressPreview && !data.issueProgressPreview.published ? "Checkpoint candidate · " : data.candidate ? "Baseline " : "Spec verified ") + data.verifiedAt;
  const panelToggle = el("panel-toggle");
  panelToggle.append(icon("panel", 17));
  function setInspector(open) {
    document.querySelector(".workspace").classList.toggle("without-inspector", !open);
    panelToggle.setAttribute("aria-expanded", String(open));
    panelToggle.title = open ? "Hide inspector" : "Show inspector";
    panelToggle.setAttribute("aria-label", panelToggle.title);
    requestAnimationFrame(frameGuide);
  }
  compact.addEventListener("change", () => setInspector(!compact.matches));
  if (selectedAgent) {
    el("orchestration-group").open = false;
    el("agent-group").open = true;
  } else if (compact.matches) setInspector(false);
  el("drawer-close").addEventListener("click", () => setInspector(false));
  panelToggle.addEventListener("click", () => setInspector(panelToggle.getAttribute("aria-expanded") !== "true"));
  byActor = experimental && mode === "full" && params.get("group") === "actor";
  const linkedView = params.get("view");
  if (linkedView && Object.hasOwn(flows, linkedView)) view = linkedView;
  if (mode === "swim" && !prView(view)) mode = "full";
  if (prView(view)) paths[view] = params.get("path") || "normal";
  const requested = params.has("layers") ? params.get("layers").split(",") : mode === "swim" ? tracks : ["factory"];
  configureLayers(["factory", ...requested]);
  selected = projected() ? canvas().plan.workers[0].id : flows[view].initial;
  scope = "all";
  el("workflow-count").textContent = data.workflows.length;
  const sectionKey = params.get("section");
  if (issueGraph() && Object.hasOwn(flows.journey.regions, sectionKey)) scope = sectionKey;
  // Keep links from the former compact layer diagrams useful.
  const legacy = view === "merge"
    ? { request: "merge-command", gate: "mergeVerify", passed: "merge-done", blocked: "merge-wait" }
    : { request: "pr-command", gate: "pr-checks", passed: "pr-done", blocked: "pr-checks" };
  const oldId = params.get("review") === "1" && prView(view) ? "review" : params.get("node");
  // Single path assigned a distinct ID to each visit. Full graph shows
  // the same workflow once, with the visit number carried by the scenario.
  const aliases = { implement: "create", fresh: "reopen-stop", push: "pr-push", "merge-patch": "pr-patch",
    again: "review", retry: "mergeVerify" };
  const nodeKey = flowNode(oldId) ? oldId : aliases[oldId] ??
    (params.get("mode") === "swim" ? oldId?.replace(/-[0-9]+$/, "") : oldId);
  const linkedNode = flowNode(nodeKey) ?? (flows[view].layered && view !== "journey" &&
    flowNode({ ...legacy, revision: "review", assessment: "scope" }[nodeKey]));
  if (linkedNode?.layer?.endsWith("-off")) layers[linkedNode.layer.slice(0, -4)] = false;
  if (activeNodes().some(n => n.id === linkedNode?.id)) selected = linkedNode.id;
  else if (!activeNodes().some(n => n.id === selected)) selected = activeNodes()[0]?.id;
  if (prView(view) && !Object.hasOwn(window.deliveryExamples(view),paths[view]) && !Object.hasOwn(flows[view].scenes ?? {},paths[view])) paths[view] = "normal";
  const initialExamples = examplesForView();
  const example = params.get("example") ?? params.get("path");
  scene = inLanes() ? paths[view] : Object.hasOwn(initialExamples,example) ? example : "none";
  const sequence = initialExamples[scene]?.nodes;
  if (sequence) {
    if (prView(view)) paths[view] = scene;
    const index = Number(params.get("step")) - 1;
    step = sequence[index] ? index : linkedNode ? Math.max(0, sequence.indexOf(selected)) : 0;
    if (!linkedNode && activeNodes().some(n => n.id === sequence[step])) selected = sequence[step];
  }
  if ([...el("highlight").options].some(o => o.value === params.get("highlight"))) {
    highlight = el("highlight").value = params.get("highlight");
  }
  if (currentFlow() && !inLanes()) {
    const {plan,state} = canvas(), i = plan.direct.get(selected);
    if (!params.has("open") && projected()) focusWorker(selected);
    if (params.has("phase") && i !== undefined && Number(params.get("phase")) === plan.owner(i)) state.phase = plan.owner(i);
    if (i !== undefined && params.has("outcome") &&
        canvas().details.choices(i).some(c => c.target === null && c.text === params.get("outcome"))) {
      state.outcome = params.get("outcome");
    }
    if (state.workers.has(i) && plan.W[i].steps.some(s => s.key === params.get("detail"))) state.detail = params.get("detail");
  }
  if (!projected() && params.get("expand") === "1" && flowNode(selected)?.workflow) expanded = selected;
  setDrawingStyle(params.get("style") === "pencil");
  showList(mobile.matches);
  if (selectedAgent) {
    if (mobile.matches) document.querySelector(".inspector").scrollIntoView();
    else el("agent-list").querySelector('[aria-current=true]')?.scrollIntoView({block: "nearest"});
  }
  let lastWidth = viewport.clientWidth, lastHeight = viewport.clientHeight;
  new ResizeObserver(() => {
    const w = viewport.clientWidth, h = viewport.clientHeight;
    if (w && prView(view) && (inLanes() || byActor) && columns !== columnCount()) rebuildDelivery(tracks, selected);
    if (Math.abs(w - lastWidth) > 20 || Math.abs(h - lastHeight) > 25) { lastWidth = w; lastHeight = h; frameGuide(); }
  }).observe(viewport);
})();

(() => {
  const plan = window.FACTORY_SNAPSHOT.advisoryPreview;
  const dialog = document.querySelector("#advisory");
  const label = key => key.replace(/[-_]/g, " ");
  function draw(results) {
    const path = window.advisoryRoute(plan, results);
    dialog.querySelector("ol").replaceChildren(...path.map((stage, i) => {
      const row = document.createElement("li");
      row.textContent = (plan.workers[stage] || label(stage)) + (plan.gates[stage] ? " · " + plan.gates[stage] : "") + (results[i] ? " → " + label(results[i]) : "");
      if (stage === plan.privateIntake?.entry) {
        const context = document.createElement("p");
        context.textContent = (plan.privateIntake.candidate ? "Candidate · " : "") +
          "Intake reads the private report. A correction PR adds its diff to the next assessment.";
        row.append(context);
      }
      if (stage === "advisory-remediation" && plan.privateEvidenceSteps) {
        const steps = document.createElement("p");
        const heading = plan.privateEvidenceCandidate ? "Private evidence candidate" : "Private evidence";
        steps.textContent = heading + " · " + plan.privateEvidenceSteps.join(" → ");
        row.append(steps);
      }
      return row;
    }));
    const choices = dialog.querySelector("#advisory-next");
    choices.replaceChildren();
    function add(text, next) {
      const button = document.createElement("button");
      button.className = "button";
      button.textContent = text;
      button.onclick = () => draw(next);
      choices.append(button);
    }
    for (const outcome of Object.keys(plan.steps[path.at(-1)] || {})) {
      add(label(outcome), [...results, outcome]);
    }
    if (results.length) add("Restart", []);
    dialog.scrollTop = dialog.scrollHeight;
  }
  document.querySelector("#advisory-preview").onclick = () => {
    draw([]);
    dialog.showModal();
  };
})();

(() => {
  const plan = window.FACTORY_SNAPSHOT.intakeSecurityPreview;
  if (!plan) return;
  const open = document.querySelector("#intake-security-preview");
  const dialog = document.querySelector("#intake-security");
  const parent = document.querySelector("#intake-security-parent");
  const options = {
    "issue-to-pr-implementation": "Issue to PR Implementation",
    "pr-to-ready": "PR to Ready",
    "pr-to-merge": "PR to Merge",
    "advisory-intake": "Advisory Intake",
  };
  parent.replaceChildren(...plan.parents.map(key => new Option(options[key], key)));
  function draw(outcome) {
    dialog.querySelector("ol").replaceChildren(...window.intakeSecurityRoute(plan, parent.value, outcome).map(text => {
      const item = document.createElement("li");
      item.textContent = text;
      return item;
    }));
    const buttons = document.querySelector("#intake-security-next");
    buttons.replaceChildren(...Object.keys(plan.decisions).map(result => {
      const button = document.createElement("button");
      button.className = "button";
      button.textContent = result === "clear" ? "No indicators" : "Flagged or incomplete";
      button.setAttribute("aria-pressed", String(result === outcome));
      button.onclick = () => draw(result);
      return button;
    }));
  }
  parent.onchange = () => draw();
  if (plan.published) {
    open.querySelector("span").textContent = "Intake Security";
    dialog.querySelector("#intake-security-title").textContent = "Intake Security";
  }
  open.hidden = false;
  open.onclick = () => {
    draw();
    dialog.showModal();
  };
})();
