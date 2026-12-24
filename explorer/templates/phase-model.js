// Presentation metadata only. Workflow membership, step order, actions and routes come from the public snapshot.
window.phasePlan = function (snapshot, flowId = snapshot.orchestration.id) {
  const flow = snapshot.orchestrations[flowId];
  const { definitions, delivery } = snapshot.phaseModel;
  const binding = delivery[flowId];
  const issue = flowId === snapshot.orchestration.id;
  const lookup = (id) => snapshot.workflows.find((w) => w.id === id);
  // Single-job routes call only their allowed workers, never the shared fix loop.
  const parts = binding
    ? [
        { name: "Intake", workflows: [binding.authorization] },
        ...binding.phases.map((key) => definitions[key]),
      ]
    : flow.allowedWorkflowIds.map((id, i) => ({
        name:
          i === 0
            ? "Intake"
            : id === "assess-repository-scope"
              ? "Scope"
              : "Worker",
        workflows: [id],
      }));
  // The original Issue canvas folds adjacent components into two larger visual groups.
  const blocks = issue
    ? [
        parts[0],
        {
          name: "Scope & triage",
          workflows: [
            ...definitions.scope.workflows,
            ...definitions.triage.workflows,
          ],
        },
        definitions.plan,
        definitions.implement,
        {
          name: definitions.review.name,
          workflows: [
            ...definitions.review.workflows,
            ...definitions.security.workflows,
          ],
        },
      ]
    : parts;
  const ids = blocks.flatMap((b) => b.workflows);
  const groups = blocks.map((b) => b.workflows.map((id) => ids.indexOf(id)));
  const names = blocks.map((b) => b.name);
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
    "bug-verification": {
      baseline: ["Resolve HEAD", "Bind the event and current open issue to the default branch and exact commit."],
      checkout: ["Clone default branch", "Prepare an unchanged checkout of the authorized repository."],
      investigate: ["Check the report", "Inspect intervening changes and attempt a minimal isolated reproduction. Describe a failing regression check."],
      decide: ["Validate evidence", "Recheck issue and HEAD. Only reproduction or documented inspection can proceed."],
      resolve: ["Post final analysis", "For a fully resolved issue, verify the bot explanation before closing. Otherwise leave the issue alone."],
      confirm: ["Confirm closure", "Check the closed issue, bot, comment, revision, no-action-needed and all previous labels."],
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
      baseline: ["Bind the request", "Record the issue, discussion and default branch SHA."],
      decide: ["Check RCA evidence", "Require high confidence, a current explanation and no outstanding work."],
      resolve: ["Post final analysis", "For a fully resolved issue, verify the bot explanation before closing. Otherwise leave the issue alone."],
      confirm: ["Confirm closure", "Check the closed issue, bot, comment, revision, no-action-needed and all previous labels."],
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
  const stepTitles = {
    "snyk-evo-scan-merged-code": {
      "clone-repo": "Clone paperlens",
      "prepare-target": "Validate exact scan target",
      "run-evo": "Run Evo and fingerprint findings",
      "report-findings": "Publish security issues",
    },
    "authorize-pr-to-ready": {
      "authorize-and-label": "Verify GitHub approval and hand off the PR",
    },
    "authorize-pr-to-merge": {
      "authorize-and-label":
        "Verify GitHub write access and authorize merge workflow",
    },
    "verify-and-merge-pr-to-main": {
      "verify-and-merge": "Wait for checks and merge the verified head",
    },
    "deliver-fork-fix": {
      deliver:
        "Verify the direct fixer run and deliver to the unchanged fork head",
    },
    "verify-ci": {
      verify: "Verify scope, approve eligible PR runs and wait for CI",
    },
    "fix-ci-failures": {
      "git-clone": "Clone Repo",
      "checkout-pr-head": "Check out the exact GitHub pull request head",
      "ci-evidence": "Confirm failed jobs on the checked-out public PR head",
      "plan-fixes": "Diagnose failed CI jobs",
      "apply-fixes": "Apply Fixes",
      "deliver-fix": "Push verified PR fixes or prepare the patch",
      "report-fix": "Report the push or post the patch on GitHub",
    },
  };
  const W = ids.map((id) => {
    const w = lookup(id);
    const steps = w.steps.map(({ name: key, action: kind, agentIds }) => {
      const [name, note] = descriptions[id]?.[key] ?? [
        stepTitles[id]?.[key] ?? key.replaceAll("-", " "),
        kind.replaceAll("-", " ") + " · " + w.name,
      ];
      return { name, note, kind, key, agentIds };
    });
    return { ...w, steps };
  });
  const R = flow.routes.map((r) => [
    ids.indexOf(r.from),
    ids.indexOf(r.to),
    r.when,
  ]);
  const links = binding
    ? [
        [
          0,
          ids.indexOf(flow.entryTriggers[0].firstWorkflowId),
          flow.entryTriggers[0].conditions.rules.find(
            (r) => r.field === "label.added",
          ).value,
        ],
        ...R,
      ]
    : R;
  return { W, R, groups, names, binding, flow, issue, links };
};
