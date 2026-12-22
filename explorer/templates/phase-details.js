// Human explanations supplement the snapshot's declared transitions.
// These descriptions never add a worker to an orchestration.
window.phaseDetails = function (snapshot, {W, R, issue, flow, binding, links}) {
  const summary = [
    "Three GitHub events share one authorization workflow. Only a verified label starts Issue to PR.",
    "Scope runs first. Triage can route to analysis, use an existing plan or send an existing PR directly to review.",
    "These are alternative jobs. The supervisor reassesses the issue after each result and reuses current work.",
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
      ["Existing implementation PR", 8],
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
      ["One deliverable", 6],
      ["Several deliverables", 5],
    ],
    [
      ["Needs a design", 6],
      ["Current plan available", 7],
      ["Evidence missing", "Wait for input."],
    ],
    [
      [
        "Usable sub-issues",
        "Finish the parent with an explanation. Each child issue follows its own route.",
      ],
      ["Requirements missing", 3],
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
      ["Findings persist or new blockers", 9],
      ["Stale SHA", 10],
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
  const edges = (i) =>
    !issue
      ? nextSteps(i)
      : [
          ...R.filter((r) => r[0] === i).map((r) => [
            r[2].replaceAll("-", " "),
            r[1],
            true,
          ]),
          ...extra[i],
        ];
  function nextSteps(i) {
    const paths = links
      .filter(([a]) => a === i)
      .map(([a, b, when]) => [
        a === 0 && binding ? when : when.replaceAll("-", " "),
        b,
      ]);
    const id = W[i].id;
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
    const clean = {
      "check-ready-evidence": "Recheck CI and leave the PR open.",
      "check-issue-completion":
        "Check issue coverage and any required security proof.",
      "verify-and-merge-pr-to-main":
        "Require fresh approval and run the dedicated merge verifier.",
    };
    const budget = {
      "five-combined-ci-and-review": "Five fixes shared across CI and review.",
      "two-review-fixes": "At most two review fixes.",
      "remaining-instance-limits":
        "Stay within the instance and workflow limits.",
    };
  return { edges, summary: issue ? summary : [], clean, budget };
};
