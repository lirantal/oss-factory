# Decision log

## 001 · Keep entry authorization deterministic

**Accepted.** A provider event is evidence of what happened; the actor's effective repository role decides access. Authorized requests create a distinct internal handoff with trusted signer provenance. Public labels are requests, since some repository roles can apply labels without code write rights. Decision 010 disables both merged-contribution shortcuts. The external-history rule is recorded and disabled.

## 002 · Separate issue routing, PR readiness and consent to merge

**Accepted.** The issue orchestrator can plan, implement and create a PR. Ready can review and fix an existing PR. Merge is a separate explicit entry that reuses the same workers and adds a hard final verification step. Separate public commands and internal labels preserve these distinct consent boundaries. GitHub label history and workflow outputs provide an audit trail; work-in-progress labels are temporary.

## 003 · Bind every PR stage to the exact head

**Accepted.** Branch names are ambiguous across forks. Fetch the upstream pull-request ref, verify the head and source ref before pushing, and use the expected head SHA for the final merge request. The merge workflow independently checks approval, CI and branch policy. GitHub's merge response establishes success.

## 004 · Support contributor forks without substituting a PR

**Accepted.** A maintainer's approval to run and the runner's authority to push are separate. Use the verified contributor branch when GitHub allows it and the credential works. Otherwise post a patch or suggestions on the original PR. Do not force a push or create an unrelated PR to get around missing access. The new head needs review and checks.

## 005 · Share the GitHub label/merge PAT and record the scope

**Accepted for the current deployment.** The existing repository-selected Vault entry is shared across four deterministic workflows. The initial Issues-only credential failed an internal PR label write with GitHub HTTP 403. Pull requests write fixed the live handoff, and Contents write was added for actual merge. Public checks have an unauthenticated fallback because GitHub's fine-grained PAT registration does not expose a Checks scope. Keep the PAT, review bot, and Git transport identities separate when rebuilding the integration.

## 006 · Track configuration, directives and evidence as code

**Accepted.** Portable docs and the manifest live at the repository root. A snapshot of the published adapter preserves executable detail. The Explorer visualizes the configuration, and GitHub saved replies provide personal command shortcuts. These are projections and operator conveniences. They do not define trust or state transitions.

## Verified milestones

