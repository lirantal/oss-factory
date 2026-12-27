// One ordered list of graph visits per example. A repeated ID is a new visit,
// not a second workflow definition. Both layouts use the same step index.
window.deliveryExamples = function deliveryExamples(key) {
  const issue = key === "journey", merge = key === "merge";
  const examples = {};
  const split = window.FACTORY_SNAPSHOT?.workflows.some(w => w.id === "collect-intake-security");
  const prefix = split ? "collect-intake-security assess-intake-security validate-intake-security " : "";
  const add = (id, name, route) => { examples[id] = { name, nodes: route.split(" ") }; };
  if (issue) {
    const progress = window.FACTORY_SNAPSHOT?.issueProgressPreview;
    const verifiedIntake = "intake pass orchestrate " + prefix;
    const entry = verifiedIntake + (progress ? "issue-progress " : "") + "scope";
    const start = entry + (progress ? " bounded-triage" : "") + " triage decide";
    if (progress) {
      add("resumeIssue", "Reuse scope and triage", "command " + verifiedIntake + "issue-progress bug");
      add("resumeTriage", "Reuse scope · reassess triage",
        "command " + verifiedIntake + "issue-progress bounded-triage bug");
    }
    const plan = "design design-handoff create";
    const reuse = "command " + start + " reuse reuse-handoff create";
    add("normal", "Reuse a posted design", reuse + " review done");
    add("opened", "New issue · design needed", "opened " + start + " " + plan + " review done");
    add("label", "Intake label", "issue-label " + start + " reuse reuse-handoff create review done");
    add("feature", "Requirements and design", "opened " + start + " requirements requirements-handoff " + plan + " review done");
    add("bug", "Investigate a bug", "opened " + start + " bug rca rca-handoff " + plan + " review done");
    add("verified", "Verified bug · reuse design", "opened " + start + " bug reuse reuse-handoff create review done");
    add("unverified", "Bug needs more evidence", "opened " + start + " bug wait");
    add("alreadyFixed", "Already fixed · close issue", "opened " + start + " bug resolved");
    add("resolvedRca", "RCA confirms resolution", "command " + start + " bug rca resolved");
    add("large", "Break down the issue", "opened " + start + " breakdown breakdown-handoff");
    add("existing", "PR already exists", "command " + start + " existing-pr review done");
    add("fix", "Review requests fixes", reuse + " review fix review done");
    add("security", "Marked security fix", reuse + " review verify done");
    add("blocked", "Implementation blocked", reuse + " validation");
    add("held", "Intake needs review", "opened intake review-hold");
    add("reopened", "Reopened issue", "opened intake reopen-stop");
    add("advisory", "Advisory tracking issue", "opened intake advisory-stop");
    add("outside", "Out of scope", "command " + entry + " scope-stop");
    add("unclear", "Unclear scope", "command " + entry + " scope-stop");
  } else {
    const p = merge ? "merge" : "pr";
    const entry = p + "-command " + p + "Auth " + p + "-handoff " + (merge ? "merge-orchestration" : "pr-ready") + " " + prefix + "scope";
    const review = entry + " verifyCI review";
    const gate = merge ? " mergeVerify merge-ci" : " pr-checks";
    const finish = gate + " " + p + "-done";
    const fix = review + " fix pr-branch";
    const reassess = merge && window.FACTORY_SNAPSHOT?.prToMerge?.ci.reassessVerifiedFixes
      ? " merge-reassess collect-intake-security assess-intake-security validate-intake-security" : "";
    const againAfterPush = " pr-push" + reassess + " verifyCI review";
    const again = fix + againAfterPush;
    add("normal", merge ? "Green CI · guarded merge" : "Clean review", review + finish);
    if (window.FACTORY_SNAPSHOT?.prToMerge?.ci.requireReportedChecks === false) {
      add("noChecks", "No reported checks · continue", review + finish);
    }
    add("label", "Label request", review.replace("-command", "-label") + finish);
    add("denied", "Authorization denied", p + "-command " + p + "Auth " + p + "-denied");
    add("outside", "Out of scope", entry + " scope-stop");
    add("unclear", "Unclear scope", entry + " scope-stop");
    add("fix", "Fix pushed · review again", again + finish);
    add("patch", "Fork patch · await contributor", fix + " pr-patch pr-wait");
    if (reassess) add("intakeBlocked", "Reassessment held · report the blocker", fix + " pr-push" + reassess + " mergeVerify");
    add("stale", "Head changed", merge ? review + " mergeVerify merge-stale" : fix + " pr-stale");
    add("pending", "Checks pending or red", review + gate + (merge ? " merge-wait" : " pending"));
    if (merge) {
      add("blocked", "Merge blocked", review + gate + " merge-blocked");
      if (window.FACTORY_SNAPSHOT?.prToMerge?.routes.some(r => r.when === "no-changes")) {
        add("reconciled", "Earlier fix · reconcile and merge", review + " fix" + finish);
      }
      add("recheck", "Pending CI · wait and recheck", review + gate + " merge-wait" + finish);
    }
    add("ciFix", "CI failure · fix before review", entry + " verifyCI repair pr-branch" + againAfterPush + finish);
    add("ciManual", "CI needs manual approval", entry + " verifyCI ci-stop");
    add("limit", "Fix limit reached", review + (" fix pr-branch deliver" + againAfterPush).repeat(5) + " limit");
    add("forkFallback", "Fork permission denied · deliver and review", fix + " deliver" + againAfterPush + finish);
    add("fork", "Fork with write access", again.replace("-command", "-label") + finish);
    add("ciFork", "CI repair · fork delivery", entry + " verifyCI repair pr-branch deliver" + againAfterPush + finish);
  }
  return examples;
};

