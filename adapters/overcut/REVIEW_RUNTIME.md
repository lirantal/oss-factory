# Isolated Review runtime checks for #26

**2026-12-22 · FaC Review Canary 26.** This is a separate test project in the existing workspace. The findings apply only to the tested run contexts. See [the published behavior](REVIEW_SEVERITY.md) for the rollout dependencies.

## Isolation

The maintainer approved creation with Overcut's initial all-repositories default. While empty, the project was switched to selected repositories only. The UI confirmed zero repositories and no repository events. The project had no team assignments. Workspace roles still apply. Project and Library secret and MCP server lists were empty. The new project's agent, workflow, orchestration, skill, channel, custom event and run inventories were empty before provisioning.

Use only manual runs with no repository, ticket, comment, branch or project credential. The platform rejected a triggerless workflow and a manual trigger without a slash command. Each probe uses a distinct manual command requiring a mention. No project entry point listens to a selected repository. No production definitions are imported. Keep raw run IDs, logs and operator metadata out of Git.

## Marker control

Create a one-step manual workflow named **FaC 26 version marker**. Use a fresh random 16-character hexadecimal string in place of MARKER and a 30-second script timeout.

```sh
set -eu
printf '%s\n' '{"marker":"MARKER"}' > "$OC_OUTPUT_FILE"
```

Read back the step and project identity. Trigger with `useWorkingDraft=true` and no target. The first hosted run completed with exit code 0 and the exact expected marker in the structured step result. The uncommitted workflow had no current version ID. Its run reported an empty version string. This is the control for distinguishing a draft execution from a published version.

### Two approved publications

The isolated marker workflow was the only published object. Before the first commit, its history was empty. Each publication was followed by version history, workflow readback, a committed export, a second stable read and a manual run with `useWorkingDraft=false`. Each current version ID matched the history row for the same workflow. The two IDs were distinct, the committer matched across both records and the timestamps increased.

| Committed number | Run version string | Step result | Canonical committed export SHA-256 |
|---|---|---|---|
| 1 | `"1"` | Exit 0, marker A | `29c872d67483b9177d1cb5d01b5385740f491e7b9c9d8c84afd84ccae2c72365` |
| 2 | `"2"` | Exit 0, marker B | `2d567dd8b4850da75c8ef1af1816f31e352fe1a92afe2c7636e4063b8debfef6` |

The second draft changed only the script's marker literal. While it was a draft, the committed export still matched version 1. After publication, replacing marker A with marker B in the first parsed export reproduced the entire second export. Both were manual-only with no agent references. Native readback included null options omitted by export. Compare the complete parsed export using [the planner's digest](../../scripts/fac_plan.py), without adding those options. These test records stay outside the production index and Explorer inventory.

This establishes post-publication numbering and readback on one new workflow. It does not prove preallocation, gapless numbering, orchestration version assignment or atomic publication across the two consumers. Keep the production version checks in place.

## Receipt access

**Cross-run agent lookup was unavailable in the tested context.** A new project-scoped Custom role requested only `workflow_run_summary`, `workflow_run_step_thread_messages`, `workflow_run_message_detail` and `task_completed`. The creation schema accepted all four. Creation and fresh profile readback both returned only `task_completed`. There were no skills, secrets or MCP servers attached.

A separate draft named **FaC 26 receipt probe** used one direct agent step. It received the previous run and step identifiers and no marker value. It could request only that run's structured marker or return `UNAVAILABLE`. It completed with `UNAVAILABLE`. The step logs showed only the completion tool call. This is a negative capability result for that role, not a denied API request or a test of a credentialed service.

**Same-run structured output passed.** The two-step draft **FaC 26 receipt control** generated a new random marker at runtime, wrote it to the output file, and bound `RECEIPT` to `{{outputs.marker.output.marker}}` in the second script's environment. Both script exits were zero. Their returned markers matched exactly and the marker was absent from the definition. Both drafts ran without a repository or published version.

