// Execution kinds and role names come from the public snapshot. Descriptions
// here explain the public effects of each workflow (docs/WORKFLOWS.md).
window.factoryComponents = (() => {
  const contracts = {
    "advisory-bind": ["Owner command and labeled issue", "Verify repository ID and re-read the command and advisory."],
    "advisory-scope": ["Policy excerpts and current repository revision", "Require both policy citations to exclude a report."],
    "advisory-scope-comment": ["Confirmed scope exclusion", "Explain the scope decision privately."],
    "advisory-verification": ["Bound advisory and disposition", "Prepare a private brief or validate the linked change."],
    "advisory-remediation": ["Private maintenance brief", "Plan the correction, run regression tests and open a public PR."],
    "advisory-invalid-comment": ["Disproved report", "Explain the negative result privately."],
    "advisory-close": ["Verified explanation and owner authorization", "Close the advisory."],
    "advisory-metadata": ["Reviewed metadata", "Reconcile package, versions, CWE and CVSS."],
    "advisory-accept": ["Reviewed report", "Confirm draft state."],
    "advisory-request-cve": ["Accepted draft", "Check assignment or request a CVE."],
    "advisory-public-fix": ["Ready implementation PR", "Check the issue link and changed files. Pin the head SHA."],
    "advisory-wake": ["Tracked issues with wait labels", "Every 15 minutes, remove the wait label when its prerequisite is met."],
    "advisory-merge": ["Pinned SHA and current checks", "Respect branch rules and merge the clean revision or queue it."],
    "advisory-release": ["Merge commit and release tag", "Verify the stable release contains the merge."],
    "advisory-fixed-version": ["Affected package and verified release", "Record its patched version."],
    "advisory-publish": ["CVE and verified release", "Publish the advisory."],
    "advisory-thank": ["Published advisory and merged PR", "Thank the reporter with the PR link."],
    "check-issue-progress": ["Current clear intake receipt and versioned execution history", "Resume with verified scope or triage, or run the first missing step"],
    "assess-preclassified-issue": ["Bounded current issue and duplicate evidence", "Verified next step or full triage"],
    "github-issue-intake": ["Event sender, request and issue history", "Skip security-advisory-tracking issues. Check writer access. Apply a trusted label only on a verified Issue to PR request."],
    "authorize-pr-to-ready": ["PR, event sender and target access", "Apply the Ready handoff label if eligible. This grants no merge authority."],
    "authorize-pr-to-merge": ["PR, sender, target access and base branch", "Apply the Merge handoff label only for an eligible request on the configured target branch."],
    "collect-intake-security": ["Authorized trigger and current GitHub submission", "Saves bounded evidence in this orchestration and returns ready or maintainer review."],
    "assess-intake-security": ["Instance-bound evidence packet", "A credential-free agent returns a categorical verdict. A script seals it to the packet."],
    "validate-intake-security": ["Sealed verdict and fresh GitHub evidence", "Only an unchanged case can receive a single-use clear receipt. Findings or missing evidence pause for review."],
    "collect-advisory-intake-security": ["Owner command, private advisory report and any linked correction PR", "Saves a bounded private packet for the current intake instance and returns ready or maintainer review."],
    "assess-advisory-intake-security": ["Current instance’s private case reader", "Screens the report and any correction diff, then seals a categorical verdict."],
    "validate-advisory-intake-security": ["Sealed verdict and freshly collected advisory evidence", "Rechecks the exact case and binds a clear initial result to the report that design receives."],
    "assess-repository-scope": ["Verified request, proposal and repository guidance", "A script checks the verdict and evidence separately from the wording. Only a verified conflict permits closure. Unsafe prose is replaced with a fixed explanation."],
    "automated-ticket-triage": ["Issue, related work and posted evidence", "Record the classification and recommend the next step. The supervisor controls routing."],
    "generate-requirements": ["Issue and repository context", "Post acceptance criteria or request missing information."],
    "bug-verification": ["Open issue, reported versions and default branch HEAD", "Validate reproduction or a source trace at the same SHA. Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels."],
    "auto-root-cause-analysis": ["Bug report and repository checkout", "Post findings or request missing information. Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels."],
    "break-down-ticket": ["Parent issue and repository context", "Create linked issues or request clarification. Each child needs its own route."],
    "generate-technical-design-proposal": ["Scoped proposal and requirements", "Post a testable design or request missing details."],
    "create-pr-from-design": ["Actionable design and target repository", "Create a branch and draft PR, implement and test changes, then finalize the PR and update the issue."],
    "code-review": ["Current PR head, diff and existing feedback", "Publish findings or approval for the reviewed commit. Approval alone cannot merge."],
    "verify-ci": ["Authorized PR, verified scope and exact head", "Approve eligible PR runs and report green, failed, pending or blocked CI."],
    "fix-ci-failures": ["Failed jobs and steps for the current head", "Prepare a minimal local fix and use verified branch delivery."],
    "deliver-fork-fix": ["Direct fixer run and unchanged editable fork", "One verified fast-forward or a stop with the existing patch."],
    "fix-review-comments": ["Current findings, verified source branch and head SHA", "Prepare fixes. A script checks delivery authority before pushing or offering a patch. Missing evidence stops delivery."],
    "verify-and-merge-pr-to-main": ["Authorization, approval, threads, checks and branch policy", "Ask GitHub to merge the exact approved SHA into the verified target branch. Record the confirmed merge SHA."],
    "snyk-evo-verify-security-fix": ["Linked finding and remediation PR head", "Verify the target and record the result on the issue and PR."],
    "snyk-evo-scan-merged-code": ["Confirmed Paperlens merge SHA", "Scan the verified revision and create or update issue evidence."]
  };
  function kind(n) {
    const id = n.ref ?? n.id;
    if (n.workflow && !n.triggerEntry) {
      const actions = n.workflow.steps.map(s => s.action);
      const agent = actions.some(a => a === "agent" || a === "agent-session");
      return agent ? actions.includes("script") ? "mixed" : "agent" : "script";
    }
    if (["pass","pr-handoff","merge-handoff"].includes(id)) return "label";
    if (["pr-wait","limit","review-hold"].includes(id)) return "human";
    if (["results","pr-patch","pr-push","existing-pr"].includes(id)) return "artifact";
    if (["ci","checks","main-ci","release"].includes(id)) return "ci";
    if (["validation","security-block","merge-blocked","pr-denied","merge-denied","pr-stale","reopen-stop"].includes(id)) return "stop";
    if (n.type === "manual" || n.triggerEntry || ["issue-label","pr-label","merge-label","opened"].includes(id)) return "trigger";
    return n.type;
  }
  const labels = { agent: "AI workflow", mixed: "AI + script", script: "Script", trigger: "Trigger",
    label: "Trusted label", event: "GitHub event", decision: "Decision", orchestration: "Supervisor",
    artifact: "Evidence", ci: "Repository CI", human: "Human action", hold: "Wait / stop",
    stop: "Stopped", handoff: "Handoff", done: "Outcome", workflow: "Workflow" };
  const conditions = {
    "review/fix": "Findings", "review/mergeVerify": "Approved", "review/pr-checks": "Clear",
    "review/verify": "Security fix", "review/done": "Clear review", "review/limit": "Limit reached",
    "mergeVerify/merge-stale": "New SHA", "merge-ci/merge-blocked": "Blocked",
    "merge-ci/merge-wait": "Pending", "merge-ci/merge-done": "Passed",
    "pr-checks/pr-done": "Passed", "pr-checks/pending": "Checks missing",
    "pr-branch/deliver": "Permission denied", "deliver/pr-push": "Verified", "deliver/pr-stale": "Blocked",
    "pr-branch/pr-patch": "No push access", "pr-branch/pr-push": "Can push", "pr-branch/pr-stale": "Unverified",
    "intake/reopen-stop": "Reopened", "intake/review-hold": "Needs review", "intake/pass": "Authorized",
    "prAuth/pr-denied": "Denied", "mergeAuth/merge-denied": "Denied",
    "scope/scope-stop": "No pass", "scope/review": "In scope", "scope/triage": "In scope",
    "decide/requirements": "Unclear goals", "decide/bug": "Bug or regression", "bug/rca": "Cause unknown",
    "decide/breakdown": "Too large", "decide/design": "Need design", "decide/reuse": "Plan exists",
    "decide/existing-pr": "PR exists", "decide/wait": "Need input",
    "fix/review": "Fix pushed", "fix/merge-patch": "No push access",
    "verify/done": "Verified", "verify/fix": "Still affected", "create/validation": "Tests failed"
  };
  const relations = { next: "Sequence", choice: "Condition", manual: "Event", evidence: "Evidence",
    hold: "Pause", human: "Human action", reject: "Stop", loop: "Retry", call: "Invocation" };
  function transition(e, a, b) {
    const from = a.ref ?? a.id, to = b.ref ?? b.id;
    const condition = conditions[from + "/" + to];
    const type = kind(b) === "stop" ? "reject"
      : kind(b) === "human" || ["pr-wait","merge-patch"].includes(from) ? "human"
      : ["results","triage"].includes(from) || to === "results" ? "evidence"
      : ["head","landed"].includes(from) || to === "head" || kind(a) === "label" || kind(a) === "trigger" ? "manual"
      : e.type === "loop" || ["pr-push","merge-stale","merge-wait"].includes(from) ? "loop"
      : b.type === "hold" ? "hold" : condition || a.type === "decision" ? "choice"
      : b.workflow ? "call" : "next";
    return { ...e, type, condition, relation: relations[type] };
  }
  const stepHeight = 46;
  function stepExpansion(n) {
    return { at: n.y + n.height, extra: 12 + n.workflow.steps.length * stepHeight };
  }
  function port(n, side) {
    const { x, y, width: w, height: h } = n;
    return { top: [x + w / 2, y], bottom: [x + w / 2, y + h], left: [x, y + n.baseHeight / 2], right: [x + w, y + n.baseHeight / 2] }[side];
  }
  function edgePoints(edge, from, to, source, adjustY) {
    // Side ports stay on the card header. Bottom ports follow the expanded
    // card itself, while bends below its row move with the entire row.
    const start = edge.start ? [edge.start[0], from.y + (edge.start[1] === source.y + source.height
      ? from.height : edge.start[1] - source.y)] : port(from, edge.out ?? "right");
    const end = port(to, edge.input ?? "left").map((v,i) => v + (edge.toOffset?.[i] ?? 0));
    return [start, ...(edge.points ?? []).map(([x,y]) => [x, adjustY(y)]), end];
  }
  function edgeCaption(edge, points, adjustY) {
    const [x, y] = points[0], [u, v] = points.at(-1);
    if (edge.label) {
      return { text: edge.label, width: edge.label.length * 6.6 + 12,
        x: edge.labelAt ? edge.labelAt[0] : (x + u) / 2,
        y: edge.labelAt ? adjustY(edge.labelAt[1]) : (y + v) / 2 - 15 };
    }
    // Only straight runs with room for both arrow and caption get an inline condition.
    if (!edge.condition || points.length !== 2) return null;
    const width = edge.condition.length * 7 + 14;
    if ((x === u && Math.abs(y - v) >= 48) || (y === v && Math.abs(x - u) > width + 28)) {
      return { text: edge.condition, x: (x + u) / 2, y: (y + v) / 2, width };
    }
    return null;
  }
  function stepMatches(action, filter) {
    if (filter === "agent") return action === "agent" || action === "agent-session";
    if (filter === "repository") return action === "clone-repository" || action === "identify-repository";
    return (filter === "script" || filter === "agent-session") && action === filter;
  }
  function matches(n, filter) {
    const k = kind(n);
    switch (filter) {
      case "all": return true;
      case "agent": case "script": case "agent-session": case "repository":
        return !n.triggerEntry && !!n.workflow?.steps.some(s => stepMatches(s.action,filter));
      case "trigger": return k === "trigger" || (!!n.trigger && k !== "label");
      case "event": return ["event","label"].includes(k);
      case "decision": return ["decision","orchestration"].includes(k);
      case "writes": return !!contracts[n.workflow?.id] && !n.triggerEntry;
      case "external": return n.context || k === "ci";
      case "human": return k === "human" || (n.ref ?? n.id) === "merge-patch";
      default: return k === filter;
    }
  }
  return { kind, labels, contracts, matches, stepMatches, transition, relations, stepHeight, stepExpansion, edgePoints, edgeCaption };
})();

