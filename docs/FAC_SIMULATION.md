# Phase 4A · Offline writer and recovery drill

Run from the repository root with Git and Python 3.11+ on Linux or macOS.

```sh
python3 scripts/simulate_writer.py
python3 scripts/simulate_writer.py --fault during-verification --step 4 --json
python3 scripts/test_writer.py
```

Each drill uses a fresh private temporary directory and discards it on completion. Choose `before-publish`, `after-publish` or `during-verification` at step 1 through 5. The default loses the response to the parent update. JSON output includes the Git revision, plan and final state fingerprints, counts and a separate rollback result. A new environment identity and timestamps change the fingerprints each run.

The simulator has no remote target option, credentials, deployment command or dependency on a live reader. It uses three synthetic resources. Its only configurable policy values are 1 and 2. No workflow body executes. Real Review plans remain shadow comparisons and cannot enter this writer.

## Why five publications?

The fixture models two consumers that check the version of their parent. A direct parent replacement would cause both checks to fail. The simulation assumes the next version is predictable, both consumers can temporarily accept two versions and no instances are in flight. Each publication atomically makes its new version active. The planner returns `manual-only` if evidence for this strategy is missing, including conditional publication or reliable attempt receipts.

| Step | Verify CI accepts | Deliver Fork Fix accepts | Ready version | Policy |
|---|---|---|---|---|
| Start | 1 | 1 | 1 | 1 |
| 1 | 1, 2 | 1 | 1 | 1 |
| 2 | 1, 2 | 1, 2 | 1 | 1 |
| 3 | 1, 2 | 1, 2 | 2 | 2 |
| 4 | 2 | 1, 2 | 2 | 2 |
| 5 | 2 | 2 | 2 | 2 |

The [fixture](../scripts/fac_simulation.py) checks compatibility after **every** step. This is one possible strategy in an isolated model. Real dependencies can include additional pins in both directions. Supporting two versions may itself expand authority. The real planner's pin warnings stand. A real adapter must demonstrate a compatible transition and preserve its existing authorization guarantees before adopting a strategy.

## What survives a crash

1. The simulator uses the [Phase 3 envelope](../scripts/fac_plan.py) with a distinct simulation plan kind. The plan binds revision, toolchain, unique environment, scope, policy, full state fingerprints and ordered operations. A separate test value represents approval of that exact artifact. The [writer](../scripts/fac_writer.py) rebuilds the operations from the supplied baseline and fixture rules, and checks expiry before submitting each operation.
2. A process lock serializes writers in the same environment. The writer commits intent and attempt events to a local SQLite journal before acting. A stable plan and step identifier links retries. The journal retains expected version, resource, before and after fingerprints, status, sequence and time.
3. A separate target database performs a conditional update against the entire expected state, including versions, settings, drafts and pins, inside a transaction. It commits the new state and a unique publication record together. The writer reads back state and checks the record before moving on. Other writers can edit the fixture outside the process lock. The target comparison protects against that race.
4. Restart supplies the same plan, approval, baseline and revision. Reconcile the uninterrupted sequence of matching target records and journal attempts, then compare fresh state with that exact intermediate state. Resume at the first unfinished step. A lost response to step 3 therefore leaves **two** publications to perform. A duplicate submission produces zero. A fresh plan for the same desired result has zero operations.

The process tests terminate a child abruptly and reopen both databases. The test harness retains the approved inputs. Durable storage of protected plans, authenticated approval, trusted receipts and exclusion across machines remain separate real-environment requirements. The local digest represents artifact identity only.

## Recovery decisions

| Observation | Action |
|---|---|
| Timeout before commit, unchanged target, no corresponding target record | Reconcile and retry the same conditional operation under the same key. This depends on the fixture's atomic record and state update. |
| Missing response or interrupted verification, matching record and expected state | Record verification and continue from the next step. |
| Partial rejection | Preserve the completed prefix. Resolve the cause and reconcile before resuming. Later operations remain skipped. |
| Expiry or source change | Re-observe, review the partial state and create a fresh plan and approval. |
| Draft, unexpected edit, unexplained matching content, evidence gap or activation mismatch | Preserve evidence. Investigate provenance and reconcile under maintainer review. Do not overwrite or infer success from content alone. |
| Incompatible historical policy, changed pin or active instances | Reassess compatibility, drain work when appropriate or plan a compatible roll-forward. An emergency containment action requires its own authority. |

Rollback uses a new plan from the actual intermediate or final state. Before the parent changes, undo only the widened pins. After it changes, restore policy 1 as version 3 and move both pins to 3. A previous approval cannot authorize this plan. Configuration recovery cannot undo external actions.

## Evidence and limits

The [test suite](../scripts/test_writer.py) covers 15 abrupt exits across the five steps, rollback from every partial position, rejected and delayed submissions, dropped responses, verification failure, missing evidence, lock contention, concurrent edits, approval mismatch, expiry and incompatible rollback. The [drill](../scripts/simulate_writer.py) checks duplicate execution and an empty replan.

The next provider-specific question is whether a conditional update, reliable publication identity and sufficient readback actually exist. Document any unsupported operation and keep it manual. A simulator result grants no real authority. Reader credential qualification can proceed independently.
