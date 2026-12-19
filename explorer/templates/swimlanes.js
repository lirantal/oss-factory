// A single example at a time. Retain the source node for workflow and trigger inspection.
window.makeSwimlanes = function makeSwimlanes(key, graph, requested) {
  const issue = key === "journey", merge = key === "merge";
  const scenarios = issue ? {
    normal: "Reuse a posted design", opened: "New issue · design needed", label: "Intake label",
    feature: "Requirements and design", bug: "Investigate a bug", large: "Break down the issue",
    existing: "PR already exists", fix: "Review requests fixes", security: "Marked security fix",
    blocked: "Implementation blocked", held: "Intake needs review", reopened: "Reopened issue",
    outside: "Out of scope", unclear: "Unclear scope"
  } : {
    normal: merge ? "Green CI · merge into main" : "Clean review", label: "Label request",
    denied: "Authorization denied", outside: "Out of scope", unclear: "Unclear scope",
    fix: "Fix pushed · review again", patch: "Fork patch · await contributor",
    stale: "Head changed", pending: "Checks pending or red",
    ...(merge ? { blocked: "Merge blocked" } : { limit: "Fix limit reached" })
  };
  const scenario = Object.hasOwn(scenarios, requested) ? requested : "normal";
  const is = (...names) => names.includes(scenario);
  const source = new Map(graph.nodes.map(n => [n.id, n]));
  const nodes = [], edges = [], bands = [];
  const stride = 190, row = 166, width = stride * 6 + 10;
  function lane(text, tone = "blue") {
    bands.push({ text, tone, at: [21, bands.length * row + 27] });
  }
  function add(id, column, kicker, title, note, options = {}) {
    const ref = options.ref ?? id, base = source.get(ref);
    const n = { ...base, id, ref, kicker, title: title || base.title, note, ...options,
      layer: undefined, choices: undefined, x: 18 + stride * (column - 1),
      y: 44 + (bands.length - 1) * row, width: stride * (options.span ?? 1) - 26, height: 101 };
    nodes.push(n);
    return n;
  }
  function link(a, b, caption, external = false) {
    const edge = { from: a.id, to: b.id, caption, type: external ? "manual" : b.type === "hold" ? "hold" : "next" };
    if (a.y !== b.y) {
      const down = a.y < b.y;
      edge.out = down ? "bottom" : "top";
      edge.input = down ? "top" : "bottom";
      const y = down ? a.y + a.height + 12 : a.y - 12;
      edge.points = [[a.x + a.width / 2, y], [b.x + b.width / 2, y]];
    }
    edges.push(edge);
  }
  let last, draft, gate, outcome;
  function step(...args) {
    const n = add(...args);
    if (last) link(last, n, n.reason ?? n.note);
    last = n;
    return n;
  }
  function stop(id, col, title, reason) {
    step(id, col, "WAIT / STOP", title, reason, { type: "hold", detail: source.get(id)?.detail ?? reason, span: Math.min(2, 7 - col) });
  }
  function scopeStop(col) {
    if (!is("outside", "unclear")) return false;
    if (is("outside")) stop("scope-stop", col, "Closed as out of scope", "Confirmed conflict with repository purpose");
    else stop("scope-stop", col, "Maintainer needed", "Scope is uncertain");
    return true;
  }
  function implementation() {
    lane("ISSUE   /   INTAKE AND PLANNING", "purple");
    const entry = is("opened", "held", "reopened") ? "opened" : is("label") ? "issue-label" : "command";
    if (is("reopened")) {
      step("reopen-stop", 1, "EVENT", "Issue reopened", "No automatic restart", { span: 2 });
      stop("fresh", 3, "Wait for a new request", "Use /issue-to-pr or apply intake-passed again");
      return;
    }
    step(entry, 1, "START", null, entry === "command" ? "Issue comment" : "GitHub event");
    step("intake", 2, "INTAKE", is("held") ? "Authorize Intake" : "Authorize & scope", "Verify writer access", {
      detail: "Authorize Intake checks the original request. Only the trusted issue-to-pr-authorized label starts the orchestration. Assess Repository Scope runs first."
    });
    if (is("held")) return stop("review-hold", 3, "Intake needs review", "No authorized handoff");
    if (scopeStop(3)) return;
    const plan = is("opened") ? "design" : is("large") ? "breakdown" : is("bug") ? "rca" :
      is("feature") ? "requirements" : is("existing") ? "triage" : "reuse";
    const labels = { design: "Prepare design", breakdown: "Break down ticket", rca: "Find root cause",
      requirements: "Requirements", triage: "Find existing PR", reuse: "Reuse design" };
    step(plan, 3, "AFTER TRIAGE", labels[plan], is("existing") ? "Skip creation" : is("large") ? "Split the work" : "Assess the plan", {
      reason: "Scope passed. Automated Ticket Triage checks existing work and unresolved questions."
    });
    if (is("large")) return step("breakdown-handoff", 4, "END", null, "Parent work ends here", { span: 2 });
    if (is("feature", "bug")) step("design", 4, "WORKFLOW", "Prepare design", "Fill remaining gaps");
    const offset = is("feature", "bug") ? 1 : 0;
    lane("PULL REQUEST   /   IMPLEMENTATION AND REVIEW");
    if (!is("existing")) {
      draft = step("create", 3 + offset, "SUPERVISOR CALLS", null, "Open linked draft", {
        reason: "The supervisor passes the actionable design link to Create PR from Design.",
        detail: "The worker prepares the branch and draft. Opening the draft can start repository CI. The separate review-on-open route excludes drafts."
      });
      if (is("blocked")) return stop("validation", 4, "Validation failed", "Report the blocker before finalizing the PR");
      if (!offset) step("implement", 4, "SAME WORKER", "Implement", "Test & mark ready", {
        type: "workflow", ref: "create", detail: "Implement and validate the design, finalize the PR description, remove draft status and update the issue."
      });
    }
    step("review", is("existing") ? 4 : 5, "FACTORY", null, "Exact PR head", {
      reason: is("existing") ? "Use the existing PR instead of opening a second one." :
        "After the worker validates and finalizes the PR, the supervisor calls Code Review."
    });
    if (is("security")) step("verify", 6, "PAPERLENS", null, "Verify the finding");
    if (is("fix")) step("fix", 6, "FINDINGS", "Fix & re-review", "Review the new SHA", {
      detail: "Fix Review Comments addresses actionable findings. A pushed fix requires Code Review on the new head."
    });
    if (is("fix", "security")) lane("PULL REQUEST   /   OUTCOME");
    outcome = step("done", 6, "END", null, "PR stays open", {
      reason: is("security") ? "Verification passed for the marked finding on this head." : "Review blockers are resolved. Record the linked PR and outcome."
    });
  }
  function pullRequest() {
    const prefix = merge ? "merge" : "pr";
    lane("PULL REQUEST   /   " + (merge ? "MERGE INTO MAIN" : "PREPARE FOR MAINTAINER"));
    step(prefix + (is("label") ? "-label" : "-command"), 1, "START", null, is("label") ? "Public label" : "Exact PR comment");
    step(prefix + "Auth", 2, "INTAKE", "Authorize", "Verify writer access");
    if (is("denied")) return stop(prefix + "-denied", 3, "Request denied", "No review or fixes");
    step("scope", 3, "INTERNAL LABEL", "Assess scope", "Check repository fit", {
      reason: "Only the trusted " + source.get(prefix + "-handoff").title + " label starts this orchestration."
    });
    if (scopeStop(4)) return;
    step("review", 4, "WORKFLOW", null, "Review exact head");
    if (is("fix", "patch", "limit") || (!merge && is("stale"))) {
      step("fix", 5, "FINDINGS", "Fix comments", "Scoped fixes only");
      if (!merge && is("stale")) return stop("pr-stale", 6, "Delivery stopped", "Head no longer verified");
      if (is("patch")) {
        step(prefix + "-patch", 6, "WAIT", "Patch posted", "Await a new head", {
          reason: "Head verified but push unavailable. Post suggestions or a patch on the original PR."
        });
        return;
      }
      step("push", 6, "DELIVERY", "Push fix", "Verified branch", { type: "handoff", ref: merge ? "fix" : "pr-push",
        detail: "Verify the current head, source branch and push access. Forks also need the maintainer-edit grant." });
      lane("NEW PR HEAD   /   FRESH REVIEW AND CHECKS");
      step("again", 4, "NEW REVISION", "Review again", "Discard old evidence", { ref: "review" });
      if (is("limit")) return stop("limit", 5, "Maintainer needed", "Blockers remain after two fix passes");
    }
    gate = step(merge ? "mergeVerify" : "pr-checks", 5, "DECISION", merge ? "Verify merge" : "Ready?",
      merge ? "Approval · CI · rules" : "Review + required CI", {
        reason: "The latest review has no actionable findings. Check evidence for the reviewed SHA."
      });
    if (merge && is("stale")) {
      step("merge-stale", 6, "STALE", "Head changed", "Stop the merge");
      lane("NEW PR HEAD   /   RECHECK");
      step("again", 4, "NEW REVISION", "Review again", "New approval needed", { ref: "review" });
      gate = step("retry", 5, "DECISION", "Verify again", "Check the new SHA", { ref: "mergeVerify" });
    }
    if (is("pending")) return stop(merge ? "merge-wait" : "pending", 6, "Wait for checks",
      merge ? "Recheck within limits" : "Report missing evidence");
    if (is("blocked")) return stop("merge-blocked", 6, "Merge blocked", "Policy or review block");
    outcome = step(prefix + "-done", 6, "END", merge ? "Merged" : "Ready", merge ? "Record merge SHA" : "PR stays open");
  }
  if (issue) implementation(); else pullRequest();
  const available = ["factory"];
  if (draft || gate) available.push("ci");
  if (draft || gate || outcome) available.push("governance");
  if (outcome) available.push("post");
  if (source.has("head") && available.includes("ci")) {
    lane("REPOSITORY CI   /   IN PARALLEL", "teal");
    const event = add("head", issue ? 3 : 1, "GITHUB EVENT", issue ? "Draft opened" : "PR opened or updated",
      issue ? "Or push to branch" : "Can precede the request", { span: issue ? 1 : 2 });
    const jobs = add("ci", issue ? 4 : 3, "PARALLEL JOBS", "CI jobs", "Lint · build · tests", { span: issue ? 1 : 2 });
    const results = add("results", 5, "EVIDENCE", "Check results", issue ? "On the PR" : "Current head SHA");
    if (draft) link(draft, event, "Opening the draft can start repository jobs before implementation finishes.", true);
    link(event, jobs, "Eligible repository workflows start independently of factory review.", true);
    link(jobs, results, "Report results for the tested revision.", true);
    if (gate) link(results, gate, "Read check evidence for the reviewed head.", true);
  }
  if (source.has("owners") && available.includes("governance")) {
    lane("GITHUB GOVERNANCE   /   APPLICABLE RULES", "purple");
    last = null;
    for (const [id, col] of [["owners", 1], ["rules", 3], ["policy", 5]]) {
      step(id, col, "GITHUB", null, source.get(id).note, { span: 2 });
    }
  }
  if (source.has("landed") && available.includes("post")) {
    lane(merge ? "AFTER MERGE   /   SEPARATE EVENTS" : "AFTER A LATER MERGE   /   OUTSIDE THIS RUN", "teal");
    const landed = add("landed", 1, "GITHUB EVENT", null, "Actual merge SHA");
    for (const [id, column, span] of [["main-ci", 2, 1], ["release", 3, 2], ["scan-target", 5, 2]]) {
      const n = add(id, column, source.get(id).kicker, null, source.get(id).note, { span });
      link(landed, n, id === "scan-target" ? "Eligible Paperlens merge event" : "Push to main", true);
      Object.assign(edges.at(-1), { out: "bottom", input: "bottom",
        points: [[landed.x + 82, landed.y + 114], [n.x + n.width / 2, landed.y + 114]] });
    }
  }
  return { title: graph.title, description: graph.description, width, height: row * bands.length + 6,
    nodes, edges, bands, available, initial: nodes[0].id, scenario, scenarios, swim: true, layered: graph.layered };
};
