// Presentation metadata only. Workflow membership, step order, actions and routes come from the public snapshot.
window.issuePhases = function (snapshot) {
  const ids = [
    "github-issue-intake",
    "assess-repository-scope",
    "automated-ticket-triage",
    "generate-requirements",
    "auto-root-cause-analysis",
    "break-down-ticket",
    "generate-technical-design-proposal",
    "create-pr-from-design",
    "code-review",
    "fix-review-comments",
    "snyk-evo-verify-security-fix",
  ];
  const descriptions = {
    "github-issue-intake": {
      authorize: [
        "Authorize the original GitHub request",
        "Check the original GitHub event, requester, item and repository permission. Reopening an issue does not grant a new automatic request.",
      ],
      route: [
        "Recheck permission and revision before routing",
        "Recheck identity, permission and revision before dispatch. Only an authorized request can emit the internal handoff.",
      ],
    },
    "assess-repository-scope": {
      snapshot: [
        "Verify request and collect target repository evidence",
        "Bind the issue and its revision to evidence about this repository.",
      ],
      assess: [
        "Compare proposed work to repository purpose",
        "Compare the proposal with the project\u2019s purpose and exclusions. The assessment is advisory.",
      ],
      decide: [
        "Validate verdict and enforce scope decision",
        "Validate the final decision and current revision before allowing triage. A missing result ends the instance.",
      ],
    },
    "automated-ticket-triage": {
      "identify-repos": [
        "Identify Repositories",
        "Identify the repository for the issue.",
      ],
      "git-clone": ["Clone Repo", "Check out the project for context."],
      "triage-ticket": [
        "Triage Ticket",
        "Classify the request, look for duplicates and identify reusable work in the issue discussion.",
      ],
    },
    "generate-requirements": {
      "identify-repos": [
        "Identify Repositories",
        "Identify the repository from the request.",
      ],
      "clone-repo": [
        "Clone Repository",
        "Check out the project to inspect existing behavior.",
      ],
      "analyze-ticket": [
        "Analyze Ticket",
        "Find missing requirements and ambiguous acceptance criteria.",
      ],
      "requirements-session": [
        "Requirements Session",
        "Develop a testable description of the intended outcome.",
      ],
      "post-requirements": [
        "Post Requirements",
        "Post the requirements so the supervisor can reassess the scope.",
      ],
    },
    "auto-root-cause-analysis": {
      "identify-repos": [
        "Identify Repositories",
        "Locate the affected project.",
      ],
      "git-clone": [
        "Clone Repositories",
        "Check out the source for investigation.",
      ],
      "rca-session": [
        "Root Cause Analysis Session",
        "Investigate the cause of the failure and identify supporting evidence or open questions.",
      ],
    },
    "break-down-ticket": {
      "identify-repos": [
        "Identify Repositories",
        "Identify the project that owns the issue.",
      ],
      "clone-repo": [
        "Clone Repository",
        "Check out the source to understand the work involved.",
      ],
      "evaluate-ticket": [
        "Evaluate Ticket",
        "Determine whether the work can be split into independent deliverables.",
      ],
      "create-sub-tickets": [
        "Create Sub-Tickets",
        "Create the separate tickets. A usable breakdown can finish the parent.",
      ],
    },
    "generate-technical-design-proposal": {
      "identify-repos": [
        "Identify Repositories",
        "Identify the implementation repository.",
      ],
      "clone-repo": [
        "Clone Repository",
        "Check out the code to ground the proposal.",
      ],
      "create-design": [
        "Create Design",
        "Turn the current requirements and analysis into a technical plan.",
      ],
      "post-design": [
        "Post Design & Open Session",
        "Post the proposal for discussion and pass its link to implementation when ready.",
      ],
    },
    "create-pr-from-design": {
      "identify-repos": [
        "Identify Repositories",
        "Identify the repository that will receive the change.",
      ],
      "clone-repo": [
        "Clone Repository",
        "Prepare a working copy for implementation.",
      ],
      "prep-context": [
        "Prepare Context",
        "Gather the issue, linked design and relevant code context.",
      ],
      planning: [
        "Planning",
        "Plan the changes and validation against the design.",
      ],
      "setup-pr": [
        "Setup PR",
        "Set up the linked draft PR. GitHub checks can begin here.",
      ],
      "implement-changes": [
        "Implement Changes",
        "Apply the planned change to the PR branch.",
      ],
      "validate-implementation": [
        "Validate Implementation",
        "Check the implementation against the design and run relevant validation.",
      ],
      "finalize-pr": [
        "Finalize PR",
        "Finalize the PR with a summary, validation notes and a link to the issue.",
      ],
    },
    "code-review": {
      "git-clone": ["Clone Repo", "Prepare a working copy for review."],
      "checkout-pr-head": [
        "Check out the exact GitHub pull request head",
        "Check out the specific revision under review. Findings belong to this head.",
      ],
      "prepare-review-plan": [
        "Prepare Review Plan",
        "Identify the changes and review areas.",
      ],
      "code-review": [
        "Code Review",
        "Examine the change for actionable problems.",
      ],
      "optimize-review-item": [
        "Optimize Review Items",
        "Refine the findings before posting them.",
      ],
      "submit-review": [
        "Submit Review Results",
        "Submit the review. Actionable findings can trigger a fix cycle.",
      ],
    },
    "fix-review-comments": {
      "git-clone": ["Clone Repo", "Prepare a working copy for fixes."],
      "checkout-pr-head": [
        "Check out the exact GitHub pull request head",
        "Bind the fixes to the current PR revision.",
      ],
      "plan-fixes": [
        "Plan Fixes",
        "Plan changes for actionable review comments.",
      ],
      "apply-fixes": ["Apply Fixes", "Apply the selected fixes."],
      "deliver-fix": [
        "Push verified PR fixes or prepare the patch",
        "Deliver verified changes where permitted or prepare a patch for the contributor.",
      ],
      "report-fix": [
        "Report the push or post the patch on GitHub",
        "Report the push or post the patch. A proposed patch alone does not change the head.",
      ],
    },
    "snyk-evo-verify-security-fix": {
      "clone-repo": [
        "Clone paperlens",
        "Check out Paperlens for verification.",
      ],
      "prepare-target": [
        "Validate exact scan target",
        "Match the original marked issue, remediation PR and current head.",
      ],
      "run-evo": [
        "Run Evo and fingerprint findings",
        "Scan the revision and compare findings with the original issue.",
      ],
      "report-findings": [
        "Verify remediation evidence",
        "Check the evidence against the current SHA and report the result. Stale or inconclusive evidence cannot establish success.",
      ],
    },
  };
  const W = ids.map((id) => {
    const w = snapshot.workflows.find((row) => row.id === id);
    const steps = w.steps.map(({ name: key, action: kind }) => {
      const [name, note] = descriptions[id][key] ?? [key, ""];
      return { name, note, kind, key };
    });
    return { ...w, steps };
  });
  const R = snapshot.orchestration.routes.map((r) => [
    ids.indexOf(r.from),
    ids.indexOf(r.to),
    r.when,
  ]);
  return { W, R };
};
