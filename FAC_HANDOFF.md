# OSS factory · Working handoff

## Continuation prompt

Work on the next maintainer-requested workflow, agent or repository in `lirantal/oss-factory`. Start with [AGENTS.md](AGENTS.md) and [Building the OSS factory](docs/CONTRIBUTING.md). Check the checkout, current main and any local changes before branching. Keep the factory's policy and bindings separate from the reusable FaC system. Overcut is the operating target. The portability exercise is finished.

Describe who can trigger the change, which repositories and revisions it can affect, what the worker can do and when it must finish. Check existing jobs and shared callers before adding a new one. Implement the smallest complete path with synthetic success and refusal cases, affected plans, docs and Explorer checks. Report any gaps in compiler coverage. Record work in focused commits.

Published versions retain execution authority. Check [the inventory](adapters/overcut/README.md#deployment-inventory) before relying on a snapshot. Keep drafts, labs and simulated output out of sync. Publication, activation and cleanup require their own authorization. The [isolation assessment](adapters/overcut/CANARY_QUALIFICATION.md) and unattended reader remain separate from everyday development.

## Six-phase record

[Roadmap and evidence](FAC_PLAN.md#where-we-are) · [Architecture](docs/FAC_ARCHITECTURE.md) · [Founding conversation](FAC_THESIS.md)

The original 79 commits run from base `5773631` (exclusive) through `8abbc8b` on `work/fac-portability`. Earlier branch tips are ancestors of that commit. Use `git log --reverse --oneline 5773631..8abbc8b` to inspect the history independently of branch names. The evidence below is historical. Live adoption remains open.

| Phase | Branch under `work/` | Tip | Review focus |
|---|---|---|---|
| 1–2 | `fac-review-pilot` | `8c6cc71` | Portable Review, renderer, ownership pins and historical diff |
| 3 | `fac-planning` | `0bab0a7` | Compatibility, three-way plan, dependencies and Explorer |
| 3 | `fac-reader-boundary` | `86cb846` | Constrained reads and private receipts |
| 4A | `fac-writer-simulation` | `c0e9c68` | Interrupted publications and safe repeat |
| 4A | `fac-staged-recovery` | `732b443` | Draft, commit and activation recovery |
| 4A | `fac-review-rehearsal` | `9d24776` | Detached end-to-end rehearsal |
| 4A | `fac-offline-canary` | `9930f86` | Isolated reporting proposal and recovery |
| 4A | `fac-field-ownership` | `50b1eec` | Sync protection across all generated representations |
| 4A | `fac-ownership-lifecycle` | `bbfce1f` | Adoption, reconciliation and handback |
| 4A | `fac-interrupted-reconciliation` | `f5945b4` | Reconcile stale Git without replaying effects |
| 4A | `fac-canary-qualification` | `54e68cc` | `d0c2006` workspace evidence, `f2bcf21` native mapping check, then roadmap and handoff |
| 5A | `fac-standalone-review` | `6b462c3` | `44e1ca6` contract and fixtures, `9c1c79d` shadow compilation, `8908038` reusable comparison, then documentation |
| 5A–B | `fac-triage-workflow` | `38dfc92` | `f1df8ca` two standalone jobs, `eb25734` shared triage workflow and prompt, then documentation |
| 5B | `fac-code-review-workflow` | `070a600` | `9135a1b` shared compiler, `1a05d33` Code Review, `9f24be2` checkout and submission tests, then documentation |
| 5C | `fac-code-reviewer-role` | `6ae2ea9` | `1d88788` role intent and assignments, `2f13d3f` shadow compiler and impact checks, then documentation |
| 5C | `fac-role-inventory` | `5070c88` | `53135e6` portable catalog, `5471a57` complete role compiler, `b0f6e52` impact tests, `f4b363d` synthetic access comparison, then documentation |
| 5D | `fac-environment-bindings` | `83a5723` | `8c3f42c` portable settings, `3351d62` comparison, `38f4835` lifecycle rehearsal, `3ddb34c` offline contract tests, `dd84831` sync and recovery, then documentation |
| 5E | `fac-resource-lifecycle` | `73dc079` | `fd16461` lifecycle model and writer, `f9ea194` inactive restore, `5968945` rehearsal, `cf2c9c4` process exit matrix, `97ffa95` baseline recovery, then documentation |
| 6 | `fac-portability` | `8abbc8b` | `c3c9e88` selection, `28501b2` rendering and local execution, `16b34eb` reader, `960fdcf` isolated fork, `145b78e` tests, `d785b17` deterministic plans, `add6837` kit, then documentation |

<details>
<summary>Prior commit evidence and recovery results</summary>

| Local commit | Evidence |
|---|---|
| `55526da` | Both render modes propagate common and caller-only edits. Default files match all three baselines byte for byte. |
| `e2cf04a` | Plan, evidence reader, closure, risk checks and tests. Historical replay found zero parent differences, the Code Review draft and no fresh evidence. Composed mode identifies both Ready v8 consumers. |
| `54f6ccb` | Candidate Explorer, PR artifact definitions and preview test. Browser checks reached Ready Review, original guide and route map. No remote CI run. |
| `9531b91` | Guarded five reads and pinned scope. Private receipt comparison and preview. 13 planner tests, 7 Review tests, contract regressions, validation and Explorer checks passed locally. |
| `e3eadf0` | Synthetic target, plan, conditional writer, journal and local recovery drill. |
| `0225232` | Process crash matrix, negative tests, partial rollbacks and offline contract test definition. |
| `0cb104f` | Reject unsupported simulation capabilities. 14 writer tests passed. |
| `02d7cf4` | Design decision 024 and named Ready regression. Recover three publications, complete two, repeat with zero writes. |
| `236970b` | Staged lifecycle, action receipts, operator handoffs and CLI profiles. |
| `1ed52b3` | Draft revision checks, verified operator attribution, end-to-end counters and 11 lifecycle tests. |
| `4a9771e` | Detached document target with draft and commit only. |
| `7d29d56` | Review compiler, planner, source spans and assisted recovery in a single offline rehearsal. |
| `fe794c7` | Whole-export readback receipts and nine offline contract tests. |
| `759997a` | Constrain the simulated target to the two one-field canary documents and expose draft recovery. |
| `ded1081` | Derive and verify the packet from the reporting comparison and two recovery drills. |
| `d73b1b0` | Eight offline canary tests plus the contract suite definition. |
| `9930f86` | Canary criteria, verification, recovery and remaining provider questions. |
| `85a8f9c` | Bind field ownership to the existing target and register. Check complete snapshot imports and expose ownership in Review plans. |
| `49d8855` | Nineteen offline tests covering synthetic transfers, whole-batch refusal and permitted sibling updates. |
| `50b1eec` | Snapshot authority, conflict procedure and lifecycle assignment. |
| `9405a3c` | Simulated authority changes bound to state, reviewed decisions and independent receipts. |
| `e72b7bc` | Compiled reporting example, three-way reconciliation, disposable sync and verifiable local packet. |
| `5576bdd` | Ten lifecycle tests covering stale authority, restart at freeze, missing receipts, competing edits and handback. |
| `bbfce1f` | Ownership lifecycle evidence and decision 028. |
| `682b9c0` | Persist transfer receipts and verify publication, freeze and handback against the original approval and fresh state. |
| `f87e548` | Five offline recovery tests with abrupt process exits and a disposable Git repository. |

**Phase 4A checkpoint** · [Recovery results](docs/FAC_OWNERSHIP.md#interrupted-publication-and-handback). Each interruption left exactly one missing Git commit. Recovery made that commit, changed nothing on the target and repeated with zero new commits. Old authority failed while Git still said managed. Missing receipts, journal gaps, changed intent, competing edits and unexpected revisions stopped recovery. These tests exercise the two gaps between the target and Git using a local simulator. No live read, write, deployment, push or PR.

**Ownership lifecycle** · [Reproduce and verify](docs/FAC_OWNERSHIP.md). A copied Ready reporting slot entered managed mode at v1. Sync refused a competing console edit at v2. A simulated reviewer retained the compiled Git proposal. One assisted draft and publication reconciled the change at v3. Duplicate submission and fresh planning produced zero effects. Freeze and handback retained v3 while invalidating prior authority. The same console edit at v4 then imported with the other nine spans still shadow and the copied compiler pins awaiting review. The real factory remains unchanged. No provider access, persistent authority transfer or live approval.

**Snapshot ownership** · [Rules and conflict procedure](adapters/overcut/OWNERSHIP.md). A compiled Ready reporting change against a synthetic managed span refused the entire two-resource bundle. Every file stayed byte-identical. A sibling update passed and replay made no changes. A version-only refresh could have erased a locally authored workflow name and was also refused. The full offline contract suite and Explorer checks passed. Ten Review spans remain shadow. No actual transfer, snapshot change, remote operation or new permission.

**Canary 01** · [Runbook and acceptance criteria](docs/FAC_CANARY.md). Only the reporting sentence from the Ready example enters a new unbound, inert document. Both Ready v8 pins remain intact. Independent lost-draft and lost-publication drills recovered with no duplicates. Fresh rollback restored the baseline at synthetic v3. All offline contract suites and Explorer checks passed. No remote identity, target, grant or deployment. Runtime behavior and provider support remain unverified.

**Review rehearsal** · [Rebuild the maintainer packet](adapters/overcut/PLANNING.md#end-to-end-rehearsal). Compatibility produces no changes. The in-memory shared eligibility example changes three spans, and Ready reporting changes one. Both retain the two Ready version blockers and exit 2. The shared example lost the fourth action's reply, verified four effects and completed the last two. Repeats produced zero writes and the detached copies were restored. No provider access, changed snapshots, pin edits, trigger changes or live actor claims. Full offline regression and Explorer checks passed.

**Simulation evidence** · [Reproduce the drill](docs/FAC_SIMULATION.md). All 15 atomic and 15 staged process interruption positions recovered. A lost parent publication response left eight of 15 staged actions complete and seven remaining, including two publications. In the assisted profile the fixture operator handled saves and publications while the writer verified results and activated versions. Duplicate submissions and fresh repeat plans produced zero extra effects. Rollback restored the policy at version 3 with compatible pins. The offline regression suite and Explorer checks passed. Read the [provider comparison](adapters/overcut/WRITER.md) before generalizing.

**Access decision** · [Reader permissions and alternatives](adapters/overcut/READER.md) records the provider and workspace review. The dedicated project role is a hypothesis. Keep collection operator-assisted and unattended access open in 3B. No identity provisioned, denial probe, new live capture or schedule. The historical replay still reports the earlier draft and no parent content differences.

</details>

<details>
<summary>Historical Phase 1–2 evidence</summary>

| Commit | Evidence |
|---|---|
| `5fb11e3` | Phase format, resolver, invariants and decision 020 |
| `3c31f04` | Ownership register, native renderer and local CLI |
| `84c04eb` | Comparison and seven offline pilot tests |
| `2ba420d122cded9e46597ee8c886b3e59074f12f` | [Review packet, exact instruction diffs and reproduction](adapters/overcut/FAC_REVIEW_RESULTS.md) |

All three published exports matched the snapshot before considering candidates. One changed instruction span per candidate. Indexed versions stayed stable through final reads. Existing offline suites, Explorer builds, graph checks and browser walkthrough passed. Only read operations in Overcut. No live run, snapshot update, push, PR or deployment.

</details>