// A responsibility view groups workflows by who does the work. Mixed workers
// stay intact so the user can expand the exact order of scripts and AI steps.
window.byActor = function byActor(flow, columns) {
  const roles = [
    ["PEOPLE  /  REQUESTS AND ACTIONS","blue"],
    ["GITHUB  /  EVENTS AND EVIDENCE","teal"],
    ["AUTOMATION  /  SCRIPTS","blue"],
    ["SUPERVISOR  /  ROUTING AND HANDOFFS","purple"],
    ["AI WORKFLOWS  /  INCLUDING MIXED STEPS","purple"],
    ["REPOSITORY  /  CHECKS AND RULES","teal"],
    ["FACTORY  /  WAITS AND OUTCOMES","blue"]
  ].map(([title,tone]) => ({ title, tone, cards: [] }));
  const actor = { trigger:0, human:0, label:1, artifact:1, event:1, script:2,
    orchestration:3, decision:3, handoff:3, agent:4, mixed:4, ci:5, workflow:5 };
  for (const n of flow.nodes) {
    if (n.layer?.endsWith("-off")) continue;
    const k = window.factoryComponents.kind(n);
    const ref = n.ref ?? n.id;
    const row = ref === "opened" ? 1 : n.context && !["head","results","landed"].includes(ref) ? 5 : actor[k] ?? 6;
    roles[row].cards.push({ ...n, layer: undefined });
  }
  const visible = new Set(roles.flatMap(r => r.cards.map(c => c.id)));
  const edges = flow.edges.filter(e => visible.has(e.from) && visible.has(e.to))
    .map(({from,to,caption,detail,type,path}) => ({from,to,caption,detail,type,path}));
  const layout = window.layoutCards(roles.filter(r => r.cards.length), edges, columns);
  return { ...flow, ...layout, rails: [], fold: null, byActor: true };
};