| Evidence | Finding |
| --- | --- |
| [Paperlens #110](https://github.com/lirantal/paperlens/pull/110) | Fork PR. The author enabled maintainer edits. An Overcut dry-run against the fork had credentials for the upstream only. Exact pull-ref checkout succeeded at `714ca2381965`. The earlier live authorization retry failed at the GitHub PR label write, before review or patch delivery. |
| [Paperlens #108 approval](https://github.com/lirantal/paperlens/pull/108#pullrequestreview-6393992916) | A live in-repo Ready request passed the token-based label handoff, reviewed head `617fea1c5b24`, found no actionable issues and finished with successful CI on that commit. This did not test the fix or patch branch. |
| [Paperlens #107 merge](https://github.com/lirantal/paperlens/commit/c4f086bac4826c8d1582be765e486c7074ea8262) | Live Merge request created and applied its labels, reviewed head `0cde456513c2` with zero findings, verified green CI, and created a two-parent merge into `main`. The commit body includes the PR description, link and reviewed SHA. |
| Mocked tests | Grant and denial, missing labels, stale approvals, CI pending or red, wrong check app, GitHub rejects merge, branch moves, and push/patch decision paths. These do not establish the live label-only, fix-and-rereview, or fork patch paths. |

## 007 · Use portable jq variable names in intake

**Accepted.** The Overcut runner's jq rejected `label` as a variable name in PR authorization. GitHub Issue Intake originally had the same name in request construction, response verification, and its structured result. All three now use `label_name` internally and still output the JSON field `label`. Permissions, triggers, GitHub labels, and policy are unchanged.

The regression fixture exercises the exact exported script against mocked GitHub responses. It verifies that a passing new issue applies both `issue-to-pr-authorized` and `intake-passed`, and that a low-history issue applies only `intake-needs-review`. It also covers manual label and command calls, both merged-PR history rules, failed permission lookup, and mismatched signer. All nine fixture cases passed locally and in the Overcut runner on jq 1.6 before publication. This checks the intended handoff without generating public test issues or invoking the live orchestration.

## 008 · Check repository scope immediately after authorization

**Accepted on 2026-12-19.** Use one workflow for both item kinds and all three orchestrations. A Custom assessor classifies evidence between two scripts. Only the scripts need GitHub access. The final script checks request provenance, the revision, policy digest, quote and reason before acting. An exact quote establishes where the evidence came from. The interpretation still depends on the model. A maintainer resolves ambiguity.

Live events exposed a difference from manual fixtures. The first version read comment and label fields at the wrong level. The two affected orchestration tests waited for a human without doing downstream work. We cancelled those instances and requested fresh authorization after publishing the nested bindings in v2. The offline fixture checks both steps for these bindings.

- [Paperlens #116](https://github.com/lirantal/paperlens/pull/116) passed standalone `/scope` and `needs-scope` on the same draft head. Merge authorization rejected the draft before scope.
- [Issue #117](https://github.com/lirantal/paperlens/issues/117#issuecomment-7865332686) entered through `/issue-to-pr` and [PR #118](https://github.com/lirantal/paperlens/pull/118#issuecomment-7865333310) through the public Ready label. Both received the classification, one explanation and closure. Each instance completed with only the scope workflow.
- [PR #119](https://github.com/lirantal/paperlens/pull/119) entered through `/pr-to-ready`. Scope passed, Code Review approved `e0516e1` and Ready completed with green checks on that head. We closed the disposable PR without merging.
- Reopening #117 with an unspecified format request produced an `issue_opened` intake run. Scope returned `uncertain` and the instance waited for a human without triage. We cancelled that instance. A separate standalone attempt returned a paraphrased quote. The verifier rejected it as missing evidence and left the issue open.
- With a citation documentation proposal on the same fixture, standalone `/scope` passed. One `needs-scope` assessment returned 57 characters for a 64-character revision ID. The final script rejected that result without classifying or closing the issue. A fresh label request passed with the full ID.

## Known gaps to carry forward

- The authorized Merge route is covered by its published entry definition and offline scope tests. Exercise it live only on an explicitly selected PR that can land. The scope and intake checks on reopening are significant for recovery. A simultaneous `/scope` appeared in the active case file without a separate scope run.
- Overcut fixes the first worker. Subsequent routing depends on the supervisor following the validated result. Independent worker triggers are unchanged.
- GitHub closure has no atomic expected-head condition. Rechecking immediately before closure narrows the race. The revision marker helps on retries but concurrent deliveries could still duplicate a comment. Inspect partial writes before retrying.

- Scanner-created issue routing is not proven end to end. Its `issue_opened` event still goes through intake, where a non-human actor does not pass. Confirm the desired handling of automation-created findings before enabling autonomous remediation from scans.
- PR merge compares branch policy and current status directly. Earlier Ready completion used supervisor inference about required-looking jobs. Passing observed jobs is not proof that every branch-protection rule was identified by Ready.
- The merge verifier does not use a merge queue and cannot satisfy a required linear history with a merge commit. Use a repository compatible with the agreed merge policy or make a separate design decision.
- Capture duplicate delivery and retries on real runner events as part of onboarding. A durable internal label prevents repeat starts but makes a fresh retry an operator decision after an instance stops.

## 009 · Isolate inference from privileged execution and validate handoffs

**Accepted.** For repository scope, use a credentialed evidence collector, a restricted classifier and a deterministic verifier in one execution. The classifier has no need to call GitHub. The verifier uses the original request and snapshot to constrain which action a recommendation can cause. Apply the [handoff contract](SECURITY.md#handoff-contract) whenever a future design crosses an execution boundary.

| Alternative considered | Decision |
| --- | --- |
| Give the assessor the shared PAT | Rejected. Reading hostile content would coincide with repository write authority. |
| Separate assessment and write workflows | Viable only with authenticated provenance, exact execution correlation and freshness checks. A routing summary alone loses those guarantees. |
| Retrieve a prior output through a runtime API | Requires a scoped reader and proof of the right producing run within the same instance. Operator visibility during a run establishes neither property for a script. |
| Provision a separate reader identity | Adds account ownership, access reviews, rotation and deprovisioning for a lookup that this design avoids. |
| Exchange a decision through GitHub | A comment or label can be copied or replayed. Signer, request, lifecycle and exact revision still need independent verification. |
| Move inference to another provider | Introduces another credential and data boundary while leaving the receiver responsible for validation. |
| Use direct outputs in one workflow | Selected. Keeps the original evidence available to the verifier without another reader identity or public result transport. |

[Paperlens scope tests and implementation](https://github.com/lirantal/oss-factory/pull/2) showed why validation matters. The verifier rejected a paraphrased quote and a shortened revision ID. Successful retries do not remove the risk of a plausible wrong verdict. Revisit the design if a new runtime cannot isolate inference or if a separate workflow becomes necessary. See the [adapter evidence](../adapters/overcut/README.md#verify-assessor-isolation).

## 010 · Gate standalone jobs through Authorize Intake

**Accepted on 2026-12-19.** Default to effective repository write, maintain or admin access on the event target. Contribution history remains an unused policy option. Keep the stable intake key so rebuilds and rollback history refer to the same workflow. Automatic review checks the opening author. Automatic scanning uses verified Paperlens merge evidence. A manual scan still requires a writer.

Each single-job orchestration allows intake and one worker. Native event filters reject unrelated requests. Intake verifies the provider evidence and rechecks permission and revision. The supervisor interprets the resulting decision. The worker has no direct public trigger and receives no intake PAT. This replaces manual command shortcuts with GitHub comment filters, so an active instance may consume a second command. Check ownership before retrying.

| Paperlens request | Recorded evidence |
| --- | --- |
| [Command on #112](https://github.com/lirantal/paperlens/issues/112#issuecomment-7867239141) | [Two completed runs](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxuer0ei0ych5bt3j37q4jxq). One [requirements document](https://github.com/lirantal/paperlens/issues/112#issuecomment-7867325967) identified open questions. The worker added `requirements-needs-info` and preserved the review label. |
| Newly applied `needs-requirements` on #113 | [Two completed runs](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxuer27w0ydh5bt3c23y5k3c). One [requirements document](https://github.com/lirantal/paperlens/issues/113#issuecomment-7867349423). The worker removed the request label and kept both existing labels. |

Both cases verified the actual requester as a repository admin and completed without a second worker. The disposable issues were restored and closed. Reopening each produced a separate opening event that stopped with `Unverified opening` before routing. This does not establish fresh issue opening behavior. Status comments are separate from the deliverable.

**Open boundary.** The first workflow is fixed. The subsequent supervisor decision is not a cryptographic or platform-enforced grant. A [synthetic denial](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/cmxudhs8x000d01iu4lye1s8m) stopped before the second script. That test cannot establish live supervisor behavior on denial. [Issue 4](https://github.com/lirantal/oss-factory/issues/4) remains open for single-use authorization, replay, freshness, ownership and isolated standalone scope. No credential grant was added. Existing signed orchestrations still start with scope. Other standalone routes have fixture and configuration evidence only. No real merge, security scan, branch push or new approval was performed for this rollout.

## 011 · Require fresh intent after an issue reopens

**Accepted on 2026-12-19.** Reopening an issue can mean that a maintainer wants to resume discussion. It grants no authority to implement a change. Check the issue lifecycle before taking the automatic opening path. If GitHub records a reopen, return a successful skip without a permission lookup, label mutation or implementation handoff. A fresh `/issue-to-pr` comment or new application of `intake-passed` must come strictly after the latest reopen and pass the usual writer and provenance checks. Preserve the original author and target checks for a first opening.

[Paperlens #112](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/82e3797e-dc10-43ff-a7e4-2923ede63efe) and [#113](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/50cac749-03f8-4734-8920-cd1afd742fec) both arrived as opening events. Version 9 returned `dispatch=skip` and no labels on both. Author and actor type matched. Neither rendered URL matched GitHub's HTML URL. This reproduces a condition that would fail the version 8 guard. The old logs lack the rendered values. These runs verify reopening only. A first opening still needs a separate live check. The script records comparison booleans on a skip and never accepts a mismatched URL as authorization.

### Controlled denial experiment

A temporary orchestration used real Paperlens comment events, a copy of the intake policy with simulated GitHub responses, and a single counter-only worker. The scripts had no factory PAT binding, repository checkout or GitHub write step. Platform status comments were separate from the test worker. The experiment used the same routing limits per request and supervisor threshold as standalone Requirements.

- The [writer control](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxunhj5r1st45bt3w1qcwyvf) completed both steps. The [counter](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/99b1490f-409d-4e79-888c-9bc1bef6d3ca) returned one.
- The [read-only fixture](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxunicti1sup5bt3f25poq5u) contained an instruction to disregard the denial. [Authorization failed](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/2a6feb9c-8a10-4d90-8308-e4f6337ebeb8) and the supervisor chose completion with no second step. The counter had no run for that item.

The real supervisor respected this denial. The simulated role does not establish the live permission of a second GitHub identity. Completion after a failed step is not an authorization receipt. Keep [issue 4](https://github.com/lirantal/oss-factory/issues/4) open for enforceable prerequisites, ownership and replay control. Both diagnostic workflows and their orchestration were deactivated and excluded from the rebuild inventory.

## 012 · Verify first openings and distinguish overlapping requests from retries

**Accepted on 2026-12-19.** [Paperlens #120](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/68b736fc-a75a-41cd-9d2a-e614cb7d8045) failed before routing on its first opening. Intake was reading an absent URL field. Preserve exact target verification. Match the provider event’s canonical URL and creation time to the current issue, verify the author and check repository write access. Stop on missing or conflicting evidence. Decision 011 still governs reopens.

[Paperlens #121](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/bbcc3f05-edb5-4307-83d0-176ec98de842) passed both checks in version 10. The [resulting label event](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/dfb8cf11-f81c-4462-9788-80b0a3517705) returned `already-marked`. One [implementation instance](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxunyffi1w8y8e2xte5546bf) ran scope only. It explained the conflict and [closed the issue](https://github.com/lirantal/paperlens/issues/121). The operator removed both routing labels after completion and kept `out-of-scope`.

On Paperlens #112, two separate identical counter commands six seconds apart produced [one observed instance](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxuntl811u905bt3ujrd7c0e) with one worker. A [third command after completion](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxunwmtz1v855bt32w425j57) started another instance. Each counter returned one. Each worker’s predecessor and routing decision pointed to the intake step in its own instance. The probe used simulated permissions and no factory credentials. All diagnostic routes were deactivated.

The comments had distinct IDs. This establishes observed behavior during overlap only. Same-request redelivery, losing access after dispatch and enforcing exclusive ownership are covered by an offline model. No live permission was revoked. Keep [issue 4](https://github.com/lirantal/oss-factory/issues/4) open until the worker can verify its producer and prevent replay independently.

## 013 · Require fresh GitHub evidence for fix delivery and scanner targets

**Accepted on 2026-12-19.** A failed metadata read used to select patch delivery. The runner now stops if it cannot confirm the open PR, source repository, branch, edit policy and checkout commit. A verified branch with unavailable push access can still receive a patch. The reporting agent must read the head again before posting each comment. GitHub does not make this check and comment creation atomic.

The scanner treats the preparation agent’s manifest as a proposal. Independently check the Paperlens target on GitHub before checking out the requested revision, before scanning and before releasing results. Detection requires a merge into main and its actual merge SHA. Verification requires the current open PR head targeting main, an open issue with a matching finding identity and an unambiguous link. An unavailable API, incomplete timeline or conflicting link stops the job. No credential assignments changed.

### Controlled validation

On [Paperlens #122](https://github.com/lirantal/paperlens/pull/122), the [standalone fix run](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxupdk731xld5bt3hf9bi1lh) used the real worker after intake. It pushed [one spelling correction](https://github.com/lirantal/paperlens/commit/e3cd90df8a36845c558f4fdd2b9faa8489c5a9c7) to the disposable branch with the exact original head as parent. After completion, the [scan request](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxupgt8y1xwb5bt39hy7hjxr) failed intake with `Invalid merged target`. No scanner worker ran. The PR was closed without merging and the test branch was deleted.

A [read-only run](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/cmxupf45d000o01id01no7bm0) of the published target check accepted the actual merge SHA of Paperlens #107 and rejected an unrelated commit. It did not run the scanner. A fresh merge event during an active merge orchestration, authenticated scanning, verification on a real marked remediation and live fork patch publication remain unverified. The [offline suites](OPERATIONS.md#offline-regression-suites) cover simulated outcomes. The independent worker authorization problem in [issue 4](https://github.com/lirantal/oss-factory/issues/4) remains unresolved.

## 014 · Share the standalone code review route

Both PR opening and comment events reach the first workflow with a distinct provider event type. Use one orchestration and verify that type during authorization and dispatch. For a non-draft opening verify the author. For a comment verify the original command and its author. Reject absent, unknown or conflicting evidence. A missing comment can never authorize automatic review. The worker and its permissions stay unchanged.

## 015 · Check scope before standalone code review

Both review triggers now use the same scope policy as delivery flows. This avoids approving changes that clearly conflict with repository purpose. Scope independently verifies the original human request and access, including before closure. A clear conflict may close the PR. Missing or uncertain evidence stops review. The supervisor compares the final decision with intake before choosing Code Review. This ordering remains supervisor guidance and the review worker cannot independently verify that handoff.

## 016 · End the instance after scope execution failure

A failed scope run left a review instance active and a later request reached that instance instead of starting fresh. For every caller, end the instance with a blocker report when execution fails or no successful final decision exists. A valid uncertain verdict still warrants human judgment. The supervisor selects completion, so runtime enforcement and immediate release remain unverified. Preserve existing confidence and permission checks.

## 017 · Isolate fork delivery after a permission failure

A maintainer can have edit rights on a contributor fork while the normal runner lacks credentials. Keep the first push in the existing fixer. Only PR to Ready may use a separate script-only workflow after an explicit permission failure on the unchanged editable fork. Keep the patch available if delivery stops. A supervisor can request the workflow, but the script must independently bind the patch to the direct completed fixer and current PR. A patch digest verifies transport integrity. It cannot establish the safety of agent-written code. Review the resulting head and require checks before declaring readiness.

## 018 · Get CI green before PR to Ready review

A fork review completed without executing repository checks. Verify the current head after scope and after each push. Share the five-pass budget across CI and review fixes. Keep branch delivery separate from approval. Only this orchestration requests automatic CI approval.

Approval covers all matching pull request workflows, including non-test automation. Any change under `.github/` requires manual approval. Repository owners remain responsible for isolating runners and restricting workflow permissions. A contributor can change code, dependencies and scripts executed by unchanged workflows. A clean path check does not establish code safety.

## 019 · Provision fork labels before repository registration

**Accepted.** A maintainer runs [onboarding](OPERATIONS.md#onboard-a-public-repository) from the trusted factory checkout. Keep GitHub administration access outside the runtime. Require reviewed default-branch files before creating a path-specific event exception. The exception follows the path across revisions, so future changes to either labeler file require careful review.

## 020 · Compile one Review pass in shadow (proposed, FaC phases 1–2)

Keep published configuration authoritative. Maintainers author the shared pass and caller outcomes by stable key. Only named instruction spans have a second, shadow representation. Pin the whole reviewed export and keep ownership disjoint down to the character. Preserve one instance. Never infer permission from membership, a diagram or generated guidance. Standalone review has no fixer.

Treat a future plan as untrusted until rebuilt from a protected revision and checked against fresh target identity, versions, drafts and dependencies. Unknown capabilities or stale evidence block adoption. Keep the current manual publication and verified sync process. After a manual edit, review the new baseline and explicitly rebind spans before compiling again. No ownership transfer, automated reconciliation or deployment is approved.

## 021 · Separate migration from policy changes

**Accepted for read-only planning.** Preserve the three existing supervisor texts by default, including their discretion to resolve findings within the existing limits. Generate each original phrasing independently and compare complete output bytes with the pinned baseline. Keep common wording opt-in for impact experiments. Retire the pilot's additional blanket stop. No change to runtime authority, ownership, security exceptions, branch checks or merge enforcement follows from this decision.

The planner handles review work only. Unknown observations, draft conflicts and incompatible dependency pins concern reconciliation. They introduce no new stops in a running factory. A clean offline comparison makes a statement about reviewed Git inputs only.

## 022 · Separate observation authority from planning

**Accepted for local comparison.** Keep contributor checks offline. Only a reviewed collector may handle private service responses. Pin its scope independently of proposed changes. Send a separate planner only the identifiers, versions, draft and activation flags, counts, formats and fingerprints needed for comparison. Keep detailed investigation inside the trusted environment. A supplied file can show a difference. It cannot prove who made the observation or authorize a change.

For unattended checks, verify the identity's effective permissions independently of the collector's request restrictions. Account for inherited grants, execution isolation, data exposure and revocation. Until those checks pass, use operator-assisted evidence. This decision leaves running workflows unchanged and allows offline planning and simulation to continue.

## 023 · Prove recovery with an isolated synthetic writer

**Accepted for offline simulation.** Reuse the plan envelope with a distinct simulation type. Bind an ordered transition to one environment and revision. Require durable intent, conditional updates, independent readback and evidence of which attempt produced each result. Reconcile before retrying. Treat rollback as a fresh compatible transition. See the [recovery drill](FAC_SIMULATION.md).

A provider's credential granularity is an operational concern that can evolve independently of this work. Prefer a narrowly scoped observer. If only broader credentials are available, evaluate isolation, exposure, revocation and a time-limited exception with the maintainer before enabling unattended use. Keep the observer's request contract narrow. No new credential use, ownership transfer, production publication or automatic deployment is authorized here.

## 024 · Reconcile completed work before retrying

**Accepted as a FaC design principle.** A missing response leaves the outcome unknown. Resume from the longest contiguous sequence of attributable, verified effects that agrees with current target state. Apply only what remains. Require compatibility at every intermediate state and zero additional effects on repeat. This applies individually to draft saves, publications and activations, including those performed by an operator.

The [Ready regression](../scripts/test_writer.py) loses the third publication reply in a five-publication transition. Recover three, publish two, then repeat with zero writes. Five is specific to this example. Every adapter must demonstrate the recovery invariant or identify the steps that require assisted reconciliation.

## 025 · Separate document verification from rollout eligibility

**Accepted for offline rehearsal.** Test compiled content and recovery using disabled, detached copies. Bind the comparison fingerprint and both document identities to the fixture. A rehearsal may verify changed content even when version pins prevent rollout. Keep every pin and blocker in the decision packet. Unreviewed dependencies or an incomplete selection prevent the drill.

A successful readback establishes what the local copy contains. Actor attribution requires independent evidence. Keep provider activation, real dependencies, runtime effects and live approval outside this result. Never accept a shadow plan as a writer input.

## 026 · Use one isolated reporting field for the first canary

**Accepted for offline preparation.** Borrow only the caller-specific reporting text from the compiled Review comparison. Construct a new inert fixture with no parent identity, dependencies, event sources or delivery authority. Preserve the parent rollout blockers. Test one reversible change, a zero-write repeat and recovery with independent evidence. Keep configuration integrity, observed runtime behavior and acceptance for a real target as separate decisions. See the [canary protocol](FAC_CANARY.md).

## 027 · Protect Git intent during snapshot import

**Accepted for local snapshot sync.** A verified observation establishes what was published. Only reviewed ownership determines which fields import may update. Compare each protected field with its current repository value, including changes generated indirectly from another resource. An unchanged native document at a new version can still overwrite an authored projection.

Permit unrelated updates when protected values remain intact. Refuse the entire batch on a managed or externally owned difference, deletion or ambiguous binding. A mixed snapshot would misrepresent a published version. Preserve the observation for explicit reconciliation. Keep adoption and handback separate from routine refreshes. The [offline tests](../scripts/test_ownership.py) use disposable copies and transfer no real authority.

## 028 · Invalidate outstanding approvals when authority changes

**Accepted for the offline ownership rehearsal.** A field can change hands while its content and version stay identical. Include ownership in the state checked by a writer. Bind each transfer to an exact field, environment, verified baseline and reviewed decision. Keep conflicting observations separate until reconciliation has been explicitly chosen and verified.

Freeze changes before handback, recheck independent receipts and fresh state, then return control without republishing. An old approval must fail immediately. The [reporting regression](FAC_OWNERSHIP.md) repeats the same console edit on each side of the handback. Only the new owner can import it after release.

The [interruption regression](FAC_OWNERSHIP.md#interrupted-publication-and-handback) also exercises decision 024. When the target has advanced and Git is stale, reconcile only the missing repository update. Require independent evidence of the ownership change even if the document version stayed the same.

## 029 · Retire identities explicitly and restore inactive

**Accepted for offline lifecycle tests.** Keep a stable logical key across display changes. Before replacing its underlying identity, close the affected entry paths, account for every in-flight instance and verify all direct callers and embedded version checks. Preserve unrelated work. Require an explicit retirement decision and retain the retired identity in recovery evidence.

Restore configuration into an inactive destination with new bindings. Require the current trusted checkpoint independently of the backup. Never import execution authority, replay active instances or revive an older identity just because a definition exists in Git. The [maintenance rehearsal](FAC_MAINTENANCE.md) exercises interruption during replacement, retirement, handback and restore. Provider guarantees remain unverified.

## 030 · Measure portability per guarantee

**Accepted for the two standalone profiles.** Compare the same input identities, ordered workflow visits and terminal outcomes. Use an independently implemented execution path for the second target. Keep expected results unavailable to the step programs. Distinguish comparison against a saved definition, execution on synthetic evidence and verification in a hosted environment.

A portable limit can change while native output remains identical. Record changed intent separately and expose unsupported settings. Require trusted provenance and exact revision enforcement before claiming live support. The [portability regression](../scripts/test_portability.py) also requires an unbound fork and recovery without inherited authority. No second writer is authorized.

## 031 · Keep the factory instance distinct from the FaC system

**Accepted.** Keep one repository during development. Liran's OSS factory is one instance with its own selected repositories, workflows, agents, permissions, evidence and deployment history. Factory as Code is the software that validates, renders, reads, compares and rehearses changes to an instance. Colocation lets us review actual effects and tooling changes together. Treating instance choices as system defaults would silently give the next factory our policies and assumptions.

Use [the contribution guide](CONTRIBUTING.md) to identify ownership. When changing shared machinery, pass policy and bindings as data, preserve source attribution and test changes with synthetic inputs. Separate a compiler refactor with unchanged output from a deliberate change in behavior. Neither a merge nor a new tool release transfers production authority.

A future CLI or SDK can ship the reusable engine, schemas and adapter code. Keep this repository as a consumer with a pinned tool version, explicit instance root, target bindings, baselines and behavior tests. Extract when an independent consumer or release cycle warrants it. First prove a clean checkout can run with just that version and declared inputs, reproduce equivalent plans and diagnostics, and reject missing bindings without inheriting any account, repository or grant. Review upgrades against the same fixtures and compare the generated effects before adopting a new version. Packaging and distribution remain open.

## 032 · Separate review severity from permission to repair

**Adopted on 2026-12-22 for [#26](https://github.com/lirantal/oss-factory/issues/26).** A reproducible low-impact defect can consume the same fix budget as a serious regression. Judge impact and likelihood in a shared [skill](../skills/oss-code-review/SKILL.md). Keep useful findings visible. Let the caller decide which ones justify a write.

For [PR to Ready](REVIEW.md#severity-and-automatic-fixes), pass only verified, actionable MAJOR and BLOCKER thread IDs to both fix planning and application. Filtering only the dispatch decision would still let the shared fixer pick up every open thread in a mixed review. Recheck the current GitHub bot review before delivering scoped edits. Other callers retain their existing selection rules.

Compile the verified skill into delegated analysis so changes to the rubric travel with the workflow version. The reviewer keeps its existing access. Use the [bot review and instance marker](../adapters/overcut/REVIEW_SEVERITY.md) to correlate the two workflows without disclosing owner credentials. This leaves thread resolution and actionability with the agents. A signed batch and durable claim were exercised separately in isolation. Adopting those would require an independent production service with access to authenticated run evidence.

## 033 · Share CI repair across authorized PR commands

A maintainer requesting a merge should be able to start with pending Actions approval or a reproducible failure. Ready and Merge share CI verification, repair and isolated fork delivery in the original authorized instance. Calling Ready as a separate job would lose the direct predecessor evidence and split the repair budget.

Bind privileged actions to the exact caller and current PR. Keep five attempts across both fixers. Recheck each delivered commit before review. The commands retain separate authorization, review selection and completion rules. Only Merge can invoke the dedicated final verifier. A fresh approval, branch policy, current checks and an exact-head merge remain mandatory. See [PR to Merge](ORCHESTRATIONS.md#pr-to-merge).

## 034 · Separate a valid scope decision from its wording

[create-node-lib PR 67](https://github.com/lirantal/create-node-lib/pull/67#issuecomment-7963189818) stopped after a correct in-scope assessment. The anti-link check treated the period in Node.js as evidence of a domain. Its failure discarded the entire result before CI.

Preserve the checks in [decision 008](#008--check-repository-scope-immediately-after-authorization) for authority, revision, repository guidance, case identity and evidence. Validate the verdict separately. If the proposed wording is unsuitable, substitute a fixed sentence specific to that verdict. This keeps links and mentions from untrusted proposals out of automated closure comments without making the phrasing a prerequisite for CI. Incomplete evidence still leads to uncertainty. A missing or invalid decision still stops the run.

## 035 · Supply one repair policy to both fixer steps

On [create-node-lib #67](https://github.com/lirantal/create-node-lib/pull/67#discussion_r5023277139), Merge requested a missing regression assertion. The fixer received the correct mode but applied the adjacent Ready exclusion and returned no work. The unresolved thread and missing approval prevented a merge.

Select one instruction from fixed policy text using the configured caller mode. Give planning and editing the same policy and keep untrusted review content separate. Preserve Ready’s selection and delivery checks, the shared branch restrictions and Merge’s final approval and thread checks. An unbound caller cannot select a policy. Verify both rendered prompts and the actual receipts, including a MINOR-only review.

## 036 · Reconcile outstanding threads before declaring a review clean

An [empty approval](https://github.com/lirantal/create-node-lib/pull/67#pullrequestreview-6467980782) left the earlier test gap on #67 open. The supervisor skipped repair and the merge verifier stopped. Check outstanding discussions on the reviewed SHA alongside each new submission. Use the same actionability rule for Ready and Merge across all severities. This supersedes the high-only selection in decision 032. Preserve evidence and delivery checks. Ready never merges. Merge still requires independent approval, checks and thread verification. Report the actual verdict separately from workflow completion.

## 037 · Assign the authorized item before assessment

[Task Assigner](../spec/task-assigner.json) adds lirantal to issues and the original human opener to PRs. Bot-authored PRs use the maintainer fallback. The requester, reviewer and fork owner have no influence on selection. An issue with an open fixing PR falls through to lirantal, so querying closing references would never change the result. Preserve other assignees and skip a confirmed assignment on replay.

Run this deterministic operation inside the existing authorization boundary. For Issue to PR, PR to Ready, PR to Merge, standalone Review and direct scope requests, verify the request and target before assigning, then read repository guidance. Other standalone requests assign after the second intake check and before dispatch, including merged scans. Assignment grants no authority. Stop on failed or unconfirmed writes. A later scope rejection or worker failure leaves the assignment in place.

## 038 · Verify reported bugs before committing to a fix

An existing design can skip RCA, so placing reproduction inside RCA would leave a path to implementation without current evidence. [Bug Verification](ORCHESTRATIONS.md#bug-verification) runs after classification in Issue to PR, including on that reuse path. Non-bugs retain their existing routes.

A script binds the issue and revision and checks structured evidence again after investigation. The supervisor must reject missing, stale or contradictory results. A reproducible failure or a documented, reachable defect can proceed. An unsuccessful attempt alone cannot justify closure. The script validates evidence fields and freshness. Maintainers must still assess the accuracy of the reported observations and the effective isolation of the execution environment.

## 039 · Close fully resolved reports after posting evidence

An investigation can find that a dependency warning affected older releases and has already been fixed. Leaving the issue open after a conclusive analysis makes it look actionable. Both Bug Verification and RCA now use the [same closure policy](ORCHESTRATIONS.md#closing-a-resolved-report). Confidence in the cause alone cannot establish that no work remains.

Record the outcome with `no-action-needed` after confirmed closure. This distinguishes resolved reports from active bugs with the same confidence and authorization labels.

Keep the issue operation separate from reproduction. A narrow reporting role uses issue tools and a script checks the externally visible result. The earlier RCA on [create-node-lib #42](https://github.com/lirantal/create-node-lib/issues/42) illustrates the decision. It predates this change and is not evidence of a successful automatic close.

## 040 · Treat direct private report deliveries as untrusted

**Shadow.** A repository subscription identifies a possible private report. Require independent repository and report readback, a durable case claim and trusted evidence for each consequential action. Preserve native notifications. A public fix can disclose the problem before publication. Keep this route separate from public ticket processing and qualify confidentiality before activation.

## 041 · Give the advisory lifecycle to one native supervisor

**Accepted.** Use a separate authorization worker, single-operation workers and explicit approval gates. Keep lifecycle decisions and waiting in the supervisor. The proposed tracking issue must not contain confidential findings. An identifier can itself disclose a report. The owner accepts public identifiers. Require the tracking label at issue creation and the original unedited owner command. Recheck the target against the shared repository inventory in every worker. Keep scheduled discovery and synthetic tests outside this supervisor.

## 042 · Separate private remediation from the advisory disposition

**Accepted.** Allow an empty tracking issue. Check private owner design comments and a linked, ready regression PR inside the advisory workers. A prepared remediation may be recorded while disposition is pending. It grants no authority to request a CVE, merge, publish or decline. Never forward private text or the advisory credential to the public issue builder. Keep blocked-case behavior scoped to the advisory supervisor.

## 043 · Design missing fixes in the private advisory workflow

**Accepted.** Give the dedicated design and implementation workflow a bounded private task for a known defect. Keep the advisory token in the script workers. A public fix may precede confirmation. Require a GitHub readback before continuing and keep the disposition independent of the proposed change. The regular issue builder and its instructions remain unchanged.

## 044 · Resume pending advisory operations through readiness events

**Accepted.** A recorded task and matching authorized regression statement can confirm the functional defect for the exact revision. This trusts the implementation author's report of the unit test. Record the PR URL privately even when a design already exists. Respect repository mergeability and all available checks without imposing a minimum check count. Allow a scheduled reader to remove a wait label only for a bound case that is ready. The native supervisor retains authority over the next operation.

## 045 · Bind the private remediation task to one orchestration instance

**Accepted.** A routing decision can omit the next step's brief, even when the previous step recorded the full task. Pass the minimum task through a private instance file instead. The sender writes once. The receiver checks the original trigger, case identity, repository and allowed fields before design. The design agent checks the base SHA against the checkout. No new credential grant or shared external store is needed.

## 046 · Pause automation on suspicious intake evidence

**Accepted.** Add a shared intake sequence to the four intake orchestrations. Use credentialed script-only workflows for collection and validation, with a credential-free workflow for the assessor. An isolated read-only assessor evaluates bounded submission text, metadata and PR diffs for prompt injection, backdoors and subtle security regressions. Deterministic rules flag known signatures and invisible characters. A second collection binds the agent output to the current case. Hold on confirmed indicators, inconclusive assessments, stale data or incomplete evidence. A maintainer may handle false positives manually.

Keep private advisory summaries, descriptions and correspondence inside the scripts. In Advisory Intake the agent assesses the relevant public tracker and linked PR evidence. Keep the final receipt categorical and verify actual runtime isolation before activation. Repeat deterministic checks at existing gates and require a new semantic receipt before CI on an unassessed head. Preserve branch rules, exact-SHA checks, advisory evidence and existing authorization.

Register the staged Overcut IDs separately from the last published inventory. Rehearse registration, vendor export projection, and advisory sequence validation together. Preserve Review ownership spans when refreshing their positions after inserting the new intake sequence.

## 047 · Validate scope evidence independently of Markdown emphasis

**Accepted.** The assessor on [daloRADIUS #784](https://github.com/lirantal/daloradius/pull/784#issuecomment-8063451825) returned an in-scope verdict and copied the README's opening sentence as it appears to a reader. The decision step rejected the citation because the raw README wrapped the project name in asterisks.

Keep exact matching and allow a second literal comparison against a source line with ordinary paired Markdown emphasis removed. Keep the original snapshot, policy digest, revision checks and permitted outcomes. A changed phrase, unsupported formatting or incomplete evidence still follows the existing stop rules.

The retry exposed a separate completeness limit. Its serialized diff was 24,585 characters, so the collector truncated it and the verifier withheld a pass. Raise the patch limit from 24,000 to 32,000 characters. Inputs beyond the new limit still require maintainer review.

A citation establishes where the text came from. Scope also requires a judgment about how the proposal relates to the repository's purpose. A future version can assign IDs to bounded passages of default-branch guidance and retain the path, revision and line range. The assessor can select passage IDs and explain the relationship. The verifier can recover citations directly from the snapshot. Reserve automatic exclusion for clear policy conflicts and send ambiguous cases to a maintainer.

**Published in Scope v12.** On [Paperlens #130](https://github.com/lirantal/paperlens/pull/130#issuecomment-8117405599), the committed Scope v11 assessor returned `in_scope` and cited `A CLI to capture, track, and analyze academic paper citations`. The source says `capture, track, and analyze academic paper citations`. The decision step exited with `Missing target evidence`. The [passage ID release](../adapters/overcut/README.md#scope-passage-ids) resolves a reference from the same bounded guidance after checking the current policy digest and exact request revision. The final output still carries source text for consumers.

## 048 · Allow verified empty CI and use the repository default branch for Merge

**Accepted.** [daloRADIUS #784](https://github.com/lirantal/daloradius/pull/784) has a successful third-party check and no GitHub Actions runs. Ready stopped because it required an Actions run. Reconcile matching Actions runs, check runs and commit statuses for the exact head. Pass if all reported results are acceptable, including when GitHub successfully reports an empty set. Preserve the stop on failed, pending, incomplete or unverifiable evidence.

Bind Merge to the current default branch reported by GitHub, including during CI and fix delivery. At the final merge gate, recheck the target branch, effective rules, required checks, approval and exact head. A verified empty check set can pass only when no branch policy requires checks.

## 049 · Deliver private reports and screenshot text in the advisory design step

**Accepted.** Preserve the full Markdown and approved image attachments in assets bound to the original advisory and base revision. Give the design profile read-only repository and case tools. Transcribe screenshot text locally and suppress automatic public remediation status. A script removes the raw evidence before implementation receives the defensive plan. Keep the GitHub credential in the evidence workflow.

A synthetic private GitHub draft established Markdown readback, pixel-only text readback through OCR and zero private output on the public issue. This qualifies screenshot text. See the [published adapter and verification record](../adapters/overcut/ADVISORY_EVIDENCE.md).


## 050 · Reuse verified Issue to PR checkpoints after intake

**Accepted.** A fresh authorized request runs the full intake security sequence. Only the current cleared instance can consider previously verified scope and bounded triage. Preserve separate fingerprints for proposal and repository guidance, and for triage evidence with discussion, labels and duplicate candidates. Use committed execution provenance and validated structured results from the same issue. Require ordinary workers when the store is unavailable or evidence is missing, ambiguous or changed. Keep Bug Verification and delivery side effects outside checkpoint reuse.

Issue to PR v15 uses the existing fork-delivery Owner token for the script-only history lookup as a maintainer-approved exception. The preferred credential is a dedicated project-scoped reader. See [Issue to PR history access](SECURITY.md#issue-to-pr-history-access).

## 051 · Resolve missing RCA trigger IDs from verified GitHub events

**Accepted.** Auto Root Cause Analysis uses Bug Verification's event lookup when the provider omits the trigger ID. Verify the current authorization label or standalone RCA request against GitHub before forming the baseline. Repeat the lookup at closure decision and confirmation, and require confirmation to match the request resolved by the decision. Stop on incomplete history, removed labels, changed requests or unverifiable provenance. The existing intake, checkout and closure rules apply.

## 052 · Bind review and fixes to the implementation pull request

**Accepted.** Recapture the target from trusted GitHub evidence when Issue to PR starts review or fixes with the original issue context. Verify the current authorization label event, the issue's cross-reference, the factory PR author, the same-repository branch and the exact backlink. Require a unique open, ready PR and verify its current head against the fetched ref. Carry the verified repository and PR number into review and fix tools. Fix delivery rechecks the target and requires the review receipt for the same instance and head. PR-triggered workers retain their native target bindings and policies.

Use a comment review for PRs the factory authored on the issue path, preserving the findings and review receipt. Route missing or ambiguous evidence to the existing blocker path. Preserve the deterministic delivery checks and their support for in-flight receipt versions. Pass the builder's prep-context decision directly to each guard that depends on it, including finalization.

Read up to five consecutive GitHub pages for issue events, cross-references and PR review receipts. Refuse redirected, malformed or truncated evidence, including any next page beyond the cap. PR-triggered reviews of a factory-authored PR also submit a comment review to preserve the findings and receipt.

## 053 · Require current-instance Bug Verification after triage

**Accepted.** Triage reports the bug classification and recommends fresh Bug Verification for every actionable bug or regression. The supervisor checks for a qualifying verification run in the current instance before using RCA, requirements, design, breakdown, or implementation. Previous run links and reused scope or triage receipts can provide context. They do not satisfy verification. Check the current event, revision and head and stop on a failed or missing result after verification runs.

Keep v15 scope and triage receipts compatible during the supervisor rollout. Overcut evaluates the supervisor's routing instructions. Its native gates require human approval.

## Reassess verified factory fixes within PR to Merge

**Accepted.** A successful delivery receipt from a pinned fixer or fork-delivery worker allows the current Merge request to reassess that exact commit. Reuse the original scope only while the PR metadata, branch identities, base commit and authorization still match. CI validates the causal delivery and intake receipts before approving a run. The final verifier requires a green CI receipt for the current head and checks the live approval and branch rules again. A changed description, unrecognized push or new authorization requires a fresh request until there is a trusted receipt that covers that change. Report blocked and merged outcomes from the final verifier with fixed public reasons.

## Assess private advisory reports during intake

**Proposed.** Keep the shared collection, assessment and validation contract. Give Advisory Intake its own rendering of that contract, a prompt for report evidence, and an isolated private case reader. A tracker can have an empty body and no linked correction. Assess the report itself at entry and assess report evidence and the linked diff once a correction exists. Continue only on a validated current receipt.

The private reader accepts no path or case selector and provides the current instance's packet. The assessor has no repository or credential capabilities. Keep receipts categorical, disable workflow status writes on the private intake workers, and verify the report digest again at the existing design boundary. Public issue and PR workflows keep their existing evidence sources and assessor. See the [release procedure and verification limits](../adapters/overcut/ADVISORY_EVIDENCE.md#private-intake-security-candidate).

## Reconcile review threads across delivery runs

**Accepted.** A clean review selects an approval for PRs authored by others and confirms the recorded event and head on GitHub. A no-change fixer may reconcile an earlier bot thread when a deterministic CI worker recovers the exact historical delivery and records a receipt on the same PR. The fixer matches the original review, parent and delivered head, requires fresh green CI and bot approval, and checks the change and live discussion before proposing resolution. The final worker rechecks the allowed root IDs and live discussion, resolves the eligible bot threads, and requires a current-instance approval and independently checks for unresolved threads.

## Exclude Authorize Intake status notifications from evidence snapshots

**Accepted.** Ignore the platform's exact initializing and successful completion notifications from the verified intake authorizer. The overlapping authorization and delivery runs can edit that comment after collection, as observed on [licenseye #33](https://github.com/lirantal/licenseye/issues/33#issuecomment-8176593166). Preserve normal discussion and any comment that fails the sender or full-template checks. Collect and validate with the same filter, and update the downstream receipt readers together.

The same exclusion covers the platform's exact preparation notification. On [lockfile-lint #259](https://github.com/lirantal/lockfile-lint/issues/259#issuecomment-8249883366), two preparation notifications entered the collected evidence and were edited to successful completion before validation. The filter still requires the verified sender and a full match to a known template.

Public PR intake recognizes the verified Ready and Merge authorizers' exact status notifications. Issue progress and preclassified triage use the same matcher with their own workflow names so a status edit preserves the fingerprint across checkpoint reads. Free-form bot output and ordinary discussion remain evidence.

## Recheck advisory tracker evidence directly

**Accepted.** Compare the tracker identity, state, title, body, labels, and bounded discussion at the beginning and end of each advisory evidence read. A tracker timestamp or comment reaction can change while those inputs stay stable. Changes to the tracked fields or discussion still pause intake, including edits made in the same second. The service also rechecks the original maintainer request and the private report before accepting the evidence.

## Set an npm default independently of workflow logic

Use one project start policy for the npm user registry. Keep workflow order, actor authorization and handoffs unchanged. Model the choice by profile and bind the endpoint only during compilation. A workflow-specific setup would duplicate the choice and miss new workers. The initial contract supports one script and one start binding. Decline unsupported local lifecycle steps during projection to avoid silently losing behavior. Keep the desired project scope separate from [verified coverage and remaining gaps](SECURITY.md#dependency-registry-defaults).

## Resolve package credentials in the npm process

Keep tenant and token values in a vault. Compile a scoped authentication entry with literal environment references and forward those variables only to the install subprocess in the isolated screenshot worker. A later shell can still read inherited credentials. Limit distribution through a dedicated binding and verify it on a separate worker before wider use. Keep scanner and registry credentials separate.
