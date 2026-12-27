/* Positions and explanatory transitions for the published routing. Trigger predicates come from the snapshot. */
window.makeFactoryFlows = function makeFactoryFlows(data) {
  const w = Object.fromEntries(data.workflows.map(row => [row.id, row]));
  const names = {
    intake: data.intake.workflow, scope: "assess-repository-scope", triage: "automated-ticket-triage",
    bug: "bug-verification", requirements: "generate-requirements", rca: "auto-root-cause-analysis",
    breakdown: "break-down-ticket", design: "generate-technical-design-proposal",
    create: "create-pr-from-design", review: "code-review", fix: "fix-review-comments", deliver: "deliver-fork-fix", verifyCI: "verify-ci", repair: "fix-ci-failures",
    scan: "snyk-evo-scan-merged-code", verify: "snyk-evo-verify-security-fix",
    prAuth: data.prToReady.authorizationWorkflow,
    mergeAuth: data.prToMerge.authorizationWorkflow, mergeVerify: data.prToMerge.mergeWorkflow,
  };
  const stateByName = Object.fromEntries(data.stages.map(stage => [stage.workflow, stage]));
  const node = (id, x, y, title, type, note, options = {}) =>
    ({ id, x, y, title, type, note, width: 208, height: 82, ...options });
  const workflow = (id, x, y, title, note, options = {}) =>
    node(id, x, y, w[names[id]]?.name ?? title, "workflow", note, { workflow: w[names[id]], stage: stateByName[names[id]], requiresWorkflow: names[id], ...options });
  const edge = (from, to, options = {}) => ({ from, to, type: "next", ...options });
  const route = (from, to, when, ...paths) => ({ from, to, when, paths });
  const gate = data.intake.handoffLabel;
  const intakeTriggers = w[names.intake]?.triggers;
  const triggerFor = (triggers, event) => triggers?.find(t => t.event === event);
  const caption = (trigger, fallback) => trigger?.command
    ?? trigger?.conditions?.rules?.find(rule => rule.field === "comment.body")?.value.match(/\/[a-z0-9-]+/i)?.[0]
    ?? fallback;
  const reviewLabel = data.intake.reviewLabel;
  const owned = data.routing.labelOwnership;
  const laneNodes = [
    { id: "requirements", y: 298, title: "Generate Requirements", when: "Desired behavior or scope is unclear", to: "requirements-handoff", result: "Reassess the scope", next: "Design or Breakdown", detail: "Once requirements are clear, the supervisor checks whether the work fits one deliverable or should be split.", choices: ["design", "breakdown"] },
    { id: "rca", y: 396, title: "Auto Root Cause Analysis", when: "Verified bug with an unknown cause", to: "rca-handoff", result: "Plan the fix", next: "Design if a plan is still needed", detail: "When RCA has enough evidence, the supervisor can ask for design or reuse a sufficient existing plan. It can wait if evidence is missing.", choices: ["design", "create", "wait"] },
    { id: "breakdown", y: 494, title: "Break Down Ticket", when: "Work needs several smaller issues", to: "breakdown-handoff", result: "Track the sub-issues", next: "Finish the parent or ask for details", detail: "A successful breakdown can finish the parent. The new issues have their own routes. An incomplete breakdown can lead to Requirements or a wait.", choices: ["wait", "requirements"] },
    { id: "design", y: 592, title: "Technical Design Proposal", when: "Scoped work still needs a technical plan", to: "design-handoff", result: "Continue to implementation", next: "Create PR from Design", detail: "A current, testable design with no unresolved blocker can be handed to the implementation workflow.", choices: ["create"] },
    { id: "reuse", y: 690, title: "Reuse a posted design", when: "Triage finds a current, actionable plan", to: "reuse-handoff", result: "Continue to implementation", next: "Create PR from Design", detail: "The supervisor can use the existing design and skip the design workflow. This is the normal handoff when a maintainer runs Design first and then starts /issue-to-pr.", choices: ["create"] },
  ];
  const journey = {
    title: "Issue to PR",
    description: "Follow an issue from authorization through triage, implementation and review.",
    icon: "◎", width: 1156, height: 1141, initial: "decide",
    orchestrationId: data.orchestration.id,
    entryWorkflowId: names.intake,
    routeMappings: [
      route(names.scope, names.triage, "verified-in-scope", ["scope", "triage"]),
      route(names.triage, names.bug, "actionable-bug-or-regression", ["triage", "decide", "bug"]),
      route(names.bug, names.rca, "verified-cause-unknown", ["bug", "rca"]),
      route(names.bug, names.design, "verified-needs-design", ["bug", "design"]),
      route(names.bug, names.create, "verified-current-plan", ["bug", "reuse", "reuse-handoff", "create"]),
      route(names.triage, names.requirements, "acceptance-criteria-unclear", ["triage", "decide", "requirements"]),
      route(names.triage, names.breakdown, "work-spans-deliverables", ["triage", "decide", "breakdown"]),
      route(names.triage, names.design, "scoped-but-no-actionable-design", ["triage", "decide", "design"]),
      route(names.triage, names.create, "existing-actionable-plan", ["triage", "decide", "reuse", "reuse-handoff", "create"]),
      route(names.design, names.create, "current-actionable-design", ["design", "design-handoff", "create"]),
      route(names.create, names.review, "implementation-pr-created", ["create", "review"]),
      route(names.review, names.fix, "actionable-findings", ["review", "fix"]),
      route(names.fix, names.review, "head-changed", ["fix", "review"]),
      route(names.review, names.verify, "marked-paperlens-remediation", ["review", "verify"]),
    ],
    regions: {
      all: { title: "Overview", y: 0, height: 1141 },
      entry: { title: "Intake", y: 0, height: 252 },
      routing: { title: "Routing", y: 254, height: 610 },
      delivery: { title: "Delivery", y: 870, width: 891, height: 271 },
    },
    rails: [{ region: "routing", points: [[235, 339], [290, 339], [290, 822]] }],
    nodes: [
      node("opened", 24, 34, "GitHub issue opened", "event", "Checks the issue author", { width: 193, height: 63, requiresTrigger: true, trigger: triggerFor(intakeTriggers, "issue_opened"), detail: "Intake checks lifecycle history first. For a new issue, verify the opening evidence. " + data.intake.firstOpening }),
      node("command", 24, 108, caption(triggerFor(intakeTriggers, "issue_commented"), "Issue command"), "manual", "Checks the commenter", { width: 193, height: 63, requiresTrigger: true, trigger: triggerFor(intakeTriggers, "issue_commented"), detail: "The GitHub issue comment matches this exact command. Intake evaluates the person who posted it using the same rules as automatic intake." }),
      node("issue-label", 24, 182, data.intake.passLabel, "event", "Checks who added the label", { width: 193, height: 63, requiresTrigger: true, trigger: triggerFor(intakeTriggers, "issue_labeled"), detail: "A human can add intake-passed to request implementation. Intake checks the person who added the label before handing off." }),
      workflow("intake", 252, 106, "Authorize Intake", "Write, maintain or admin", { width: 226, height: 67, detail: "New issues check the author. The command and label check the requester. Each path uses the same repository writer policy." }),
      node("pass", 515, 45, gate, "event", "Internal GitHub handoff", { width: 220, requiresTrigger: true, trigger: data.orchestration.entryTriggers[0], detail: "Only the configured automation identity may fire this orchestration entry. On automatic intake, the script also records intake-passed on the issue." }),
      node("orchestrate", 766, 45, data.orchestration.name, "orchestration", "Starts with scope", { width: 196, orchestration: data.orchestration, detail: "The verified label event starts this tracked instance. Scope assessment precedes triage." }),
      workflow("scope", 985, 45, "Assess Repository Scope", "", { width: 160, height: 76, detail: "Task Assigner runs after authorization, before this check. Compare the submission with the target repository’s purpose and exclusions. Only a verified in-scope result continues." }),
      node("scope-stop", 766, 165, "Stop after scope", "hold", "No downstream work", { width: 196, height: 72, detail: "On scope failure or missing decision, report the blocker and end the instance without retrying. Clear conflicts receive out-of-scope, an explanation and closure. Ambiguous or unverified results pause for a maintainer." }),
      workflow("triage", 985, 163, "Ticket Triage", "", { width: 160, height: 74, detail: "Classifies the issue, checks for duplicates, and reads the issue and comments for reusable requirements, RCA or design. Its result guides the supervisor.", choices: ["decide"] }),
      node("reopen-stop", 252, 191, "Reopened issue", "hold", "Await a fresh request", {
        width: 226, height: 59, detail: data.intake.reopen.explicitRequest,
      }),
      node("advisory-stop", 515, 118, "Advisory tracking issue", "hold", "Skip ordinary intake", {
        width: 220, height: 60, detail: "Authorize Intake checks for security-advisory-tracking at authorization and again before dispatch. An excluded issue keeps its labels and assignees.",
      }),
      node("review-hold", 515, 193, reviewLabel, "hold", "Review the issue or re-request", { width: 220, height: 58, detail: "Failed automatic intake adds intake-needs-review. A denied command or label request cannot emit the authorized handoff." }),
      node("decide", 24, 298, "Choose the next step", "decision", "Based on ticket triage", { width: 211, height: 82, detail: "Verify every actionable bug or regression before using any plan. Other issues can go directly to an appropriate row. After that job reports back, reevaluate the issue state. The rows are alternatives, not a queue." }),
      workflow("bug", 24, 396, "Bug Verification", "Check unchanged HEAD", {
        width: 211, height: 82, layer: "analysis", choices: ["rca", "design", "reuse", "wait"],
        detail: "Reproduce on the current default branch or confirm by inspection with a specific code trace. Only verified bugs can enter RCA, design or plan reuse. Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels. Request details for failed reproduction, report environment blockers and seek review for uncertain evidence.",
      }),
      node("resolved", 24, 551, "Issue closed", "done", "no-action-needed", { width: 170, layer: "analysis", detail: "The full report was already fixed or describes intended behavior. GitHub confirms the explanation, closure and no-action-needed label. No PR is needed." }),
      ...laneNodes.flatMap(lane => [
        lane.id === "reuse"
          ? node(lane.id, 341, lane.y, lane.title, "decision", lane.when, { width: 342, layer: "analysis", detail: lane.detail })
          : workflow(lane.id, 341, lane.y, lane.title, lane.when, { width: 342, layer: "analysis" }),
        node(lane.to, 775, lane.y, lane.result, "handoff", lane.next, { width: 357, layer: "analysis", choices: lane.choices, detail: lane.detail }),
      ]),
      node("analysis-summary", 341, 298, "Analysis and reuse options", "decision", "Expand to inspect each alternative", { width: 350, layer: "analysis-off", detail: "Verify bugs before RCA, design or reuse. Other work can proceed to requirements, breakdown, design or reuse." }),
      node("wait", 341, 788, "Wait or stop", "hold", "Input needed, duplicate, or no actionable work", { width: 342, height: 68, detail: data.routing.stop }),
      workflow("create", 24, 909, "Create PR from Design", "Open draft · implement · finalize", { width: 235, continuationPath: "deliver", detail: "Open a linked draft, implement and validate the design, then mark the PR ready for review. GitHub can start CI as soon as the draft opens. The supervisor calls Code Review after implementation." }),
      workflow("review", 327, 909, "Code Review", "Review the exact PR head", { width: 235, layer: "review" }),
      workflow("fix", 630, 909, "Fix Review Comments", "Review found actionable issues", { width: 235, layer: "review" }),
      node("review-summary", 327, 909, "Review and fix cycle", "decision", "Expand to inspect the loop", { width: 235, layer: "review-off", detail: "Review findings can route through Fix Review Comments and then Code Review again." }),
      workflow("verify", 24, 1064, "Verify Security Fix", "For marked Paperlens remediation", { title: "Verify Security Fix", width: 235, height: 65, detail: data.routing.security }),
      node("done", 327, 1064, "Complete", "done", "Issue-to-PR outcome recorded", { width: 235, height: 65, detail: "Complete when the PR and review criteria are satisfied. Marked Paperlens security work also needs successful verification against the current PR head." }),
    ],
    edges: [
      edge("opened", "intake", { points: [[234, 65.5], [234, 139.5]], path: "opening", caption: "Check issue lifecycle" }),
      edge("command", "intake", { type: "manual", path: "manual-entry", caption: "Verify the command sender" }),
      edge("issue-label", "intake", { points: [[241, 213.5], [241, 139.5]], path: "label-entry", caption: "Verify the label sender" }),
      edge("intake", "pass", { points: [[496, 139.5], [496, 86]], path: "accepted", caption: "Authorize the request", detail: "The script applies issue-to-pr-authorized after confirming repository write access." }),
      edge("pass", "orchestrate", { path: "accepted", caption: "Verified label starts the orchestration" }),
      edge("orchestrate", "scope", { path: "orchestration-entry", caption: "Check repository scope first" }),
      edge("scope", "scope-stop", { out: "bottom", input: "top", points: [[1065, 144], [864, 144]], caption: "Stop before further work" }),
      edge("scope", "triage", { out: "bottom", input: "top", caption: "Verified in scope" }),
      edge("intake", "reopen-stop", { out: "bottom", input: "top", type: "hold", path: "reopened", caption: "Reopened issue · no label changes" }),
      edge("intake", "advisory-stop", { start: [478, 147], points: [[490, 147], [490, 148]], type: "hold", path: "advisory-exclusion", caption: "Advisory tracking issue · skip without writes" }),
      edge("intake", "review-hold", { start: [478, 161], points: [[483, 161], [483, 222]], type: "hold", path: "held", caption: "Automatic intake needs review" }),
      edge("triage", "decide", { out: "bottom", input: "top", points: [[1065, 253], [129.5, 253]], type: "choice", path: "decision-entry", caption: "Triage returns its findings" }),
      edge("decide", "bug", { out: "bottom", input: "top", caption: "Actionable bug or regression" }),
      edge("bug", "resolved", { out: "bottom", input: "top", start: [109,478], caption: "Already fixed or intended" }),
      edge("rca", "resolved", { out: "bottom", input: "right", points: [[512,486],[251,486],[251,592]], caption: "RCA confirms no remaining work" }),
      ...["design", "reuse", "wait"].map((id, i) => edge("bug", id, {
        out: "bottom", input: "left", start: [203 + i * 12, 478],
        points: [[203 + i * 12, [633, 731, 822][i]]], type: id === "wait" ? "hold" : "choice",
        caption: ["Verified · needs design", "Verified · reuse plan", "Stop or ask for evidence"][i],
      })),
      ...laneNodes.flatMap(lane => [
        edge(lane.id === "rca" ? "bug" : "decide", lane.id, { start: [lane.id === "rca" ? 235 : 290, lane.y + 41], type: "choice", path: lane.id, caption: lane.when,
          detail: "The supervisor can choose this route after triage or after a workflow result changes the issue state." }),
        edge(lane.id, lane.to, { path: lane.id, type: lane.id === "breakdown" ? "hold" : "next",
          caption: lane.result, detail: lane.detail }),
      ]),
      edge("decide", "analysis-summary", { start: [290, 339], type: "choice", path: "analysis-summary", caption: "Choose an analysis or reuse route" }),
      edge("decide", "wait", { start: [290, 822], type: "hold", path: "wait", caption: "Pause or stop the issue" }),
      // Make the handoff visible in Overview even before an edge is pinned.
      ...laneNodes.filter(lane => lane.choices.includes("create")).map(lane =>
        edge(lane.to, "create", { type: "choice", input: "left", path: lane.id,
          points: [[1145, lane.y + 41], [1145, 864], [11, 864], [11, 950]],
          caption: "An actionable plan lets the supervisor start implementation",
          ...(lane.id === "reuse" ? { label: "Actionable plan → create PR", labelAt: [878, 864] } : {}) })),
      edge("create", "review", { path: "deliver", caption: "The supervisor requests review after implementation" }),
      edge("create", "review-summary", { path: "deliver", caption: "The supervisor requests review after implementation" }),
      edge("review", "fix", { type: "choice", path: "review-loop", caption: "Review finds actionable changes" }),
      edge("fix", "review", { out: "bottom", input: "bottom", toOffset: [64, 0], type: "loop",
        points: [[747.5, 1030], [508.5, 1030]], path: "review-loop", caption: "Code changes return to review", label: "Re-review after fixes", labelAt: [661, 1030] }),
      edge("review", "done", { out: "bottom", input: "top", type: "choice", path: "complete", caption: "Review passes with no security verification required", label: "Criteria met", labelAt: [444.5, 1030] }),
      edge("review-summary", "done", { out: "bottom", input: "top", type: "choice", path: "complete", caption: "Review passes with no security verification required" }),
      ...["review", "review-summary"].map(source => edge(source, "verify", {
        start: [379.5, 991], input: "top", points: [[379.5, 1037], [141.5, 1037]],
        type: "choice", path: "verify-remediation", caption: "Marked Paperlens remediation needs verification",
      })),
      edge("verify", "done", { path: "verify-remediation", caption: "Security verification passes on the reviewed head" }),
    ],
    bands: [
      { at: [24, 23], text: "ISSUE   /   INTAKE AND ENTRY EVENTS", region: "entry" },
      { at: [24, 278], text: "SUPERVISOR", region: "routing" },
      { at: [341, 278], text: "CHOOSE ONE ROUTE", region: "routing" },
      { at: [775, 278], text: "WHAT CAN HAPPEN NEXT", region: "routing" },
      { at: [24, 890], text: "PULL REQUEST   /   IMPLEMENTATION AND REVIEW", region: "delivery" },
    ],
  };
  const fieldValue = (condition, field) => {
    if (condition?.field === field) return condition.value;
    return condition?.rules?.map(child => fieldValue(child, field)).find(value => value !== undefined);
  };
  const entryTitle = trigger => trigger.command
    ?? fieldValue(trigger.conditions, "label.added")
    ?? fieldValue(trigger.conditions, "comment.body")?.match(/\/[a-z0-9-]+/i)?.[0]
    ?? trigger.event.replaceAll("_", " ");
  const manual = {
    title: "Workflow catalog",
    description: "Inspect every workflow in the spec, its exact triggers and its execution steps.",
    icon: "◇", width: 1156, height: Math.ceil(data.workflows.length / 2) * 100 + 76,
    initial: data.workflows[0]?.id, nodes: [], edges: [],
    bands: [{ at: [25, 24], text: "ENTRY FILTERS" }, { at: [241, 24], text: "WORKFLOW" },
      { at: [600, 24], text: "ENTRY FILTERS" }, { at: [816, 24], text: "WORKFLOW" }],
  };
  const split = Math.ceil(data.workflows.length / 2);
  data.workflows.forEach((spec, i) => {
    const x = i < split ? 25 : 600, y = 44 + (i % split) * 100;
    const entries = [...spec.triggers, ...spec.requestTriggers];
    const trigger = entries[0], extras = entries.length - 1;
    const type = trigger?.event === "manual" ? "manual" : trigger ? "event" : "handoff";
    const state = stateByName[spec.id];
    manual.nodes.push(node(spec.id + "-entry", x, y, trigger ? entryTitle(trigger) : "Orchestration only", type,
      spec.requestTriggers.length ? "Via Authorize Intake" : extras > 0 ? `+${extras} other ${extras === 1 ? "trigger" : "triggers"}` : "Inspect entry", {
        width: 191, workflow: spec, triggerEntry: true,
      }));
    manual.nodes.push(node(spec.id, x + 217, y, spec.name, "workflow",
      `${spec.steps.length} execution steps`, { width: 306, workflow: spec, stage: state }));
    manual.edges.push(edge(spec.id + "-entry", spec.id, { type: type === "manual" ? "manual" : "next" }));
  });
  const pr = {
    title: "PRs and security",
    description: "Standalone PR events and the conditional verification path for marked Paperlens security work.",
    icon: "⑂", width: 1156, height: 545, initial: "pr-open",
    bands: [{ at: [26, 29], text: "STANDALONE PR EVENTS" }, { at: [26, 296], text: "CONDITIONAL ORCHESTRATION CHECK" }],
    nodes: [
      node("pr-open", 26, 56, "PR opened", "event", "Non-draft pull requests", { width: 246, requiresTrigger: true, trigger: w[names.review]?.requestTriggers.find(t => t.event === "pull_request_opened"), detail: owned }),
      node("review-access", 344, 56, w[names.intake].name, "workflow", "Opening author must have write access", { width: 285, workflow: w[names.intake] }),
      workflow("review", 726, 56, "Code Review", "Also available via /review", { width: 285 }),
      node("merge", 26, 170, "Paperlens PR merged", "event", "Base branch = main", { width: 246, requiresTrigger: true, trigger: w[names.scan]?.requestTriggers.find(t => t.event === "pull_request_merged"), detail: "The standalone merged-code scan is scoped to lirantal/paperlens and the main base branch." }),
      node("scan-access", 344, 170, w[names.intake].name, "workflow", "Verify merger and exact merge commit", { width: 285, workflow: w[names.intake] }),
      workflow("scan", 726, 170, "Scan Merged Code", "Snyk Evo · /security-scan", { width: 285, detail: data.routing.scan }),
      node("marked", 26, 323, "Marked security issue", "decision", "Paperlens orchestration case", { width: 246, detail: data.routing.security }),
      workflow("verify", 344, 323, "Verify Security Fix", "Snyk Evo · /security-verify", { width: 285, detail: data.routing.security }),
      node("verified", 726, 323, "Verification result", "done", "Current PR head required", { width: 296, detail: "For marked Paperlens work, the supervisor requires valid verification tied to the current PR head before completion. If fixes change the head, recheck it." }),
    ],
    edges: [edge("pr-open", "review-access"), edge("review-access", "review"),
      edge("merge", "scan-access"), edge("scan-access", "scan"), edge("marked", "verify", { type: "choice" }), edge("verify", "verified")],
  };
  const q = data.prToReady;
  const optionalChecks = !data.prToMerge.ci.requireReportedChecks;
  const repairPolicy = "Check earlier open threads alongside the new review. Batch safe, actionable findings at every severity, including MINOR and NIT. Recheck CI after delivery. ";
  const authTriggers = w[names.prAuth]?.triggers;
  const deliveryRoutes = [
      route(names.scope, names.verifyCI, "verified-in-scope", ["scope","verifyCI"]),
      route(names.verifyCI, names.review, "ci-green", ["verifyCI","review"]),
      route(names.verifyCI, names.repair, "failed-ci-jobs", ["verifyCI","repair"]),
      route(names.review, names.fix, "actionable-findings", ["review","fix"]),
      route(names.fix, names.deliver, "fork-permission-denied", ["fix","pr-branch","deliver"]),
      route(names.fix, names.verifyCI, "confirmed-push", ["fix","pr-branch","pr-push","verifyCI"]),
      route(names.repair, names.deliver, "fork-permission-denied", ["repair","pr-branch","deliver"]),
      route(names.repair, names.verifyCI, "confirmed-push", ["repair","pr-branch","pr-push","verifyCI"]),
      route(names.deliver, names.verifyCI, "verified-fork-push", ["deliver","pr-push","verifyCI"]),
  ];
  const deliveryNodes = policy => [
      workflow("verifyCI", 24, 675, "Verify CI", "Check this head before review", { detail: "Approve pending PR runs after verifying scope and the entire diff. Changes under .github/ need manual approval. Recheck pending runs once. " + (optionalChecks ? "Wait for emitted checks and statuses. If GitHub reports none, continue to review. " : "") + "Collect earlier open thread IDs on green CI, then run Code Review." }),
      workflow("repair", 280, 675, "Fix CI Failures", "Diagnose failed jobs", { detail: "Use failed jobs and steps on this head to reproduce a scoped issue. Never alter workflows or bypass tests. Each fix consumes one shared round." }),
      node("ci-stop", 540, 675, "CI blocked", "hold", "Manual approval or missing evidence", { detail: "Stop if approval is manual, CI remains unavailable or a safe fix cannot be identified." }),
      workflow("review", 24, 280, "Code Review", "Check out the exact PR head", { width: 210, detail: policy + "Fetch refs/pull/<number>/head from GitHub and check out its commit. This works for branches in the upstream repo and branches in forks." }),
      workflow("fix", 273, 280, "Fix Review Comments", "Prepare scoped fixes locally", { width: 210, detail: policy + "Inspect outstanding threads even on an empty approval. After fork delivery, the fixer can recheck an earlier bot thread without another edit. Resolve it only if the delivered change fully addresses it, nobody has replied, and CI and approval are current." }),
      node("pr-branch", 522, 280, "Branch and push access", "decision", "Verify where the fix can go", { width: 207, detail: "For an in-repo PR, push only to its eligible source branch. For a fork, GitHub maintainer edits must be enabled and the runner credential must be able to push to that specific branch. " + data.routing.patch }),
      node("pr-push", 772, 280, "Fix commit pushed", "handoff", "Existing PR branch updated", { width: 288, detail: "GitHub accepts the update to the exact PR source branch. The orchestration verifies CI and reviews the new head before proceeding.", choices: ["verifyCI"] }),
      node("pr-patch", 772, 402, "Patch or suggestions posted", "handoff", "Push unavailable · keep the PR open", { width: 288, detail: "A verified branch can still reject a push. The runner can offer suggestions or a patch on the original PR. " + data.routing.patch, choices: ["pr-wait"] }),
      node("pr-wait", 772, 524, "Await a new PR head", "hold", "Contributor or maintainer applies fix", { width: 288, detail: "End blocked. After the patch is applied, request a new run for that head." }),
      workflow("deliver", 273, 429, "Deliver Fork Fix", "Fork permission denied", { width: 210, detail: "Only after the normal push lacks credentials or fork permission. Verify the direct fixer run, patch, editable branch and unchanged head. Attempt one fast-forward and verify its SHA. Stop on uncertainty." }),
      node("pr-stale", 522, 429, "Delivery stopped", "hold", "Head changed or can’t be verified", { width: 207, detail: "Stop if the head moved, disappeared, or no longer matches the reviewed commit. Reassess the PR at its new head." }),
  ];
  const deliveryEdges = merge => [
      edge("scope", "verifyCI", { out: "bottom", input: "top", points: [[909, 240], [129, 240]], path: "pr-review", caption: optionalChecks ? "Check GitHub CI on this head" : "Check Actions on the exact PR head" }),
      edge("verifyCI", "review", { caption: optionalChecks ? "Checks clear or none reported" : "CI passed", type: "choice" }),
      edge("verifyCI", "repair", { caption: "Reproducible failure", type: "choice" }),
      edge("verifyCI", "ci-stop", { caption: "Manual approval or blocked", type: "hold" }),
      edge("repair", "pr-branch", { caption: "Deliver a scoped CI fix" }),
      edge("review", "fix", { type: "choice", path: "pr-fix", caption: "New or open finding" }),
      edge("fix", "pr-branch", { path: "pr-fix", caption: "Fix workflow prepares commits and verifies delivery" }),
      edge("pr-branch", "deliver", { type: "choice", caption: "Fork permission denied", out: "bottom", input: "top", points: [[580, 380], [378, 380]], start: [580, 362] }),
      edge("deliver", "pr-push", { out: "bottom", input: "right", points: [[378, 628], [1100, 628], [1100, 321]], caption: "Verified push" }),
      edge("deliver", "pr-stale", { type: "hold", caption: "Blocked" }),
      edge("pr-branch", "pr-push", { type: "choice", path: "pr-push", caption: "Push allowed", detail: "The runner has push rights to the exact branch. Forks also require the author’s maintainer-edits permission." }),
      edge("pr-push", "verifyCI", { out: "top", input: "top", type: "loop", points: [[916, 270], [166, 270]], toOffset: [37, 0], path: "pr-push", caption: "Verify CI on the new head" }),
      edge("pr-branch", "pr-patch", { start: [705, 362], points: [[705, 387], [750, 387], [750, 443]], type: "choice", path: "pr-patch", caption: "Push unavailable or maintainer edits disabled" }),
      edge("pr-patch", "pr-wait", { out: "bottom", input: "top", type: "hold", path: "pr-patch", caption: "Wait for the patch to be applied" }),
      edge("pr-branch", "pr-stale", { out: "bottom", input: "top", type: "hold", path: "pr-stale", caption: "Stop when the head is stale or unknown" }),
  ];
  const ready = {
    title: q.name,
    description: "Authorize an existing PR, get CI green before review, then follow a push or patch handoff to completion.",
    icon: "↻", width: 1156, height: 806, initial: "prAuth",
    orchestrationId: q.id,
    entryWorkflowId: names.prAuth,
    routeMappings: deliveryRoutes,
    bands: [
      { at: [24, 27], text: "REQUEST AND AUTHORIZE" },
      { at: [24, 258], text: "REVIEW" },
      { at: [772, 258], text: "DELIVERY OUTCOME" },
    ],
    nodes: [
      node("pr-command", 24, 50, caption(triggerFor(authTriggers, "pull_request_commented"), "PR command"), "manual", "Exact GitHub PR comment", { width: 193, requiresTrigger: true, trigger: triggerFor(authTriggers, "pull_request_commented"), detail: "A human with repository write access can request autonomous review and fixes by posting this command on the PR." }),
      node("pr-label", 24, 152, q.requestLabel, "event", "Exact GitHub PR label", { width: 193, requiresTrigger: true, trigger: triggerFor(authTriggers, "pull_request_labeled"), detail: "Applying this label requests the same flow. Overcut checks the person who applied it against the same permission rule." }),
      workflow("prAuth", 249, 50, "Authorize PR to Ready", "Check target repo write access", { width: 230, detail: q.access + " The PR must be open and non-draft. The connected repository and the automation identity also need the required GitHub access." }),
      node("pr-denied", 249, 152, "Request stopped", "hold", "Unauthorized or ineligible PR", { width: 230, detail: "The automation stops before review if the actor fails the permission check or the PR is ineligible." }),
      node("pr-handoff", 508, 50, q.handoffLabel, "event", "Internal label · automation identity", { width: 237, requiresTrigger: true, trigger: q.entryTriggers[0], detail: "The authorization workflow applies this label. Only the configured GitHub identity can start the orchestration with it." }),
      node("pr-ready", 774, 50, q.name, "orchestration", "Authorized review and fixes", { width: 270, orchestration: q, detail: "Check scope, then verify CI before review. The authorized request is the approval to proceed. The supervisor can run up to five combined CI and review fix rounds." }),
      workflow("scope", 774, 148, "Assess Repository Scope", "", { width: 270, height: 76, detail: "Task Assigner runs after authorization, before this check. Compare the submission with the target repository’s purpose and exclusions. Only a verified in-scope result continues." }),
      node("scope-stop", 508, 148, "Stop after scope", "hold", "No downstream work", { width: 237, height: 72, detail: "On scope failure or missing decision, report the blocker and end the instance without retrying. Clear conflicts receive out-of-scope, an explanation and closure. Ambiguous or unverified results pause for a maintainer." }),
      ...deliveryNodes(repairPolicy),
      node("pr-checks", 24, 430, "Required checks pass", "decision", "On the latest reviewed commit", { width: 210, detail: "The reviewed head has no actionable blockers and its required GitHub checks pass. Pending, failing, or unknown checks keep the PR from being marked ready." }),
      node("pr-done", 24, 551, "Ready for maintainer", "done", "Merge stays with the maintainer", { width: 210, detail: "The orchestration records the result. The maintainer controls merge and draft status." }),
    ],
    edges: [
      edge("pr-command", "prAuth", { type: "manual", path: "pr-command", caption: "Check the commenter’s access" }),
      edge("pr-label", "prAuth", { points: [[233, 193], [233, 91]], path: "pr-label", caption: "Check the label sender’s access" }),
      edge("prAuth", "pr-denied", { out: "bottom", input: "top", type: "hold", path: "pr-denied", caption: "Stop before review if the access check fails" }),
      edge("prAuth", "pr-handoff", { path: "pr-entry", caption: "Authorized request produces the internal label" }),
      edge("pr-handoff", "pr-ready", { path: "pr-entry", caption: "Start the tracked PR orchestration" }),
      edge("pr-ready", "scope", { out: "bottom", input: "top", path: "orchestration-entry", caption: "Check repository scope first" }),
      edge("scope", "scope-stop", { out: "left", input: "right", caption: "Stop before further work" }),
      ...deliveryEdges(false),
      edge("review", "pr-checks", { out: "bottom", input: "top", type: "choice", path: "pr-complete", caption: "No outstanding work" }),
      edge("pr-checks", "pr-done", { out: "bottom", input: "top", path: "pr-complete", caption: "Record readiness after GitHub checks pass" }),
    ],
  };
  const m = data.prToMerge;
  const mergeTriggers = w[names.mergeAuth]?.triggers;
  const merge = {
    title: m.name,
    description: "Approve eligible CI runs, repair failures and review each green head before a guarded merge to " + m.baseBranch + ".",
    icon: "⑂", width: 1156, height: 1110, initial: "mergeAuth",
    orchestrationId: m.id,
    entryWorkflowId: names.mergeAuth,
    routeMappings: [
      ...deliveryRoutes,
      route(names.review, names.mergeVerify, "fresh-approval-on-current-head-with-zero-actionable-findings", ["review", "mergeVerify"]),
      route(names.mergeVerify, names.mergeVerify, "checks-still-pending-and-additional-window-available", ["mergeVerify", "merge-ci", "merge-wait", "mergeVerify"]),
    ],
    bands: [
      { at: [24, 27], text: "REQUEST AND AUTHORIZE" },
      { at: [24, 246], text: "REVIEW" },
      { at: [24, 788], text: "VERIFY AND MERGE" },
    ],
    nodes: [
      node("merge-command", 24, 49, caption(triggerFor(mergeTriggers, "pull_request_commented"), "PR command"), "manual", "Exact GitHub PR comment", {
        width: 191, height: 72, requiresTrigger: true, trigger: triggerFor(mergeTriggers, "pull_request_commented"),
        detail: "Post /pr-to-merge as a standalone comment. The runner verifies the GitHub sender before the merge orchestration can start.",
      }),
      node("merge-label", 24, 136, m.requestLabel, "event", "Exact GitHub PR label", {
        width: 191, height: 72, requiresTrigger: true, trigger: triggerFor(mergeTriggers, "pull_request_labeled"),
        detail: "Adding pr-to-merge is the other request path. The same GitHub repository write-access check applies to the person who added the label.",
      }),
      workflow("mergeAuth", 248, 49, "Authorize PR to Merge", "Verify target repo write access", { width: 231, height: 72, detail: m.access }),
      node("merge-denied", 248, 136, "Request stopped", "hold", "Access or PR eligibility failed", {
        width: 231, height: 72, detail: "No orchestration starts if the human sender lacks write access, the PR is closed or a draft, or it targets a branch other than " + m.baseBranch + ".",
      }),
      node("merge-handoff", 514, 49, m.handoffLabel, "event", "Internal label from automation", {
        width: 236, height: 72, requiresTrigger: true, trigger: m.entryTriggers[0],
        detail: "Authorization applies the internal label. The runner starts the orchestration only when the configured automation identity applied it.",
      }),
      node("merge-orchestration", 786, 49, m.name, "orchestration", "Authorized review, fixes and merge", {
        width: 250, height: 72, orchestration: m,
        detail: "The authorized request is the approval to proceed. Scope and green CI precede review. CI failures and actionable findings share five attempts.",
      }),
      workflow("scope", 786, 136, "Assess Repository Scope", "", { width: 250, height: 76, detail: "Task Assigner runs after authorization, before this check. Compare the submission with the target repository’s purpose and exclusions. Only a verified in-scope result continues." }),
      node("scope-stop", 508, 136, "Stop after scope", "hold", "No downstream work", { width: 237, height: 72, detail: "On scope failure or missing decision, report the blocker and end the instance without retrying. Clear conflicts receive out-of-scope, an explanation and closure. Ambiguous or unverified results pause for a maintainer." }),
      ...deliveryNodes(repairPolicy),
      workflow("mergeVerify", 24, 810, "Verify and Merge PR to Main", "Recheck the reviewed head and rules", {
        width: 247, detail: "This script verifies the current authorization label, approval from the configured reviewer on the exact current head, clear review threads, target branch policy, and mergeability. It evaluates CI on that exact head before attempting the merge.",
      }),
      node("merge-ci", 330, 810, "CI and mergeability", "decision", "Green and eligible on the same head?", {
        width: 197, kicker: "GITHUB CHECKS", detail: "Required checks and reported checks must be green for the reviewed commit, and GitHub must say the PR can merge. " + (optionalChecks ? "An empty check list passes only when the branch requires no checks. " : "Pending, red or missing checks wait. ") + "Stale review, unresolved threads, an unverifiable policy, or incompatible branch rules block the merge.",
      }),
      node("merge-done", 660, 810, "Merged into " + m.baseBranch, "done", "GitHub confirmed a merge commit", {
        width: 248, detail: "The runner sends the reviewed SHA to GitHub with the merge-commit method. The commit message uses the PR title and description, adds the PR link, and records the reviewed SHA. The orchestration completes when GitHub returns a merge commit SHA.",
      }),
      node("merge-wait", 330, 966, "Wait for CI or mergeability", "hold", "Poll GitHub every " + m.ci.pollSeconds + " seconds", {
        width: 236, detail: "The workflow checks every " + m.ci.pollSeconds + " seconds for up to " + m.ci.waitWindowMinutes + " minutes. The supervisor may use one more window if the head and authorization are unchanged. After that it reports what’s blocking the merge and waits for maintainer input.",
      }),
      node("merge-stale", 24, 966, "PR head changed", "hold", "Fresh request needed", {
        width: 247, detail: "A newer commit invalidates the prior approval and check results. Stop and request fresh authorization, scope and CI on the new head.",
      }),
      node("merge-blocked", 660, 966, "Merge blocked", "hold", "Report the GitHub or policy block", {
        width: 248, detail: "A missing fresh approval, unresolved thread, unverifiable policy, merge queue, linear-history requirement, or GitHub rejection stops the merge.",
      }),
    ],
    edges: [
      edge("merge-command", "mergeAuth", { type: "manual", path: "merge-comment", caption: "Verify the commenter" }),
      edge("merge-label", "mergeAuth", { points: [[232, 172], [232, 85]], path: "merge-label", caption: "Verify who added the label" }),
      edge("mergeAuth", "merge-denied", { out: "bottom", input: "top", type: "hold", path: "merge-denied", caption: "Stop if the request is unauthorized or ineligible" }),
      edge("mergeAuth", "merge-handoff", { path: "merge-entry", caption: "Apply the internal authorization label" }),
      edge("merge-handoff", "merge-orchestration", { path: "merge-entry", caption: "Start PR to Merge" }),
      edge("merge-orchestration", "scope", { out: "bottom", input: "top", path: "orchestration-entry", caption: "Check repository scope first" }),
      edge("scope", "scope-stop", { out: "left", input: "right", caption: "Stop before further work" }),
      ...deliveryEdges(true),
      edge("review", "mergeVerify", { out: "bottom", input: "top", type: "choice", path: "merge-clean", caption: "Fresh approval with zero actionable findings" }),
      edge("mergeVerify", "merge-ci", { path: "merge-clean", caption: "Verify authorization, branch rules and exact-head checks" }),
      edge("merge-ci", "merge-done", { path: "merge-success", caption: "Green CI and GitHub confirms a merge commit" }),
      edge("merge-ci", "merge-wait", { out: "bottom", input: "top", toOffset: [-55, 0], type: "hold", path: "merge-wait", caption: "Checks are pending, red or missing, or mergeability is unresolved" }),
      edge("merge-wait", "mergeVerify", { type: "loop", path: "merge-wait", caption: "Use one more window on the same head" }),
      edge("mergeVerify", "merge-stale", { type: "hold", caption: "Stop for fresh authorization" }),
      edge("merge-ci", "merge-blocked", { type: "hold", caption: "Unresolved policy or GitHub rejection" }),
    ],
  };
  if (m.routes.some(r => r.from === names.fix && r.to === names.mergeVerify && r.when === "no-changes")) {
    merge.edges.push(edge("fix", "mergeVerify", {
      out: "bottom", input: "left", type: "choice", caption: "Fix already present",
      detail: "A fixer can produce no new commit. Final verification can resolve an addressed bot thread using verified earlier delivery and current review evidence.",
    }));
    merge.routeMappings.push(route(names.fix, names.mergeVerify, "no-changes", ["fix", "mergeVerify"]));
  }
  if (m.ci.reassessVerifiedFixes) {
    const reassess = "merge-reassess";
    merge.nodes.push(node(reassess, 502, 535, "Reassess intake security", "handoff",
      "Collect, assess and validate the delivered commit", { width: 235, choices: ["collect-intake-security"] }));
    merge.edges = merge.edges.filter(e => !(e.from === "pr-push" && e.to === "verifyCI"));
    merge.edges.push(
      edge("pr-push", reassess, { out: "bottom", input: "top", type: "loop", caption: "Verified factory delivery" }),
      edge(reassess, "collect-intake-security", { out: "left", input: "bottom", type: "loop", caption: "Assess the delivered commit" }),
      edge("validate-intake-security", "verifyCI", { out: "left", input: "left", type: "loop", caption: "Clear assessment on the delivered commit" }),
      edge("validate-intake-security", "mergeVerify", { out: "right", input: "left", type: "hold", caption: "Report the intake blocker" }),
    );
    merge.routeMappings = merge.routeMappings.filter(r => !r.paths.some(path => path.includes("pr-push")));
    for (const [name, path] of [
      [names.fix, ["fix", "pr-branch", "pr-push"]],
      [names.repair, ["repair", "pr-branch", "pr-push"]],
      [names.deliver, ["deliver", "pr-push"]],
    ]) {
      merge.routeMappings.push(route(name, "collect-intake-security", "verified-fix-delivery", [...path, reassess, "collect-intake-security"]));
    }
    merge.routeMappings.push(
      route("validate-intake-security", names.verifyCI, "verified-fix-intake-clear", ["validate-intake-security", "verifyCI"]),
      route("validate-intake-security", names.mergeVerify, "verified-fix-intake-blocked", ["validate-intake-security", "mergeVerify"]),
    );
    const pushed = merge.nodes.find(n => n.id === "pr-push");
    pushed.choices = [reassess];
    pushed.detail = "The existing PR branch advanced through a verified factory push. Reassess that commit and pass CI before review.";
  }
  // These are intended worker results. Only the provider can confirm delivery.
  const outcomes = {
    [names.requirements]: "Requirements posted on the issue",
    [names.rca]: "RCA posted · close only if resolved",
    [names.breakdown]: "Issue split into follow-up tasks",
    [names.design]: "Technical design posted",
    [names.triage]: "Triage decision recorded",
    [names.create]: "Pull request proposed",
    [names.review]: "Review submitted on the PR head",
    [names.fix]: "Fix pushed or patch offered",
    [names.scan]: "Clean scan or findings reported",
    [names.verify]: "Remediation verdict recorded",
  };
  const intakeSequence = ["collect-intake-security", "assess-intake-security", "validate-intake-security"];
  if (intakeSequence.every(id => w[id])) {
    for (const view of [journey, ready, merge]) {
      const entry = view.nodes.find(n => n.orchestration?.id === view.orchestrationId);
      const first = view.edges.find(e => e.from === entry.id && e.to === "scope");
      const progress = view === journey ? data.issueProgressPreview : null;
      const offset = progress ? 234 : 128;
      const move = p => Array.isArray(p) ? [p[0], p[1] + offset] : p;
      view.height += offset;
      for (const n of view.nodes) n.y += offset;
      for (const band of view.bands ?? []) band.at = move(band.at);
      for (const rail of view.rails ?? []) rail.points = rail.points.map(move);
      for (const region of Object.values(view.regions ?? {})) {
        if (region.y === 0) region.height += offset;
        else region.y += offset;
      }
      for (const e of view.edges) {
        for (const field of ["start", "end", "labelAt"]) if (e[field]) e[field] = move(e[field]);
        if (e.points) e.points = e.points.map(move);
      }
      view.nodes.push(...intakeSequence.map((key, i) =>
        node(key, 24 + 290 * i, 24, w[key].name, "workflow",
          ["Read the authorized submission", "Judge without credentials", "Recheck and consume the decision"][i],
          { width: 252, workflow: w[key] })));
      view.nodes.push(node("intake-security-hold", 900, 24, "Maintainer review",
        "hold", "Automation pauses", { width: 226 }));
      view.edges.splice(view.edges.indexOf(first), 1,
        edge(entry.id, intakeSequence[0], { out: "top", input: "bottom", caption: "Check intake security" }),
        edge(intakeSequence[0], intakeSequence[1], { caption: "Evidence ready" }),
        edge(intakeSequence[1], intakeSequence[2], { caption: "Decision sealed" }),
        edge(intakeSequence[2], "scope", { out: "bottom", input: "top", caption: "Clear and current" }),
        edge(intakeSequence[2], "intake-security-hold", { type: "hold", caption: "Review required" }));
      if (view === merge && m.ci.reassessVerifiedFixes) {
        view.nodes.find(n => n.id === intakeSequence[2]).choices = ["scope", "verifyCI", "mergeVerify"];
        view.nodes.find(n => n.id === "ci-stop").choices = ["mergeVerify"];
      }
      if (progress) {
        const validator = intakeSequence[2];
        const fromValidator = view.edges.find(e => e.from === validator && e.to === "scope");
        view.edges.splice(view.edges.indexOf(fromValidator), 1);
        view.nodes.push(
          node("issue-progress", 595, 130, "Check Issue to PR Progress", "workflow",
            "Verify earlier results", { width: 252, workflow: w["check-issue-progress"] }),
          node("bounded-triage", 918, 130, "Assess Preclassified Issue", "workflow",
            "Use bounded issue evidence", { width: 226, workflow: w["assess-preclassified-issue"] }),
        );
        view.edges.push(
          edge(validator, "issue-progress", { out: "bottom", input: "top", caption: "Clear and current" }),
          edge("issue-progress", "scope", { out: "bottom", input: "left", caption: "Scope missing or stale" }),
          edge("issue-progress", "bounded-triage", { caption: "Scope reused" }),
          edge("issue-progress", "triage", { out: "bottom", input: "left", caption: "Reconcile prior delivery" }),
          edge("scope", "bounded-triage", { out: "top", input: "bottom", caption: "Fresh scope passed" }),
          edge("bounded-triage", "triage", { out: "right", input: "right", caption: "Full triage required" }),
        );
        for (const [outcome, destination] of Object.entries(progress.routes)) {
          if (["scope", "triage", "full-triage"].includes(outcome)) continue;
          const next = { "bug-verification": "bug", requirements: "requirements",
            design: "design", breakdown: "breakdown" }[outcome];
          view.edges.push(edge("issue-progress", next, { out: "bottom", input: "top", caption: "Triage reused" }));
          view.routeMappings.push(route("check-issue-progress", destination, outcome, ["issue-progress", next]));
          view.edges.push(edge("bounded-triage", next, { out: "bottom", input: "top", caption: "Verified triage" }));
          view.routeMappings.push(route("assess-preclassified-issue", destination, outcome, ["bounded-triage", next]));
        }
        view.routeMappings.push(
          route(validator, "check-issue-progress", "clear-current-assessment", [validator, "issue-progress"]),
          route("check-issue-progress", names.scope, "scope", ["issue-progress", "scope"]),
          route("check-issue-progress", "assess-preclassified-issue", "triage", ["issue-progress", "bounded-triage"]),
          route("check-issue-progress", names.triage, "full-triage", ["issue-progress", "triage"]),
          route(names.scope, "assess-preclassified-issue", "verified-in-scope-bounded-triage", ["scope", "bounded-triage"]),
          route("assess-preclassified-issue", names.triage, "full-triage", ["bounded-triage", "triage"]),
        );
      } else {
        view.routeMappings.push(
          route(intakeSequence[2], names.scope, "clear-current-assessment", [intakeSequence[2], "scope"]));
      }
      view.routeMappings.push(
        route(intakeSequence[0], intakeSequence[1], "ready", intakeSequence.slice(0, 2)),
        route(intakeSequence[1], intakeSequence[2], "sealed", intakeSequence.slice(1)));
    }
  }
  const views = { journey, ready, merge, manual, pr };
  for (const item of Object.values(data.orchestrations)) {
    const key = "routes-" + item.id;
    if (item.id.startsWith("standalone-")) {
      const { from } = item.routes[0];
      const { to } = item.routes.at(-1);
      const scoped = item.id === "standalone-review";
      const workerX = scoped ? 974 : 656;
      const workerId = scoped ? "to-1" : "to-0";
      const outcome = outcomes[to] ?? "Worker result recorded";
      const sources = item.entryTriggers.map(entryTitle);
      const triggerNodes = item.entryTriggers.map((trigger, i) => node(
        i ? "entry-" + i : "entry", 20, 48 + i * 112, sources[i], "event",
        trigger.event.replaceAll("_", " "), {
          width: 256, trigger, orchestration: item,
          detail: item.id === "standalone-review"
            ? (trigger.event === "pull_request_opened"
              ? "A non-draft PR opening requires write access for the PR author."
              : "The person posting /review needs write access, even when the PR author is an external contributor.")
            : "This GitHub event starts " + item.name + ". Intake must authorize the original request before the worker can run.",
        }));
      const triggerEdges = triggerNodes.map((n, i) => edge(n.id, "from-0", {
        caption: "Check the original " + n.trigger.event.replaceAll("_", " "),
        points: i ? [[302, n.y + 41], [302, 89]] : [],
      }));
      const gate = item.id === "standalone-security-scan-merged" ? "Verify the merger and merge SHA"
        : item.id === "standalone-review" ? "Check author or commenter access" : "Check the requester’s write access";
      views[key] = {
        title: item.name, description: scoped ? "Check access and repository scope before reviewing the PR." : "One authorized request runs one worker. Select a trigger to inspect its conditions.",
        routeDetail: true, standalone: true, width: workerX + 332, height: 282, initial: "entry",
        bands: [{ at: [20, 26], text: "TRIGGER" }, { at: [335, 26], text: "AUTHORIZATION" },
          ...(scoped ? [{ at: [656, 26], text: "REPOSITORY SCOPE" }] : []),
          { at: [workerX, 26], text: "WORKER & OUTCOME" }],
        nodes: [...triggerNodes,
          node("from-0", 335, 48, w[from].name, "workflow", gate, { width: 262, workflow: w[from], detail: gate + ". Stop if evidence is missing, stale or inconsistent. Task Assigner runs after authorization, before " + (scoped ? "scope." : "the worker.") }),
          ...(scoped ? [
            node("to-0", 656, 48, w[item.routes[0].to].name, "workflow", "Check this PR revision", { width: 264, workflow: w[item.routes[0].to], detail: "Review only after an in-scope decision for the authorized PR and head." }),
            node("scope-stop", 656, 160, "Stop after scope", "hold", "No code review", { width: 264, detail: "On scope failure or missing decision, report the blocker and end the instance without retrying. A clear conflict can close the PR. Uncertainty or stale evidence stops review for a maintainer." }),
          ] : []),
          node(workerId, workerX, 48, w[to].name, "workflow", "Only after authorization", { width: 312, workflow: w[to], detail: "Intended result · " + outcome }),
          node("denied", 335, 160, "Request stopped", "hold", "No worker runs", { width: 262, detail: "Intake denied the request or could not validate it. No worker should run." }),
          node("outcome", workerX, 160, outcome, "done", "Expected on success", { width: 312, detail: "Expected result for a successful run. Inspect the actual workflow result and GitHub state to verify delivery." }),
        ],
        edges: [...triggerEdges,
          edge("from-0", "to-0", { caption: "Authorized · " + item.routes[0].when.replaceAll("-", " ") }),
          edge("from-0", "denied", { type: "hold", out: "bottom", input: "top", caption: "Authorization failed" }),
          ...(scoped ? [
            edge("to-0", workerId, { caption: "In scope" }),
            edge("to-0", "scope-stop", { out: "bottom", input: "top", type: "hold", caption: "Scope failed, uncertain or out of scope" }),
          ] : []),
          edge(workerId, "outcome", { out: "bottom", input: "top", caption: "Worker succeeds" })],
      };
      continue;
    }
    const routeNodes = [node("entry", 24, 44, item.name, "orchestration", "Inspect the entry triggers", {
      width: 278, orchestration: item,
    })];
    const routeEdges = [];
    for (const [i, route] of item.routes.entries()) {
      const y = 44 + i * 100, from = w[route.from], to = w[route.to];
      routeNodes.push(node("from-" + i, 337, y, from.name, "workflow", "From workflow", {
        width: 282, workflow: from,
      }));
      routeNodes.push(node("to-" + i, 790, y, to.name, "workflow", route.when.replaceAll("-", " "), {
        width: 330, workflow: to,
      }));
      routeEdges.push(edge("from-" + i, "to-" + i, {
        type: "choice", caption: route.when.replaceAll("-", " "),
      }));
    }
    views[key] = {
      title: item.name + " routes", description: "Workflow transitions declared in the factory spec.",
      icon: "◇", width: 1156, height: Math.max(140, item.routes.length * 100 + 52), initial: "entry",
      nodes: routeNodes, edges: routeEdges, bands: [{ at: [337, 24], text: "FROM WORKFLOW" },
        { at: [790, 24], text: "NEXT WORKFLOW" }], routeDetail: true, standalone: false,
    };
  }
  for (const view of Object.values(views)) {
    view.nodes = view.nodes.filter(n => (!n.requiresTrigger || n.trigger)
      && (!n.requiresWorkflow || n.workflow));
    const ids = new Set(view.nodes.map(n => n.id));
    view.edges = view.edges.filter(e => ids.has(e.from) && ids.has(e.to));
    if (!ids.has(view.initial)) view.initial = view.nodes[0]?.id;
  }
  return views;
};

