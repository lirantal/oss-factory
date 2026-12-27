// Project the complete guide onto lanes. Keep every trigger, inspector and trace ID.
window.makeFullLanes = function makeFullLanes(key, guide) {
  if (guide.routeDetail) return guide;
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
  const splitIntake = source.has("collect-intake-security");
  const issueProgress = issue && source.has("issue-progress");
  function intakeCards(line, start) {
    put("collect-intake-security", start, line);
    put("assess-intake-security", start + 1, line);
    put("validate-intake-security", start + 2, line);
    put("intake-security-hold", start + 3, line);
  }
  // Leave a separate channel for cross-row routes beside centered conditions.
  const gap = 42, pitch = 176 + gap, width = 6 * pitch + 10;
  const height = 98, rowGap = 64, row = height + rowGap;
  let top = 0, band;
  function lane(text, tone, rows, region = "delivery", inset = 0) {
    band = { text, tone, region, at: [21, top + 28], top, inset, height: 46 + row * rows + inset };
    bands.push(band);
    top += band.height + 8;
  }
  function put(id, col, line = 0, span = 1, note, kicker) {
    const n = source.get(id);
    if (!n) throw new Error("Missing guide node " + id);
    const card = { ...n, region: band.region, lane: band.text, x: 26 + col * pitch,
      y: band.top + 48 + band.inset + line * row, width: span * pitch - gap, height,
      note: note ?? n.note, kicker: kicker ?? n.kicker };
    nodes.push(card);
    return card;
  }
  // Routing functions run once both endpoints have their final coordinates.
  const cx = n => n.x + n.width / 2, cy = n => n.y + n.height / 2;
  const below = n => n.y + height + rowGap / 2;
  function wire(from, to, draw) { routes.set(from + "/" + to, draw); }
  function cross(from, to, label) {
    wire(from, to, (a, b) => {
      const y = below(a) + row;
      return { out: "bottom", input: "left", toOffset: [0, -24],
        points: [[cx(a), y], [12, y], [12, cy(b) - 24]],
        label, labelAt: [(cx(a) + cx(b)) / 2, y] };
    });
  }
  function rail(from, to, side, delta, label, offset = 0, startOffset = 0) {
    wire(from, to, (a, b) => {
      const y = side === "top" ? Math.min(a.y, b.y) - delta : Math.max(a.y, b.y) + height + delta;
      return { out: side, input: side, toOffset: [offset, 0],
        start: [cx(a) + startOffset, a.y + (side === "top" ? 0 : height)],
        points: [[cx(a) + startOffset, y], [cx(b) + offset, y]],
        label, labelAt: [(cx(a) + cx(b) + offset) / 2, y] };
    });
  }
  function fork(from, to) {
    wire(from, to, window.laneFork);
  }
  function outside(from, to, label, track = 0) {
    wire(from, to, (a, b) => {
      const y = b.y - 57 - track * 16, x = width - 9 - track * 10;
      const end = to === "create" ? [[cx(b) + track * 26, y]] : [[10, y], [10, cy(b)]];
      return { input: to === "create" ? "top" : "left", toOffset: [track * 26, 0],
        points: [[x, cy(a)], [x, y], ...end],
        label, labelAt: [width - 255, y] };
    });
  }
  if (issue) {
    lane("ISSUE   /   REQUEST AND AUTHORIZATION", "purple", issueProgress ? 6 : splitIntake ? 5 : 3, "entry");
    put("opened", 0); put("command", 0, 1); put("issue-label", 0, 2);
    put("intake", 1, 1); put("pass", 2, 1, 1, "Trusted label"); put("orchestrate", 3, 1);
    if (splitIntake) intakeCards(3, 1);
    const scopeLine = issueProgress ? 5 : splitIntake ? 4 : 1;
    if (issueProgress) {
      put("issue-progress", 2, 4);
      put("bounded-triage", 4, 4);
    }
    put("scope", 4, scopeLine, 1, "Check repository fit");
    put("triage", 5, scopeLine, 1, "Find existing work");
    put("reopen-stop", 1, 0); put("review-hold", 1, 2, 1, "Seek clarification");
    put("scope-stop", splitIntake ? 3 : 4, splitIntake ? scopeLine : 2);
    put("advisory-stop", 2, 0);
    wire("intake", "advisory-stop", (a, b) => {
      const x = a.x + a.width - 20, y = b.y + b.height + 25;
      return { start: [x, a.y], input: "bottom", points: [[x, y], [cx(b), y]] };
    });
    fork("opened", "intake"); fork("issue-label", "intake");
    outside("triage", "decide", "Triage complete");
    lane("ISSUE   /   ANALYSIS AND ROUTING", "purple", 6, "routing");
    put("decide", 0, 0, 1, "Select a route");
    put("bug", 0, 1, 1, "Check unchanged HEAD");
    wire("decide", "bug", () => ({ out: "bottom", input: "top" }));
    wire("bug", "rca", () => ({}));
    put("resolved", 0, 2, 1, "no-action-needed");
    wire("bug", "resolved", () => ({ out: "bottom", input: "top" }));
    wire("rca", "resolved", (a,b) => ({ out: "bottom", input: "right",
      points: [[cx(a), below(a)], [b.x + b.width + 6, below(a)], [b.x + b.width + 6, cy(b)]] }));
    for (const [i, id] of ["design", "reuse", "wait"].entries()) {
      wire("bug", id, (a, b) => {
        const x = a.x + a.width + 20 + (2-i) * 12;
        return { out: "right", input: "left", start: [a.x+a.width, cy(a)+14+i*12], toOffset: [0, 22],
          points: [[x, cy(a)+14+i*12], [x, cy(b) + 22]] };
      });
    }
    // Reserve a separate bend for each handoff, including arrows that
    // return to an earlier workflow when an intermediate card grows.
    let handoffTrack = 0;
    const arrivals = new Map();
    function routingCard(id, line) {
      const card = put(id, 1, line, 2);
      card.x += 40;
      card.width -= 80;
    }
    const choices = ["requirements", "rca", "breakdown", "design", "reuse"];
    function decisionBranch(id, i) {
      wire("decide", id, (a, b) => {
        const x = b.x - 18 - (i - 1) * 12, y = cy(a) + i * 8;
        return { start: [a.x + a.width, y], points: [[x, y], [x, cy(b)]] };
      });
    }
    choices.forEach((id, i) => {
      routingCard(id, i);
      const handoff = put(id + "-handoff", 3, i, 3);
      handoff.width -= 30;
      if (i && id !== "rca") decisionBranch(id, i);
      // The sectioned diagram exposes these alternatives as inspector actions.
      // Show the same handoffs on the canvas when the full graph is open.
      const returns = source.get(id + "-handoff").choices.filter(next => next !== "create");
      for (const [choice, next] of returns.entries()) {
        branch(id + "-handoff", next, "Continue to " + source.get(next).title);
        const x = handoff.x - 13 - 10 * handoffTrack++;
        const dy = arrivals.get(next) ?? -35;
        arrivals.set(next, dy + 18);
        wire(id + "-handoff", next, (a, b) => {
          const y = cy(a) + (choice + 1) * 18;
          return { out: "left", input: "right", start: [a.x, y], toOffset: [0, dy],
            points: [[x, y], [x, cy(b) + dy]] };
        });
      }
    });
    put("analysis-summary", 1, 0, 3);
    branch("analysis-summary", "create", "Proceed with an actionable plan");
    outside("analysis-summary", "create", "Actionable design");
    routingCard("wait", 5);
    {
      const id = "existing-pr";
      source.set(id, { id, type: "handoff", title: "Use existing PR", note: "Skip duplicate implementation",
        detail: "When triage finds the issue already implemented, review the linked PR if appropriate or stop." });
      put(id, 3, 5, 3).width -= 30;
      branch("decide", id, "A PR already implements the issue");
      wire("decide", id, (a, b) => ({ out: "bottom", input: "bottom",
        start: [a.x + 12, a.y + a.height], points: [[a.x + 12, below(a)], [12, below(a)], [12, below(b)], [cx(b), below(b)]] }));
      for (const review of ["review", "review-summary"]) {
        branch(id, review, "Review the implementation already linked to the issue");
        wire(id, review, (a, b) => ({ out: "bottom", input: "top",
          start: [a.x + 72, a.y + height], points: [[a.x + 72, b.y - 42], [cx(b), b.y - 42]] }));
      }
    }
    decisionBranch("wait", 5);
    for (const [i, id] of ["rca", "design", "reuse"].entries()) {
      outside(id + "-handoff", "create", id === "reuse" ? "Actionable design" : undefined, i);
    }
    lane("PULL REQUEST   /   DELIVERY", "blue", 2, "delivery", 36);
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
    rail("verify", "fix", "bottom", rowGap / 2, "Actionable blocker");
    wire("fix", "review", (a, b) => ({ out: "left", input: "left", toOffset: [0, 27],
      points: [[a.x - gap / 2, cy(a)], [a.x - gap / 2, cy(b) + 27]] }));
    for (const id of ["review", "review-summary"]) {
      wire(id, "verify", (a, b) => ({ input: "top", toOffset: [-76, 0], start: [a.x + a.width, cy(a) + 23],
        points: [[cx(b) - 76, cy(a) + 23]] }));
      wire(id, "done", (a, b) => ({ label: "Clear review", labelAt: [(cx(a) + cx(b)) / 2, cy(a)] }));
    }
    wire("verify", "done", (a, b) => ({ out: "top", input: "bottom", toOffset: [0, 0],
      start: [cx(a) + 90, a.y], points: [[cx(a) + 90, a.y - rowGap / 2], [cx(b), a.y - rowGap / 2]] }));
  } else if (source.has("scope")) {
    const p = merge ? "merge" : "pr";
    lane("PULL REQUEST   /   REQUEST AND AUTHORIZATION", "blue", splitIntake ? 3 : 2);
    put(p + "-command", 0, 0, 1, "Exact comment"); put(p + "-label", 0, 1, 1, "Public label");
    put(p + "Auth", 1, 0, 1, "Verify writer access"); put(p + "-denied", 1, 1, 1, "Ineligible request");
    put(p + "-handoff", 2, 0, 1, "Trusted label"); put(merge ? "merge-orchestration" : "pr-ready", 3);
    if (splitIntake) intakeCards(1, 2);
    put("scope", 4, splitIntake ? 2 : 0, 1, "Check repository fit");
    put("scope-stop", 5, splitIntake ? 2 : 0);
    fork(p + "-label", p + "Auth");
    cross("scope", "verifyCI", "In scope");
    lane("PULL REQUEST   /   CI BEFORE REVIEW", "teal", 1);
    put("verifyCI", 0, 0, 1, "Approve and check");
    wire("verifyCI", "review", a => ({ out:"bottom", input:"top", start:[cx(a)-38,a.y+height], toOffset:[-38,0] }));
    put("repair", 1, 0, 1, "Reproduce failure");
    put("ci-stop", 4, 0, 2, "Manual approval or missing evidence");
    wire("verifyCI", "ci-stop", (a,b) => ({ out:"bottom", input:"bottom", start:[cx(a)+60,a.y+height], points:[[cx(a)+60,below(a)],[cx(b),below(a)]],label:"Manual or blocked",labelAt:[cx(b)-140,below(a)] }));
    wire("repair", "pr-branch", (a,b) => ({ input: "top", points: [[cx(b),cy(a)]] }));
    wire("pr-push", "verifyCI", (a,b) => ({ out: "top", input: "top", toOffset: [50,0],
      points: [[cx(a),b.y-14],[cx(b)+50,b.y-14]] }));
    lane("PULL REQUEST   /   REVIEW AND FIXES", "blue", 2, "delivery", 56);
    put("review", 0, 0, 1, "Review exact head");
    put("fix", 1, 0, 1, "Scoped fixes"); put("pr-branch", 2, 0, 1, "Verify source branch");
    put("pr-push", 3, 0, 1, "New head"); put("deliver", 3, 1, 1, "Fork permission denied"); put("pr-patch", 4, 1, 1, "No push access");
    put("pr-wait", 5, 1, 1); put("pr-stale", 2, 1, 1, "Head unverified");
    if (source.has("merge-reassess")) {
      put("merge-reassess", 4, 0);
      wire("merge-reassess", "collect-intake-security", (a, b) => {
        const x = width - 9, y = b.y + height + 14;
        return { out: "top", input: "bottom", toOffset: [-35, 0],
          points: [[cx(a), a.y - 24], [x, a.y - 24], [x, y], [cx(b) - 35, y]],
          labelAt: [width - 240, a.y - 24] };
      });
      wire("validate-intake-security", "verifyCI", (a, b) => {
        const x = 11, y = a.y + height + 34, start = cx(a) - 42;
        return { out: "bottom", input: "left", start: [start, a.y + height], toOffset: [0, -28],
          points: [[start, y], [x, y], [x, cy(b) - 28]], labelAt: [526, y] };
      });
      wire("validate-intake-security", "mergeVerify", (a, b) => {
        const x = width - 24, start = cx(a) + 48, y = a.y + height + 53;
        return { out: "bottom", input: "top", start: [start, a.y + height], toOffset: [35, 0],
          points: [[start, y], [x, y], [x, b.y - 26], [cx(b) + 35, b.y - 26]],
          labelAt: [width - 240, y] };
      });
    }
    fork("pr-branch", "deliver");
    wire("pr-branch", "pr-patch", (a,b) => ({ out: "bottom", input: "top", start: [cx(a)+75,a.y+height], points: [[cx(a)+75,below(a)-15],[cx(b),below(a)-15]] }));
    wire("deliver", "pr-push", (a) => ({ start: [cx(a)+55,a.y], out: "top", input: "bottom", toOffset: [55,0] }));
    wire("deliver", "pr-stale", () => ({ out:"left", input:"right" }));
    end("limit", 5, 0, "Fix limit reached", "Maintainer needed", "Escalate remaining actionable findings after five fix passes.");
    branch("review", "limit", "Five fix passes exhausted", "hold");
    wire("review", "limit", (a,b) => ({ out: "top", input: "top",
      points: [[cx(a), a.y - 52], [cx(b), a.y - 52]] }));
    if (merge) {
      lane("PULL REQUEST   /   VERIFY AND MERGE", "blue", 2);
      cross("review", "mergeVerify", "Fresh approval");
      wire("fix", "mergeVerify", (a, b) => {
        const x = cx(a) - 73, y = b.y - 16;
        return { out: "bottom", input: "top", start: [x, a.y + a.height], toOffset: [-46, 0],
          points: [[x, y], [cx(b) - 46, y]], labelAt: [(x + cx(b) - 46) / 2, y] };
      });
      put("mergeVerify", 2, 0, 1, "Recheck approval"); put("merge-ci", 3, 0, 1, "Checks and policy");
      put("merge-done", 4, 0, 2); put("merge-stale", 2, 1); put("merge-wait", 3, 1, 1, "Recheck within limits");
      put("merge-blocked", 4, 1, 2);
      wire("merge-wait", "mergeVerify", (a, b) => ({ out: "top", input: "bottom", start: [a.x + 30, a.y],
        toOffset: [62, 0], points: [[a.x + 30, a.y - rowGap / 2], [cx(b) + 62, a.y - rowGap / 2]] }));
      wire("merge-ci", "merge-blocked", (a, b) => ({ out: "bottom", input: "top", start: [cx(a) + 55, a.y + height],
        points: [[cx(a) + 55, b.y - rowGap / 2], [cx(b), b.y - rowGap / 2]] }));
    } else {
      source.set("pr-checks", { ...source.get("pr-checks"), title: "Required checks?" });
      put("pr-checks", 0, 1, 1, "Latest reviewed SHA"); put("pr-done", 1, 1, 1, "PR stays open");
      end("pending", 4, 0, "Checks pending", "Wait or report", "A pending, failing or missing required check prevents readiness. Report the head and blocker.");
      branch("pr-checks", "pending", "Checks have not passed on the current head", "hold");
      wire("pr-checks", "pending", (a, b) => {
        // Cross above the Unverified caption, between the two rows of cards.
        const y = a.y - 3 * rowGap / 4, x = cx(a) + 56;
        return { out: "top", input: "bottom", start: [x, a.y],
          points: [[x, y], [cx(b), y]], label: "Missing or failing checks", labelAt: [x + pitch, y] };
      });
    }
  }
  if (source.has("head")) {
    lane("REPOSITORY CI   /   PARALLEL CHECKS", "teal", 2, "delivery", issue ? 0 : 16);
    if (!issue) band.at[0] = 103;
    put("head", 1, .5, 1, "PR event or push");
    put("ci", 2, 0, 2); put("checks", 2, 1, 2); put("results", 4, .5, 2);
    for (const id of ["ci", "checks"]) { fork("head", id); fork(id, "results"); }
    if (issue) wire("create", "head", () => ({ out: "bottom", input: "top", type: "manual" }));
    else wire("results", "verifyCI", (a, b) => {
      const x = 7;
      const y = a.y - row / 2 - 18;
      return { out: "top", input: "left", type: "manual",
        toOffset: [0, 25],
        points: [[cx(a), y], [x, y], [x,cy(b)+25]],
        label: "Current check results", labelAt: [805, y] };
    });
  }
  if (source.has("owners")) {
    lane("GITHUB GOVERNANCE   /   APPLICABLE RULES", "purple", 1);
    put("owners", 0, 0, 2); put("rules", 2, 0, 2); put("policy", 4, 0, 2);
  }
  if (source.has("landed")) {
    lane(merge ? "AFTER MERGE   /   SEPARATE EVENTS" : "AFTER A LATER MERGE   /   OUTSIDE THIS RUN", "teal", 1);
    put("landed", 0); put("main-ci", 1); put("release", 2, 0, 2); put("scan-target", 4, 0, 2);
    rail("landed", "release", "bottom", 20);
    rail("landed", "scan-target", "bottom", 40, undefined, 0, -28);
  }
  if (splitIntake) {
    const enter = issue ? "orchestrate" : merge ? "merge-orchestration" : "pr-ready";
    const drop = (a, b) => {
      const y = b.y - rowGap / 2;
      return { out: "bottom", input: "top", points: [[cx(a), y], [cx(b), y]] };
    };
    wire(enter, "collect-intake-security", drop);
    wire("validate-intake-security", issueProgress ? "issue-progress" : "scope", drop);
    if (issueProgress) {
      // The guided map has exact destinations. The lane view joins verified
      // results at the routing decision so its four parallel exits stay readable.
      const exits = new Set(["bug", "design", "requirements", "breakdown"]);
      for (let i = connections.length - 1; i >= 0; i--) {
        const edge = connections[i];
        if (["issue-progress", "bounded-triage"].includes(edge.from) && exits.has(edge.to))
          connections.splice(i, 1);
      }
      branch("issue-progress", "decide", "Reuse verified triage");
      branch("bounded-triage", "decide", "Verified triage");
      const down = (inset, gap) => (a, b) => {
        const x = cx(a) + inset, end = cx(b) + inset, y = b.y - gap;
        return { out: "bottom", input: "top", start: [x, a.y + a.height],
          toOffset: [inset, 0], points: [[x, y], [end, y]] };
      };
      wire("issue-progress", "scope", down(-24, 36));
      wire("issue-progress", "triage", down(0, 22));
      wire("bounded-triage", "triage", down(24, 48));
      wire("scope", "bounded-triage", () => ({ out: "top", input: "bottom", toOffset: [0, 0] }));
      wire("issue-progress", "decide", (a, b) => {
        const x = cx(a) + 35, y = a.y + a.height + 18, end = cy(b) - 18;
        return { out: "bottom", input: "left", start: [x, a.y + a.height], toOffset: [0, -18],
          points: [[x, y], [12, y], [12, end]] };
      });
      wire("bounded-triage", "decide", (a, b) => {
        const x = width - 12, y = b.y - 23, end = cx(b) + 34;
        return { out: "right", input: "top", toOffset: [34, 0],
          points: [[x, cy(a)], [x, y], [end, y]] };
      });
    }

    if (issue) wire("scope", "scope-stop", () => ({ out: "left", input: "right" }));
    else wire("scope", "verifyCI", drop);
  }
  const index = new Map(nodes.map(n => [n.id, n]));
  const edges = connections.map(({ from, to, path, type, caption, detail }) => {
    const a = index.get(from), b = index.get(to);
    const draw = routes.get(from + "/" + to);
    const vertical = a.x === b.x && a.y !== b.y;
    const ports = a.y < b.y ? { out: "bottom", input: "top" } : { out: "top", input: "bottom" };
    return { from, to, path, type, caption, detail, ...(draw ? draw(a, b) : vertical ? ports : {}) };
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
