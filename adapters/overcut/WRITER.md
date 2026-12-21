# Phase 4A · Compare the synthetic writer with Overcut

**Metadata review only.** Inspected the six project-scoped MCP tool descriptions and input schemas below using discovery. No authoring, restore or commit operation was invoked. This records the tested interface. Other interfaces and server-side guarantees remain unverified.

| Tools | Exposed inputs | Implication |
|---|---|---|
| `update_orchestration`, `update_workflow` | Object ID, name, definition and optional orchestration color | Orchestration updates replace the supplied definition in a draft. The committed export wrapper is not an authoring payload. |
| `commit_orchestration`, `commit_workflow` | Object ID and message | Commits the current draft. The descriptions require explicit confirmation. Existing orchestration instances retain their pinned snapshot. Workflow traffic shifts on the next run. |
| `restore_orchestration_version`, `restore_workflow_version` | Object ID and historical version ID | Replaces draft content and can discard existing edits. Publication requires another commit. |

None of the six schemas exposes an expected current version, draft revision or idempotency key. The restore version selects the source to copy. A commit message can help investigation but cannot enforce exactly one publication. A local lock and matching preflight read cannot exclude another editor between draft update and commit.

## Next offline exercise

Model draft save, publish and activation as separate operations. Inject an unrelated draft before save, a different editor between save and commit, and lost replies after either step. Preserve the existing draft and report the last verifiable state. Model the case where a version appears with matching content but cannot be attributed to our attempt. Keep the mutation manual unless another supported mechanism proves exclusion and attribution. Continue generating the plan, human diff, dependency checks and post-change verification independently.

Before any separately approved remote exercise, identify a disposable isolated target without production events or delivery credentials. Establish effective access, exclusion of other writers, attribution, version history, active-instance handling, recovery and cleanup. Select a reversible change with no external effects. Do not transplant the [simulation's pin sequence](../../docs/FAC_SIMULATION.md) to the [actual dependency set](FAC_REVIEW_RESULTS.md#dependencies-outside-parent-membership). The two consumers themselves have additional version checks.

Reader credential scope is a parallel operational decision. Prefer the [restricted identity](READER.md). A temporary broader credential would require an explicit risk decision, isolation of the collector, limited duration and a retirement path. None was configured here.