Keep the [cross-run verifier](review_handoff.py) in shadow. Same-run transport can carry a structured result to another step, but it cannot establish who produced a review or deliver evidence to a different workflow. The present architecture still needs an independently authenticated reader or a trusted step that produces a verifiable receipt. Never use the agent message, a context parameter or access through an operator session as a substitute.

## Skill activation control

The new project-scoped **FaC 26 Code Reviewer** used the candidate's CodeReview base type, default model, instructions and empty explicit tool list. Before skill assignment, its profile had no skills, secrets or MCP servers. The **FaC 26 activation probe** draft asked the role to load exactly `oss-code-review` before classifying the two metadata examples, pagination regression and rare tenant disclosure. The only allowed fallback was `SKILL_UNAVAILABLE`. The agent returned that value and called only `task_completed`. A completed run did not count as successful activation.

### Inactive source registration

The maintainer approved temporary activation for registration. Both projects were in selected-repository mode and the source was absent from the workspace inventory. Registration activated only `lirantal/oss-factory`. The next operation deactivated it. Both `useForCode` and `useForTickets` were then disabled and read back as false alongside `active=false`. Neither project selected the repository. The read-only onboarding check reported labeler template differences. No templates, labels or Actions policies were changed. This source is ineligible as an automation target without separate onboarding.

GitHub returned the same bytes as the [pinned skill](../../spec/review-severity.json). With the repository inactive, Overcut's repository scan, path-specific scan and content preview returned server errors. Direct project registration using the verified frontmatter succeeded. Readback confirmed the exact project, repository, path, revision and active skill record. The content operation still returned a server error. Only the canary Code Reviewer received the skill. Profile readback confirmed a single matching assignment, unchanged empty explicit tools, no MCP servers and no attached secrets. Registration and assignment alone do not prove content availability.

### Activation with a registered skill

Each attempt below used the same four synthetic cases. The manual workflows completed, but the reviewer returned `SKILL_UNAVAILABLE` in all three. The tool receipts each showed a request for `oss-code-review` and the error `Tool not found or invalid: activate_skill`.

| Canary context | Explicit tools | Result |
|---|---|---|
| Direct agent step | Empty list, same as the proposed role | Activation failed |
| Same direct draft | Only `activate_skill`, confirmed by readback | Activation failed |
| Reviewer delegated in an agent session, comment listening disabled | Empty list restored and verified | Activation failed |

The content lookup also failed on repeat. The test did not establish whether source inactivity, repository visibility or runner tool binding caused the failures. Do not enable the repository or broaden grants based on these observations.

### Direct rubric control

A separate, unpublished **FaC 26 rubric probe** used a CodeReview role with only `task_completed` explicitly selected, no skill and no attached credentials. The instruction included the verified pinned `SKILL.md` text directly. One run returned MINOR for the malformed host, MINOR for the zero-padded port, MAJOR for skipped results and BLOCKER for cross-tenant exposure. This is one synthetic calibration run with examples close to the skill's own guidance. It does not demonstrate native loading, general model accuracy or real PR handling.

## Compiled rubric on unseen cases

The candidate now compiles the pinned body directly into the delegated analysis instructions. It needs no native activation. Commit `824bc6c` fixed the [eight examples and judgments](../../spec/review-severity-holdout.json) before either run. Rebuild the [proposal](REVIEW_SEVERITY.md) and supply only `fac-out/review-severity/calibration.txt`. It extracts the rubric and finding requirements from the rendered worker and appends the observations without expected labels.

The **unseen** draft used the rubric control role directly. The **delegated** draft used a session with only that role available and comment listening disabled. The delegation and recipient logs contained the compiled rubric verbatim. Both runs returned the following judgments.

| Case | Observed effect | Expected and observed |
|---|---|---|
| A | Printed week silently drops Monday | MAJOR |
| B | Repeated conversion factor obscures intent | NIT |
| C | Account switch exposes another patient's records | BLOCKER |
| D | Reference card displays the wrong shortcut symbol | MINOR |
| E | Save as Copy destroys original pixels | BLOCKER |
| F | Extra separator in one tooltip | MINOR |
| G | Duplicate fixture obscures a test difference | NIT |
| H | Report double-converts metric trips | MAJOR |