// Reflow short paths at the available width. Start each phase on a fresh
// row, with a return line in the gap between rows. Side tracks are independent.
window.makeSwimlanes = function makeSwimlanes(key, graph, requested, columns = 4) {
  const full = window.makeFullLanes(key, graph);
  const examples = { ...window.deliveryExamples(key), ...full.scenes };
  const scenario = Object.hasOwn(examples, requested) ? requested : "normal";
  const path = examples[scenario].nodes;
  const source = new Map(full.nodes.map(n => [n.id, n]));
  const edges = [], counts = new Map();
  const issue = key === "journey", merge = key === "merge";
  const available = ["factory"];
  const gate = "verifyCI";
  if (path.includes("create") || path.includes(gate) || path.includes("existing-pr")) available.push("ci");
  if (available.includes("ci")) available.push("governance");
  if (path.at(-1).endsWith("done")) available.push("post");
  const sections = [];
  const scenarios = Object.fromEntries(Object.entries(examples).map(([k,v]) => [k,v.name]));
  // A lifecycle example can contain concurrent jobs. Keep its real edges,
  // never connect successive visits merely because the walk lists them in order.
  if (full.scenes?.[scenario]) {
    const keep = new Set(path);
    for (const band of full.bands) {
      const cards = full.nodes.filter(n => keep.has(n.id) && n.lane === band.text)
        .map(n => ({ ...n, ref:n.id, choices:undefined, layer:undefined, kicker:n.kicker ?? n.type.toUpperCase() }));
      if (cards.length) sections.push({title:band.text, tone:band.tone, cards});
    }
    for (const {from,to,type,caption} of full.edges) {
      if (keep.has(from) && keep.has(to)) edges.push({from,to,type,caption:caption || "Continue"});
    }
    return { ...window.layoutCards(sections,edges,columns), title:graph.title, description:graph.description,
      initial:path[0], swim:true, layered:true, scenes:full.scenes, scenario, scenarios, visits:path };
  }
  function append(ref, title, tone, visit) {
    const n = source.get(ref);
    const count = (counts.get(ref) ?? 0) + 1;
    counts.set(ref, count);
    const id = count === 1 ? ref : ref === "review" && count === 2 ? "again" :
      ref === "mergeVerify" && count === 2 ? "retry" : ref + "-" + count;
    const card = { ...n, id, ref, visit, layer: undefined, choices: undefined,
      lane: title, kicker: n.kicker ?? n.type.toUpperCase() };
    if (ref === "scope-stop") {
      card.title = scenario === "outside" ? "Close as out of scope" : "Ask a maintainer";
      card.note = scenario === "outside" ? "Confirmed conflict" : "Uncertain fit · pause";
    }
    if (ref === "review" && count > 1) card.title = "Review again";
    if (ref === "mergeVerify" && count > 1) card.title = "Verify again";
    if (ref === "create") card.note = "Draft · implement · validate";
    if (ref === "head" && issue && path.includes("create")) card.title = "Draft opened";
    if (sections.at(-1)?.title !== title) sections.push({ title, tone, cards: [] });
    sections.at(-1).cards.push(card);

    return card;
  }
  const firstReview = path.indexOf("review");
  const route = path.map((ref, i) => {
    const phase = issue ? source.get(ref).region : firstReview < 0 || i < firstReview ? "entry" : "delivery";
    const [title, tone] = phase === "entry" ? ["REQUEST AND AUTHORIZATION", "blue"] :
      phase === "routing" ? ["ANALYSIS AND ROUTING", "purple"] :
      [issue ? "IMPLEMENTATION AND REVIEW" : merge ? "REVIEW AND MERGE" : "REVIEW AND FIXES", "blue"];
    return append(ref, title, tone, i);
  });
  function connect(a, b) {
    const edge = full.edges.find(e => e.from === a.ref && e.to === b.ref)
      ?? graph.edges.find(e => e.from === a.ref && e.to === b.ref);
    if (!edge) throw new Error("Missing transition " + a.ref + " → " + b.ref);
    edges.push({ from: a.id, to: b.id, type: edge.type, caption: edge.caption || b.note, detail: edge.detail });
  }
  route.slice(1).forEach((n, i) => connect(route[i], n));
  const side = {};
  for (const [track, ids, title, tone] of [
    ["ci", ["head","ci","checks","results"], "REPOSITORY CI  /  PARALLEL CHECKS", "teal"],
    ["governance", ["owners","rules","policy"], "GITHUB GOVERNANCE", "purple"],
    ["post", ["landed","main-ci","release","scan-target"], merge ? "AFTER MERGE  /  SEPARATE EVENTS" : "AFTER A LATER MERGE  /  OUTSIDE THIS RUN", "teal"]
  ]) {
    if (!available.includes(track) || !source.has(ids[0])) continue;
    for (const id of ids) side[id] = append(id, title, tone);
  }
  for (const e of full.edges) {
    if (side[e.from] && side[e.to]) connect(side[e.from], side[e.to]);
  }
  if (side.head && path.includes("create")) connect(route.find(n => n.ref === "create"), side.head);
  if (side.results && path.includes(gate)) connect(side.results, route.findLast(n => n.ref === gate));
  const layout = window.layoutCards(sections, edges, columns);
  return { ...layout, title: graph.title, description: graph.description, available, initial: route[0].id,
    scenario, scenarios, scenes:full.scenes,
    swim: true, layered: graph.layered, visits: route.map(n => n.id) };
};

