// Compact companion to the factory guides. Hiding a lane never relaxes a gate.
window.makePRLayers = function makePRLayers(data, guide, tracks) {
  const has = key => tracks.includes(key);
  if (tracks.length === 1 && has("factory")) return guide;
  const merge = guide.orchestrationId === data.prToMerge.id;
  const factory = has("factory"), activities = data.lifecycle.activities;
  const nodes = [], edges = [], bands = [];
  const scenes = { none: { name: "Choose a scenario" } };
  const xs = [18, 272, 526, 788, 1030];
  const band = (text, y, x = 18) => bands.push({ text, at: [x, y - 15] });
  function card(id, col, y, type, kicker, fields) {
    nodes.push({ id, x: xs[col], y, type, kicker, width: col === 3 ? 198 : 216, height: 86, ...fields });
  }
  function connect(from, to, caption, options = {}) {
    edges.push({ from, to, caption, type: "next", ...options });
  }
  const activity = (id, col, y, type = "workflow") =>
    card(id, col, y, type, "TARGET", { ...activities[id], target: true });
  const original = id => guide.nodes.find(n => n.id === id);
  const request = original(merge ? "merge-command" : "pr-command");
  const label = original(merge ? "merge-label" : "pr-label");
  const lanes = [];
  let y = 46;
  if (factory) {
    band("OSS FACTORY  /  CONFIGURED", y);
    card("request", 0, y, "event", "REQUEST", {
      title: request.title, note: "Or label · " + label.title, guideNode: request.id,
      detail: "Verify the original requester’s repository write access and PR eligibility. A trusted authorization label starts the orchestration. Scope must pass before review."
    });
    card("assessment", 1, y, "workflow", "FACTORY", {
      title: original("scope").title, note: "Stop or pause on conflict", guideNode: "scope",
      detail: original("scope").detail
    });
    card("revision", 2, y, "workflow", "FACTORY", {
      title: original("review").title, note: "Fix · push · review again", guideNode: "review",
      detail: "Review the exact PR head. A pushed fix requires another review and new checks. If delivery needs a patch, wait for a contributor to apply it.",
      steps: ["Confirm the branch and revision before delivery.", "Discard stale evidence on a new head.", "Run review and repository checks again for the new revision."]
    });
    connect("request", "assessment", "Authorized handoff");
    connect("assessment", "revision", "Scope passed");
    lanes.push(["request", "assessment", "revision"]);
    y += 138;
  }
  if (has("ci")) {
    band("REPOSITORY AUTOMATION  /  DESIRED", y);
    card("head", 0, y, "event", "GITHUB EVENT", {
      title: "PR opened or updated", note: "Check the new revision", target: true,
      detail: "Repository automation can start before any factory command. A push and a pull request event can both produce runs. Compare the commit and issuer before counting a result."
    });
    activity("ci", 1, y);
    activity("checks", 2, y);
    connect("head", "ci", "Start the Node job");
    // The two jobs are siblings, not consecutive steps.
    connect("head", "checks", "Start other eligible jobs in parallel", { out: "bottom", input: "bottom",
      points: [[126, y + 100], [634, y + 100]] });
    lanes.push(["head", "ci", "checks"]);
    y += 138;
  }
  if (has("governance")) {
    band("GITHUB GOVERNANCE  /  DESIRED", y);
    activity("owners", 0, y, "event");
    activity("rules", 1, y, "decision");
    activity("policy", 2, y, "decision");
    connect("owners", "rules", "Consider owner approval only when a rule requires it", { type: "choice" });
    connect("rules", "policy", "Evaluate applicable review and branch requirements");
    lanes.push(["owners", "rules", "policy"]);
    y += 138;
  }
  if (lanes.length) {
    const mid = 46 + (lanes.length - 1) * 69 + (lanes.length === 1 ? 54 : 0);
    const final = merge ? "mergeVerify" : "pr-checks";
    const policy = data.prToMerge.ci;
    band(factory ? "FACTORY DECISION" : "TARGET DECISION", mid, xs[3]);
    card("gate", 3, mid, "decision", factory ? "FACTORY" : "TARGET", {
      title: merge ? "Merge checks" : "Ready checks", note: "Same reviewed head",
      guideNode: factory ? final : undefined, target: !factory,
      detail: !factory ? "Assess current evidence together. Visible layers are a filter, never permission to skip an omitted check."
        : merge ? "The deterministic verifier checks fresh authorization and approval on the exact head, review blockers, checks, branch policy and mergeability."
        : "The supervisor needs a clean review and passing applicable required checks for this SHA. Ready has no final merge operation.",
      steps: factory && merge ? [
        "Require fresh approval from the configured reviewer after authorization. Resolve current blocking threads.",
        "Check emitted runs, commit statuses and required contexts, including the configured issuer. Accepted check conclusions: " + policy.acceptedCheckConclusions.join(", ") + ".",
        "Poll every " + policy.pollSeconds + " seconds for up to " + policy.waitWindowMinutes + " minutes per window. A new head requires fresh review."
      ] : ["Check the current head and relevant review evidence.", "Investigate unavailable, failing or stale results before proceeding."]
    });
    const recipients = lanes.flatMap(row => row[0] === "head" ? row.slice(1) : row.slice(-1));
    recipients.forEach((id, i) => {
      const node = nodes.find(n => n.id === id);
      const offset = (i - (recipients.length - 1) / 2) * 16;
      const bus = 756 + i * 6;
      const lower = id === "ci";
      const points = lower ? [[380, node.y - 7], [bus, node.y - 7]] : [[bus, node.y + 43]];
      points.push([bus, mid + 43 + offset]);
      connect(id, "gate", "Evaluate " + node.title + " for this head", {
        out: lower ? "top" : "right", points, toOffset: [0, offset]
      });
    });
    card("passed", 4, mid - 50, "done", "IF CLEAR", {
      title: merge ? "Merge into main" : "Ready for maintainer",
      note: merge ? "Reviewed SHA required" : "PR stays open",
      detail: merge ? "Confirm the merge in GitHub and use its actual merge commit for follow-up work." : "Report readiness and leave the merge decision to a maintainer. A later merge is a separate action.",
      guideNode: factory ? (merge ? "merge-done" : "pr-done") : undefined
    });
    card("blocked", 4, mid + 58, "hold", "IF BLOCKED", {
      title: "Wait or stop", note: "Recheck changed evidence",
      detail: "Do not report success on missing or failed required checks. Re-evaluate the actual blocker. A changed head needs new review and CI.",
      guideNode: factory && merge ? "merge-wait" : undefined
    });
    connect("gate", "passed", "Evidence is current and sufficient", { points: [[1008, mid + 43], [1008, mid - 7]] });
    connect("gate", "blocked", "Evidence is stale, missing or blocking", { type: "hold", points: [[1008, mid + 43], [1008, mid + 101]] });
    y = Math.max(y, mid + 208);
    const evidence = lanes.flat();
    scenes.success = { name: "Parallel work · checks pass", nodes: [...evidence, "gate", "passed"] };
    scenes.failed = { name: "Missing or failing checks", nodes: [...evidence, "gate", "blocked"] };
    if (has("ci")) {
      const rerun = [...(factory ? ["revision"] : []), "head", "ci", "checks"];
      scenes.changed = { name: "New head · refresh evidence", nodes: [...evidence, "gate", "blocked", ...rerun,
        ...(has("governance") ? ["owners", "rules", "policy"] : []), "gate", "passed"],
        restart: evidence.length + 2 };
    }
  }
  if (has("post")) {
    // A separate event boundary, including when Ready leaves the PR open.
    band(merge ? "AFTER MERGE  /  SEPARATE EVENTS" : "AFTER A LATER MERGE  /  OUTSIDE PR TO READY", y);
    card("landed", 0, y, "event", "GITHUB EVENT", {
      title: "Merged into main", note: "Actual merge SHA",
      detail: "GitHub confirms a merge into main. A main push and a merged PR event have different consumers. Readiness alone triggers neither."
    });
    activity("main-ci", 1, y);
    activity("release", 2, y);
    const scope = data.repositories.securityScanScope;
    card("scan-target", 3, y, "workflow", "PAPERLENS ONLY", {
      title: "Scan merged code", note: "Delivery unverified", width: 458, scan: true,
      detail: "The separate automatic scan is configured only for " + scope.repository + " merges into " + scope.baseBranch + ". Verify the merger and actual merge SHA before scanning. Delivery while another orchestration owns the PR is unresolved. A merge alone does not prove a scan ran."
    });
    for (const [id, x, caption] of [["main-ci", 380, "Run CI on push"], ["release", 634, "Evaluate release on push"], ["scan-target", 1017, "Eligible merge event targets separate intake"]]) {
      connect("landed", id, caption, { out: "bottom", input: "bottom", type: id === "scan-target" ? "choice" : "next",
        points: [[126, y + 108], [x, y + 108]] });
      scenes[id] = { name: "After merge · " + nodes.find(n => n.id === id).title, nodes: ["landed", id] };
    }
    y += 136;
  }
  return { title: guide.title, width: 1264, height: y - 6, nodes, bands, edges, scenes,
    initial: lanes.length ? "gate" : "landed", layered: true,
    description: "Repository target based on Paperlens · illustrative scenarios only." };
};
