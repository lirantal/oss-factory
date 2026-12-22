# Rebuild the review severity proposal

[Issue #26](https://github.com/lirantal/oss-factory/issues/26) changes the [review policy](../../docs/REVIEW.md#severity-and-automatic-fixes). This is an offline comparison against the indexed exports. Production has no new skill, assignment or parameter. No field has transferred to Git.

See [isolated runtime checks](REVIEW_RUNTIME.md) for the separate canary project and the limits of the hosted evidence.

## Reproduce the candidate

Run from the repository root with Python 3, Git and OpenSSL on the trusted host. No service credentials are needed.

```sh
python3 scripts/test_review_severity.py
python3 scripts/test_review_cycle.py
python3 scripts/test_review_github_cycle.py
python3 scripts/compile_review_severity.py --preview
python3 scripts/compile_review_severity.py --verify
python3 scripts/plan_review.py --offline --preview
python3 scripts/plan_review.py --offline --verify fac-out/plan.json
```

Read `fac-out/review-severity/summary.md` and open `fac-out/review-severity/explorer/review.html`. Compare the Ready review and fix steps with `fac-out/explorer/review.html`. The PR artifact `fac-review-preview` includes both projected guides and summaries. Keep the raw plans and definitions local. Rebuild after any input or revision change or after one hour.

The ordinary compatibility comparison should show zero edits on the original baseline. The separate severity plan is deliberately non-deployable. Verification checks reproducibility, including expected dependency warnings. It does not clear them.

| Local candidate under `fac-out/review-severity/` | What to compare |
|---|---|
| `code-reviewer.json` | Identical to the baseline, including skills and tools. |
| `code-review.json` | Analysis, optimization and submission instructions. Check returned counts, canonical labels and thread mapping. |
| `fix-review-comments.json` | Planning and application must use the same restricted thread list. Checkout and delivery stay unchanged. |
| `pr-to-ready.json` | Only the Review pass changes. Check the exact-head CI loop, shared limit and no-merge rule around it. |
| `issue-to-pr-implementation.json`, `pr-to-merge.json` | Parent instructions must match the saved exports. Shared worker changes still reach both. |
| `plan.json` | Inspect `content.paths`, `sources`, `readySpans`, `parameter`, `impact`, `blockers` and `unverified`. |

## Compiled skill source

Use [lirantal/oss-factory at 3f1e26f](https://github.com/lirantal/oss-factory/tree/3f1e26f033a4ef2d19b2d058e6ac36246e633bf6/skills/oss-code-review), directory `skills/oss-code-review`. The [binding](../../spec/review-severity.json) pins the full Git revision and SHA-256 of `SKILL.md`. The compiler verifies the local bytes, removes the frontmatter and embeds the body once in the analysis delegation. Missing or altered content stops the build. There is no runtime import or activation fallback. In a full checkout, verify the source independently before changing the pin.

```sh
git show 3f1e26f033a4ef2d19b2d058e6ac36246e633bf6:skills/oss-code-review/SKILL.md | shasum -a 256
git diff --exit-code 3f1e26f033a4ef2d19b2d058e6ac36246e633bf6 -- skills/oss-code-review
```

Expect `1f59409f7e5eb636d2cddb80c9782df87ccbf8fd16b2b36eac9a26eadbbf01a1`. Preserve the source commit when merging. For a revision, commit the reviewed skill first, then update the binding and examples in a later commit. Rebuild and review the affected callers again.

## Skill qualification on 2026-12-22

GitHub returned the exact pinned bytes. The installed integration can see `lirantal/oss-factory` in its remote repository search. The initial workspace repository list and a targeted search returned no connected source ID for it. Skill discovery and preview require that ID. The [subsequent hosted canary](REVIEW_RUNTIME.md#inactive-source-registration) registered an inactive source and tested direct skill assignment without changing production. Check the resolved bytes before any rollout.

The active Code Reviewer profile matched the saved fields, including empty explicit tools, skills, secrets and MCP servers. The project listed one existing skill and no `oss-code-review`. The CodeReview base role already used tools with empty explicit grants. In Paperlens #110, analysis included file reads and terminal calls and submission produced review threads and a final review. The candidate preserves the whole profile. The plan's `skillQualification.probes` lists minimum checks for each context. Probe names are requirements, never grants or evidence of access.

## Before a separately authorized rollout

1. Re-read published versions, drafts, effective grants and active instances. Resolve the embedded Ready v8 and Fix Review Comments v6 checks in **Verify CI** and **Deliver Fork Fix** as a coordinated dependency change. Recheck their mutual version references against actual assigned versions. Never guess future version numbers or replace the indexed exports with these candidates.
2. Check that each delegated analysis receives the compiled rubric intact and can read the intended files. The [failed activation checks](REVIEW_RUNTIME.md#activation-with-a-registered-skill) explain why the candidate binds at compile time. Confirm optimization and posting retain their restricted tools. Check effective shell, filesystem, network, memory, credentials and posting permissions for each context. No new secrets or repository grants are requested.
3. Qualify the proposed `review_fix_scope` parameter with default `unbound`. Only PR to Ready gets `ready-high`. Issue to PR, PR to Merge and Standalone Fix Review get `existing`. Verify the runner resolves these overrides from the authenticated caller. An absent or inconsistent binding must leave the checkout unchanged.
4. Independently verify the successful submission, bot identity, PR, instance, attempt, current head, green CI and complete mapping of findings to current threads. [The routing function](../../scripts/fac_severity.py) consumes normalized evidence in tests. Its booleans are assumptions supplied by a trusted verifier. A prompt, review body or agent response cannot establish them. Prove that the exact allowed IDs reach both fix steps without substitution or replay. If the runner lacks that transport, implement a deterministic verifier and handoff before enabling automatic writes. Never fall back to all open threads for Ready.
5. Replay the [calibration cases](../../spec/review-severity-cases.json) and unseen examples with the intended binding in isolation. The offline suite tests labeled consequences and routing. It cannot establish model quality. Check a mixed batch, an advisory-only pass after five attempts, a stale head, an interrupted submission and a new push followed by CI. Verify the other callers still work, including standalone review without repair. Follow the [sync procedure](README.md#sync-a-published-change) only after separately approved publication and verification.

To discard this proposal, leave the published definitions untouched and revert the proposal commits in Git. For a future interrupted rollout, stop new dispatches, account for in-flight attempts and compare actual versions and grants before restoring the previous workflows, parent and bindings together. Reconcile embedded checks again and verify activation. Never replay a submission or push solely because a receipt is missing.

## Published dependency checks on 2026-12-22

For each of the seven resources in the [observation](review-severity-observation.json), the project and resource ID matched. Reads before and after committed export agreed, the resource was active with no unpublished edits, and version history mapped the current ID to the number below. The complete parsed exports matched Git. The receipt retains canonical payload fingerprints. This is a historical comparison and must be repeated before rollout.

| Consumer | Embedded checks that would need rebinding | Checks that stay fixed |
|---|---|---|
| Verify CI v1 | PR to Ready v8, Fix Review Comments v6, Deliver Fork Fix v4, Verify CI v1 on a pending retry | Assess Repository Scope v4, Fix CI Failures v1 |
| Deliver Fork Fix v4 | PR to Ready v8, Fix Review Comments v6, Verify CI v1 on the CI repair path | Fix CI Failures v1 |

Code Review v3 is an identity check on the review path in Deliver Fork Fix. Neither script embeds its version. A new handoff verifier must bind the actual review version independently.

[The checker](review_severity_pins.py) locates all ten operands in the saved scripts. Tests replace seven in memory with distinct synthetic versions, reject either stale consumer, and restore both scripts byte for byte. This includes the Verify CI self-check and the mutual references. No later published numbers were inferred.

For a future rollout, drain affected requests and keep dispatch closed across the change. Establish how to reserve or reliably determine the two consumer versions before publication in isolation. With supported version assignment, prepare the whole set, compare actual receipts and script operands, then reopen only after the complete set agrees. A sequential rollout on active routes can strand the next verification or fork push. If version assignment cannot be established, keep this path closed and qualify an alternative such as binding both consumers to one independently verified release manifest. The simulator's overlapping pins are absent from these exact-equality checks.

## What reached the fixer on Paperlens #110

The read-only check on 2026-12-22 followed a completed PR to Ready **v6** instance with three Code Review v3 runs and two direct Fix Review Comments v6 successors. This predates Ready v8. It supplies historical evidence about review submission and linkage only.

| GitHub review | Threads matched | Following step |
|---|---:|---|
| [First review](https://github.com/lirantal/paperlens/pull/110#pullrequestreview-6432513748) | 1 | Fix Review Comments |
| [Second review](https://github.com/lirantal/paperlens/pull/110#pullrequestreview-6432567969) | 1 | Fix Review Comments |
| [Final review](https://github.com/lirantal/paperlens/pull/110#pullrequestreview-6432609040) | 2 | No further fix |

All three submission step outputs were messages without the review ID, head or thread IDs. Only the first orchestration result included a thread ID list. The two direct successors had matching predecessor IDs. The submission step's tool results contained review node IDs and the posting tools returned thread node IDs. All three review IDs and all four original threads matched GitHub, including the reviewed commit, original author, comment body and review membership. The same Bot account authored the reviews and original comments. The first two threads are now outdated. Replaying that history would be unsafe.

### Recheck the evidence

1. From the authenticated instance and current fixer run, follow the sole direct predecessor using `get_orchestration_instance`. Confirm the target, instance, unique step/run IDs and `causedByStepIds`. Join both runs with `get_workflow_run` to check their version strings against the separately approved release. The attempt in this comparison identifies the preceding review run.
2. Use the successful `submit-review` step ID with `get_run_step` and `list_run_step_logs`. Read every page privately. Inspect actual posting and submission tool results and their request targets. A read tool can return prior review IDs too. A message substring, a timestamp, an agent's summary or a supervisor brief cannot prove submission. Confirm stable tool identity, response pairing and completeness before relying on any adapter.
3. Query the exact GitHub PR for the submitted review node, state, author type and ID, commit and all associated threads. Compare the original comments' review IDs, author IDs, commits and bodies to the posting receipts. Match by identity even when batches return out of order. Check resolution and outdated flags again at application. Never retain raw logs, prompt text or PR comments as qualification artifacts.
4. [The offline verifier](review_handoff.py) joins **normalized** independent observations and invokes the existing Ready router. It tests scope, lineage, version, successful submission and the exact set of thread IDs. It needs an independent assessment of finding content and actionability. Compare the stored planning batch with a fresh batch and the plan's exact thread list. A change stops application. The fingerprint compares content and confers no authority.

The existing project has no `review_fix_scope` key. Context parameters are static configuration resolved before execution. An agent override can supersede an orchestration value. Use the parameter only as a cross-check against actual caller identity. Keep attempt-specific IDs outside configuration.

The operator's ability to inspect completed runs does not establish runtime access from a fixer. No collector or credential was attached to either agent. The missing piece is a trusted runtime component that can read the necessary receipts, prove their provenance and completeness, bind the exact validated findings, and enforce the selected batch at both steps. Prefer a narrow verifier that passes only verified IDs and necessary evidence. Avoid giving a model broad run-log access. If the tool result envelope cannot prove its origin, use a deterministic submission receipt instead. Verify a new-head CI cycle and rejection of a replay in isolation before enabling writes.

## Signed batch and recovery

The [private GitHub canary](REVIEW_RUNTIME.md#private-github-pr-canary) verified the scoped edit and CI on a real PR with an external writer. The [calendar rehearsal](REVIEW_RUNTIME.md#calendar-review-fix-and-ci-rehearsal) checks two temporary refs, including a hosted preview and a separately gated local replay. The [hosted transfer](REVIEW_RUNTIME.md#assisted-cross-workflow-transfer) used a synthetic purpose and a manual trigger. The [shadow Ready path](review_handoff.py) has stricter requirements.

- A protected reader supplies independent observations to `issue_fix`. Only a successful `fix_batch` can produce a receipt. The signer stays outside the model, checkout and untrusted execution environment. Use a trusted executable path and a separate pinned verification key. The payload contains the review ID, fix run, sorted thread IDs and a fingerprint covering the release, request, exact head, producer run and evidence. Signatures do not provide confidentiality.
- At planning, `receive_fix` checks the signature, five-minute lifetime, purpose, project, workflow and actual receiver run. Compare against a fresh join. Keep the result outside agent control. At application, repeat the join and use `claim_application` with the stored result and proposed IDs. An expired receipt needs fresh verification. A new signature cannot reset an existing claim.
- The local SQLite test uses a separate connection across retries. A unique claim on both the fix run and review prevents reuse after restart. For a real rollout the trusted component must own a persistent shared ledger, the clock and the final write gate. A failed or uncertain claim stops the operation. If a crash follows a claim, reconcile the target and any pending write before permitting a new attempt. Never delete a claim to force a retry.

A manual trigger assigns a new run ID after dispatch. To bind a real receipt, let an already dispatched fixer request validation using its authenticated run identity. The verifier must resolve the direct predecessor itself and return only the matching batch. Prove this in isolation before considering automatic writes. Prompts, static parameters and the manual canary cannot enforce that boundary.