// Keep the responsive column count in sync with the card and routing gutters.
const cardWidth = 196, cardGap = 46, sideGutter = 40;
window.laneWidth = columns => columns * cardWidth + (columns - 1) * cardGap + 2 * sideGutter;

// Separate the arrowheads where parallel jobs or triggers converge.
window.laneFork = function laneFork(a, b) {
  const dy = a.y < b.y ? 18 : -18;
  const x = (a.x + a.width + b.x) / 2;
  const start = [a.x + a.width, a.y + a.height / 2 + dy];
  return { start, toOffset: [0, -dy], points: [[x, start[1]], [x, b.y + b.height / 2 - dy]] };
};

window.layoutCards = function layoutCards(sections, edges, columns) {
  const nodes = [], bands = [], byId = new Map(), exits = new Map();
  const pitch = cardWidth + cardGap, height = 108, rowGap = 56, row = height + rowGap;
  const count = Math.min(columns, Math.max(...sections.map(s => s.cards.length)));
  const width = window.laneWidth(count);
  let top = 0;
  for (const {title, tone, cards} of sections) {
    const parallel = count >= 3 && cards.map(n => n.id).join() === "head,ci,checks,results";
    const size = (parallel ? 2 : Math.ceil(cards.length / count)) * row + 43;
    bands.push({ text: title, tone, top, height: size, at: [sideGutter, top + 26] });
    cards.forEach((card, i) => {
      const [col, line] = parallel ? [[0,.5],[1,0],[1,1],[2,.5]][i] : [i % count, Math.floor(i/count)];
      const n = Object.assign(card, { x: sideGutter + col * pitch, y: top + 46 + line * row,
        width: cardWidth, height, lane: title });
      if (parallel && line === .5) exits.set(n, col === 0 ? 0 : 1);
      nodes.push(n);
      byId.set(n.id, n);
    });
    top += size + 10;
  }
  const cx = n => n.x + n.width / 2;
  // A connector can span an entire expanded workflow. Reserve its ports
  // and bends before sizing the gutters, so two paths never share a stem.
  const ports = new Map(), rows = new Map(), sides = [[], []], routes = [];
  function reservePort(card, side, toward) {
    const key = card.id + "/" + side;
    if (!ports.has(key)) ports.set(key, []);
    const port = { toward };
    ports.get(key).push(port);
    return port;
  }
  function freeTrack(tracks, a, b) {
    const i = tracks.findIndex(spans => spans.every(([l,r]) => Math.min(a,b) > r + 10 || Math.max(a,b) < l - 10));
    return i < 0 ? tracks.length : i;
  }
  function reserve(tracks, a, b) {
    const i = freeTrack(tracks, a, b);
    (tracks[i] ??= []).push([Math.min(a,b), Math.max(a,b)]);
    return i;
  }
  for (const e of edges) {
    const a = byId.get(e.from), b = byId.get(e.to);
    if (a.y === b.y && b.x === a.x + pitch) continue;
    if (Math.abs(b.y-a.y) === row/2 && b.x === a.x + pitch) {
      routes.push({ e, a, b, down: false, fork: true });
      continue;
    }
    const down = b.y - a.y === row;
    const route = { e, a, b, down };
    if (!down && a.y !== b.y) {
      // Prefer the near side, balancing long tracks across both margins.
      // The staggered CI row can only exit through its own side.
      const mid = (cx(a) + cx(b)) / 2;
      const costs = sides.map((tracks, i) => (i ? width - mid : mid) + freeTrack(tracks, a.y, b.y) * 60);
      route.side = exits.get(a) ?? exits.get(b) ?? Number(costs[1] < costs[0]);
      route.track = reserve(sides[route.side], a.y, b.y);
    }
    const toward = route.side === undefined ? null : route.side * width;
    route.from = reservePort(a, "bottom", toward ?? cx(b));
    route.to = reservePort(b, down ? "top" : "bottom", toward ?? cx(a));
    routes.push(route);
  }
  for (const group of ports.values()) {
    const spacing = Math.min(32, (cardWidth - 42) / Math.max(1, group.length - 1));
    group.sort((a,b) => a.toward - b.toward).forEach((port, i) => {
      port.dx = (i - (group.length - 1) / 2) * spacing;
    });
  }
  function rowTrack(y, left, right, down = false) {
    if (!rows.has(y)) rows.set(y, []);
    const tracks = rows.get(y);
    if (down) return tracks.push([[Math.min(left, right), Math.max(left, right)]]) - 1;
    return reserve(tracks, left, right);
  }
  // Turn toward the next row after the side routes have turned away.
  for (const r of routes.sort((a, b) => Number(a.down) - Number(b.down))) {
    if (r.fork) continue;
    const from = cx(r.a) + r.from.dx, to = cx(r.b) + r.to.dx;
    if (r.side === undefined) r.first = rowTrack(r.a.y, from, to, r.down);
    else {
      const x = r.side * width;
      r.first = rowTrack(r.a.y, from, x);
      r.last = rowTrack(r.b.y, to, x);
    }
  }
  const margin = sides.map(tracks => Math.max(0, 20 + tracks.length * 9 - sideGutter));
  const extraWidth = margin[0] + margin[1];
  const spacing = 10;
  const extra = tracks => Math.max(0, 36 + (tracks.length - 1) * spacing - rowGap);
  const gaps = [...rows].filter(([,tracks]) => extra(tracks));
  const shift = y => gaps.reduce((sum,[at, tracks]) => sum + (at < y ? extra(tracks) : 0), 0);
  for (const band of bands) {
    band.at[0] += margin[0];
    band.at[1] += shift(band.top);
    band.height += shift(band.top + band.height) - shift(band.top);
    band.top += shift(band.top);
  }
  for (const n of nodes) {
    n.x += margin[0];
    n.y += shift(n.y);
  }
  for (const { e, a, b, fork, from, to, down, first, last, side, track } of routes) {
    if (fork) {
      Object.assign(e, window.laneFork(a, b));
      continue;
    }
    const start = [cx(a) + from.dx, a.y + height], endX = cx(b) + to.dx;
    const y = start[1] + 18 + first * spacing;
    const points = [[start[0], y]];
    if (side === undefined) points.push([endX, y]);
    else {
      const inset = 14 + track * 9;
      const x = side ? width + extraWidth - inset : inset;
      const z = b.y + height + 18 + last * spacing;
      points.push([x,y], [x,z], [endX,z]);
    }
    Object.assign(e, { out: "bottom", input: down ? "top" : "bottom", start, toOffset: [to.dx,0], points });
  }
  return { nodes, edges, bands, width: width + extraWidth, height: top + shift(top) };
};
