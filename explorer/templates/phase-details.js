// Human explanations supplement the snapshot's declared transitions.
// These descriptions never add a worker to an orchestration.
window.phaseDetails = function (snapshot, {W, R, issue, flow, binding, links}) {
  const summary = [
    "Three GitHub events share one authorization workflow. Only a verified label starts Issue to PR.",
    "Scope runs first. Triage can route to analysis, use an existing plan or send an existing PR directly to review.",
    "Verify bugs before RCA, design or reuse. Other issues can skip verification. The supervisor reassesses the issue after each result and reuses current work.",
    "One workflow carries the design through a draft, implementation, validation and delivery.",
    "Review the exact head, address findings and verify marked remediations. Completion leaves the PR open.",
  ];
  const handoff = snapshot.intake.handoffLabel;
  const extra = [
    [
      [handoff, 1],
      [
        "Reopened issue",
        "Skip automatic intake. Require a fresh explicit request after reopening.",
      ],
      [
        "Automatic intake denied",
        "Apply " +
          snapshot.intake.reviewLabel +
          ". Do not start Issue to PR.",
      ],
      ["Advisory tracking issue", "Skip ordinary intake without changing labels or assignees."],
      ["Command or label denied", "No authorized handoff."],
    ],
    [
      [
        "Verified conflict",
        "Explain and close the out-of-scope issue. End successfully.",
      ],
      [
        "Failed or missing decision",
        "End this instance immediately. Report the blocker. A fresh request is required.",
      ],
      [
        "Uncertain or stale decision",
        "Wait for a maintainer. Do not start triage.",
      ],
      ["Proposal changed", 1],
    ],
    [
      ["Existing implementation PR", 9],
      [
        "Duplicate or no actionable work",
        "Explain and stop. Do not create a second PR.",
      ],
      ["Unsafe or insufficient access", "Stop and report the blocker."],
      [
        "Open question",
        "Wait for a reply, read the latest discussion and resume at the first missing step.",
      ],
    ],
    [
      ["Already fixed or intended", "Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels."],
      ["Cannot reproduce", "Ask for steps and environment details. Verify again after clarification."],
      ["Environment blocked", "Report missing prerequisites and stop."],
      ["Inconclusive or stale", "Wait for review or repeat verification on the current revision."],
    ],
    [
      ["One deliverable", 7],
      ["Several deliverables", 6],
    ],
    [
      ["No remaining work", "Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels."],
      ["Needs a design", 7],
      ["Current plan available", 8],
      ["Evidence missing", "Wait for input."],
    ],
    [
      [
        "Usable sub-issues",
        "Finish the parent with an explanation. Each child issue follows its own route.",
      ],
      ["Requirements missing", 4],
      ["Clarification unavailable", "Wait for input."],
    ],
    [["Design blocked", "Wait for the missing decision or stop if unsafe."]],
    [
      [
        "Cannot proceed safely",
        "Explain the blocker. Do not open a duplicate PR.",
      ],
    ],
    [
      [
        "Criteria met · ordinary PR",
        "Complete with a linked PR, summary and validation notes. No merge.",
      ],
    ],
    [
      [
        "Patch pending",
        "Wait for the change to reach the PR before treating it as fixed.",
      ],
    ],
    [
      [
        "Current evidence and checks pass",
        "Complete with evidence linked to the current SHA. Leave the issue and PR open.",
      ],
      ["Findings persist or new blockers", 10],
      ["Stale SHA", 11],
      ["CI pending", "Wait if possible, otherwise stop blocked with links."],
      [
        "Missing credentials, invalid evidence or inaccessible source",
        "Escalate as blocked. Do not loop code fixes.",
      ],
      [
        "No safe remediation",
        "End unsuccessfully with an explanation. Do not close or merge.",
      ],
    ],
  ];
  const originalIssueOrder = W.filter(w => !["collect-intake-security", "assess-intake-security",
    "validate-intake-security", "check-issue-progress", "assess-preclassified-issue"].includes(w.id));
  const remap = target => typeof target === "number" ? W.findIndex(w => w.id === originalIssueOrder[target].id) : target;
  function issueOutcomes(i) {
    const id = W[i].id;
    if (id === "check-issue-progress") return [["Intake receipt rejected", "Pause for maintainer review."]];
    if (id === "assess-preclassified-issue") return [];
    const prior = originalIssueOrder.findIndex(w => w.id === id);
    if (prior < 0) return [["Evidence missing or suspicious", "Pause for maintainer review."]];
    return extra[prior].map(([label, destination]) => [label, remap(destination)]);
  }
  const edges = (i) =>
    !issue
      ? nextSteps(i)
      : [
          ...R.filter((r) => r[0] === i).map((r) => [
            r[2].replaceAll("-", " "),
            r[1],
            true,
          ]),
          ...issueOutcomes(i),
        ];
  function nextSteps(i) {
    const paths = links
      .filter(([a]) => a === i)
      .map(([a, b, when]) => [
        a === 0 && binding ? when : when.replaceAll("-", " "),
        b,
      ]);
    const id = W[i].id;
    if (id === "auto-root-cause-analysis") paths.push(["No remaining work", "Post the analysis, confirm closure and add no-action-needed. Verify the comment and all labels."]);
    if (id === "assess-repository-scope")
      paths.push(
        ["Verified conflict", "End after confirmed closure."],
        [
          "Failed or missing decision",
          "End this instance without downstream work.",
        ],
        ["Uncertain or stale decision", "Wait for a maintainer."],
      );
    if (i === 0)
      paths.push(["Authorization denied", "Stop before downstream work."]);
    if (!binding && i === W.length - 1)
      paths.push([
        "Report result",
        "End the standalone request. No delivery loop starts.",
      ]);
    if (binding && id === "code-review" && flow.id === "pr-to-ready")
      paths.push([
        "No actionable findings",
        "Confirm green checks and review on the same current head. Leave the PR open.",
      ]);
    if (binding && id === "fix-review-comments")
      paths.push([
        "Patch only",
        binding.review.patch === "await-application"
          ? "Wait for application before a fresh review."
          : "Only a qualifying direct fork denial allows isolated delivery. Otherwise stop blocked.",
      ]);
    if (id === "verify-and-merge-pr-to-main")
      paths.push(["Head changed", "Stop for a new authorized request. Recheck scope, CI and review."]);
    if (id === "verify-and-merge-pr-to-main")
      paths.push([
        "GitHub confirms a merge SHA",
        "Record the merge commit and PR URL. Otherwise report unresolved blockers.",
      ]);
    if (id === "verify-ci")
      paths.push([
        "Pending or inconclusive",
        "One pending recheck per head. Stop blocked without current green evidence or actionable failed jobs.",
      ]);
    return paths;
  }
  // Short labels for the canvas. Inspecting a stop opens the full reasons
  // above. A jump can only target an existing route or supervisor shortcut.
  const issueChoices = [
    [["Reopened", "Reopened issue"], ["Advisory tracking", "Advisory tracking issue"], ["Denied or needs review", "Automatic intake denied", "Command or label denied"]],
    [], // Scope uses the shared decisions below.
    [["Existing plan", 8], ["Existing PR", 9], ["Wait or stop"]],
    [["Investigate", 5], ["Design", 7], ["Reuse plan", 8], ["Stop or wait"]],
    [["Design", 7], ["Split", 6]],
    [["Design", 7], ["Reuse plan", 8], ["Closed", "No remaining work"], ["Wait", "Evidence missing"]],
    [["Finish parent", "Usable sub-issues"], ["Clarify", 4], ["Wait", "Clarification unavailable"]],
    [["Use design", 8], ["Blocked"]],
    [["Blocked"], ["PR created", 9]],
    [], // Review's two paths are drawn alongside the workflows.
    [["Patch pending"]],
    [["Findings persist", 10], ["Stale SHA", 11],
      ["CI pending or blocked", "CI pending", "Missing credentials, invalid evidence or inaccessible source", "No safe remediation"]],
  ];
  function choices(i) {
    const paths = edges(i);
    const id = W[i].id;
    let labels;
    if (id === "assess-repository-scope") {
      labels = [["Out of scope", "Verified conflict"], ["Wait", "Uncertain or stale decision"],
        ["Failed decision", "Failed or missing decision"]];
    } else if (["check-issue-progress", "assess-preclassified-issue"].includes(id)) {
      labels = paths.map(([condition, to]) => [condition, to]);
    } else if (issue) {
      const prior = originalIssueOrder.findIndex(w => w.id === id);
      labels = prior < 0 ? [["Maintainer review", "Evidence missing or suspicious"]]
        : issueChoices[prior].map(([label, ...reasons]) => [label, ...reasons.map(remap)]);
    } else {
      // Direct connections already have a caption. Preserve alternate
      // destinations, retries, and stops inside the owning workflow.
      labels = paths.flatMap(([condition, to]) => {
        if (typeof to === "number") {
          if (to === i+1 || (id === "verify-ci" && W[to].id === "code-review")) return [];
          return [[condition.charAt(0).toUpperCase() + condition.slice(1), to]];
        }
        if (["Report result", "GitHub confirms a merge SHA", "No actionable findings"].includes(condition)) return [];
        return [[condition, condition]];
      });
    }
    return labels.map(([text, ...reasons]) => {
      const matches = paths.filter(([when, to]) => typeof to === "number"
        ? reasons.includes(to) : !reasons.length || reasons.includes(when));
      const to = matches[0]?.[1];
      return { text, matches, target:typeof to === "number" ? to : null };
    }).filter(choice => choice.matches.length);
  }
  const clean = {
    "check-ready-evidence": "Recheck CI and leave the PR open.",
    "check-issue-completion":
      "Check issue coverage and any required security proof.",
    "verify-and-merge-pr-to-main":
      "Require fresh approval and run the dedicated merge verifier.",
  };
  const budget = {
    "five-combined-ci-and-review": "Five fixes shared across CI and review.",
    "remaining-instance-limits":
      "Stay within the instance and workflow limits.",
  };
  return { edges, choices, summary: issue ? summary : [], clean, budget };
};
