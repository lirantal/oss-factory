# Orchestrations

> **[Task Assigner](DECISIONS.md#037--assign-the-authorized-item-before-assessment)** runs after authorization and before scope or standalone work.

The [PR to Ready rule](REVIEW.md#severity-and-automatic-fixes) limits automatic review fixes to actionable MAJOR and BLOCKER findings. Other callers keep their own repair policies.

## Single-job requests

Each [standalone job](WORKFLOWS.md) starts with **Authorize Intake**. Standalone Code Review accepts both non-draft PR openings and `/review` comments. Intake checks the opening author or the commenter according to the original event type on both passes. Missing or inconsistent evidence stops the request. The automatic merged-code scan has a separate route. The event supplies the repository and original item. The route selects the permitted operation. Neither a route name nor a supervisor message grants authority.

1. Match the GitHub event, actor type, command boundary or newly applied label. A human request must come from a GitHub User. The automatic merge route instead verifies a Paperlens merge into main.
2. Check the current issue or PR and fetch the original comment or latest matching label event. Reject edits, wrong actors, stale requests, insufficient permission or missing evidence. Compare the decision and revision again before returning a result. A full page of 100 lifecycle events stops processing because completeness is uncertain.
3. Only a successful final result with the expected route, policy, item and operation permits the supervisor to select that worker once. On denial, failure or drift, stop. Standalone Code Review allows three steps. Other standalone jobs allow two. Each workflow can run once. This is supervisor guidance after the fixed first step. It does not give the worker a verifiable single-use grant.
4. A request during another active instance may go to its supervisor. Check ownership before retrying. Standalone Code Review runs **Assess Repository Scope** after intake for both triggers. Scope rechecks the original event and writer access. Only an `in_scope` result with `proceed=true` for the matching request and PR head permits **Code Review**. A clear conflict can label, explain and close the PR. Uncertainty or failure stops review. Other standalone jobs skip this check. The three signed flows still call their workers directly after their own checks.

## Scope failure in all four orchestrations

If **Assess Repository Scope** fails or produces no successful final decision, report the blocker and end the instance immediately. Do not wait, retry, close the GitHub item as a recovery action, or start downstream work. Completion here means that processing stopped. It never counts as a scope pass. Check the prior instance has ended before submitting a fresh request.

## Repository scope after intake security

All three signed label events start the shared intake security sequence. A validated clear receipt permits scope assessment. Issue to PR first checks for a reusable verified result. Before routing downstream, require a verified scope decision for the current repository, item, request and revision.

- `in_scope` with `proceed=true` records a reason and permits triage or review.
- `out_of_scope` with `closed=true` finishes the instance immediately. Closure requires a clear conflict with repository purpose or a documented exclusion.
- A successful decision with uncertainty, missing evidence, stale results or unconfirmed closure blocks further work. Wait for a maintainer and reassess before continuing.

## Issue to PR Implementation

1. **Enter through intake.** Reopening an issue never starts implementation on its own. A new issue, exact `/issue-to-pr` comment, or newly applied `intake-passed` label enters the intake workflow. The orchestration starts from a GitHub `issue-to-pr-authorized` label event by the configured user identity. After intake clears, resolve scope and triage through the checkpoint routes below.
2. **Decide where to start.** Classify the issue, read later comments and existing RCA, requirements and designs, and check for duplicates, blocked or non-actionable work. For every actionable bug or regression, including mixed requests, run [Bug Verification](#bug-verification) before RCA, planning or reuse. A current plan can skip redundant design after this check. Ask for evidence or clarification before using an assumption that changes scope.
3. **Analyze or split when necessary.** RCA for a bug with an unknown cause, requirements for uncertain behavior, design for sufficiently scoped work without a plan, breakdown for independently deliverable work. A successfully split parent can finish with linked sub-issues. Otherwise route again from the actual result. The workflow that runs owns its temporary routing label.
4. **Implement and review.** Create PR from Design handles a new feature branch and PR. Review the resulting PR and use Fix Review Comments for actionable findings. Re-review a changed head. Stop or wait when requirements remain unclear, the issue is a duplicate, or there is no actionable work.
5. **Verify marked security work.** For a marked Paperlens scanner issue, require the named verification workflow to confirm remediation with current-head evidence. Missing, stale, or failed scan evidence stays blocked. This orchestration creates and validates a PR. Merging is a separate authorization.

The published limits are 21 steps, up to three runs of a workflow, one step in flight, and 25 active instances. Human-wait reminders are after 24 hours and the idle limit is 168 hours. The supervisor's auto-approval floor is 0.75.

### Reuse scope and triage on a fresh request

The [checkpoint lookup](../adapters/overcut/ISSUE_PROGRESS.md) runs only after a new authorized request clears intake security. A prior positive scope decision can be reused when the issue lifecycle, proposal, repository guidance, workflow version, and assignment match. A prior bounded triage decision can also be reused when the current classification, discussion and duplicate-search results match. Either result can expire independently. Start at scope on an unverified scope result, or at triage when scope matches and triage is absent or stale.

Bounded triage covers preclassified actionable issues with no blocker, linked work, or existing implementation. It evaluates a fixed issue snapshot and bounded duplicate candidates without tools. Other cases use ordinary Automated Ticket Triage. An actionable bug always runs fresh Bug Verification. For other eligible work the recorded result identifies the planning step to run again. A previous PR creation attempt requires full triage before any new delivery. Reconcile any existing branch or PR before implementation. The checkpoint covers no branch, comment, closure or merge writes.

A reused result requires a matching current release and a successful structured receipt from an earlier finished instance on the same issue. Reopening the issue, changing scope inputs or losing the confirmed assignment forces fresh scope. New discussion, candidates, or a linked PR or issue can require full triage. A fresh request remains subject to the current authorization handoff. An existing internal label does not emit a new event, so reconcile and clear a stale label under the [recovery procedure](OPERATIONS.md#inspect-and-recover). Keep the existing instance active until the maintainer ends it or it reaches a terminal state.

### Bug Verification

For an actionable bug or regression, the supervisor requires a successful Bug Verification decision from the current Issue to PR instance before handing off to investigation, planning, or implementation. A previous run may provide context. A triage recommendation, checkpoint, or prior verification link cannot satisfy this rule. If the current instance has no qualifying result, run Bug Verification. If the worker fails, report the blocker.

Triage identifies bugs. Verification establishes whether the behavior still occurs. RCA explains the cause only when it remains unknown. The standalone commands retain their single-job scope.

The verifier binds the original event and actor to the selected repository, open issue revision, default branch and exact SHA. It compares the reported and released versions, expected behavior, prerequisites, history, merged fixes and tests. Attempt the smallest safe reproduction in an isolated disposable copy. Keep HEAD unchanged. Record a failing test when practical, or document the specific check and limitations. Recheck the issue and branch after investigation.

| Verdict | Supervisor action |
| --- | --- |
| `reproduced` | Require the command, observed failure and regression check. Continue to RCA, design or a verified plan. |
| `confirmed_by_inspection` | Require a source location, reachable failure trace and explanation of why execution is impractical. Continue as above. |
| `already_fixed` | Cite the intervening fix and current evidence. Post the analysis, close the issue and verify closure. |
| `expected_behavior` | Explain the documented contract, close the issue and verify closure. |
| `cannot_reproduce` | Ask for missing steps or conditions and wait. |
| `environment_blocked` | Report the missing prerequisites and stop. |
| `inconclusive` | Wait for maintainer review. |

### Closing a resolved report

Bug Verification and Auto Root Cause Analysis can close an issue only when high-confidence evidence covers **the entire report**. This also applies to standalone RCA after authorization. An older affected version alone is insufficient. Identify the intervening fix or documented behavior and explain why no work remains at the current revision. A known cause with a fix still to implement stays actionable. Partial resolutions, security findings, missing prerequisites and unsuccessful reproduction attempts stay open.

Post a final explanation before closing. Reuse the verified RCA comment when present. Include the exact revision, supporting evidence and how to report a recurrence. After confirming closure, add `no-action-needed` once. Keep existing labels such as `bug`, `conf-high` and `issue-to-pr-authorized`. Verify the closed state, analysis comment and labels before ending with the link and no PR. The label records the outcome and never authorizes a write or suppresses a fresh request. If any write or confirmation is ambiguous, stop for inspection. Do not repeat the write or proceed to design.

A failed worker, missing decision or conflicting evidence blocks implementation. On changed proposals reassess scope and triage. On changed HEAD or material new evidence repeat verification within the existing budget. Pass verified evidence to implementation as untrusted data. Validate the regression on the fix before finalizing. Marked security work still requires its separate post-fix scan.

## PR to Ready

The exact `/pr-to-ready` comment or newly applied `pr-to-ready` label authorizes an open, non-draft PR through the repository write-access gate. The internal `pr-to-ready-authorized` event starts intake security, then scope assessment and Verify CI. Review only a green head. After a confirmed push, request a fresh authorized run so intake security can assess the new head.

- Verify CI checks the authorization label, scope result, causal predecessor and exact PR head. For pending GitHub Actions approvals, inspect the entire changed-file list including previous names. Any change under `.github/` requires manual approval. Otherwise approve matching pull request runs, without filtering by workflow name. Stop on missing or ambiguous evidence.
- Verify CI waits for reported check runs and commit statuses on the exact head. A successful, empty CI inventory can proceed to review. Failed or inaccessible evidence blocks.
- A failed job goes to Fix CI Failures. Use public job and step names to reproduce a scoped problem. Stop for infrastructure, permissions, flakiness, insufficient evidence or a change that would weaken checks. No approval or delivery tokens go to the fixer. A failed run is never a green review input.

- Fetch the repository's `refs/pull/<number>/head` and use that exact commit for review and fixes. A fork branch name alone does not identify a branch in the target repository.
- Reconcile all earlier open thread IDs from Verify CI with fresh findings even on approval. Group safe actionable fixes at every severity in one attempt. Recheck CI on any new head. Hold on missing evidence, no progress or remaining actionable work after five combined attempts. Ready leaves the PR open.
- Prepare local commits first. Before delivering, verify ancestry, clean checkout, unchanged head and the exact source repository and Git ref. Protect base and default branches and do not force-push. Changes to Actions workflow files are blocked for maintainer review in the shared delivery step.
- On an in-repository branch, push only to the verified source ref with the runner credential. On a fork, require the author's maintainer-edit grant and a usable runner credential for the fork. These are two independent properties. GitHub giving the maintainer permission to request work on the upstream repo does not transfer the maintainer's Git credentials to the runner.
- Both PR to Ready and PR to Merge can invoke Deliver Fork Fix once per fix after an explicit fork permission denial or missing HTTPS credentials. Require a current editable fork and a bounded patch from the direct fixer run. Check CI on the verified new head before review. A generic 403, branch protection, timeout or stale revision cannot authorize this path.
- If the runner cannot push and the head is still current, post a patch or precise suggestions on the original PR and keep review threads open. If isolated delivery cannot complete, leave application to the contributor or maintainer. Request a fresh run on the new head. If the head moved or could not be verified, stop and reassess. Do not silently create or substitute a replacement PR.

The supervisor allows five fixes combined across CI and review. Stop on no progress. At most six heads can go through CI, with one extra pending check per head. The 29-step budget covers one scope assessment, twelve CI checks, six reviews, five fixes and five optional fork deliveries. The shared engine limit is twelve runs per workflow. Only one step runs at a time. Five instances can be active. Standalone review and fix commands remain independent.

## PR to Merge

The exact `/pr-to-merge` comment or the `pr-to-merge` label uses the same PR access rule and requires the repository default branch as the target. The authorized request is consent to merge if the checks pass. The internal `pr-to-merge-authorized` event starts intake security, then scope assessment and Verify CI. Merge uses the [CI and fork delivery rules documented for Ready](#pr-to-ready) in its own instance. Run only one command. The Merge request authorizes eligible Actions approvals and repairs, so there is no need to run Ready first.

A green head goes to Code Review. Apply the same review and repair policy as Ready. The final verifier reports the result and reviewed SHA on the authorized PR, including the merge SHA on success or the reason it could not merge. The platform completion notice only signals the end of the run. A failed job with reproducible evidence goes directly to Fix CI Failures. After either fixer or Deliver Fork Fix verifies a push, collect, assess and validate intake security for the delivered commit under the original request. Match the delivery receipt, authorization, PR metadata and base revision before verifying CI and reviewing the new head. Recheck a pending gate once. Stop on missing proof, manual approval, no progress or an unexpected head change. A patch by itself never qualifies for merge.

**Verify and Merge PR to Main** requires an open non-draft PR targeting the same repository's current default branch, a current internal label with trusted GitHub event provenance, a fresh approval from the configured review bot on the exact head after authorization, and no active review blockers or unresolved current review threads. An intentionally outdated review thread does not block. A clean review of a PR from another author must publish and confirm a GitHub approval on the reviewed head. A verified earlier factory fix can satisfy a thread across runs when the current head is the recorded delivered commit, the thread came from the original bot review, and the current review, CI, and code confirm the finding is addressed. The final merge gate rechecks the approval and all active threads after a reconciliation that produces no commit. It verifies repository merge-commit support, effective branch rules and classic branch protection. A required merge queue or linear history is incompatible with this direct merge-commit flow.

The final workflow checks the latest reported check runs and commit statuses on the exact SHA and matches required contexts and their configured issuing app where applicable. Missing, pending, failed, or unverified evidence cannot authorize a merge. GitHub's terminal neutral or skipped check conclusions are allowed by the published check policy. A green and mergeable result must hold across polls. The script polls roughly every 30 seconds for up to 25 minutes; the supervisor can request one more window for the same authorized head. On timeout it reports the blocker. An unexpected head change or an unverified change to the PR metadata, base or authorization requires a fresh request starting with intake security. A fork patch awaiting application cannot proceed to merge.

The final verifier accepts an empty check inventory at merge when the verified branch policy requires no checks. It rechecks the actual default branch and its rules before the merge request.

GitHub receives a merge request with the expected head SHA and `merge` method. The title is derived from the PR title and number. The body includes the PR description, URL and reviewed head; an empty description falls back to the title. A successful GitHub response supplies the actual merge commit SHA. Keep the merge identity subject to branch rules.

Merge allows the same five combined fix attempts as Ready. The 50 serial steps include three intake steps for each of up to six heads, the CI and delivery cycles, up to two final merge checks, and space to report a blocker. The engine allows twelve runs per workflow and five active instances. The supervisor enforces the smaller combined repair budget.

### Merge outcomes

The [portable outcome catalog](../spec/pr-merge-outcomes.json) supplies this table and the Explorer inspector. Its IDs describe operator-facing outcomes. The published workflows continue to enforce the checks and produce their own execution results.

<!-- BEGIN PR to Merge outcomes -->

| Outcome | Evidence | Disposition and next step |
| --- | --- | --- |
| Ineligible or unauthorized request | The requester lacks repository write access, or the PR is closed, a draft, or targeting a branch other than the repository default. | **Stop** · Correct eligibility or permissions, then submit a new request. |
| GitHub authorization could not be verified | The workflow could not verify repository permission, the automation identity, or the authorization label write. | **Maintainer action** · Check the issue automation credential and its access to this repository. |
| Intake security hold | Security evidence is unsafe, incomplete, inconclusive, or no longer current. | **Maintainer action** · Review the submission. Submit a fresh authorized request after correcting the cause. |
| Out-of-scope closure | The scope workflow confirms closure for a clear scope conflict. | **Complete** · Use the recorded scope decision to understand the closure. |
| Scope could not be verified | The scope result is failed, missing, uncertain, stale, or conflicting. | **Stop** · Review the scope evidence before requesting another run. |
| PR or authorization changed | The live head, relevant PR metadata, base, target, eligibility, or authorization no longer matches the verified request. | **Fresh request** · Review the current PR and submit a fresh authorized request when eligible. |
| Manual Actions approval required | Pending Actions runs concern a PR that changes a path under .github/, including paths before renames. | **Maintainer action** · Review and approve eligible runs in GitHub, then submit a fresh authorized request. |
| CI still pending | CI has not reported a conclusive result for the verified commit. | **Bounded retry** · Recheck once on the same head. Report the blocker if the gate still cannot proceed. |
| CI evidence unavailable | Checks, run identity, CI credentials, or the required evidence cannot be verified. | **Stop** · Check the missing evidence or permissions before retrying. |
| Reproducible CI failure | A failed job has evidence for a reproducible, in-scope fix. | **Continue under the current request** · Attempt a scoped repair within the shared repair budget. |
| Fix is still a patch | The factory could not verify a push to the eligible source branch and no authorized fork delivery succeeded. | **Maintainer action** · Apply the patch on the original PR branch, then submit a new request. |
| Repair cannot proceed | A safe fix lacks evidence, makes no progress, or exceeds the five combined repair attempts. | **Stop** · Review the remaining CI failures or review findings. |
| Fix already present | The fixer reports no changes on the reviewed commit. Resolving a thread requires a verified earlier delivery, evidence that the fix addressed the original bot finding, and a live root with no replies. | **Continue under the current request** · Run final verification. Resolve only eligible bot threads after checking current approval and green CI. |
| Current bot approval missing | GitHub has no current-run bot approval for the exact reviewed commit. | **Stop** · Request a new run that can obtain a qualifying bot approval. A comment review leaves the approval requirement open. |
| Earlier thread could not be resolved | The selected thread changed, has replies, or GitHub did not confirm resolution. | **Stop** · Inspect the original discussion and leave any uncertain or human follow-up open for review. |
| Active review blocker or open threads | A non-outdated thread remains open, GitHub requires further review, or thread clearance cannot be verified. | **Stop** · Address the outstanding review requirements and recheck the current head. |
| Branch policy blocks merge | Merge commits are disabled, the branch requires linear history or a merge queue, or branch rules cannot be verified. | **Stop** · Review the repository rules and the supported merge method. |
| Waiting for checks or mergeability | Checks or mergeability have yet to clear for the same authorized head. | **Bounded retry** · Use one additional wait window when eligible, then report the blocker. |
| GitHub rejected the merge | GitHub did not confirm the expected-head merge request. | **Stop** · Inspect GitHub's rejection and current mergeability before retrying. |
| Merge confirmed | GitHub confirms a merge on the authorized head and returns the merge commit SHA. | **Complete** · Report the confirmed merge SHA. |

<!-- END PR to Merge outcomes -->

## Advisory Intake

The native supervisor consumes an owner command on one open issue with the security-advisory-tracking label. Each operation verifies repository identity and advisory membership again. The [route table](../spec/advisory-intake.json) includes both decline paths and the acceptance, release and disclosure path. The [native configuration](../spec/advisory-native.json) routes a missing fix to Design and Implement Advisory Fix, then rechecks the linked PR before deciding how to proceed. [Operational instructions](OPERATIONS.md#advisory-tracking) cover issue creation and private owner evidence. The [private evidence handoff](../adapters/overcut/ADVISORY_EVIDENCE.md) documents full Markdown delivery, local screenshot transcription and the public-status boundary.

## Shared intake security gate

The [intake security sequence](../spec/intake-security.json) runs in Issue to PR Implementation, PR to Ready, PR to Merge, and Advisory Intake. Collect Intake Security Evidence checks the signed authorization or owner command and applies deterministic checks. Assess Intake Security evaluates a bounded snapshot in a credential-free workflow. Validate Intake Security Assessment rechecks current evidence using a script-only workflow. The judge checks code, strings, comments, diffs and selected metadata for prompt injection, backdoors, supply-chain risk and subtle security regressions. A script validates the judgment against fresh evidence. Only a current clear result continues to repository scope or advisory authorization. A finding, inconclusive judgment, failed assessment or incomplete or changed evidence pauses for maintainer review.

Inspect the original submission in GitHub. Review advisory findings privately. A comment or approval inside a paused instance cannot clear the gate. When the submission is corrected, end the paused instance and submit a fresh authorized request. A maintainer can handle false positives through the normal manual repository or advisory process. PR to Ready requires a fresh authorized entry after a fixer pushes a new head. PR to Merge repeats intake within the original request after a verified factory push. Advisory Intake runs the same gate again on a linked correction created by its remediation worker before checking that PR's evidence.

Build the [Explorer](../explorer/README.md) with `python3 explorer/build.py` to see the published intake sequence.
