# Factory as Code · Phase 4A handoff

Local branch `work/fac-writer-simulation` starts at `86cb846716c3e8f94146f8b603af87e58f55c953`. Its base `work/fac-reader-boundary` started at `0bab0a71cef1166746e968c7969b078a5df98f48` on `work/fac-planning`. The planning branch started at the pilot handoff `8c6cc71112d725a45afd4c541654c30d42bf9e85`. The pilot began on main at `577363176e45a82143c72097a44b7ce0faf72abd`. Run `git log -1 --format=%H` for the tip. Preserve the unrelated untracked fork-delivery experiment.

The maintainer authorized the offline writer and recovery tests and prefers autonomy. Compatibility preserves current behavior. The earlier extra stop instruction was dropped. Runtime authority remains with the existing published definitions. No live writer, remote automation change or deployment was authorized.

| Local commit | Evidence |
|---|---|
| `55526da` | Both render modes propagate common and caller-only edits. Default files match all three baselines byte for byte. |
| `e2cf04a` | Plan, evidence reader, closure, risk checks and tests. Historical replay found zero parent differences, the Code Review draft and no fresh evidence. Composed mode identifies both Ready v8 consumers. |
| `54f6ccb` | Candidate Explorer, PR artifact definitions and preview test. Browser checks reached Ready Review, original guide and route map. No remote CI run. |
| `9531b91` | Guarded five reads and pinned scope. Private receipt comparison and preview. 13 planner tests, 7 Review tests, contract regressions, validation and Explorer checks passed locally. |
| `e3eadf0` | Synthetic target, plan, conditional writer, journal and local recovery drill. |
| `0225232` | Process crash matrix, negative tests, partial rollbacks and offline contract test definition. |
| `0cb104f` | Reject unsupported simulation capabilities. 14 writer tests passed. |

**Simulation evidence** · [Reproduce the drill](docs/FAC_SIMULATION.md). All 15 process interruption positions recovered without duplicate publication. Repeating the approved submission and applying a new empty plan produced zero additional publications. A fresh rollback restored the original policy at version 3 after a completed switch. The synthetic model assumes atomic updates and compatible intermediate pins. Read the [provider comparison](adapters/overcut/WRITER.md) before generalizing.

**Access decision** · [Reader permissions and alternatives](adapters/overcut/READER.md) records the provider and workspace review. The dedicated project role is a hypothesis. Keep collection operator-assisted and unattended access open in 3B. No identity provisioned, denial probe, new live capture or schedule. The historical replay still reports the earlier draft and no parent content differences.

**Next task** · Read AGENTS.md, FAC_THESIS.md, FAC_PLAN.md, docs/FAC_ARCHITECTURE.md and the [recovery drill](docs/FAC_SIMULATION.md). Run `python3 scripts/test_writer.py` and `python3 scripts/simulate_writer.py`. The recommended next offline increment is to model separate draft, publication and activation steps, including an intervening console edit and ambiguous receipts. Demonstrate the manual path when exclusion cannot be established. Keep reader qualification separate. No remote writes, new grants, schedules, pushes, PRs or deployments without separate authorization.

<details>
<summary>Historical Phase 1–2 evidence and original assignment</summary>

| Commit | Evidence |
|---|---|
| `5fb11e3` | Phase format, resolver, invariants and decision 020 |
| `3c31f04` | Ownership register, native renderer and local CLI |
| `84c04eb` | Comparison and seven offline pilot tests |
| `2ba420d122cded9e46597ee8c886b3e59074f12f` | [Review packet, exact instruction diffs and reproduction](adapters/overcut/FAC_REVIEW_RESULTS.md) |

All three published exports matched the snapshot before considering candidates. One changed instruction span per candidate. Indexed versions stayed stable through final reads. Existing offline suites, Explorer builds, graph checks and browser walkthrough passed. Only read operations in Overcut. No live run, snapshot update, push, PR or deployment.

```text
We are continuing lirantal/oss-factory, the OSS Maintainer Factory. We call this evolution FaC, Factory as Code. If opening the parent workspace, cd into oss-factory. Read AGENTS.md first. Check the current branch, status and history. Preserve unrelated edits and untracked experiments. Fetch origin/main and start a new local work/ branch from its latest commit for the read-only Review pilot. Record the base SHA.

Read FAC_THESIS.md for the original rationale and FAC_PLAN.md for the roadmap. Read docs/FAC_ARCHITECTURE.md, docs/REVIEW.md, adapters/overcut/FAC_PILOT.md and the repository's architecture, access, security and operations guidance. Treat the transcript as history. Check actual files and current published state before trusting old counts or version claims.

Your assignment is to execute Phases 1 and 2 through the first read-only Review comparison. Start with a short assessment of what already exists, the proposed ownership boundary and missing evidence. Then implement and test the smallest useful version in reviewable local commits. Do not stop after drafting another plan.

Use the existing spec/phases.json, spec/factory.json, scripts/review_phase.py, adapter exports and projection code. Define one shared Review pass and bind it to Issue to PR, PR to Ready and PR to Merge. Keep each caller's entry, budget, completion, exact-head checks, CI, security, patch and merge responsibilities intact. Preserve the current single-instance chain. Standalone review must never inherit the fixer. Keep portable intent separate from Overcut-specific rendering.

Generate all three complete native candidates locally, with a source map identifying generated and preserved fields. Prove real reuse with common and caller-only input mutations. Run offline regressions, validate the spec and verify Explorer impact. Use read-only Overcut MCP calls to compare against committed published versions, checking versions before and after export. Separate current drafts, activation, out-of-band settings and pin dependencies. Show baseline versus candidate, live versus baseline and live versus candidate. Keep private evidence outside Git. If live access is missing, finish the offline work and label the missing comparison explicitly.

Stop after presenting the exact safe diffs, tests, risks and go/no-go recommendation. Do not change anything in Overcut, run automations, overwrite snapshots, push a branch, open a PR or deploy anything in this assignment. Do not build the writer yet. Update the plan and leave a concise handoff with commit IDs, evidence, remaining decisions and the next executable task.
```

</details>
