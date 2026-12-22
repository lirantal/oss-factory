# Review across the three delivery paths

**Design proposal.** Keep one supervisor per delivery request. Share one review pass, including at most one scoped fix. The parent chooses whether and when to start another pass. The existing standalone review and standalone fix commands remain independent requests with their own authorization.

## Severity and automatic fixes

**Published on 2026-12-22 for [#26](https://github.com/lirantal/oss-factory/issues/26).** The [severity policy](../spec/review-severity.json) compiles the pinned [oss-code-review](../skills/oss-code-review/SKILL.md) rubric into each delegated analysis instruction. The reviewer profile and permissions stay unchanged. The skill teaches judgment. Workflow steps still own analysis, pruning, posting and the final submission. All four callers see the shared review changes. Only PR to Ready changes its rule for choosing fixes.

A reliable reproduction answers “does this happen?” Severity answers “who is affected, how badly and how likely is it?” A MAJOR or BLOCKER finding needs a concrete failure scenario, a credible path and user impact. Preserve those details through deduplication. Repetition alone cannot raise severity.

| Highest retained finding | Example | Review event | PR to Ready |
|---|---|---|---|
| BLOCKER | Rare cross-tenant disclosure | REQUEST_CHANGES | Include if actionable |
| MAJOR | Pagination skips a page in normal use | COMMENT | Include if actionable |
| MINOR | Optional metadata validation mismatch | COMMENT | Report only |
| NIT | Clearer name for a timestamp | COMMENT | Report only |
| Verified empty | Complete review with no retained findings | APPROVE | Check readiness evidence |

Normalize input case. Map CRITICAL to BLOCKER with the same evidence requirement, SUGGESTION to NIT and exclude PRAISE. Unknown labels, missing evidence and incomplete submissions are inconclusive. The review event alone never selects a fix.

For [Paperlens #110](https://github.com/lirantal/paperlens/pull/110), runtime validation already rejects malformed hosts and the optional URL is never fetched. Rejecting a valid but unusual `:000001` port also has limited impact. Both are MINOR. Together they consume **zero** fix attempts. If the review also identifies the pagination regression, only that thread goes to the fixer. Reassess the risk if the URL ever controls a network request.

Match the complete, successful bot review to the authorized request, attempt and current green head. Group only actionable, unresolved, current MAJOR and BLOCKER thread IDs from that review into one fix attempt. A high finding that needs human judgment stops automatic repair. The shared five-attempt CI and review budget still applies. An advisory-only result can proceed to readiness checks even after attempt five. A new pushed head goes back to CI. Independent checks, branch protections and the no-merge rule remain in force.

The fixer gets one policy at checkout, used by both the planner and the editor. Ready limits repairs to the verified high findings. Merge, Issue to PR and standalone Fix Review consider all actionable, unresolved, current findings. A MINOR finding can justify a narrow fix, such as a missing regression assertion. Severity alone never obliges the fixer to make an unsafe or speculative edit.

A review comment does not count as an approval. If Merge dispatches a repair and the fixer defers the thread, the unchanged head still lacks a clean review. The final verifier also requires no unresolved current threads. A successful workflow exit cannot satisfy either requirement.

Code Review puts an instance and head marker in the GitHub review summary. The Ready fixer reads the latest matching bot review at checkout and again before delivery. Its scripts check review membership, the current head, severity, evidence fields and changed lines. The agents match the original comment IDs to open threads and assess actionability. The supervisor checks successful submission, sequencing, green CI and remaining attempts. The signed handoff in the isolated canary remains an experiment.

See the [rebuild guide](../adapters/overcut/REVIEW_SEVERITY.md) for the exact skill version, published versions, rollout, recovery and first-use checks.

## Code Review as a shared workflow

The [authored worker](../spec/workflows.json) runs six steps in order. It clones the event repository, checks out the PR head, prepares a plan, analyzes the change, organizes findings and submits the review. The [prompt source](../spec/review-prompts.json) defines the head instruction once for planning, analysis and submission. The optimizer receives the analysis result. Only the submission step is intended to post threads and a final review.

| Caller | Entry evidence | What a clean review means |
|---|---|---|
| Standalone Review | Authorized request and current in-scope PR | End this request. No fixer. |
| Issue to PR | Linked implementation PR | Check issue completion and any required security verification. |
| PR to Ready | Green CI on this head | Check readiness evidence. Keep the PR open. |
| PR to Merge | In-scope PR targeting main with green CI on the current head | Send the current head to the dedicated merge verifier. |

A worker result alone cannot authorize a fix or merge. The caller owns those decisions. The [offline checks](../scripts/test_review_worker.py) compare the requested head with checkout and pre-submission evidence and require one matching successful submission. The saved checkout can fetch a newer head than the caller intended. A successful offline comparison preserves this behavior. Runtime enforcement at the point of posting remains unverified.

## Code Reviewer role

The [role](../spec/roles.json) participates in review analysis, runs optimization directly and joins the final submission session. Planning belongs to the Senior Developer. A change to the role can affect all four callers even when the workflow itself is unchanged.

Run `python3 scripts/compile_role.py` followed by `python3 scripts/compile_role.py --verify`. The [role contract](../scripts/fac_role.py) keeps explicit grants, participants, prompt references and task effects separate. For example, analysis mentions submission because the prompt prohibits it at that step. Empty explicit lists leave inherited permissions unknown. Check each execution context independently before claiming that a role can or cannot perform a particular action.

## Where the phase ends

```mermaid
flowchart TD
    I[Issue with a linked PR] --> R
    C[Ready with green CI on this head] --> R
    M[Merge with verified scope and green CI] --> R
    subgraph Review
      R[Code Review at H] -->|Actionable and within budget| F[Fix Review Comments at H]
    end
    R -->|No actionable findings| P[Parent checks completion criteria]
    R -->|Unclear or unsafe| B[Block and explain]
    F -->|Confirmed push| N[Parent checks new head H2]
    F -->|Patch only| A[Parent handles delivery or waits]
    F -->|Failure or no progress| B
    N -->|Ready or Merge| V[Verify CI at H2]
    V -->|Green| R
    N -->|Issue| R
```

A pass ends at the first result that changes what the parent must do. A hidden retry loop inside Review would let Ready skip CI or lose track of its combined fix budget. An existing review approval and a workflow's successful exit status are insufficient to decide that a PR is ready or safe to merge.

| Parent decision | Issue to PR | PR to Ready | PR to Merge |
| --- | --- | --- | --- |
| Enter | Use the linked implementation PR or a verified existing PR for the issue | Verify scope and green CI on the exact current head | Verify scope and green CI on the authorized PR targeting main |
| No actionable findings | Check issue coverage, PR link and validation notes. A marked remediation still needs security proof. | Recheck latest head and checks. Leave the PR open. | Require fresh approval and send the head to the dedicated merge verifier. Only a confirmed merge SHA finishes the request. |
| Confirmed push | Review the changed head | Verify CI first on every confirmed new head, including fork delivery | Verify CI on the new head, then review before any merge attempt |
| Patch only | Keep the work unresolved until the change lands | Only a qualifying direct fixer result permits one isolated fork delivery. Otherwise end blocked and require fresh authorization after application. | Use the same fork rule as Ready. Stop on an unapplied patch. |
| Limits | 16 steps, 3 visits per workflow | 29 steps, 12 visits per workflow, 5 fixes shared by both fixers | 31 steps, 12 visits per workflow, 5 combined fixes and one additional merge wait window |

These are current path-specific limits. A repeat limit is not an entitlement to that many fixes. For example, three reviews with two fixes may already exhaust the review allowance.

**Two exceptions matter.** A marked Paperlens issue requires successful security verification and applicable checks on the current revision. Stale proof requires another verification. Persistent findings can send the exact blockers back to the fixer, followed by review and verification. This entry is specific to Issue to PR and stays with its parent. Ready and Merge also have a second fixer for CI defects. It shares the budget and fork delivery path but does not enter through Code Review.

## Proposed call contract

No new public trigger, label or credential. A protected caller supplies references to the following evidence, never arbitrary instructions to a privileged consumer.

- Bind the original event ID, actor, authorization purpose, policy version, repository, item and open lifecycle. For Issue to PR preserve both the issue identity and its verified link to the destination PR.
- Bind source repository and ref, base ref and SHA, head SHA, scope evidence, parent instance and version, invocation attempt, producing step and run IDs, and remaining budgets. Ready and Merge must also bind current green CI.
- Return one of `clean`, `pushed`, `patch` or `blocked`, with the reviewed head and trusted evidence references. A confirmed push also needs the resulting head. A patch needs the delivery result and link. Distinguish an inconclusive review from a clean one. Do not transport tokens, raw patches, private findings or commands through the result.
- Before acting, authenticate the producer and predecessor, re-read authoritative state, verify unchanged identity and consume the attempt once. A changed head invalidates old evidence. Ready and Merge stop on an unexplained head change. Both recheck CI before reviewing a confirmed push. A duplicate, cancelled, late or mismatched result must never dispatch another write.
- Keep authorization, fork delivery, CI approval, security verification, counters and merge credentials with the original owners. Agents can propose findings. The caller never treats model text as authority.

## Representation and tests

[Phase definitions](../spec/phases.json) describe membership and caller policies. Order is for display. Actual declared edges remain in [factory.json](../spec/factory.json). The validator compares the three Review boundaries with those edges and the existing adapter inventory. Supervisor-only conditions such as issue reuse and security retries are documented instructions, not guaranteed transitions. The two standalone commands each use only one member of the phase.

Run `python3 scripts/validate.py`, `python3 scripts/test_rebuild.py`, `python3 scripts/test_ci_first.py` and `python3 scripts/test_fork_delivery.py` for structural and synthetic evidence. These tests cannot establish child execution support, branch permissions or atomic delivery.

## Adoption order

1. Keep the current in-instance workflows. Use phase metadata for design and visualization. No runner change is needed.
2. Prefer a reusable group that expands into the same instance and preserves step identities. Check the [adapter feasibility record](../adapters/overcut/review-composition.md) before considering a separate child.
3. If supported, use a disposable read-only PR with no credentials for a review-only experiment. Compare the call and return records with the current path. Exercise duplicate completion, timeout, cancellation, changed head, wrong item and stale attempt. Reject any ambiguous transfer.
4. Before enabling fixes, prove that a new head in Ready goes through CI, a patch cannot cause a second push, and exhausted budgets survive re-entry. Exercise the marked issue exception separately. Test Merge last with writes disabled. A real merge requires a separately selected PR.
5. Stop on any missing evidence. Drain or cancel the experiment, reconcile writes and resume the existing single supervisor only on a fresh authorized request. Do not run two writers in parallel.

## Shadow contract v1

[Phase format 1](../spec/phases.json) adds a pass to the existing Review definition. The checked-in file lists the required keys. [Validation and resolution](../scripts/review_phase.py) reject other versions, extra policy fields, missing evidence, unresolved workflow keys and inconsistent routes. Migrate the former unversioned file by adding the pass and all three caller extensions together. Change interpretation or retire keys only with a new format, explicit key mapping and a reviewed migration diff. Phase order is presentation order. Workflow order within Review identifies the reviewer then the optional fixer. Routes describe runtime edges, including bounded returns. Expansion itself is flat.

The only variable rules in v1 are eligibility (clear, scoped, current actionable findings, optionally requiring reproduction) and Ready reporting (evidence and outstanding checks, optionally with check links). Other outcomes, entry conditions, limits and evidence are safety assertions. Changing them requires contract review. Evidence names refer to the full [handoff checks](SECURITY.md#handoff-contract), never to model-supplied authority. The resolver records source pointers, named consumers, effects, credentials and checks. It cannot validate a live execution.

## Compatibility during migration

[Decision 021](DECISIONS.md#021--separate-migration-from-policy-changes) keeps existing instructions byte-for-byte for the current inputs. The shared contract remains a design and validation boundary. A historical parent may express fewer guarantees in its text. Neither a blocked outcome in the design nor a planner warning adds a runtime gate. Shared eligibility edits and caller-only reporting edits still propagate in either rendering mode. Review the [planner](../adapters/overcut/PLANNING.md) before treating a wording change as a migration.