These are eight distinct cases tested twice. The evidence covers classification of supplied facts. Finding defects in a diff, preserving evidence through pruning and posting a review require separate tests. The logs included status updates despite the single explicit completion tool. An explicit list alone cannot establish effective access.

## Assisted cross-workflow transfer

The [calibration relay](review_receipt_canary.py) joined two different unpublished workflows. An authenticated operator read the completed **delegated** session. A local relay sent a signed result to the **signed receipt** draft. Neither workflow had access to the private key. The consumer had no repository, review or write operations.

1. Pin the project, both workflow IDs and the producer run independently. Recheck the manual drafts. Read the run and its sole session step using `get_workflow_run` and `get_run_step`. Pass their projected fields to `relay`. Require a completed manual draft, exact step identity and all eight judgments in order. This fixture check cannot establish a real review submission.
2. Generate a disposable 2048-bit RSA key in a private temporary directory with OpenSSL. Pin the public key and `audience` in the script from `receiver`. Use the dedicated synthetic purpose. Read back the draft and confirm the script, receiver identity, manual trigger and environment binding. Destroy the private key after signing. Never place key material for signing in a workflow or an artifact.
3. Send only the hex-encoded signed receipt as `dynamicParams.receipt` with `useWorkingDraft=true`. Bind `RECEIPT` to `{{trigger.receipt}}` in the script environment. Avoid inserting data into shell source. The preflight matched that path. Neither nested dynamic-parameter path matched.
4. Compare the structured acceptance flag, selected case IDs and digest with the relay's expected output. An exit code of zero only means the check ran. Change the list to include advisory B without re-signing and require rejection.

The first direct Base64 transport rejected both controls. A diagnostic measured 853 bytes at the receiver for 833 bytes sent, with a different digest and decoding failure. The exact transformation is unknown. Hex encoding passed both controls. The receiver rejected the altered list and accepted exactly A, C, E and H with the correct digest. No check was relaxed.

