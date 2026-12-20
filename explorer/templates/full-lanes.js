// Project the complete guide onto lanes. Keep every trigger, inspector and trace ID.
window.makeFullLanes = function makeFullLanes(key, guide) {
  const issue = key === "journey", merge = key === "merge";
  const nodes = [], bands = [], routes = new Map(), connections = [...guide.edges];
  function branch(from, to, caption, type = "choice") {
    connections.push({ from, to, caption, type });
  }
  function end(id, column, line, title, note, detail) {
    source.set(id, { id, type: "hold", title, note, detail });
    put(id, column, line);
  }
  const source = new Map(guide.nodes.map(n => [n.id, n]));
  const pitch = 206, width = 6 * pitch + 10, row = 132, height = 98;
  let top = 0, band;
  function lane(text, tone, rows, region = "delivery", extra = 0) {
    band = { text, tone, region, at: [21, top + 28], top, height: 46 + row * rows + extra };
    bands.push(band);
    top += band.height + 8;
  }
  function put(id, col, line = 0, span = 1, note, kicker) {
    const n = source.get(id);
    if (!n) throw new Error("Missing guide node " + id);
    nodes.push({ ...n, region: band.region, lane: band.text, x: 20 + col * pitch,
      y: band.top + 48 + (band.inset ?? 0) + line * row, width: span * pitch - 30, height,
      note: note ?? n.note, kicker: kicker ?? n.kicker });
  }
  // Routing functions run once both endpoints have their final coordinates.
  const cx = n => n.x + n.width / 2, cy = n => n.y + n.height / 2;
  function wire(from, to, draw) { routes.set(from + "/" + to, draw); }
  function cross(from, to, label) {
    wire(from, to, (a, b) => {
      const y = b.y - 58 - (merge ? 0 : 38);
      return { out: "bottom", input: "left", points: [[cx(a), y], [11, y], [11, cy(b)]],
        label, labelAt: [(cx(a) + cx(b)) / 2, y] };
    });
  }
  function rail(from, to, side, delta, label, offset = 0) {
    wire(from, to, (a, b) => {
      const y = side === "top" ? Math.min(a.y, b.y) - delta : Math.max(a.y, b.y) + height + delta;
      return { out: side, input: side, toOffset: [offset, 0], points: [[cx(a), y], [cx(b) + offset, y]],
        label, labelAt: [(cx(a) + cx(b) + offset) / 2, y] };
    });
  }
  function fork(from, to, offset = 15) {
    wire(from, to, (a, b) => {
      const x = a.x + a.width + offset;
      return { points: [[x, cy(a)], [x, cy(b)]] };
    });
  }
  function outside(from, to, label) {
    wire(from, to, (a, b) => {
      const y = b.y - 57;
      const end = to === "create" ? [[cx(b), y]] : [[10, y], [10, cy(b)]];
      return { input: to === "create" ? "top" : "left", points: [[width - 9, cy(a)], [width - 9, y], ...end],
        label, labelAt: [width - 255, y] };
    });
  }
  if (issue) {
    lane("ISSUE   /   REQUEST AND AUTHORIZATION", "purple", 3, "entry");
    put("opened", 0); put("command", 0, 1); put("issue-label", 0, 2);
    put("intake", 1, 1); put("pass", 2, 1, 1, "Trusted label"); put("orchestrate", 3, 1);
    put("scope", 4, 1, 1, "Check repository fit"); put("triage", 5, 1, 1, "Find existing work");
    put("reopen-stop", 1, 0); put("review-hold", 1, 2, 1, "Seek clarification"); put("scope-stop", 4, 2);
    fork("opened", "intake"); fork("issue-label", "intake");
    outside("triage", "decide", "Triage complete");
    lane("ISSUE   /   ANALYSIS AND ROUTING", "purple", 6, "routing");
    put("decide", 0, 0, 1, "Select a route");
    const choices = ["requirements", "rca", "breakdown", "design", "reuse"];
    choices.forEach((id, i) => {
      put(id, 1, i, 2); put(id + "-handoff", 3, i, 3);
      if (i) fork("decide", id);
      // The sectioned diagram exposes these alternatives as inspector actions.
      // Show the same handoffs on the canvas when the full graph is open.
      for (const next of source.get(id + "-handoff").choices) {
        if (next === "create") continue;
        branch(id + "-handoff", next, "Continue to " + source.get(next).title);
        wire(id + "-handoff", next, (a, b) => {
          const x = a.x - 15;
          return { out: "left", input: "right", start: [a.x, cy(a) + 26], toOffset: [0, -26],
            points: [[x, cy(a) + 26], [x, cy(b) - 26]] };
        });
      }
    });
    put("analysis-summary", 1, 0, 3);
    branch("analysis-summary", "create", "Proceed with an actionable plan");
    outside("analysis-summary", "create", "Actionable design");
    put("wait", 1, 5, 2);
    {
      const id = "existing-pr";
      source.set(id, { id, type: "handoff", title: "Use existing PR", note: "Skip duplicate implementation",
        detail: "When triage finds the issue already implemented, review the linked PR if appropriate or stop." });
      put(id, 3, 5, 3);
      branch("decide", id, "A PR already implements the issue");
      wire("decide", id, (a, b) => ({ out: "bottom", input: "bottom",
        points: [[cx(a), b.y + 115], [cx(b), b.y + 115]] }));
      for (const review of ["review", "review-summary"]) {
        branch(id, review, "Review the implementation already linked to the issue");
        wire(id, review, (a, b) => ({ out: "bottom", input: "top",
          start: [a.x + 72, a.y + height], points: [[a.x + 72, b.y - 42], [cx(b), b.y - 42]] }));
      }
    }
    fork("decide", "wait");
    for (const id of ["rca", "design", "reuse"]) {
      outside(id + "-handoff", "create", id === "reuse" ? "Actionable design" : undefined);
    }
    lane("PULL REQUEST   /   DELIVERY", "blue", 2);
    put("create", 1, 0, 1, "Open draft · implement");
    put("review", 2, 0, 1, "Exact PR head"); put("review-summary", 2);
    put("fix", 2, 1, 1, "Address findings");
    put("verify", 3, 1, 2, "Marked Paperlens remediation only");
    put("done", 5, 0, 1, "PR stays open");
    end("validation", 0, 0, "Validation failed", "Report blocker", "Stop if implementation cannot be validated.");
    branch("create", "validation", "Unable to finalize implementation", "hold");
    wire("create", "validation", () => ({ out: "left", input: "right" }));
    end("security-block", 5, 1, "Fix unverified", "Wait or escalate", "Missing or inconclusive verification cannot establish resolution. Escalate the blocker.");
    branch("verify", "security-block", "Missing or inconclusive evidence", "hold");
    branch("verify", "fix", "Actionable security blocker requires a fix and fresh review", "loop");
    wire("verify", "fix", (a, b) => ({ out: "bottom", input: "bottom",
      points: [[cx(a), a.y + 115], [cx(b), a.y + 115]], label: "Actionable blocker", labelAt: [674, a.y + 115] }));
    wire("fix", "review", (a, b) => ({ out: "left", input: "left", toOffset: [0, 27],
      points: [[a.x - 18, cy(a)], [a.x - 18, cy(b) + 27]] }));
    for (const id of ["review", "review-summary"]) {
      wire(id, "verify", (a, b) => ({ input: "top", toOffset: [-76, 0], start: [a.x + a.width, cy(a) + 23],
        points: [[cx(b) - 76, cy(a) + 23]] }));
      wire(id, "done", (a, b) => ({ label: "Clear review", labelAt: [(cx(a) + cx(b)) / 2, cy(a)] }));
    }
    wire("verify", "done", (a, b) => ({ out: "top", input: "bottom", toOffset: [0, 0],
      start: [cx(a) + 90, a.y], points: [[cx(a) + 90, a.y - 16], [cx(b), a.y - 16]] }));
  } else if (source.has("scope")) {
    const p = merge ? "merge" : "pr";
    lane("PULL REQUEST   /   REQUEST AND AUTHORIZATION", "blue", 2);
    put(p + "-command", 0, 0, 1, "Exact comment"); put(p + "-label", 0, 1, 1, "Public label");
    put(p + "Auth", 1, 0, 1, "Verify writer access"); put(p + "-denied", 1, 1, 1, "Ineligible request");
    put(p + "-handoff", 2, 0, 1, "Trusted label"); put(merge ? "merge-orchestration" : "pr-ready", 3);
    put("scope", 4, 0, 1, "Check repository fit"); put("scope-stop", 5, 0);
    fork(p + "-label", p + "Auth");
    cross("scope", "review", "In scope");
    lane(merge ? "PULL REQUEST   /   REVIEW AND MERGE" : "PULL REQUEST   /   REVIEW AND FIXES", "blue", 2, "delivery", merge ? 15 : 53);
    if (!merge) band.inset = 38;
    put("review", 0, 0, 1, "Review exact head");
    if (merge) {
      put("fix", 0, 1, 1, "Push if verified"); put("merge-patch", 1, 1, 1, "Await new head");
      put("mergeVerify", 2, 0, 1, "Recheck approval"); put("merge-ci", 3, 0, 1, "Checks and policy");
      put("merge-done", 4, 0, 2); put("merge-stale", 2, 1); put("merge-wait", 3, 1, 1, "Recheck within limits");
      put("merge-blocked", 4, 1, 2);
      wire("fix", "review", (a, b) => ({ out: "left", input: "left", points: [[7, cy(a)], [7, cy(b)]] }));
      wire("merge-patch", "review", (a, b) => ({ out: "top", input: "bottom", toOffset: [64, 0],
        points: [[cx(a), a.y - 16], [cx(b) + 64, a.y - 16]] }));
      wire("merge-stale", "review", (a, b) => ({ out: "bottom", input: "left", toOffset: [0, -22],
        points: [[cx(a), a.y + 120], [4, a.y + 120], [4, cy(b) - 22]], label: "Review new head", labelAt: [233, a.y + 120] }));
      wire("merge-wait", "mergeVerify", (a, b) => ({ out: "top", input: "bottom", start: [a.x + 30, a.y],
        toOffset: [62, 0], points: [[a.x + 30, a.y - 16], [cx(b) + 62, a.y - 16]] }));
      wire("merge-ci", "merge-blocked", (a, b) => ({ out: "bottom", input: "top", start: [cx(a) + 55, a.y + height],
        points: [[cx(a) + 55, b.y - 16], [cx(b), b.y - 16]] }));
    } else {
      put("fix", 1, 0, 1, "Scoped fixes"); put("pr-branch", 2, 0, 1, "Verify source branch");
      put("pr-push", 3, 0, 1, "New head"); put("pr-patch", 3, 1, 1, "No push access");
      put("pr-wait", 4, 1, 2); put("pr-stale", 2, 1, 1, "Head unverified");
      source.set("pr-checks", { ...source.get("pr-checks"), title: "Required checks?" });
      put("pr-checks", 0, 1, 1, "Latest reviewed SHA"); put("pr-done", 1, 1, 1, "PR stays open");
      fork("pr-branch", "pr-patch");

      rail("pr-push", "review", "top", 19, "Re-review pushed fix", 59);
      end("pending", 4, 0, "Checks pending", "Wait or report", "A pending, failing or missing required check prevents readiness. Report the head and blocker.");
      branch("pr-checks", "pending", "Checks have not passed on the current head", "hold");
      wire("pr-checks", "pending", (a, b) => ({ out: "top", input: "bottom", start: [cx(a) + 52, a.y],
        points: [[cx(a) + 52, a.y - 17], [cx(b), a.y - 17]], label: "Missing or failing checks", labelAt: [366, a.y - 17] }));
      end("limit", 5, 0, "Fix limit reached", "Maintainer needed", "Escalate remaining actionable findings after two fix passes.");
      branch("review", "limit", "Two fix passes exhausted", "hold");
      wire("review", "limit", (a,b) => ({ out: "top", input: "top",
        points: [[cx(a), a.y - 42], [cx(b), a.y - 42]] }));
      wire("pr-wait", "review", (a, b) => ({ out: "bottom", input: "left",
        points: [[cx(a), a.y + 120], [7, a.y + 120], [7, cy(b)]], label: "Resume after patch applied", labelAt: [560, a.y + 120] }));
    }
  }
  if (source.has("head")) {
    lane("REPOSITORY CI   /   PARALLEL CHECKS", "teal", 2);
    if (!issue && !merge) band.at[0] = 103;
    put("head", 1, .5, 1, "PR event or push");
    put("ci", 2, 0, 2); put("checks", 2, 1, 2); put("results", 4, .5, 2);
    for (const id of ["ci", "checks"]) { fork("head", id); fork(id, "results"); }
    if (issue) wire("create", "head", () => ({ out: "bottom", input: "top", type: "manual" }));
    else wire("results", merge ? "mergeVerify" : "pr-checks", (a, b) => {
      const x = merge ? b.x + b.width + 13 : b.x + 30;
      return { out: "top", input: merge ? "right" : "bottom", type: "manual",
        toOffset: merge ? [0, 24] : [-58, 0],
        points: [[cx(a), a.y - 78], [x, a.y - 78], ...(merge ? [[x, cy(b) + 24]] : [])],
        label: "Current check results", labelAt: [805, a.y - 78] };
    });
  }
  if (source.has("owners")) {
    lane("GITHUB GOVERNANCE   /   APPLICABLE RULES", "purple", 1);
    put("owners", 0, 0, 2); put("rules", 2, 0, 2); put("policy", 4, 0, 2);
  }
  if (source.has("landed")) {
    lane(merge ? "AFTER MERGE   /   SEPARATE EVENTS" : "AFTER A LATER MERGE   /   OUTSIDE THIS RUN", "teal", 1);
    put("landed", 0); put("main-ci", 1); put("release", 2, 0, 2); put("scan-target", 4, 0, 2);
    rail("landed", "release", "bottom", 12);
    rail("landed", "scan-target", "bottom", 23);
  }
  const index = new Map(nodes.map(n => [n.id, n]));
  const edges = connections.map(({ from, to, path, type, caption, detail }) => {
    const a = index.get(from), b = index.get(to);
    const draw = routes.get(from + "/" + to);
    const vertical = a.x === b.x && a.y !== b.y;
    return { from, to, path, type, caption, detail, ...(draw ? draw(a, b) : vertical
      ? { out: "bottom", input: "top" } : {}) };
  });
  const result = { ...guide, width, height: top, bands, nodes, edges, rails: [], branched: true };
  if (issue) {
    const routing = bands[1].top, delivery = bands[2].top;
    result.regions = { all: { title: "Overview", y: 0, height: top }, entry: { title: "Intake", y: 0, height: routing },
      routing: { title: "Routing", y: routing, height: delivery - routing },
      delivery: { title: "Delivery", y: delivery, height: top - delivery } };
    result.fold = { at: routing + 46 + 5 * row, amount: 4 * row };
  }
  return result;
};
