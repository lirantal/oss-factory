# Workflow catalog

> **[Task Assigner](DECISIONS.md#037--assign-the-authorized-item-before-assessment)** runs after authorization and before scope or standalone work.

All Code Review callers use the [compiled severity rubric](REVIEW.md#severity-and-automatic-fixes). Ready and Merge consider safe, actionable repairs at all four severities, including earlier unresolved threads.

A slash command is the body of a GitHub comment. The four commands `/issue-to-pr`, `/pr-to-ready`, `/pr-to-merge` and `/scope` take no arguments. The ten standalone job commands accept optional whitespace-separated context, including multiple lines. Treat that text as untrusted input. Each job starts through a [single-job orchestration](ORCHESTRATIONS.md#single-job-requests) that runs Authorize Intake first. A label route matches the label newly added, not the whole label set.

| Workflow | Standalone entry and filter | Output and use |
| --- | --- | --- |
| Authorize Intake | GitHub issue opened; human issue comment `/issue-to-pr`; human applies `intake-passed` | Checks writer access twice. Standalone routes also call this workflow to recheck the requested operation and revision. Emits `issue-to-pr-authorized` on pass. A reopen returns `dispatch=skip` with no label writes. A first opening also records `intake-passed` or `intake-needs-review`. A denied manual request emits no handoff. |
| Collect Intake Security Evidence | First step in the four delivery and advisory orchestrations | Verifies the authorized request and writes bounded evidence to the instance. Uses the read-only GitHub token. |
| Assess Intake Security | Orchestration only | An assessor with no attached secrets evaluates prompt injection, supply-chain risk and security regressions. A script seals its decision. |
| Validate Intake Security Assessment | Orchestration only | A script rechecks the original evidence and consumes a single-use decision. Holds on a finding, missing evidence or stale data. |
| Assess Repository Scope | Exact `/scope` or newly applied `needs-scope` on an issue or PR, including a draft | Checks requester access for standalone use. Rechecks the original PR opening or comment for Standalone Code Review and validates signed handoffs for delivery flows. Returns evidence and a revision-bound verdict. Only a clear conflict permits `out-of-scope`, a comment and closure. |
| Automated Ticket Triage | `/triage` | Product Manager classifies the issue, checks duplicates and missing input, reads posted work, and recommends a next step. Follows a scope pass in Issue to PR. |
| Bug Verification | Issue to PR only | Checks the reported failure against unchanged default branch HEAD and closes fully resolved reports after explaining the evidence. [Routing and stops](ORCHESTRATIONS.md#bug-verification). |
| Generate Requirements | `needs-requirements` added or `/requirements` | Posts requirements and acceptance criteria or `requirements-needs-info`. Senior Developer, System Architect, Product Manager. |
| Auto Root Cause Analysis | `needs-rca` added or `/bug-rca` | Posts evidence and cause, or `rca-needs-info`. Confirms closure when the entire issue is already fixed or working as documented. Conclusive results can apply `conf-high`, `conf-med`, or `conf-low`. RCA Expert. |
| Break Down Ticket | `needs-breakdown` added or `/breakdown` | Posts decomposition, creates independently actionable linked issues, or applies `breakdown-needs-info`. Child issues exclude parent routing and intake labels. Senior Developer. |
| Generate Technical Design Proposal | `needs-design` added or `/design` | Posts a testable design, or applies `design-needs-info`. Senior Developer, Technical Writer, Product Manager. |
| Create PR from Design | `/pr` | Reuses current accepted design, creates a feature branch and draft PR, implements and validates changes, posts progress and finalizes the PR. Backend and Frontend Developers. |
| Code Review | Non-draft PR opened or `/review` | Standalone review requires intake and an in-scope verdict. Fetches exact PR head, plans and reviews, deduplicates findings, publishes a GitHub review. Posts approval for a clear head. Senior Developer, Code Reviewer, Technical Writer. |
| Fix Review Comments | `/fix-review` | Checks the current bot review and selected hunks in Ready. Plans unresolved current findings, prepares local commits on the exact PR head, and pushes to the verified source branch or offers a patch on a confirmed current head. Missing metadata stops delivery. PR Review Fixer. |
| Verify CI | PR to Ready and PR to Merge | Check scope and current revision, withhold approval for `.github/` changes, approve eligible runs and wait for results. Script only. |
| Fix CI Failures | PR to Ready and PR to Merge | Recheck failed jobs, diagnose and fix scoped issues, then verify delivery or prepare a patch. PR Review Fixer. |
| Deliver Fork Fix | PR to Ready and PR to Merge | Verify the direct fixer run and the unchanged editable fork. Apply the bounded patch in a bare repository and confirm one fast-forward. No agents. |
| Authorize PR to Ready | GitHub PR comment `/pr-to-ready` or `pr-to-ready` added by a human | Verifies current target-repo role and PR eligibility, then stamps `pr-to-ready-authorized`. No agent. |
| Authorize PR to Merge | GitHub PR comment `/pr-to-merge` or `pr-to-merge` added by a human | Same access rule as Ready, additionally requires the repository default branch. Creates missing request and handoff labels, then stamps `pr-to-merge-authorized`. No agent. |
| Verify and Merge PR to Main | Orchestration only | Checks authorization, exact-head approval, unresolved threads, rules, CI and mergeability, then calls GitHub with exact SHA and merge-commit method. No agent. |
| Scan Merged Code | PR merged into `main` on `lirantal/paperlens`, or `/security-scan` | Snyk Evo checks the proposed merge SHA against GitHub before checkout, scanning and reporting. Uses scanned revision and stable finding fingerprints to create or update issue evidence, deduplicate, and suppress previously addressed findings when appropriate. |
| Verify Security Fix | `/security-verify` or conditional Issue to PR step | Checks the linked open issue, finding identity and current remediation PR head targeting main before scanning. Checks original finding fingerprint and moved/renamed equivalents, records evidence on issue and PR, and reports verified, persistent, stale, blocked or failed. Secure Coding agent. |

## Temporary issue labels

The orchestration-scoped setting `issue_to_pr_manages_routing_labels` is the string `true` for Issue to PR and defaults to `false`. The selected step replaces the routing family with its own `needs-*` label and clears it when it finishes. It removes stale waiting labels when beginning orchestrated work, reconciles its own waiting label on exit, removes legacy `*-complete` labels, and preserves unrelated labels. Read, write only changes, and verify. Outputs and comments establish completion. Standalone Triage can apply `needs-rca` for bugs or `needs-requirements` for features when work is substantial. Missing information uses `needs-info`, and security classification can use `needs-cve-remediation`.

The four standalone routing label triggers remain useful for on-demand work. Orchestration routing chooses the next step from outcomes. A posted design can be reused after someone runs Design independently and later requests Issue to PR.

## Agent capabilities

The catalog lists worker roles, while session coordination is provided by the runner. Keep merge and authorization credentials out of agent execution. Reproduce tool permissions and scope as well as prompts. The adapter inventories all registered roles and records which workflows actually reference them.


## Issue to PR checkpoints

After a current clear intake security receipt, Check Issue to PR Progress reads the same issue's Overcut run history. It can reuse a verified scope or bounded triage result when the corresponding inputs are current. Assess Preclassified Issue evaluates bounded evidence without tools or a history credential. The normal scope and triage workflows handle missing or stale evidence, and a bug still needs fresh Bug Verification.

The checkpoint lookup needs a project-scoped read-only history credential. The current factory uses the existing Overcut fork-delivery token as a documented Owner-access exception. Its reach and the isolated script attachment are recorded in [Access](ACCESS.md) and [Security](SECURITY.md#issue-to-pr-history-access).