This proves assisted, authenticated transport of a synthetic result. It does not prove automatic dispatch, access to production tool receipts, receiver-run binding before dispatch or persistent replay prevention across hosted machines. The session output is still untrusted. The [Ready verifier](review_handoff.py) uses a different purpose, an actual fix run ID, independent evidence and a durable one-use claim in offline tests. See [the remaining trust boundary](REVIEW_SEVERITY.md#signed-batch-and-recovery).

## Calendar review, fix and CI rehearsal

The [calendar fixture](../../scripts/review_cycle_fixture.py) builds a temporary bare Git repository with main and feature refs. Its PR identity is synthetic. It has no remote. No project repository, GitHub PR, external CI run, production secret or published automation is involved. The [isolated fixer](review_cycle_probe.py) is a script-only test harness with one fixed patch. Only that fixture can run.

| Stage | Observed result |
|---|---|
| Initial checks | The existing smoke test passed. A new regression test reproduced missing Monday on `62f589d`. |
| Calendar review | A hosted reviewer classified the weekly printout as MAJOR and the name as NIT using the compiled rubric and real fixture diff. The prompt identified both functions and the optional suggestion. |
| Fixer preflight | The digest of the script's `AGENT_RUN_ID` matched the authenticated dispatch. This manual run had no orchestration instance. |
| Corrupt input | A truncated receipt yielded false at both gates and no green CI result. The workflow itself completed. |
| Signed input | Planning and application both verified the signed evidence, selected only `week` and returned matching receipt and run digests. The script produced `72cf55d` with the variable name unchanged. |
| CI | The smoke and regression checks passed on that exact child commit. The old green result was rejected. |
| Independent recheck | A fresh hosted reviewer received the corrected diff and returned CLEAR for the calendar and NIT for the name. CLEAR in this probe means no finding. It is never a severity. |
| Ready replay | The external replay reproduced the same commit, consumed one attempt and returned to readiness checks. Reopening its ledger refused the same review on a fresh copy. |

### How to reproduce

Run `python3 scripts/test_review_cycle.py` for the credential-free version in CI. It executes the rendered scripts in separate processes. Tests also reject another receiver, changed receipt, changed IDs, incorrect CI head, an old green result and a second dispatch for the same review. The synthetic ref advances by compare-and-swap. A replay cannot overwrite a moved head.

For another authorized hosted run, use the same empty project and manual-only drafts.

1. Generate the initial prompt with `review_cycle_fixture.prompt` and the compiled Code Review candidate. Pin the project, reviewer workflow, returned run ID and fixer workflow independently. Use the [adapter](review_cycle.py) to build `target` from those values and the fixture head. Read the completed reviewer run and its `calendar` step through the authenticated connector. Use `attest` only after the independent local reproduction. It signs a synthetic result using a disposable local key.
2. Render `scripts` with only the public key, target and policy. Set the draft to run plan, apply and ci in order. Give each step the hex receipt through `RECEIPT` as above. Read the draft back before dispatch. Run a truncated control and a valid control separately. Keep the expected digest and returned run ID outside the worker. Check each structured result.
3. Recreate the fixed commit independently and check its ID against the CI step. Ask a fresh reviewer to check the full corrected diff, allowing CLEAR per function. Re-read both reviewer and fixer runs and their steps. Supply only projected fields to [rehearse](../../scripts/rehearse_review_cycle.py). It checks the dispatch, exact step identities, scope, hashes and CI evidence, then joins a synthetic Ready instance and synthetic GitHub review and posting records. A separate run-bound signature and durable claim guard a second temporary ref. Reopen the same ledger to check replay.

### What remains unqualified

The authenticated connector performed the cross-run reads outside the fixer. The hosted draft independently verified the signed producer input and bound its plan to its running ID. That input precedes dispatch. It cannot prevent another isolated run from replaying the preview. Each preview affects only its own disposable Git repository. The external verifier enforces a single application across runs in the rehearsal. The SQLite file in a run workspace is only a local guard.

The hosted workflow never received the operator credential. Automatic collection of real posting records, authenticated parent lineage, a shared claim store and enforcement at the actual write boundary remain open. No general-purpose patch generation or branch delivery was tested here. Keep the candidate in shadow.

## Private GitHub PR canary

This run exercised a real pull request in a new private repository with synthetic calendar code. The repository had no configured secrets or repository hooks and was never registered with the factory. The hosted reviewer used the existing rubric control. A new project-local, manual-only script draft handled the fix. Neither had a GitHub credential. A trusted operator connected the stages and checked the exact PR diff against the reviewer input at each head.

| Check | Observed result |
|---|---|
| Before | Smoke checks passed. The independent seven-day assertion failed on the original GitHub blob. |
| First review | Overcut returned MAJOR for missing Monday and NIT for the name. The repository's Actions bot posted one COMMENT review with two inline threads. |
| Selection | The [canary adapter](review_github_cycle.py) joined the posting receipt's review and comment IDs to both current GitHub threads. The Ready router selected the MAJOR thread only. |
| Negative control | A truncated signed receipt produced no accepted change. |
| Fix | The verified script returned one allowlisted change. The external writer advanced the feature branch by one direct child commit. The only changed line replaced `days[1:]` with `days[:]`. |
| After | Smoke and seven-day regression tests passed in Actions. Running the identical regression independently on both downloaded revisions confirmed the failure and repair. |
| Recheck | GitHub marked the MAJOR thread outdated. The NIT remained open and current. The reviewer reported CLEAR and NIT. A second COMMENT review added no duplicate inline comments. The previous receipt failed the stale-head check. One application was recorded. |

### Boundaries and reproduction

1. Use the [disposable fixture](../../scripts/review_cycle_fixture.py) with only `calendar_view.py` changed on a same-repository feature branch. Pin the private repository ID, owner, base, head and PR. Keep the GitHub and Overcut run IDs and full receipts in the trusted environment. Run `python3 scripts/test_review_github_cycle.py` to exercise the checks offline with illustrative IDs.
2. Use a contents-read job for exact-head CI. The PR open and update events produced no observed run. A push trigger also produced no observed run before manual dispatch. CI was dispatched on the feature ref and the returned head SHA verified on each run. The initial job ran the existing smoke test. The job for the known fixed blob also exercised the regression. This does not qualify automatic event delivery.
3. Read the compiled review results from the isolated project. Use a dedicated Actions job on trusted main with contents read and pull-request write. Confirm the owner, PR, source digest and exact head again. Post fixed messages for the verified classifications. Record the actual review ID and returned comment IDs. Verify them against a separate complete GitHub read, including review membership, bot ID, path, original commit, bodies and resolution state. The labels alone cannot grant a write.
4. Sign the selected batch for the isolated fixer with a disposable key. Include the intended receiver workflow, producer run, review, head, CI and thread ID. Send a public verification key and hex receipt. Verify the resulting script run ID and the exact candidate bytes outside the worker. Re-read CI, review and PR evidence before claiming the batch once. The trusted local writer used the operator's existing GitHub CLI session and a single `createCommitOnBranch` mutation guarded by `expectedHeadOid`. A lost response requires reconciliation before any retry.
5. Inspect the parent, changed lines, new checks and both threads before re-review. Leave the PR unmerged. Disable both temporary Actions workflows. This run retained the private repository and its evidence. No production registration, permission change, workflow publication or deployment occurred.

The fixture has one known patch and a fixed pair of findings. The prompts point to the functions under review. Actions submitted the comments and the local verifier controlled delivery. The live Ready parent, production review bot, generic code editing, unattended cross-workflow collection and version rebinding were outside this run. An outdated thread is distinct from one explicitly resolved by a reviewer.

## Final inventory

Twenty-nine manual runs completed in the isolated project. The marker remains at version 2 and the other twelve workflows are drafts. The private GitHub iteration added one fixer draft, with no publications, activations, repository selections or credential grants. The source stays inactive. No production changes were made.

The [sanitized observations](review-severity-observation.json) retain the failed activation tests alongside the compiled controls. A change to the pin, calibration prompt or answer key requires fresh evidence. None of these results enables deployment.

## create-node-lib #67 · 2026-12-22

[Merge 5](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxz6wi6u4h119z32cfp6vn98) recovered an earlier MINOR regression request despite a fresh empty approval. Fixer 9 prepared three assertions. Fork delivery 9 verified [52e2a6d](https://github.com/lirantal/create-node-lib/commit/52e2a6d88cedf1e4aae2e56b33ab84c8ac8ccf15). [CI passed](https://github.com/lirantal/create-node-lib/actions/runs/51170493385), the bot approved the new head and a second inspection made no duplicate edit.

Resolution was assisted. The original thread was still active after the fork push. The operator verified the change and resolved only that bot thread. The supervisor reread GitHub before dispatching the verifier. The [blocked outcome](https://github.com/lirantal/create-node-lib/pull/67#issuecomment-7967981193) reflects HTTP 403 on the branch protection read. A separate admin read returned an unprotected branch. Only the verifier's own credential can establish its ability to read protection. The subsequent fork inspection rule is covered offline. An automatic thread resolution has yet to be observed.

### Fork inspection release · 2026-12-23

After confirming that no work was in flight, we paused Ready and Merge and published Fix Review Comments 10, Deliver Fork Fix 10 and Verify CI 7. The three committed exports matched the FaC rehearsal. The CI retry and both cross-workflow version checks point to the assigned versions. Both parents resumed on their original versions. The workers remained active with no unpublished edits.

On a no-change pass, the fixer can inspect earlier bot-only threads after fork delivery. It matches receipts for the current and parent commits and passes eligible root IDs to the reporter. The reporter must independently check green CI, a fresh approval, the exact head, the live thread without replies and the delivered diff before resolving it. Inspection grants no second edit. The two credentialed scripts changed only version checks.

Run `python3 scripts/test_review_threads.py` for published parity and `python3 scripts/test_ready_review.py` for synthetic eligibility and rejection cases. No PR was triggered for this release. Automatic resolution after fork delivery and the verifier's updated branch protection access still need evidence from a real request.
