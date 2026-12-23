# Review severity and Ready fixes

[Issue #26](https://github.com/lirantal/oss-factory/issues/26) shipped to OSS Maintainer Factory on 2026-12-22. [PR #38](https://github.com/lirantal/oss-factory/pull/38) records the release. The [behavior guide](../../docs/REVIEW.md#severity-and-automatic-fixes) explains the four severities and the shared five-attempt budget.

## Production release

This table describes the original #26 release. See [the shared CI runbook](README.md#publishing-or-recovering-the-shared-ci-path) for the subsequent Merge rollout. The current observation covers eight resources and the checker verifies twelve version operands across the two isolated scripts.

| Resource | Before → #26 | Change |
| --- | --- | --- |
| Code Review | 3 → 4 | Compile the rubric for all four callers, preserve findings through pruning and post canonical labels and evidence. |
| Fix Review Comments | 6 → 7 | Check the selected review and diff in Ready. Preserve existing selection for the other callers. |
| PR to Ready | 8 → 9 | Route only actionable MAJOR and BLOCKER findings to the fixer. Keep advisory feedback visible. |
| Deliver Fork Fix | 4 → 5 | Pin Ready 9, review fixer 7 and Verify CI 2. |
| Verify CI | 1 → 2 | Pin Ready 9, review fixer 7, fork delivery 5 and its own retry at 2. |

Assess Repository Scope 4 and Fix CI Failures 1 stayed fixed. The [observation](review-severity-observation.json) now includes Merge alongside the seven original IDs and payload digests. The [pin checker](review_severity_pins.py) originally covered ten comparisons, seven of which moved. Code Review has no numeric operand in the fork script.

The release kept the selected repository, authorizers, workflow triggers, agents, model and credentials intact. No test PR or fix was initiated in Paperlens. The isolated [GitHub PR rehearsal](REVIEW_RUNTIME.md#private-github-pr-canary) tested a real review, scoped patch and CI with assisted delivery. The deployed path still needs observation on its first normal request.

## How the fixer selects work

Create the project parameter `review_fix_scope` with default `unbound`. Bind orchestration overrides from [the manifest](../../spec/factory.json). Use `ready-high` for PR to Ready and `existing` for Issue to PR, PR to Merge and standalone Fix Review. Check effective values after remapping IDs. Keep mode selection in script environments. An unbound or unknown value fails closed. The parameter is configuration and carries no permission to write.

The deployed string `ready-high` is a legacy identifier for Ready’s receipt checks. Both policy strings now include actionable MINOR and NIT findings. The [compiler](review_threads.py) assembles both parents, the shared fixer, Verify CI, Deliver Fork Fix and the final verifier. Replay their exported scripts with `python3 scripts/test_review_threads.py`, `python3 scripts/test_ci_first.py` and `python3 scripts/test_ready_review.py`.

1. On green CI, read every page of GitHub review threads using the existing pull-request read permission. Expose only unresolved, non-outdated IDs for the exact head. Fail closed on incomplete evidence. This pre-review observation is a routing hint. Live state can change.
2. Combine these IDs with new findings after Code Review, including on empty approval. The fixer checks current threads again before planning and editing. It groups overlapping findings and treats their contents as data.
3. Ready additionally authenticates the latest bot review via the instance and head marker, and accepts candidates from earlier marked bot reviews on that same head. The public REST read is bounded to 100 entries per collection and cannot prove resolution. Match root comment IDs against live open threads. Recheck the run fingerprint and hunk proximity before delivery. Proximity alone cannot establish relevance. Human or cross-head findings without a verified Ready receipt need maintainer review.
4. The report step checks direct pushes. For an earlier fork delivery, checkout matches the current approval and the parent review to this instance, filters unchanged bot roots without replies on modified files and emits only inspection IDs. On no changes the reporter must recheck the live conversation, green CI, approval, exact head and actual diff before resolving a fully addressed bot thread. Patches, human requests and uncertain discussions stay open. If the integration lacks the resolution tool, report the outstanding IDs for assisted resolution. The merge verifier independently checks all active threads. It posts an authorized outcome comment with fixed reasons and the verified merge SHA on success. A comment failure cannot retry a merge. If the generic completion notice is the only message, check the structured result and current GitHub state.

## Reproduce the release

```sh
python3 scripts/validate.py
python3 scripts/test_ready_review.py
python3 scripts/test_review_severity.py
python3 scripts/test_review_cycle.py
python3 scripts/test_review_github_cycle.py
python3 scripts/test_delivery.py
python3 scripts/test_ci_first.py
python3 scripts/test_fork_delivery.py
python3 scripts/compile_review_severity.py --preview
python3 scripts/compile_review_severity.py --verify
python3 scripts/plan_review.py --offline --preview
```

Read `fac-out/review-severity/summary.md` and open `fac-out/review-severity/explorer/review.html`. Expect empty differences for the saved release. The [fixer compiler](review_fix.py) reconstructs the two guard blocks and prompt prefixes from the reviewed worker. The [Review renderer](review.py) binds shared thread handling to Ready and Merge. Rebuilds cannot publish. Git field ownership stays in shadow.

## Compiled skill source

Use [lirantal/oss-factory at 3f1e26f](https://github.com/lirantal/oss-factory/tree/3f1e26f033a4ef2d19b2d058e6ac36246e633bf6/skills/oss-code-review), directory `skills/oss-code-review`. The [binding](../../spec/review-severity.json) pins the full Git revision and SHA-256 of `SKILL.md`. The compiler verifies the local bytes, removes the frontmatter and embeds the body once in the analysis delegation. Missing or altered content stops the build. There is no runtime import or activation fallback. In a full checkout, verify the source independently before changing the pin.

```sh
git show 3f1e26f033a4ef2d19b2d058e6ac36246e633bf6:skills/oss-code-review/SKILL.md | shasum -a 256
git diff --exit-code 3f1e26f033a4ef2d19b2d058e6ac36246e633bf6 -- skills/oss-code-review
```

Expect `1f59409f7e5eb636d2cddb80c9782df87ccbf8fd16b2b36eac9a26eadbbf01a1`. Preserve the source commit when merging. For a revision, commit the reviewed skill first, then update the binding and examples in a later commit. Rebuild and review the affected callers again.

## Skill qualification on 2026-12-22

GitHub returned the exact pinned bytes. The installed integration can see `lirantal/oss-factory` in its remote repository search. The initial workspace repository list and a targeted search returned no connected source ID for it. Skill discovery and preview require that ID. The [subsequent hosted canary](REVIEW_RUNTIME.md#inactive-source-registration) registered an inactive source and tested direct skill assignment without changing production. Check the resolved bytes before any rollout.

The active Code Reviewer profile matched the saved fields, including empty explicit tools, skills, secrets and MCP servers. The project listed one existing skill and no `oss-code-review`. The CodeReview base role already used tools with empty explicit grants. In Paperlens #110, analysis included file reads and terminal calls and submission produced review threads and a final review. The release preserves the whole profile. The plan's `skillQualification.probes` lists minimum checks for each context. Probe names are requirements, never grants or evidence of access.

## Rollout and recovery

1. Confirm the target, all eight committed exports, drafts, active instances and effective scope bindings. Compare candidate paths with the intended change and preserve unrelated edits. Test the [calibration cases](../../spec/review-severity-cases.json) and both delivery paths. Keep owner credentials confined to the existing isolated scripts.
2. Stage full definitions, check validation and compare exported drafts. Publish Code Review. Drain Ready and Merge and pause both entry triggers for the coordinated fixer, Ready and two script publications. Check for an instance that started during the pause. Reconcile any authorization event that occurred while paused before considering a retry.
3. Verify the **assigned** versions against the committed exports and every pin before resuming. If a version differs, keep both parents paused and recompute both scripts with `rebind`, including their future self and mutual checks. Verify again. Never remove a comparison to make the release fit.
4. Restore activation, repeat the reads and [sync the published snapshots](README.md#sync-a-published-change). Check the Explorer and the zero-change FaC comparison. For this release all five exports matched the staged definitions and all seven resources were active without drafts after rollout.
5. On the first natural request compare the bot review, marker and root comment IDs with the current open threads. Verify actionable low-severity repairs, one attempt for an eligible mixed batch and CI on the new head before another review. Check for missing fields, rate limits or unexpected edits. Record only public-safe evidence.

If the gate rejects valid work or scope broadens, pause Ready and Merge, inspect in-flight instances and compare the actual PR head, patches and CI before retrying. Pause other affected callers if the shared review itself regresses. Recover the prior definitions from Git revision `92120a7` or Overcut version history. Republish changed resources as **new** versions and rebind both consumers to the resulting numbers. Restore the previous parameter inventory only after no definition references it. Verify committed exports, active flags, exact pins and zero outstanding drafts before reopening. Reverting Git alone cannot roll back Overcut. Never replay a push or patch with an uncertain outcome.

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

## Signed batch and recovery

The [isolated controls](REVIEW_RUNTIME.md) exercised [signed batches](review_receipt.py) and a separate durable claim in the local rehearsal. These remain experimental. A future independent verifier would need authenticated predecessor and submission records, a fresh comparison at application, a pinned verification key and a persistent claim ledger. The deployed path uses the existing supervisor and the GitHub bot review. It provides no cross-run signed attestation or durable once-only claim.