window.advisoryRoute = (plan, results) => {
  const path = [plan.entry ?? "bind"];
  for (const outcome of results) {
    const next = plan.steps[path.at(-1)]?.[outcome];
    if (!next) throw Error("Invalid advisory outcome");
    path.push(next);
  }
  return path;
};

window.intakeSecurityRoute = (plan, parent, outcome) => {
  const next = {
    "issue-to-pr-implementation": "Assess Repository Scope → Automated Ticket Triage",
    "pr-to-ready": "Assess Repository Scope → Verify CI → Code Review",
    "pr-to-merge": "Assess Repository Scope → Verify CI → Code Review → Verify and Merge",
    "advisory-intake": "Authorize Advisory → Assess Advisory Scope → Check Advisory Evidence",
  };
  const entry = parent === "advisory-intake"
    ? "Owner command /advisory-intake GHSA-xxxx-xxxx-xxxx or verified resume event"
    : "Signed authorization event";
  if (!plan.parents.includes(parent) || !Object.hasOwn(next, parent)) throw Error("Unknown intake route");
  const workers = parent === "advisory-intake" && plan.advisoryPrivate
    ? plan.privateAdvisory.workflows : plan.workflows;
  const path = [entry, ...Object.values(workers).map(worker => worker.name)];
  if (outcome === "clear") path.push(next[parent]);
  if (outcome === "review") path.push("Pause for maintainer review");
  if (outcome && !Object.hasOwn(plan.decisions, outcome)) throw Error("Invalid intake result");
  return path;
};
