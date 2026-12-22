# Phase 4A · Compare the synthetic writer with Overcut

**Metadata review only.** Inspected the six project-scoped MCP tool descriptions and input schemas below using discovery. No authoring, restore or commit operation was invoked. This records the tested interface. Other interfaces and server-side guarantees remain unverified.

| Tools | Exposed inputs | Implication |
|---|---|---|
| `update_orchestration`, `update_workflow` | Object ID, name, definition and optional orchestration color | Orchestration updates replace the supplied definition in a draft. The committed export wrapper is not an authoring payload. |
| `commit_orchestration`, `commit_workflow` | Object ID and message | Commits the current draft. The descriptions require explicit confirmation. Existing orchestration instances retain their pinned snapshot. Workflow traffic shifts on the next run. |
| `restore_orchestration_version`, `restore_workflow_version` | Object ID and historical version ID | Replaces draft content and can discard existing edits. Publication requires another commit. |

None of the six schemas exposes an expected current version, draft revision or idempotency key. The restore version selects the source to copy. A commit message can help investigation but cannot enforce exactly one publication. A local lock and matching preflight read cannot exclude another editor between draft update and commit.

## Mapping the offline exercise

The [staged and assisted profiles](../../docs/FAC_SIMULATION.md#separate-draft-published-and-active-versions) exercise interrupted draft saves, publications and activations, including intervening edits and ambiguous results. These profiles deliberately model independent active-version selection and verified console receipts. The six inspected schemas do not establish either capability.

| Fixture assumption | Evidence needed for an Overcut adapter |
|---|---|
| Draft revision can be compared at commit | Prove exclusion of other editors or leave save and commit to the maintainer. A preflight read alone cannot close this gap. |
| Publish and activation can be independently staged | Map traffic behavior for a newly committed version of an already active object. Enabling triggers and choosing which version receives traffic are different operations. Do not insert a fictional activation step. |
| A receipt identifies a specific attempt and actor | Demonstrate an independently attributable version or audit record. A matching commit message or content hash alone leaves the result unresolved. |
| Two pins can overlap | Verify every dependency and the treatment of active instances. Never weaken current version guards based on the synthetic sequence. |

A useful assisted adapter can still compute exact diffs, prepare a scoped maintainer request and check observed postconditions. An unsupported action stays with the maintainer. A missing audit trail leaves attribution unresolved even if the observed content matches.

Before any separately approved remote exercise, identify a disposable isolated target without production events or delivery credentials. Establish effective access, exclusion of other writers, attribution, version history, active-instance handling, recovery and cleanup. Select a reversible change with no external effects. Do not transplant the [simulation's pin sequence](../../docs/FAC_SIMULATION.md) to the [actual dependency set](FAC_REVIEW_RESULTS.md#dependencies-outside-parent-membership). The two consumers themselves have additional version checks.

Reader credential scope is a parallel operational decision. Prefer the [restricted identity](READER.md). A temporary broader credential would require an explicit risk decision, isolation of the collector, limited duration and a retirement path. None was configured here.

## Canary 01 · Source selection and provider gaps

[Offline preparation](../../docs/FAC_CANARY.md) uses the existing Ready reporting option. The [source assessment](review_canary.py) checks the exact one-span comparison, ownership, entry points and reverse pins. The disposable document contains the report text alone. It is an internal fixture, never an Overcut authoring payload. The two Ready v8 consumers still prohibit an independent Ready update.

Before a separately approved exercise, establish whether a disposable disabled object can hold the text without production bindings, delivery workflows or active triggers. Map the field to one reviewed instruction span in the native document and verify the complete surrounding definition. If the provider requires executable dependencies, isolate them independently or reject that mapping. Verify how publication affects trigger eligibility. A commit and a restore both require the draft protections above. No project, credential, service account or remote canary has been selected or created.

## Read-only target qualification

The [workspace assessment](CANARY_QUALIFICATION.md) excluded the sole visible project by production ID. It found historical workflow version IDs in audit events and confirmed version history metadata for both resource kinds. The target, native field mapping, exclusive edit access and attempt attribution remain open. Keep the canary unbound.
