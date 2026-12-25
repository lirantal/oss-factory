# Factory as Code implementation plan

**Starting point** · OSS Factory after [PR #30](https://github.com/lirantal/oss-factory/pull/30), commit `285715d`. Review compilation, read-only planning and a simulated writer now exist. Remote deployment remains a proposal.

**First milestone completed** · [Compared one shared Review pass across three parents](adapters/overcut/FAC_REVIEW_RESULTS.md). Compatibility mode preserves their published wording.

[Founding conversation](FAC_THESIS.md) · [Target architecture](docs/FAC_ARCHITECTURE.md) · [Review contract](docs/REVIEW.md) · [Overcut pilot](adapters/overcut/FAC_PILOT.md) · [Fresh session prompt](FAC_HANDOFF.md)

[Native Advisory Intake · published supervisor and 15 workers](adapters/overcut/advisory-pilot/NATIVE.md)

## Where we are

**Current priority** · [Build the requested OSS factory capabilities](docs/CONTRIBUTING.md) for selected repositories on Overcut. Keep the system and its first instance distinct as [decision 031](docs/DECISIONS.md#031--keep-the-factory-instance-distinct-from-the-fac-system) describes. The phases below record scope and evidence. The portability study is closed.

**Phase 6 · Offline portability proof complete for standalone Review and Triage.** The [second adapter](adapters/github_actions/README.md) reproduces all 54 synthetic traces independently. The clean local fork starts unbound and needs no original account. The six-phase roadmap has offline evidence for its selected slices. Hosted qualification and live adoption remain separate. No production ownership transfer. The [isolation search](adapters/overcut/CANARY_QUALIFICATION.md) continues in parallel. Only production was visible at the last check. The [canary](docs/FAC_CANARY.md) remains unbound.

| Phase | Evidence | Next decision |
|---|---|---|
| 1 · Architecture and ownership | Complete for the pilot. [Field ownership](adapters/overcut/OWNERSHIP.md) and [Review contracts](docs/REVIEW.md) are explicit. | Keep new intent independent of the runner. |
| 2 · Composition | Complete for the pilot. [Three parents](adapters/overcut/FAC_REVIEW_RESULTS.md) share one pass and preserve their caller rules. | Keep compatibility and behavior changes separately reviewable. |
| 3 · Planning | [Read-only plans](adapters/overcut/PLANNING.md), dependencies and Explorer previews work locally. | [Unattended reader qualification](adapters/overcut/READER.md) continues independently. |
| 4A · Controlled deployment | [Writer](docs/FAC_SIMULATION.md) and [interruption recovery](docs/FAC_OWNERSHIP.md#interrupted-publication-and-handback) exercised offline. Target screening complete for the current workspace. | Qualify an isolated target, then seek approval for one reversible assisted change, readback, repeat and recovery. |
| 4B · First adoption | Pending. No production ownership transfer. | Select one field only after reviewing isolated results, dependency impact and rollback. |
| 5 · Expansion | Waves A–E exercised offline. The final rehearsal recovered across 22 forced process exits and both inactive restores. | Keep staging, production adoption and runtime verification separate. Apply the same contracts to new capabilities. |
| 6 · Portability | Two local plans per job, 54 matching traces, isolated fork, disabled installation recovery and [explicit limitations](adapters/github_actions/README.md#compatibility-and-upgrades). | Resume capability design with a bounded job and fixtures. No live parity claim or second writer. |

## What success looks like

A maintainer edits one rule in Git. A PR identifies every affected parent, the exact proposed native changes, effective permissions, affected tests and Explorer paths. A protected deployment applies an approved plan to the intended target, verifies the result and leaves an evidence record. Repeating it produces no writes. An unexpected console edit is reported before it can be overwritten. A second target can either demonstrate equivalent behavior or explain exactly where it cannot.

We can stop after any phase with a useful outcome. A working read-only planner is worthwhile even if the provider cannot support safe automated writes.

## Delivery map

| Phase | Deliverable | Decision before proceeding |
|---|---|---|
| 1. Architecture and ownership | Schema, ownership register, invariant tests and adapter capability record | Can every pilot field be accounted for? |
| 2. Review experiment | Three generated configurations, fixture results and a live read-only diff | Does composition preserve behavior and reduce maintenance? |
| 3. Planning | Reproducible plans, drift reports, CI and Explorer previews | Can maintainers reliably detect a stale or unsafe change? |
| 4. Controlled deployment | Verified non-production rollout, recovery drill and limited production adoption | Can we prevent lost updates and recover without repeating side effects? |
| 5. Expansion | More managed resources, safe sync and day-to-day operations | Is each new category cheaper and safer to maintain? |
| 6. Portability | Independent second adapter trial and clean-room rebuild | Which claims about portability have been demonstrated? |

The maintainer decides ownership transfers, acceptable differences and production rollout. Contributors implement and test each increment. A restricted reader collects observations. A separate writer acts only after approval. One person can perform multiple roles, but the credentials and execution contexts must stay separate.

## Phase 1 — Set the boundaries

**Already available:** the [canonical manifest](spec/factory.json), [phase metadata](spec/phases.json), [Review validator](scripts/review_phase.py), [native snapshots](adapters/overcut/index.json), offline regression suites and two additional Explorer views. These are inputs to the work. No desired-state writer is active.

### 1A · Inventory and ownership

- [x] Recheck the branch, baseline revision, adapter index, deployment mode, inventory and target identity. The starting snapshot has 18 workflows, 14 orchestrations and 13 agent profiles. Keep drafts and inactive diagnostics separate.
- [x] Produce a field-level inventory for the three parents. Classify authored intent, projected data, provider metadata, preserved content, external settings and unobservable state. Identify the lifecycle owner and evidence source for each.
- [x] Inventory consumers beyond explicit workflow lists, including scripts that verify producer versions, credentials, parameter overrides and dashboards. Model reverse dependencies and document any inferred ones.
- [x] Record proposed decisions in the existing decision log. Cover ownership granularity, plan trust, stable identity, fail-closed capabilities and the boundary between guidance and enforcement. Keep runner details under the adapter.
- [x] Document the manual edit path while the pilot is in shadow mode. The existing sync process remains authoritative for the published snapshot.

### 1B · Define the minimum contract

- [x] Version the phase and ownership formats. Specify required keys, supported values, stable references, source locations, ordering, deprecation and migration rules. Test rejection of unknown versions and ambiguous mappings.
- [x] Reuse the existing Review and delivery bindings. Express the common decision once and attach typed caller outcomes. Leave unrelated jobs untouched. Decide which existing duplicated assertions remain independent safety tests.
- [x] Define a resolved graph with resource keys, edges, evidence requirements, side effects, budgets, enforcement mechanism and source references. Keep the runtime loop separate from composition dependencies.
- [x] Add a reader-only adapter capability table. Capture version discovery, draft visibility, export completeness, secrets by reference, parameter scope, activation, concurrency controls and rollback support. Record unknowns and the evidence needed to resolve them.
- [x] Establish offline fixtures and a test adapter that records calls. Reject mutation attempts in the pilot reader. Validate and compile offline. Extend this guard to plans in Phase 3.

**Exit evidence:** a reviewed ownership table with no overlapping writers, one worked example from authored rule to generated field, negative tests for ambiguous identities, and a written list of platform constraints. No remote mutations.

## Phase 2 — Prove composition on Review

Follow the [pilot protocol](adapters/overcut/FAC_PILOT.md). Split the work into reviewable changes. Avoid a framework rewrite.

### 2A · Resolve and render offline

- [x] Implement a small pure Python resolver and a target renderer. Start with existing standard-library patterns. Make the CLI a thin wrapper. Keep network clients out of the compiler.
- [x] Resolve the common Review pass plus each caller's entry, completion, push, patch, budget and security handling. Reject impossible control flow and missing evidence. Emit a readable explanation of the resulting graph.
- [x] Generate complete native candidate documents for Issue to PR, PR to Ready and PR to Merge in an ignored output directory. Preserve reviewed non-owned fields exactly. Include a source map identifying generated and preserved content.
- [x] Demonstrate that changing a common rule in a temporary fixture affects the correct three outputs. A Ready-only change must affect Ready alone. A standalone request must never inherit the fixer. Prove actual generation with mutations and independent expected results.
- [x] Render twice in clean directories and compare bytes. Run the current validators and synthetic suites. Check the original Explorer, nested canvas, route map and Review comparison links.

### 2B · Observe and compare

- [x] Fetch committed definitions and matching version evidence using read-only operations. If only an offline baseline is available, label the result offline and leave live comparison open.
- [x] Report candidate versus baseline, live versus baseline and candidate versus live, including field ownership, policy impact and version-only drift. Keep raw evidence restricted.
- [x] Show exact text changes in instructions and prompts. Distinguish editorial differences, possible behavior changes and unknowns. Require maintainer review for every difference. Deterministic generation does not guarantee deterministic supervisor behavior.
- [x] Present per-parent findings and a recommendation. Include implementation cost, duplicated logic removed, preserved exceptions, unresolved enforcement risks and a simpler alternative if the compiler adds little value.

**Pilot decision recorded in [021](docs/DECISIONS.md#021--separate-migration-from-policy-changes).** The pilot succeeds when the three outputs are reproducible, unrelated changes are absent, the shared logic genuinely comes from one definition, the live comparison is complete and every difference is explained. A nonempty diff can be a valid finding. It cannot be silently accepted. Publish nothing.

## Phase 3 — Plan changes and detect drift

### 3A · Plan contract

- [x] Define versioned machine-readable and human-readable plans. Include target, ownership, source revision, toolchain, observed versions, draft status, payload identity, dependencies, verification, rollback, scope and expiry.
- [x] Extend the pilot comparison with read-only call guards and implement the [three-way comparison](docs/FAC_ARCHITECTURE.md#planning-and-drift). Distinguish unchanged, intended change, drift, conflict, converged externally, unknown, unsupported and unmanaged. For an incomplete read, return an explicit blocked result.
- [x] Define CLI outcomes for clean, differences, blocked and execution error. Keep the deterministic operation list separate from timestamps and attempt metadata. Reject expired plans and modified artifacts.
- [x] Add dependency closure, impact analysis and risk flags for changed prompts, provider defaults, permission grants, trigger breadth, branch selection, model selection, target repositories and weakening checks. Fail on unsafe partial selection.
- [x] Define reconciliation paths for adopt, restore, defer and retire. Require explicit adoption for preexisting objects. A removed key must never trigger automatic deletion.

### 3B · Maintainer experience

- [x] Add offline planning to factory contract CI. Publish a safe summary and an interactive candidate Explorer as PR artifacts. Never send credentials to fork builds or run contributor code in a privileged job.
- [x] Constrain the local collector to reviewed reads and target bindings. Test private operator receipts, redaction and incomplete evidence. Record provider limitations and alternatives in the [reader decision](adapters/overcut/READER.md).
- [ ] Verify provider enforcement and isolate a trusted reader for unattended drift checks. Use a protected revision and validated data inputs. Deduplicate repeat reports. Establish an owner and expected response for unresolved drift.
- [x] Display desired, last verified and observed states with source revision, timestamp and unknown markers. Never present a candidate as live. Keep existing views and shareable URLs stable.
- [x] Document maintenance procedures for manual emergency changes and import. Update contributor guidance so snapshot sync cannot overwrite managed fields.

**Local evidence** · Thirteen planning tests and seven compiler tests passed alongside the existing contract suites. The historical receipt replay yielded zero content differences and identified a dependency draft. The opt-in composition experiment raised both Ready pin dependencies. The candidate Explorer and offline CI steps were checked locally. No remote CI, protected reader or release ran. The guarded reader used a fixture transport. The access review examined workspace settings without configuring an identity. The open unattended check does not prevent local simulation in 4A. See the [handoff](FAC_HANDOFF.md).

**Exit evidence:** fixtures for every drift classification, missing pages, draft conflicts, version-only changes, concurrent edits, invalid bindings, secret redaction and unchanged re-plans. Replay a real observation offline. Demonstrate zero remote writes across all planning paths.

## Phase 4 — Deploy under explicit control

### 4A · Prove the writer away from production

- [x] Implement a simulated writer. Test partial failure, dropped responses, timeouts, duplicate submissions, crashes before and after publication, stale plans and interrupted verification.
- [x] In the simulator, persist intent before publication, verify intermediate compatibility and readback, resume after process loss and prove a zero-write repeat. Restore a compatible policy with a fresh plan and revised pins.
- [x] Preserve [reconciliation before retry](docs/DECISIONS.md#024--reconcile-completed-work-before-retrying) as a design principle and regression. Model draft save, publication and activation separately. Verify operator handoffs and recover without repeating any effect.
- [x] Reconstruct candidate documents from their Review spans, retain all planner blockers and exercise assisted recovery against inert copies. Verify no-op, shared and caller-only scenarios. The shared example recovered four of six effects and completed the last two. All original exports were restored in the fixture.
- [x] Prepare a single-field isolated reporting canary offline. Check real parent ownership and reverse pins, verify the exact draft and publication receipts, simulate lost replies and restore the complete baseline. Record acceptance, observation, stop and recovery criteria.
- [x] Enforce field ownership in snapshot sync. Use synthetic transfers to prove that managed values survive native replacements, projection, indirect updates and version-only refreshes. Keep unrelated updates possible and show actual Review ownership in the planner.
- [x] Rehearse adoption and handback of a single field on disposable copies. Prove the same edit is refused while managed and accepted after release, the repeat is empty, a restart preserves the freeze and prior approvals expire on transfer. [Interrupt publication and handback](docs/FAC_OWNERSHIP.md#interrupted-publication-and-handback) before Git catches up. Verify one Git repair and zero additional target effects in each case.
- [x] Screen the connected workspace and check the publication evidence available without writes. [Assessment](adapters/overcut/CANARY_QUALIFICATION.md) excludes the sole project. Native representation and target isolation are separate checks.
- [ ] Select an isolated remote target with synthetic items, no production triggers, no inherited write grants and no real delivery credentials. Require separate approval before any remote mutation. Start with one low-risk reversible configuration change.
- [ ] Bind the approved plan to an immutable protected revision and authenticated environment. Use least privilege and an environment lock. Demonstrate conditional update or equivalent exclusion of console writers. If unavailable, retain manual apply for that operation.
- [ ] On the isolated target, write a durable intent record before acting. Preserve previous versions and drafts, verify each postcondition, and resume only after reconciling completed work. A second apply of unchanged desired state must make zero writes.
- [ ] On the isolated target, demonstrate safe rollback, including incompatibility with an old version and a dependency pin change. Verify recovery from a partially completed roll-forward. Document what needs human intervention.

**Local evidence** · 14 atomic writer tests cover all 15 combinations of crash boundary and step, partial recovery, rollback from each position, drift, stale approval, lost replies and repeated execution. In the default drill, three publications survived and two remained. Repeating the submission and applying the empty replan each produced zero new publications. 11 additional lifecycle tests include process loss after each of 15 separate actions. After losing the parent publication reply, staged and assisted drills recovered eight actions and completed seven more. The simulator models a specific compatibility strategy. No existing consumer pin changed. See the [adapter capability comparison](adapters/overcut/WRITER.md) for the draft and commit gaps.

### 4B · First production adoption

- [ ] Choose one bounded resource with a known owner, verified baseline, no unrelated draft, compatible dependencies and a tested recovery path. The first compilation target need not be the first deployment target.
- [ ] Prepare the reviewed rollout order, active-instance policy, stop conditions, canary, monitoring window and rollback authority. Reconfirm the actual target and expected version immediately before applying.
- [ ] Publish only the approved scope. Read back published and active versions, configuration, permissions and trigger state. Capture sanitized receipts. Sync the verified export and derived fields together under the repository's existing rules.
- [ ] Check runtime evidence on a designated synthetic or staging item. An actual merge needs a separately selected PR. Replan and prove no further action. Transfer ownership only for the verified fields.

**Exit evidence:** a verified target receipt tied to a Git revision, successful recovery drill, empty repeat plan, documented incident procedure and explicit maintainer acceptance. Never couple a merge into main to an automatic production write by default.

## Phase 5 — Expand one resource class at a time

| Wave | Scope | New proof required |
|---|---|---|
| A | Other delivery phases and standalone jobs | Shared rules expand only into permitted callers. Single-job boundaries and triggers survive. |
| B | Workflow definitions, scripts and prompts | Stable step ordering, byte preservation, action compatibility, isolated fixture execution and unchanged credential exposure |
| C | Agent roles, tools, skills, models and execution settings | Effective inherited access, network, environment, memory, tool grants and pinned dependency checks |
| D | Repository bindings, activation, project parameters and credential references | Explicit opt-in, exact target identity, parameter precedence, rotation, revocation and safe onboarding |
| E | Lifecycle and maintenance | Rename, replacement, decommission, backup restore and handback drills without orphaning active instances |

For each wave repeat inventory → shadow → diff review → staging → approval → verification. Track coverage by managed fields and resources, unowned exceptions, last successful reconciliation, unresolved drift age, no-op writes and recovery outcomes. Remove legacy duplication only after migration and rollback tests pass. Keep an escape hatch to read-only operation.

### Returning to workflow development

**First example exercised offline** · [Standalone Review](docs/STANDALONE.md) compiles the existing job without inheriting the delivery fixer. The [comparison](adapters/overcut/STANDALONE.md) covers the whole parent, a single limit edit and preserved authority after snapshot sync. The [cases](spec/standalone-review-cases.json) are reusable in Phase 6. The runtime guarantees still need independent verification.

**Second job and first workflow exercised offline** · Existing `standalone-triage` shares intake and completion rules while keeping issue-specific entry and revision checks. The [worker definition](spec/workflows.json) and [prompt](spec/triage-prompt.json) preserve the different routing responsibilities of standalone Triage and Issue to PR. A prompt edit affects both callers. A standalone limit edit stays local.

**Second workflow exercised offline** · [Code Review](docs/REVIEW.md#code-review-as-a-shared-workflow) preserves its six steps and four caller policies. One authored head instruction expands to three prompts. A local Git fixture showed that checkout captures the fetched head and accepts a moved ref. Synthetic evidence checks reject a mismatch with the requested head. Runtime enforcement is unverified.

**First role exercised offline** · The [Code Reviewer](docs/REVIEW.md#code-reviewer-role) participates in two sessions and one direct task. A disposable instruction edit changes one profile field and flags the Code Review worker and four parent orchestrations. Prompt mentions include prohibitions. An empty list of extra tools cannot establish runtime isolation.

**Wave C inventory exercised offline** · [Secure Coding](adapters/overcut/ROLE_INVENTORY.md#secure-coding) has 23 explicit tools and one pinned skill. A disposable shell grant removal affects two workflows and four callers. The shared model alias reaches 13 profiles, 12 workflows and 14 callers. Synthetic tests distinguish missing and inherited tools and unknown access. Isolated staging, runtime evidence, adoption and live verification remain open.

**Wave D exercised offline** · [Project settings](adapters/overcut/ENVIRONMENT.md) distinguish workspace membership from explicit selection. The fixture tests safe onboarding, activation, parameter precedence and credential rotation. An incomplete replacement restored the prior assignment. Retrying verified the replacement before retiring the previous generation. Repeated setup, rotation and detachment had zero extra effects. Immutable repository identity and effective runtime settings still require independent verification.

**Wave E exercised offline** · [Maintenance](docs/FAC_MAINTENANCE.md) moves four callers to a replacement, reconciles two mutually dependent version checks while isolated, and retires a standalone job only after a new instance finishes. Backup recovery reuses 22 verified files and repeats without additional writes. These are synthetic operations. The saved definitions remain authoritative.

**Returning to factory development** · Use the [portable trace contract](docs/STANDALONE.md#portability-results) when designing the next orchestration. Start from an actual maintainer need. A capability beyond the supported standalone profiles must declare its own execution requirements and any target losses.

| Input | Required result | Existing evidence |
|---|---|---|
| Authorized, in-scope `/review` on the current PR head | Intake → scope assessment → Code Review. Stop after review. | [Route](spec/factory.json) and [Review invariant](scripts/review_phase.py) |
| Draft PR opened automatically | Skip automatic review. Preserve the distinct explicit command path. | [Intake cases](scripts/test_intake.py) and [entry filters](explorer/tests/graph_test.cjs) |
| Unauthorized request or out-of-scope item | Stop before the worker. Retain requester, item and revision evidence. | [Intake](scripts/test_intake.py) and [scope tests](scripts/test_scope.py) |
| Authorized issue `/triage`, followed by an edited request or an unrelated label | Only the original, unchanged command can reach triage. The worker has no direct label entry. | [Job tests](scripts/test_standalone.py) and [workflow tests](scripts/test_workflow.py) |
| Review head changes before checkout or posting | Reject stale evidence across all four callers. The existing checkout records the fetched SHA. | [Local Git and submission fixtures](scripts/test_review_worker.py) |
| Code Reviewer instructions change | Identify all three uses in Code Review and the four affected parents. Keep version checks separate. | [Role comparison](adapters/overcut/REVIEW_ROLE.md#change-impact) |
| Secure Coding loses a tool or a helper uses a different revision | Show the changed grant and all callers. Detect disagreement with the imported skill revision. | [Inventory cases](scripts/test_role_inventory.py) |
| A repository is visible but lacks opt-in, or a selected repository changes identity | Refuse fixture activation. Keep the Paperlens scan scope intact. | [Binding tests](scripts/test_binding_fixture.py) |
| A credential replacement has incomplete readback | Retain the previous assignment, verify a retry and retire the original once. | [Rehearsal](adapters/overcut/ENVIRONMENT.md#rehearsal-and-recovery) |
| Replacement interrupted after two of four callers move | Verify four completed effects, perform nine more and repeat with zero effects. | [Lifecycle tests](scripts/test_maintenance.py) |
| Restore after an explicit retirement | Refuse an older checkpoint, resolve all surviving references and leave every resource disabled. | [Cold recovery](docs/FAC_MAINTENANCE.md#failure-and-recovery) |
| Shared triage prompt changes | Show both affected callers and their routing settings even if their own exports remain unchanged. | [Triage comparison](adapters/overcut/STANDALONE.md#shared-worker) |
| Standalone route gains a fixer | Reject the definition before publication. | [Negative compiler case](scripts/test_review.py) |

For the next new capability, specify the event, stable keys, owner, authorized actor, worker inputs, completion and refusal cases first. Review one generated orchestration and its workflows together with the plan, permission changes and Explorer path. A behavior change gets its own review after compatibility is established. Keep rollout subject to the verified ownership and deployment path for that resource class. Continue designing and testing new jobs offline while awaiting target access.

## Phase 6 — Test portability

**Completed offline for the two standalone job profiles.** Review the [comparison](adapters/github_actions/README.md) and [decision 030](docs/DECISIONS.md#030--measure-portability-per-guarantee).

- [x] [Assess a second platform](adapters/github_actions/ASSESSMENT.md). Start with a synthetic review-only request and a refusal, then reuse all 30 Review and 24 Triage cases.
- [x] Build a second renderer and detached reader. Share two job definitions, three entry rules and five ordered stage assignments. Keep target mappings in the adapter and report the three unsupported project limits.
- [x] Reproduce the same contracts and results in an [account-free local fork](adapters/github_actions/isolation.py). The staging exercise requires a separate credential reference, signer, explicit repository identity and branch rules. Real credentials and activation remain absent.
- [x] [Test unsupported gates, missing head checks, incomplete provenance, version drift and refusal paths](scripts/test_portability.py). A limit change can be invisible in the native diff. Preserve that warning.
- [x] Document [compatibility and upgrades](adapters/github_actions/README.md#compatibility-and-upgrades). Interrupt local installation after one verified workflow, resume and repeat with zero additional writes. No hosted recovery or writer is claimed.

**Exit evidence** · `python3 scripts/check_portability.py` builds local contracts, plans and candidates for both targets. Repeat with `--verify` and inspect `fac-out/portability/summary.md`. The included kit reproduces the second comparison without an account. No hosted workflow ran. Event authenticity, effective grants, real checkout and posting, and traffic handling still require isolated checks.

## Keeping the plan usable across sessions

Use a reviewable commit series for each capability. Record changed behavior, test evidence, target reads or writes, unresolved risks and next steps in the PR. Link significant decisions and preserve the founding conversation as a historical record.

For the next session, use [the continuation prompt](FAC_HANDOFF.md). No live writer is authorized by this roadmap.
