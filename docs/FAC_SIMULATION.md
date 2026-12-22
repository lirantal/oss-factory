# Phase 4A · Offline writer and recovery drill

Run from the repository root with Git and Python 3.11+ on Linux or macOS.

```sh
python3 scripts/simulate_writer.py
python3 scripts/simulate_writer.py --profile staged --fault after-draft --step 3
python3 scripts/simulate_writer.py --profile assisted --fault after-publish --step 3 --json
python3 scripts/test_writer.py
python3 scripts/test_lifecycle.py
```

Each drill uses a fresh private temporary directory and discards it on completion. Choose `before-publish`, `after-publish` or `during-verification` at step 1 through 5. With separate stages, also try `before-draft`, `after-draft`, `before-activate` and `after-activate`. Step always selects a resource change from the table below. The default loses the response to the parent publication. JSON output includes the Git revision, plan and final state fingerprints, counts and a separate rollback result. A new environment identity and timestamps change the fingerprints each run.

The simulator has no remote target option, credentials, deployment command or dependency on a live reader. This drill uses three synthetic resources with policy values 1 and 2. No workflow body executes. Real Review plans remain shadow comparisons and cannot enter this writer.

## Rehearse compiled Review documents

Run `python3 scripts/rehearse_review.py --scenario shared` to exercise the same journal, assisted handoffs and recovery checks with complete compiled exports. See the [adapter runbook](../adapters/overcut/PLANNING.md#end-to-end-rehearsal) for examples and exit codes.

A separate fixture stores inert JSON under content fingerprints in a private temporary directory. Only the baseline and candidate of each parent are admissible. Its synthetic plan binds the offline comparison, toolchain, document pairs, ephemeral environment and exact draft and commit operations. The writer receives fingerprints. Reading a copy rechecks its full content. Saving a draft and committing it never enable triggers or select a running version.

The shared example uses six actions on three detached copies. Lose the reply to action four after committing Ready. The journal shows three verified actions. Independent target evidence establishes the fourth. Only the last draft and commit remain. Repeating the submission and freshly replanning both produce zero additional effects. The earlier five-publication drill below tests a different question about compatible version transitions. Its synthetic pin strategy is never applied to the compiled documents.

## Why five publications?

The fixture models two consumers that check the version of their parent. A direct parent replacement would cause both checks to fail. The simulation assumes the next version is predictable, both consumers can temporarily accept two versions and no instances are in flight. In the original atomic profile, publication also makes the new version active. The table shows settled states. The other profiles add intermediate states between rows.

| Step | Verify CI accepts | Deliver Fork Fix accepts | Ready version | Policy |
|---|---|---|---|---|
| Start | 1 | 1 | 1 | 1 |
| 1 | 1, 2 | 1 | 1 | 1 |
| 2 | 1, 2 | 1, 2 | 1 | 1 |
| 3 | 1, 2 | 1, 2 | 2 | 2 |
| 4 | 2 | 1, 2 | 2 | 2 |
| 5 | 2 | 2 | 2 | 2 |

The [fixture](../scripts/fac_simulation.py) checks compatibility after **every** step. This is one possible strategy in an isolated model. Real dependencies can include additional pins in both directions. Supporting two versions may itself expand authority. The real planner's pin warnings stand. A real adapter must demonstrate a compatible transition and preserve its existing authorization guarantees before adopting a strategy.

## Separate draft, published and active versions

[Decision 024](DECISIONS.md#024--reconcile-completed-work-before-retrying) applies to each action. The fixture supports three strategies for the same five resource changes.

| Profile | Automatic work | Simulated operator work |
|---|---|---|
| `atomic` | Five combined publications and activations | None |
| `staged` | Five draft saves, five publications, five activations | None |
| `assisted` | Verify all 15 actions and perform the five activations | Save and publish each draft, ten separate actions |

Take change 3 in the staged profile. Actions 1–6 prepared the two consumers. Action 7 saves a draft. Action 8 publishes Ready v2 while Ready v1 remains active. Action 9 activates v2. Only then can actions 10–15 remove v1 from the consumer pins. The simulator checks compatibility for both the published configuration and the configuration still running.

Lose the reply to action 8 and the journal's last verified checkpoint is action 7. The independent target receipt and fresh state establish action 8. Resume at activation with **seven actions remaining, including two publications**. The atomic example recovers three publications, performs two and repeats with zero writes. Both profiles must produce the same final configuration and the same five publications. Repeating a staged plan must also cause zero draft saves and zero activations.

### Assisted execution

When a staged action lacks conditional writes or reliable automated receipts, the [writer](../scripts/fac_writer.py) returns `awaiting-operator` and a single request. The packet identifies the approved plan and environment, expiry, exact action and resource, expected draft revision, current and desired configuration, version changes and before/after fingerprints. Check the active and published versions independently. Repeated polling yields the same request while nothing changes.

The CLI demonstration plays the operator in a separate fixture call. The writer itself cannot fulfill its own request. The fixture rechecks the packet against the plan and current target and simulates independent console evidence. The next writer invocation verifies the actor, action, attempt, both fingerprints and fresh state before continuing. The packet alone proves nothing. When the operator audit is unavailable, the simulation cannot claim success. A provider lacking compatible pins or predictable versions requires another transition strategy.

An unrelated draft before save, a changed draft revision even with identical text, or a matching published version with no attributable receipt requires reconciliation. The journal's last verified action helps locate the interruption. Never clear a draft or activate a version solely because it looks familiar. If approval expires with a draft or activation pending, preserve that state for separate review. The current simulator only starts a fresh plan from a settled baseline.

## What survives a crash

1. The simulator uses the [Phase 3 envelope](../scripts/fac_plan.py) with a distinct simulation plan kind. The plan binds revision, toolchain, unique environment, scope, policy, full state fingerprints and ordered operations. A separate test value represents approval of that exact artifact. The [writer](../scripts/fac_writer.py) rebuilds the operations from the supplied baseline and fixture rules, and checks expiry before submitting each operation.
2. A process lock serializes writers in the same environment. The writer commits intent and attempt events to a local SQLite journal before acting, or records a request before an operator handoff. A stable plan and step identifier links retries. The journal retains expected version, resource, before and after fingerprints, status, sequence and time.
3. A separate target database performs a conditional update against the entire expected state, including versions, settings, drafts and pins, inside a transaction. It commits the new state and a unique action record together. The writer reads back state and checks the record before moving on. Other writers can edit the fixture outside the process lock. The target comparison protects against that race.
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

The [atomic tests](../scripts/test_writer.py) cover 15 abrupt exits across the five steps, rollback from every partial position, rejected and delayed submissions, dropped responses, verification failure, missing evidence, lock contention, concurrent edits, approval mismatch, expiry and incompatible rollback. The [lifecycle tests](../scripts/test_lifecycle.py) terminate a process after each of the 15 staged effects and check intervention, evidence loss, replay and assisted rollback. The [drill](../scripts/simulate_writer.py) checks duplicate execution and an empty replan against actual target action counts.

The next provider-specific question is whether a conditional update, reliable publication identity and sufficient readback actually exist. Document any unsupported operation and keep it manual. A simulator result grants no real authority. Reader credential qualification can proceed independently.
