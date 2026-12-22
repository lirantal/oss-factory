// Extend the authored guides without substituting a shorter factory path.
window.makePRLayers = function makePRLayers(data, guide, tracks) {
  const issue = !!guide.regions;
  const merge = guide.orchestrationId === data.prToMerge.id;
  const factory = issue || tracks.includes("factory");
  if (tracks.every(key => key === "factory")) return guide;
  const nodes = factory ? [...guide.nodes] : [];
  const edges = factory ? [...guide.edges] : [];
  const bands = factory ? [...guide.bands] : [];
  const scenes = {};
  let y = factory ? guide.height : 0;

  let track;
  function band(key, text) {
    track = key;
    bands.push({ text, at: [24, y + 27], region: "delivery" });
  }
  function card(id, x, top, type, kicker, fields = {}) {
    nodes.push({ id, x, y: top, type, kicker, width: 246, height: 82, context: true, track,
      ...data.lifecycle.activities[id], ...fields });
  }
  function connect(from, to, caption, options = {}) {
    edges.push({ from, to, caption, type: "next", ...options });
  }
  if (tracks.includes("ci")) {
    if (factory && !issue) y += 24;
    band("ci", "REPOSITORY AUTOMATION");
    card("head", 24, y + 93, "event", "GITHUB EVENT", {
      title: issue ? "Draft opened or updated" : "PR opened or updated", note: "Check the new revision",
      detail: "Opening a PR or pushing a fix can start CI independently of review. A push and a pull request event can both produce runs."
    });
    if (issue) connect("create", "head", "Opening the draft can start CI while implementation continues",
      { out: "left", input: "left", type: "manual", start: [24, 973], points: [[10, 973], [10, y + 134]] });
    card("ci", 427, y + 41, "workflow", "CI JOB");
    card("checks", 427, y + 145, "workflow", "PARALLEL JOBS");
    card("results", 830, y + 93, "decision", "CHECK RESULTS", {
      title: "Checks for this head",
      note: issue ? "Available on the PR" : merge ? "Used by merge verification" : "Required checks for readiness",
      detail: "Match each check to its issuer and revision. A new commit invalidates previous evidence. " +
        (issue ? "Repository checks run alongside factory review. Issue to PR has no general CI gate."
          : merge ? "The merge verifier rechecks current runs, statuses and branch requirements. Missing or failing evidence can block merging."
          : "The supervisor checks applicable required results before reporting readiness. The PR stays open.")
    });
    for (const [id, offset] of [["ci", 82], ["checks", 186]]) {
      connect("head", id, "Run eligible jobs in parallel", { points: [[348, y + 134], [348, y + offset]] });
      connect(id, "results", "Report results for this revision", { points: [[751, y + offset], [751, y + 134]] });
    }
    const jobs = ["head", "ci", "checks", "results"];
    const gate = merge ? "mergeVerify" : "verifyCI";
    const decision = !factory || issue ? [] : merge ? [gate, "merge-ci", "merge-done"] : ["pr-checks", "pr-done"];
    if (decision.length) {
      // Keep the evidence line separate from the push/review loop.
      connect("results", gate, "Read current check results for the reviewed head", {
        out: "top", input: merge ? "right" : "left", type: "choice", toOffset: merge ? [0, 12] : [0, 0],
        points: merge ? [[953, y - 6], [594, y - 6], [594, 313]] : [[953, y - 6], [10, y - 6], [10, 471]],
        label: "Current check results", labelAt: [773, y - 6]
      });
    }
    const start = issue ? ["create"] : [];
    const review = factory ? (!issue && !merge ? ["verifyCI", "review"] : ["review"]) : [];
    scenes.ci = { name: "PR opened · parallel checks", nodes: [...start, ...jobs, ...review, ...decision] };
    scenes.failed = factory && !merge && !issue ? { name: "CI blocked before review", nodes: [...jobs, "verifyCI", "ci-stop"] } : { name: "Missing or failing checks", nodes: [...start, ...jobs, ...review,
      ...(decision.length ? (merge ? [gate, "merge-ci", "merge-wait"] : [gate]) : [])] };
    const first = [...start, ...jobs, ...review];
    scenes.changed = { name: "New head · refresh evidence", restart: first.length,
      nodes: [...first, ...jobs, ...review, ...decision] };
    y += 248;
  }
  if (tracks.includes("governance")) {
    band("governance", "GITHUB GOVERNANCE");
    card("owners", 24, y + 48, "event", "REVIEW");
    card("rules", 427, y + 48, "decision", "POLICY");
    card("policy", 830, y + 48, "decision", "GITHUB");
    connect("owners", "rules", "Owner approval applies only if required", { type: "choice" });
    connect("rules", "policy", "Evaluate applicable review and branch requirements");
    scenes.policy = { name: "Review and branch rules", nodes: ["owners", "rules", "policy"] };
    y += 150;
  }
  if (tracks.includes("post")) {
    band("post", merge ? "AFTER MERGE" : "AFTER A LATER MERGE");
    card("landed", 24, y + 48, "event", "GITHUB EVENT", {
      title: "Merged into main", note: "Actual merge SHA",
      detail: "A main push and a merged PR event have different consumers. Opening a PR or reporting readiness triggers neither."
    });
    card("main-ci", 310, y + 48, "workflow", "PUSH");
    card("release", 596, y + 48, "workflow", "PUSH");
    const scope = data.repositories.securityScanScope;
    card("scan-target", 882, y + 48, "workflow", "PAPERLENS ONLY", {
      title: "Scan merged code", note: "Delivery unverified", scan: true,
      detail: "The separate scan is configured only for " + scope.repository + " merges into " + scope.baseBranch +
        ". Delivery while another orchestration owns the PR is unresolved. Verify the run and its actual merge SHA."
    });
    for (const [id, x, caption] of [["main-ci", 433, "Run CI on push"], ["release", 719, "Evaluate release on push"], ["scan-target", 1005, "Eligible merge event targets separate intake"]]) {
      connect("landed", id, caption, { out: "bottom", input: "bottom", type: id === "scan-target" ? "choice" : "next",
        points: [[147, y + 151], [x, y + 151]] });
      scenes[id] = { name: "After merge · " + nodes.find(n => n.id === id).title, nodes: ["landed", id] };
    }
    y += 173;
  }
  const flow = { ...guide, height: y, nodes, bands, edges, scenes, layered: true,
    initial: factory ? guide.initial : nodes[0].id };
  if (issue) {
    const { all, delivery } = guide.regions;
    flow.regions = { ...guide.regions, all: { ...all, height: y },
      delivery: { ...delivery, width: guide.width, height: y - delivery.y } };
  }
  return flow;
};
