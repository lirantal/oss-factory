(() => {
  "use strict";

  const data = window.FACTORY_SNAPSHOT;
  const el = id => document.getElementById(id);
  const guidesByView = window.makeFactoryFlows(data);
  const flows = { ...guidesByView };
  const prView = key => key === "ready" || key === "merge" || key === "journey";
  const trackButtons = [...document.querySelectorAll("[data-track]")];
  const trackNames = trackButtons.map(button => button.dataset.track);
  let tracks = ["factory", "ci"];
  let full = false;
  const paths = { journey: "normal", ready: "normal", merge: "normal" };
  const inLanes = () => !!flows[view].swim;
  const issueGraph = () => view === "journey" && !inLanes();
  function configureLayers(requested) {
    tracks = trackNames.filter(name => requested.includes(name));
    if (!tracks.length) tracks = ["factory"];
    for (const key of ["ready", "merge", "journey"]) {
      const graph = window.makePRLayers(data, guidesByView[key], tracks);
      flows[key] = full ? window.makeFullLanes(key, graph) : window.makeSwimlanes(key, graph, paths[key]);
      if (!full) paths[key] = flows[key].scenario;
    }
  }
  const guides = new Map([[data.orchestration.id, "journey"], [data.prToReady.id, "ready"], [data.prToMerge.id, "merge"]]);
  const orchestrationView = q => guides.get(q.id) ?? "routes-" + q.id;
  const viewport = el("viewport"), graph = el("graph"), world = el("world");
  const ns = "http://www.w3.org/2000/svg";
  const palette = {
    event: ["#ecfdf5", "#77cbb0", "#08755b", "#123f32", "EVENT / LABEL"],
    workflow: ["#ffffff", "#94b6f9", "#2457c4", "#142b52", "WORKFLOW"],
    orchestration: ["#20375b", "#20375b", "#b4d4ff", "#ffffff", "ORCHESTRATION"],
    manual: ["#eefaf8", "#72c5b8", "#087265", "#10423e", "MANUAL ENTRY"],
    decision: ["#f4f0ff", "#bcabed", "#6941b6", "#302052", "DECISION"],
    handoff: ["#ecfafb", "#7bcbd1", "#096672", "#11424f", "HANDOFF"],
    hold: ["#fffaec", "#efbd62", "#945505", "#613b0c", "WAIT / STOP"],
    done: ["#ecfdf5", "#77cbb0", "#08755b", "#123f32", "STATE"],
  };
  const colorLines = { next: "#617899", choice: "#8195b3", manual: "#258b84", hold: "#c4852b", loop: "#245fe5" };
  const sketch = window.makePencil(svg);
  const graphite = Object.fromEntries(Object.keys(colorLines).map(key => [key, sketch.ink]));
  let pencil = false, lineColors = colorLines;
  let sketchDefs;
  const icons = {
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
  function icon(key, size = 18) {
    const mark = svg("svg", { width: size, height: size, viewBox: "0 0 24 24", fill: "none",
      stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": true });
    mark.append(svg("path", { d: icons[key] ?? icons.workflow }));
    return mark;
  }
  const issueScenes = {
    none: { name: "Choose a scenario" },
    "orchestrate-stop": { name: "Scope conflict or uncertainty", nodes: ["opened","intake","pass","orchestrate","scope","scope-stop"] },
    feature: { name: "Feature needs requirements", nodes: ["opened","intake","pass","orchestrate","scope","triage","decide","requirements","requirements-handoff","design","design-handoff","create","review","done"] },
    bug: { name: "Bug and review fixes", nodes: ["opened","intake","pass","orchestrate","scope","triage","decide","rca","rca-handoff","design","design-handoff","create","review","fix","review","done"] },
    large: { name: "Issue needs breakdown", nodes: ["opened","intake","pass","orchestrate","scope","triage","decide","breakdown","breakdown-handoff"] },
    resume: { name: "Resume with a posted design", nodes: ["command","intake","pass","orchestrate","scope","triage","decide","reuse","reuse-handoff","create","review","done"] },
    reopened: { name: "Issue reopened", nodes: ["opened","intake","reopen-stop"] },
    held: { name: "Intake needs review", nodes: ["opened","intake","review-hold"] },
  };
  const readyScenes = {
    none: { name: "Choose a scenario" },
    "pr-ready-stop": { name: "Scope conflict or uncertainty", nodes: ["pr-label","prAuth","pr-handoff","pr-ready","scope","scope-stop"] },
    "in-repo": { name: "In-repo branch · push and re-review", nodes: ["pr-command","prAuth","pr-handoff","pr-ready","scope","review","fix","pr-branch","pr-push","review","pr-checks","pr-done"] },
    "fork-push": { name: "Fork with write access · push and re-review", nodes: ["pr-label","prAuth","pr-handoff","pr-ready","scope","review","fix","pr-branch","pr-push","review","pr-checks","pr-done"] },
    "unverified-head": { name: "Missing PR evidence · stop delivery", nodes: ["pr-command","prAuth","pr-handoff","pr-ready","scope","review","fix","pr-branch","pr-stale"] },
    "fork-patch": { name: "Fork without bot write access · post patch", nodes: ["pr-command","prAuth","pr-handoff","pr-ready","scope","review","fix","pr-branch","pr-patch","pr-wait"] },
    "unauthorized": { name: "Requester lacks write access", nodes: ["pr-label","prAuth","pr-denied"] },
  };
  const mergeScenes = {
    none: { name: "Choose a scenario" },
    "merge-orchestration-stop": { name: "Scope conflict or uncertainty", nodes: ["merge-command","mergeAuth","merge-handoff","merge-orchestration","scope","scope-stop"] },
    "merge-now": { name: "Green CI · merge commit into main", nodes: ["merge-command","mergeAuth","merge-handoff","merge-orchestration","scope","review","mergeVerify","merge-ci","merge-done"] },
    "merge-waiting": { name: "Pending CI · wait and recheck", nodes: ["merge-label","mergeAuth","merge-handoff","merge-orchestration","scope","review","mergeVerify","merge-ci","merge-wait","mergeVerify","merge-ci"] },
    "merge-head-changed": { name: "Head changed · review again", nodes: ["merge-command","mergeAuth","merge-handoff","merge-orchestration","scope","review","mergeVerify","merge-stale","review"] },
    "merge-fixes": { name: "Fix pushed · review again before merging", nodes: ["merge-command","mergeAuth","merge-handoff","merge-orchestration","scope","review","fix","review","mergeVerify","merge-ci","merge-done"] },
    "merge-fork-patch": { name: "Fork patch · wait for contributor", nodes: ["merge-label","mergeAuth","merge-handoff","merge-orchestration","scope","review","fix","merge-patch"] },
  };
  const narration = {
    opened: "GitHub sends an opening event. Intake checks for a reopen first. " + data.intake.firstOpening,
    entry: "A matching GitHub event starts one standalone request.",
    "from-0": "Authorize Intake checks the original request and rechecks the current target. Stop if verification fails.",
    "to-0": "After a verified pass the supervisor can invoke the selected worker once.",
    intake: "Intake checks for a reopen, verifies a new issue’s author or checks a fresh request’s sender.",
    pass: "The verified request is handed off through the issue-to-pr-authorized label.",
    orchestrate: "The runner opens an Issue to PR Implementation instance and starts its first workflow.",
    scope: "Check repository purpose and exclusions. Record the evidence and reason for this revision.",
    "scope-stop": "Close a clear conflict with a label and explanation. Pause for human review when uncertain.",
    triage: "Automated Ticket Triage runs inside the instance and checks the issue for work already posted.",
    decide: "The supervisor reads the result, selects the next job, or waits if more information is needed.",
    requirements: "The outcome or acceptance criteria need clarification. Requirements posts its findings on the issue.",
    "requirements-handoff": "The supervisor checks the new scope. This example is one deliverable, so Design comes next.",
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
    command: "The /issue-to-pr command requests intake authorization. Triage can reuse work already posted on the issue.",
    "reopen-stop": "Intake leaves labels unchanged and starts no implementation. " + data.intake.reopen.explicitRequest,
    "review-hold": "Intake applies intake-needs-review. The issue waits for maintainer action.",
    "pr-command": "The exact /pr-to-ready comment reaches the authorization workflow.",
    "pr-label": "The pr-to-ready label reaches the same authorization workflow.",
    prAuth: "GitHub confirms the requester’s current permission on the target repository.",
    "pr-handoff": "The verified automation identity applies the internal label to start the orchestration.",
    "pr-ready": "PR to Ready checks scope before Code Review. The authorized request is the approval to run.",
    "pr-denied": "The requester’s access is insufficient. No review or fix work starts.",
    "pr-branch": "The runner checks the exact source branch and whether it can push there.",
    "pr-push": "GitHub accepts the commit. The new head goes back through Code Review.",
    "pr-stale": "GitHub could not confirm the current PR and checkout. Stop without pushing or posting a patch.",
    "pr-patch": "The verified head is still current. The runner can post a patch or suggestions on the original PR.",
    "pr-wait": "The contributor or maintainer needs to apply the fix before re-review.",
    "pr-checks": "Required GitHub checks must pass on the exact head that was reviewed.",
    "pr-done": "The PR is ready for maintainer action. Merge remains manual.",
    "merge-command": "GitHub sends the exact /pr-to-merge comment to authorization.",
    "merge-label": "GitHub sends the pr-to-merge label event to the same authorization workflow.",
    mergeAuth: "The runner checks the sender's write access on the destination repository and verifies the PR targets " + data.prToMerge.baseBranch + ".",
    "merge-handoff": "The automation identity applies pr-to-merge-authorized.",
    "merge-orchestration": "The internal label starts the orchestration. It uses the same Code Review and Fix Review Comments workflows as PR to Ready.",
    mergeVerify: "The merge workflow verifies the exact reviewed commit, current approval, open threads, branch rules, and CI.",
    "merge-ci": "The exact-head review, green checks, and GitHub mergeability determine whether the workflow can merge.",
    "merge-done": "GitHub confirms a merge commit on main. The run records the merge commit SHA.",
    "merge-wait": "Pending, failed, or missing checks can clear on a later poll. The runner waits and checks again.",
    "merge-stale": "The head changed after review. Review the new commit before retrying the merge.",
    "merge-patch": "After confirming the checkout SHA, the runner posts the patch. Review the new head once the contributor or maintainer applies it.",
  };

  let view = "journey", scope = "routing", selected = flows.journey.initial, scene = "none", step = 0;
  let layers = { analysis: true, review: true };
  let scale = 1, pan = { x: 0, y: 0 }, minScale = 0.16;
  let drag = null;
  const pointers = new Map();
  let pinch = null;
  let clickSuppressed = 0, hoverAfter = 0;
  let toastTimer;
  let visibleEdges = [];
  let hoveredEdge = null, pinnedEdge = null;
  let inspectTransition = false, followedHandoff = null;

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
  function applyFold(y) {
    const fold = flows[view].fold;
    return fold && !layers.analysis && y >= fold.at ? y - fold.amount : y;
  }
  function bounds() {
    const f = flows[view], r = issueGraph() ? f.regions[scope] : { y: 0, height: f.height };
    const y = applyFold(r.y);
    return { x: 0, y, width: r.width ?? f.width, height: applyFold(r.y + r.height) - y };
  }
  function activeNodes() {
    return flows[view].nodes
      .filter(n => !issueGraph() || scope === "all" || journeyRegion(n) === scope)
      .filter(n => !n.layer || (n.layer.endsWith("-off") ? !layers[n.layer.slice(0, -4)] : layers[n.layer]))
      .map(n => ({ ...n, y: applyFold(n.y) }));
  }
  function port(n, side) {
    const { x, y, width: w, height: h } = n;
    return { top: [x + w / 2, y], bottom: [x + w / 2, y + h], left: [x, y + h / 2], right: [x + w, y + h / 2] }[side];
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
    if (inLanes()) return {};
    if (flows[view].standalone) {
      const entries = flows[view].nodes.filter(n => n.trigger);
      const examples = { none: { name: "Choose a scenario" } };
      entries.forEach((n, i) => {
        const suffix = entries.length > 1 ? " · " + (namesForEvents[n.trigger.event] ?? n.title) : "";
        examples["allow" + i] = { name: "Authorized" + suffix, nodes: [n.id, "from-0", "to-0", "outcome"] };
        examples["deny" + i] = { name: "Denied" + suffix, nodes: [n.id, "from-0", "denied"] };
      });
      return examples;
    }
    const examples = { journey: issueScenes, ready: readyScenes, merge: mergeScenes }[view] ?? {};
    const nodes = new Set(flows[view].nodes.map(node => node.id));
    return Object.fromEntries(Object.entries({ ...examples, ...flows[view].scenes }).filter(([, example]) =>
      !example.nodes || example.nodes.every(id => nodes.has(id))));
  }
  function traceNodes() {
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
    const yAdjusted = ([x, y]) => [x, applyFold(y)];
    const start = edge.start ? yAdjusted(edge.start) : port(from, edge.out ?? "right");
    const end = port(to, edge.input ?? "left").map((n, i) => n + (edge.toOffset?.[i] ?? 0));
    const points = [start, ...(edge.points ?? []).map(yAdjusted), end];
    const d = route(points), color = lineColors[edge.type], id = edgeId(edge);
    const g = svg("g", { class: "map-edge", tabindex: "0", role: "button", "data-edge": id,
      "aria-label": from.title + " to " + to.title + ". " + edgeTitle(edge),
      "aria-pressed": String(pinnedEdge === id) });
    g.append(svg("path", { d, fill: "none", stroke: color, class: "edge-visible",
      "stroke-width": edge.type === "loop" ? 3 : 2.2,
      "stroke-dasharray": ["manual","choice","hold"].includes(edge.type) ? "6 5" : "",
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
    if (edge.label) {
      const [x, y] = edge.labelAt ? yAdjusted(edge.labelAt) : [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2 - 15];
      const width = edge.label.length * 6.6 + 12;
      g.append(svg("rect", { x: x - width / 2, y: y - 10, width, height: 20, rx: 6, fill: pencil ? sketch.paper : "#f8fafe" }));
      g.append(svg("text", { x, y: y + 3, "text-anchor": "middle", "font-size": 12,
        "font-weight": 650, fill: color }, edge.label));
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
  function paintNode(n) {
    const [fill, stroke, accent, titleColor, label] = palette[n.type];
    const kicker = pencil ? "#444444" : accent, ink = pencil ? "#202020" : titleColor;
    const group = svg("g", { transform: `translate(${n.x} ${n.y})`, class: "map-node", "data-node": n.id,
      tabindex: "0", role: "button", "aria-label": (n.workflow?.name ?? n.title) + ". " + n.note,
      "aria-pressed": String(n.id === selected) });
    group.style.cursor = "pointer";
    if (pencil) {
      sketch.box(group, n, n.id === selected);
    } else {
      if (n.id === selected) group.append(svg("rect", { x: -3, y: -3, width: n.width + 6, height: n.height + 6,
        rx: 12, fill: "none", stroke: "#d0dfff", "stroke-width": 4 }));
      group.append(svg("rect", { x: 0, y: 0, width: n.width, height: n.height, rx: 9, fill, stroke: n.id === selected ? "#2f64df" : stroke, "stroke-width": n.id === selected ? 2.2 : 1.3 }));
    }
    const mark = icon(({manual: "event", done: "ready", orchestration: "journey"})[n.type] || n.type, 15);
    mark.setAttribute("x", 13);
    mark.setAttribute("y", n.height >= 78 ? 10 : 7);
    mark.setAttribute("color", kicker);
    group.append(mark);
    group.append(svg("text", { x: 34, y: n.height >= 78 ? 22 : 19, fill: kicker, "font-size": pencil ? 13 : 11, "font-weight": pencil ? 400 : 700, "letter-spacing": ".065em" }, n.kicker ?? (n.stage && view === "journey" ? n.stage.label.toUpperCase() : label)));
    const size = pencil ? (n.height >= 78 ? 21 : 18) : n.title.length > 36 ? 16 : 17;
    const baseline = n.height >= 78 ? 45 : 39;
    const lines = wrappedText(group, n.title, 14, baseline, { size, color: ink, weight: pencil ? 400 : 620, max: Math.floor((n.width - 24) / (size * (pencil ? .415 : .49))) });
    const bottom = baseline + (lines - 1) * size * 1.12 + (n.height >= 78 ? 21 : 17);
    if (bottom <= n.height - 7) group.append(svg("text", { x: 14, y: bottom, fill: !pencil && n.type === "workflow" ? "#4e627f" : kicker, "font-size": pencil ? 15 : 13, "font-weight": 450 }, n.note));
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
  function renderOutline(nodes) {
    const list = el("outline");
    list.replaceChildren();
    if (list.hidden) return;
    const trace = traceNodes();
    let lane;
    for (const n of nodes) {
      const title = n.lane ?? (inLanes() && flows[view].bands.find(b => b.at[1] === n.y - 17).text);
      if (title && lane !== title) {
        lane = title;
        list.append(html("h3", title, "outline-lane"));
      }
      const row = action(undefined, () => selectNode(n.id), "outline-row");
      const colors = palette[n.type];
      row.style.setProperty("--tone", colors[2]);
      row.style.setProperty("--tint", colors[0]);
      row.setAttribute("aria-pressed", String(n.id === selected));
      if (trace.length && !trace.includes(n.id)) row.classList.add("outside");
      const label = html("span", n.kicker ?? colors[4], "node-label");
      const description = html("span", n.title, "node-title");
      row.append(label, description);
      if (n.note) row.append(html("span", n.note, "node-note"));
      list.append(row);
    }
    const current = list.querySelector('[aria-pressed="true"]');
    if (current) list.scrollTop = Math.max(0, current.offsetTop - list.clientHeight / 3);
  }
  function renderGraph() {
    world.replaceChildren();
    world.setAttribute("font-family", pencil ? "FactoryHand, cursive" : 'Inter, "Avenir Next", Arial, sans-serif');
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
        const [tint, ink] = { blue: ["#edf4ff", "#295ba6"], teal: ["#e7f8f5", "#086959"], purple: ["#f3efff", "#6546a1"] }[band.tone];
        const top = applyFold(band.at[1] - 22);
        const height = band.height ? applyFold(band.top + band.height) - top : 157;
        world.append(svg("rect", { x: 3, y: top, width: flows[view].width - 6, height, rx: 12,
          fill: pencil ? "none" : tint, "fill-opacity": .76, stroke: pencil ? "#aaa" : "none" }));
        world.append(svg("text", { x: band.at[0], y: applyFold(band.at[1]), fill: pencil ? sketch.ink : ink,
          "font-size": pencil ? 17 : 14, "font-weight": pencil ? 400 : 730, "letter-spacing": ".075em" }, band.text));
        continue;
      }
      world.append(svg("text", { x: band.at[0], y: applyFold(band.at[1]), fill: pencil ? sketch.ink : "#506481",
        "font-size": pencil ? 15 : 12, "font-weight": pencil ? 400 : 780, "letter-spacing": ".12em" }, band.text));
    }
    for (const rail of flows[view].rails ?? []) {
      if (scope !== "all" && rail.region !== scope) continue;
      world.append(svg("path", { d: route(rail.points.map(([x,y]) => [x, applyFold(y)])), fill: "none",
        stroke: pencil ? "#555555" : "#c7d4e7", "stroke-width": 2.5, class: "route-rail" }));
    }
    visibleEdges = flows[view].edges.filter(e => index[e.from] && index[e.to]);
    if (!visibleEdges.some(e => edgeId(e) === hoveredEdge)) hoveredEdge = null;
    for (const e of visibleEdges) paintEdge(e, index[e.from], index[e.to]);
    for (const n of nodes) paintNode(n);
    renderOutline(nodes);
    const url = new URL(location.href);
    url.searchParams.set("view", view);
    if (pencil) url.searchParams.set("style", "pencil");
    else url.searchParams.delete("style");
    url.searchParams.set("node", selected);
    if (prView(view)) url.searchParams.set("mode", full ? "full" : "swim");
    else url.searchParams.delete("mode");
    if (prView(view)) url.searchParams.set("path", paths[view]);
    else url.searchParams.delete("path");
    if (prView(view)) url.searchParams.set("layers", tracks.join(","));
    else url.searchParams.delete("layers");
    if (issueGraph()) url.searchParams.set("section", scope);
    else url.searchParams.delete("section");
    if (url.href !== location.href) {
      try { history.replaceState(null, "", url); }
      catch { /* Some browsers restrict local file history updates. */ }
    }
    updateHighlight();
    updateTransform();
  }
  function updateHighlight() {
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
    for (const n of world.querySelectorAll(".map-node")) {
      const id = n.dataset.node;
      n.setAttribute("opacity", isolate ? nodes.has(id) ? 1 : .20 : traced.size && !traced.has(id) ? .36 : 1);
    }
    world.querySelectorAll(".map-edge").forEach((g, i) => {
      const e = visibleEdges[i], id = edgeId(e);
      const tracedEdge = flows[view].scenes?.[scene] ? traced.has(e.from) && traced.has(e.to)
        : trace.some((value, at) => at && value === e.to && trace[at - 1] === e.from);
      const vivid = isolate ? ids.has(id) : tracedEdge;
      const dim = isolate ? !vivid : trace.length && !vivid;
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
    for (const n of activeNodes()) {
      mini.append(svg("rect", { x: ox + n.x * ratio, y: oy + n.y * ratio, width: n.width * ratio, height: n.height * ratio,
        rx: 1.5, fill: n.id === selected ? "#2365ed" : palette[n.type][1] }));
    }
    const x = Math.max(0, ox - pan.x / scale * ratio), y = Math.max(0, oy - pan.y / scale * ratio);
    const xr = Math.min(160, ox + (viewport.clientWidth - pan.x) / scale * ratio);
    const yr = Math.min(94, oy + (viewport.clientHeight - pan.y) / scale * ratio);
    if (xr > x && yr > y) mini.append(svg("rect", { x, y, width: xr - x, height: yr - y, rx: 3, fill: "none", stroke: "#375abb", "stroke-width": 1.5 }));
  }
  function revealSelection() {
    if (!flows[view].branched || !viewport.clientWidth) return;
    const n = activeNodes().find(n => n.id === selected);
    if (!n) return;
    const top = n.y * scale + pan.y, bottom = top + n.height * scale;
    if (top < 0 || bottom > viewport.clientHeight - 80) {
      pan.y += (viewport.clientHeight - 80 - top - bottom) / 2;
      clampScroll();
      updateTransform();
    }
  }
  function clampScroll() {
    const f = bounds(), max = 14 - f.y * scale;
    const min = Math.min(max, viewport.clientHeight - 90 - (f.y + f.height) * scale);
    pan.y = Math.max(min, Math.min(max, pan.y));
  }
  function fitWidth() {
    if (!viewport.clientWidth) return;
    const f = bounds();
    scale = Math.min(1.5, (viewport.clientWidth - 28) / f.width);
    pan = { x: (viewport.clientWidth - f.width * scale) / 2, y: 14 - f.y * scale };
    updateTransform();
  }
  function frameGuide() {
    if (!flows[view].branched || mobile.matches) return fit();
    fitWidth();
    revealSelection();
  }
  function fit() {
    if (!viewport.clientWidth) return;
    const f = bounds(), pad = viewport.clientWidth < 600 ? 18 : 24;
    const actual = Math.min((viewport.clientWidth - pad) / f.width, (viewport.clientHeight - pad - 76) / f.height, 1.25);
    minScale = Math.min(.20, Math.max(.08, actual * .68));
    scale = Math.max(minScale, actual);
    const freeHeight = viewport.clientHeight - f.height * scale - 76;
    pan = { x: (viewport.clientWidth - f.width * scale) / 2,
      y: Math.max(12, freeHeight / 2) - f.y * scale };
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
  function renderInspector() {
    const target = el("detail");
    target.parentElement.scrollTop = 0;
    target.replaceChildren();
    const pinned = pinnedTransition();
    if (pinned && inspectTransition) {
      const [from, to] = [pinned.from, pinned.to].map(flowNode);
      el("node-kind").textContent = "Transition";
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
    el("node-kind").textContent = current.type[0].toUpperCase() + current.type.slice(1);
    const badge = html("div", undefined, "kind-icon");
    badge.append(icon(current.type === "done" ? "ready" : current.type, 23));
    badge.style.background = palette[current.type][0];
    badge.style.color = palette[current.type][2];
    badge.style.borderColor = palette[current.type][1];
    target.append(badge);
    target.append(html("h2", current.triggerEntry ? current.title : w?.name ?? current.title));
    target.append(html("p", current.detail ?? w?.summary ?? current.note, "summary"));
    if (followedHandoff && journeyRegion(current) === "delivery" && followsPin(current.id)) {
      const handoff = section(target, "Pinned handoff");
      handoff.append(html("p", "Continued from " + handoffOrigin() + "."));
      handoff.append(action("Back to Routing", returnToRouting));
    }
    const incoming = flows[view].edges.filter(e => e.to === current.id && !flowNode(e.from)?.layer?.endsWith("-off"));
    if (inLanes() || (flows[view].branched && incoming.length)) {
      const start = section(target, "What starts it");
      if (current.id === "create" && !inLanes()) {
        start.append(html("p", "After triage, the supervisor can reuse a design or request one. A separate /pr request starts with Authorize Intake."));
      } else if (incoming.length) {
        list(start, incoming.map(e => flowNode(e.from).title + " → " + edgeTitle(e)));
      } else {
        start.append(html("p", current.id === "head" ? "GitHub can start CI before the factory receives a request." : current.note));
      }
    }
    const nextAnchor = target.lastElementChild;
    if (inLanes() && current.ref && guidesByView[view].nodes.some(n => n.id === current.ref)) {
      target.append(action("See in full graph", () => setMode(true)));
    }
    if (current.context) {
      el("node-kind").textContent = current.kicker;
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
      const s = section(target, w.orchestrationOnly ? "How it starts" : "Exact standalone triggers");
      if (w.orchestrationOnly) {
        s.append(html("p", w.requestTriggers.length ? "Standalone requests start with Authorize Intake. The supervisor selects the worker after a pass." : "Only called by an orchestration."));
        for (const q of Object.values(data.orchestrations)) {
          if (!q.id.startsWith("standalone-") || q.routes[0].to !== w.id) continue;
          (current.trigger ? [current.trigger] : q.entryTriggers).forEach(t => s.append(triggerView(t)));
          s.append(action("Trace " + q.name, () => setView("routes-" + q.id)));
        }
      } else {
        w.triggers.forEach(t => s.append(triggerView(t)));
      }
      const parents = Object.values(data.orchestrations).filter(q => q.allowedWorkflowIds.includes(w.id));
      if (parents.length) {
        const related = html("div", undefined, "related");
        for (const q of parents) {
          const key = orchestrationView(q);
          const node = guidesByView[key].nodes.find(n => n.workflow?.id === w.id);
          related.append(action(q.name, () => setView(key, node?.id)));
        }
        section(target, "Used by orchestrations").append(related);
      }
      if (w.agents.length) list(section(target, "Agent roles"), w.agents);
      if (data.orchestration.allowedWorkflowIds.includes(w.id)) {
        const o = section(target, "Inside Issue to PR");
        o.append(html("p", w.name === "Assess Repository Scope" ? "Runs first after intake." : w.name === "Automated Ticket Triage" ? "Runs after scope passes. Its standalone /triage trigger is a separate entry." :
          stage ? "The supervisor can call this workflow directly. On an orchestrated issue, its routing label shows the active step." :
          "The supervisor can call this workflow directly without its standalone trigger firing."));
      }
      if (data.prToReady.allowedWorkflowIds.includes(w.id)) {
        const o = section(target, "Inside PR to Ready");
        o.append(html("p", w.name === "Assess Repository Scope" ? "Runs first after authorization." : w.name === "Code Review" ? "Runs after scope passes. It checks out the exact GitHub PR head, including forks." :
          "The fix workflow attempts delivery to the verified head branch. If a push is unavailable and the head is current, it posts a patch or suggestions."));
      }
      if (data.prToMerge.allowedWorkflowIds.includes(w.id)) {
        const o = section(target, "Inside PR to Merge");
        const role = {
          "Assess Repository Scope": "Runs first after authorization.",
          "Code Review": "Reused after scope passes and after any pushed fix. The merge workflow requires a fresh approval on the current head.",
          "Fix Review Comments": "Reused for actionable findings. A pushed fix goes back to review. A posted patch waits for someone to apply it.",
          "Verify and Merge PR to Main": "Checks the authorization, latest review, CI and mergeability, then asks GitHub for a merge commit on main.",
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
      list(steps, w.steps.map(s => s.name + " · " + s.action), true);
      target.append(steps);
    } else if (current.trigger) {
      section(target, "Exact trigger").append(triggerView(current.trigger));
    }
    const relatedIds = new Set([...(current.choices ?? []), ...flows[view].edges
      .filter(e => e.from === current.id && !flowNode(e.to)?.layer?.endsWith("-off")).map(e => e.to)]);
    const nextNodes = [...relatedIds].map(id => flows[view].nodes.find(n => n.id === id)).filter(Boolean);
    if (nextNodes.length) {
      const next = section(target, "What happens next"), row = html("div", undefined, "related");
      nextNodes.forEach(n => row.append(action(n.title, () => revealNode(n.id))));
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
    for (const id of guides.keys()) {
      const q = data.orchestrations[id];
      const key = orchestrationView(q), f = guidesByView[key];
      const triggers = [...q.entryTriggers, ...f.nodes.flatMap(n => n.trigger ? [n.trigger] : [])];
      if (!matchesSearch(q.name, f.title, triggerTerms(triggers))) continue;
      const query = el("finder").value.trim().toLowerCase();
      const match = query && (f.nodes.find(n => n.trigger && n.title.toLowerCase() === query)
        || f.nodes.find(n => n.trigger && matchesSearch(triggerTerms([n.trigger]))));
      const button = action(undefined, () => setView(key, match?.id), "nav-item");
      button.setAttribute("aria-current", String(key === view || "routes-" + q.id === view));
      button.title = q.name;
      button.append(icon("journey", 16), html("span", f.title));
      views.append(button);
    }
    el("orchestration-count").textContent = views.querySelectorAll("button").length;
    if (!views.children.length) views.append(html("p", "No orchestrations match.", "repo-list"));
    const reference = el("reference");
    reference.replaceChildren();
    for (const key of ["manual", "pr"]) {
      const button = action(undefined, () => setView(key), "nav-item");
      button.setAttribute("aria-current", String(key === view));
      button.append(icon(key, 16), html("span", flows[key].title));
      reference.append(button);
    }
    renderWorkflowList();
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
    if (!dest.children.length) dest.append(html("p", "No workflows match.", "repo-list"));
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
  function selectNode(id) {
    if (!followsPin(id)) resetRoute();
    hoveredEdge = null; inspectTransition = false;
    selected = id;
    renderGraph();
    renderInspector();
    renderWorkflowList();
  }
  function revealNode(id, fromId = selected) {
    const node = flowNode(id), from = flowNode(fromId);
    if (!node) return;
    const handoff = issueGraph() && pinnedEdge && from?.type === "handoff" &&
      from.choices?.includes(id) && followsPin(from.id) && journeyRegion(node) === "delivery";
    if (handoff) followedHandoff = { from: fromId, to: id };
    if (issueGraph() && scope !== "all" && scope !== journeyRegion(node)) {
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
  function renderControls() {
    el("view-title").textContent = flows[view].title;
    el("view-description").textContent = flows[view].description;
    const delivery = issueGraph(), swim = inLanes();
    el("delivery-mode").hidden = !prView(view);
    viewport.classList.toggle("branched", !!flows[view].branched);
    el("swim").setAttribute("aria-pressed", String(swim));
    el("full").setAttribute("aria-pressed", String(full));
    el("path-picker").hidden = !swim;
    if (swim) {
      const select = el("path-choice");
      if (select.dataset.view !== view) {
        select.replaceChildren(...Object.entries(flows[view].scenarios).map(([id, name]) => new Option(name, id)));
        select.dataset.view = view;
      }
      select.value = paths[view];
    }
    document.querySelector(".canvas-foot .dashed").parentElement.lastChild.textContent =
      swim ? "GitHub event / result" : "Manual / conditional";
    const available = flows[view].available ?? trackNames;
    el("pr-layers").hidden = !prView(view) || available.length === 1 || (delivery && !["all", "delivery"].includes(scope));
    for (const button of trackButtons) {
      button.hidden = !available.includes(button.dataset.track) || ((delivery || swim) && button.dataset.track === "factory");
      const enabled = tracks.includes(button.dataset.track);
      button.setAttribute("aria-pressed", String(enabled));
      button.disabled = !delivery && !swim && enabled && tracks.length === 1;
    }
    el("all-tracks").textContent = available.every(name => tracks.includes(name)) ? "Factory only" : "Show all";
    document.querySelector(".gesture").textContent = flows[view].branched
      ? "Scroll through lanes · click a line to pin" : "Hover a line to trace it · click to pin";
    el("fit-width").hidden = !prView(view) || swim;
    const controls = el("layer-controls"); controls.replaceChildren();
    const scopes = el("scope-controls"); scopes.replaceChildren();
    scopes.hidden = !delivery;
    const examples = examplesForView(), scenario = el("scenario");
    el("trace-bar").hidden = !Object.keys(examples).length;
    el("trace-label").replaceChildren(icon("trace", 14), "Trace");
    const scenarioKey = swim ? "swim" : flows[view].layered ? view + ":" + tracks.join(",") : view;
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
    el("trace-controls").hidden = !steps;
    el("trace-summary").hidden = !steps;
    if (steps) {
      const visited = steps[step];
      el("trace-count").textContent = (step + 1) + " of " + steps.length;
      el("trace-prev").disabled = step === 0; el("trace-next").disabled = step === steps.length - 1;
      const branchExamples = {
        "in-repo": "The source branch is in the target repository. The runner verifies it can push to that branch.",
        "fork-push": "The fork author enabled maintainer edits and the runner has a credential that can push to the fork branch.",
        "unverified-head": data.routing.patch,
        "fork-patch": "The branch is current, but the runner credential can’t push to the fork. Fixes go back to the PR as a patch or suggestions.",
      };
      const stepText = visited === "pr-branch" ? branchExamples[scene]
        : visited === "outcome" ? "Expected result · " + flowNode(visited).title
        : narration[visited];
      if (flows[view].scenes?.[scene]) {
        const restart = examples[scene].restart;
        const revision = restart === undefined ? "" : step < restart ? "Head A · " : "Head B · ";
        const message = step === restart ? "New commit. Previous approval and CI evidence no longer apply."
          : flowNode(visited).detail ?? flowNode(visited).note;
        el("trace-summary").textContent = revision + message;
      } else {
        el("trace-summary").textContent = "Example route · " + (stepText ?? flowNode(visited)?.detail ?? flowNode(visited)?.note);
      }
    }
  }
  function render(shouldFit) {
    renderNav(); renderControls(); renderGraph(); renderInspector();
    if (shouldFit) requestAnimationFrame(frameGuide);
  }
  function rebuildDelivery(next, id) {
    configureLayers(!full || view === "journey" ? ["factory", ...next] : next);
    scene = "none"; step = 0;
    const visible = activeNodes();
    selected = visible.find(n => n.id === id)?.id ?? visible.find(n => n.id === flows[view].initial)?.id ?? visible[0].id;
    resetRoute();
    render(true);
  }
  function setMode(advanced) {
    const id = advanced ? flowNode(selected)?.ref ?? selected : selected;
    full = advanced;
    scope = "all";
    layers = { analysis: true, review: true };
    rebuildDelivery(tracks, id);
  }
  el("full").addEventListener("click", () => setMode(true));
  el("swim").addEventListener("click", () => setMode(false));
  el("path-choice").addEventListener("change", e => {
    paths[view] = e.target.value;
    rebuildDelivery(tracks);
  });
  function changeLayers(next) { rebuildDelivery(next, selected); }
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
    if (key === "journey" && !tracks.includes("factory")) configureLayers(["factory", ...tracks]);
    if (prView(key) && n && !flows[key].nodes.some(node => node.id === n)) {
      full = true;
      configureLayers(["factory", ...tracks]);
    }
    view = key; scene = "none"; step = 0; el("scenario").value = "none";
    selected = n ?? flows[key].initial;
    if (issueGraph()) {
      const node = flows[key].nodes.find(x => x.id === selected);
      scope = n && node ? journeyRegion(node) : "all";
    }
    resetRoute();
    render(true);
  }

  el("scenario").addEventListener("change", e => {
    scene = e.target.value; step = 0;
    if (scene !== "none") {
      layers = { analysis: true, review: true };
      selected = examplesForView()[scene].nodes[0];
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
  el("trace-prev").addEventListener("click", () => moveTrace(-1));
  el("trace-next").addEventListener("click", () => moveTrace(1));
  const navGroups = [el("orchestration-group"), el("workflow-group")];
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
  el("mini-button").addEventListener("click", fit);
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
    if (flows[view].branched && !event.ctrlKey && !event.metaKey) {
      hoverAfter = Date.now() + 160;
      if (hoveredEdge) { hoveredEdge = null; updateHighlight(); }
      const before = pan.y;
      pan.y -= event.deltaY * (event.deltaMode === 1 ? 16 : 1);
      clampScroll();
      if (pan.y !== before) { event.preventDefault(); updateTransform(); }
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
    content.querySelectorAll("[tabindex]").forEach(n => { n.removeAttribute("tabindex"); n.removeAttribute("role"); n.removeAttribute("aria-pressed"); });
    exported.append(content);
    const blob = new Blob([new XMLSerializer().serializeToString(exported)], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob), a = html("a");
    a.href = url; a.download = "factory-" + view + (inLanes() ? "-swim-" + paths[view] : issueGraph() ? "-" + scope : "") + (flows[view].layered ? "-" + tracks.join("-") : "") + (pencil ? "-pencil" : "") + ".svg"; document.body.append(a); a.click(); a.remove();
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
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") toggleMenu(false);
    if (event.target === el("finder") && event.key === "Enter") {
      document.querySelector("#views button, #workflow-list button")?.click();
      return;
    }
    if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey ||
        event.target.closest("input,select,textarea") || el("focus").getAttribute("aria-pressed") === "true") return;
    event.preventDefault();
    if (mobile.matches) toggleMenu(true);

    el("finder").focus();
  });
  document.addEventListener("click", event => {
    if (event.target.closest("#menu")) return;
    const target = event.composedPath().find(item => item.matches?.(".workflow-item,.nav-item,.map-node,.map-edge,.outline-row"));
    if (target || !event.target.closest("#navigation")) toggleMenu(false);
    if (target?.matches(".workflow-item,.outline-row") && panelToggle.getAttribute("aria-expanded") === "false") setInspector(true);
    if (!target || !matchMedia("(max-width: 1150px)").matches ||
        el("focus").getAttribute("aria-pressed") === "true") return;
    const panel = target.matches(".nav-item") ? ".center" : ".inspector";
    document.querySelector(panel).scrollIntoView({ block: "start" });
  });
  el("jump").addEventListener("click", () => document.querySelector(".center").scrollIntoView());
  el("export").prepend(icon("export", 16));
  for (const chip of document.querySelectorAll(".swatch:not(.dashed)")) {
    const kind = chip.classList[1];
    chip.append(icon(kind === "orchestration" ? "journey" : kind, 14));
  }
  el("verification").textContent = "Spec verified " + data.verifiedAt;
  const panelToggle = el("panel-toggle");
  panelToggle.append(icon("panel", 17));
  function setInspector(open) {
    document.querySelector(".workspace").classList.toggle("without-inspector", !open);
    panelToggle.setAttribute("aria-expanded", String(open));
    panelToggle.title = open ? "Hide inspector" : "Show inspector";
    panelToggle.setAttribute("aria-label", panelToggle.title);
    requestAnimationFrame(frameGuide);
  }
  panelToggle.addEventListener("click", () => setInspector(panelToggle.getAttribute("aria-expanded") !== "true"));
  const params = new URLSearchParams(location.search);
  const linkedView = params.get("view");
  if (linkedView && Object.hasOwn(flows, linkedView)) view = linkedView;
  // Older section, layer and node links address the original full graph.
  full = params.get("mode") === "full" || (prView(view) && !params.has("mode") &&
    ["section", "layers", "node"].some(name => params.has(name)));
  if (prView(view)) paths[view] = params.get("path") || "normal";
  const requested = params.has("layers") ? params.get("layers").split(",") : full ? ["factory"] : tracks;
  configureLayers(full && view !== "journey" ? requested : ["factory", ...requested]);
  selected = flows[view].initial;
  scope = "all";
  el("workflow-count").textContent = data.workflows.length;
  const repos = el("repos");
  repos.append(html("p", "Project access · " + data.repositories.projectAccess + "."));
  data.repositories.workspaceInventory.forEach(repo => repos.append(code(repo)));
  repos.append(html("p", "Workspace inventory only. See the access guide before enabling another repository."));
  const sectionKey = params.get("section");
  if (issueGraph() && Object.hasOwn(flows.journey.regions, sectionKey)) scope = sectionKey;
  // Keep links from the former compact layer diagrams useful.
  const legacy = view === "merge"
    ? { request: "merge-command", gate: "mergeVerify", passed: "merge-done", blocked: "merge-wait" }
    : { request: "pr-command", gate: "pr-checks", passed: "pr-done", blocked: "pr-checks" };
  const nodeKey = params.get("node");
  const linkedNode = flowNode(nodeKey) ?? (flows[view].layered && view !== "journey" &&
    flowNode({ ...legacy, revision: "review", assessment: "scope" }[nodeKey]));
  if (linkedNode?.layer?.endsWith("-off")) layers[linkedNode.layer.slice(0, -4)] = false;
  if (activeNodes().some(n => n.id === linkedNode?.id)) selected = linkedNode.id;
  else if (!activeNodes().some(n => n.id === selected)) selected = activeNodes()[0]?.id;
  setDrawingStyle(params.get("style") === "pencil");
  showList(mobile.matches);
  let lastWidth = viewport.clientWidth, lastHeight = viewport.clientHeight;
  new ResizeObserver(() => {
    const w = viewport.clientWidth, h = viewport.clientHeight;
    if (Math.abs(w - lastWidth) > 20 || Math.abs(h - lastHeight) > 25) { lastWidth = w; lastHeight = h; frameGuide(); }
  }).observe(viewport);
})();
