# Resource lifecycle · Phase 5E

The rehearsal uses disposable copies of the saved factory. It asks whether a shared worker can change identity while existing runs finish safely, then whether a retired job stays retired during recovery. The real Code Review workflow, standalone Review job and production ownership are unchanged.

## Run offline

```sh
python3 scripts/compile_environment.py
python3 scripts/compile_environment.py --verify
python3 scripts/test_maintenance.py
python3 scripts/rehearse_maintenance.py
python3 scripts/rehearse_maintenance.py --verify
```

Run from a trusted checkout. Start with `fac-out/maintenance/summary.md`. The adjacent plan records the source revision, checkpoints, action counts and simulated version checks. The two local backup files contain reference data. Keep them with the exact reviewed Git revision. Verification repeats the rehearsal on new copies and compares its evidence within the local plan window. The command accepts no destination, credentials or remote apply option.

## What changes in the fixture

| Operation | Required evidence | Result |
|---|---|---|
| Rename | Unique display name and unchanged key, identity and dependencies | Only the Code Review label changes. Current runs continue. |
| Drain | Close admission to the four affected parents. Check each run against an independent ledger of the identities and versions it holds. | Ready and standalone Review finish separately. The writer cannot cancel a run or manufacture completion. An unrelated Triage run continues. |
| Replace | Create an inactive copy and enable the internal worker before rebinding its callers. | Issue to PR, PR to Merge, PR to Ready and standalone Review each move once. Every caller resolves before the old identity retires. The logical key survives. |
| Reconcile pins | Ready moves from fixture version 9 to 10 and Merge from 4 to 5. Verify CI and Deliver Fork Fix check one another too. | Recalculate the closed group while Ready and Merge are paused and drained. All pins must agree before any affected entry reopens. |
| Decommission | Close standalone Review again. Wait for a run admitted after replacement. Check that no caller or version pin depends on the job. | Retire that copy and its routing override. The shared worker survives with three callers. A missing key alone never authorizes retirement. |
| Hand back | Freeze the maintenance scope. Verify the configuration and the separate release receipt. | Ownership returns to observed. The configuration stays identical. An approval from before release fails. |
| Restore | Use a trusted checkpoint and matching source files. Assign fresh local IDs, reconstruct references and verify all outputs before marking completion. | The baseline restores 44 resources. The later checkpoint restores 43. Both start inactive without repository or credential attachments. |

These are fixed test scenarios. Fixture versions model dependency constraints. Only the recorded version checks supply their initial numbers. Other fixture counters start at one. A display rename retains the stable key. Replacing an identity needs a reviewed mapping for every caller. Changing the logical key would require its own migration.

## Failure and recovery

The [lifecycle model](../scripts/fac_maintenance.py) uses the existing [simulated writer](FAC_SIMULATION.md). Each operation has a conditional state check, an attempt in the journal and an independently committed receipt. The runner ledger records admissions and terminal evidence separately from writer actions. A new admission after planning invalidates the old plan. Unrelated runs can continue, although an intervening change to the recorded state requires reconciliation.

In the example, the reply to the second caller update disappears. The restarted writer accounts for four effects and performs the remaining nine. Separate interruptions follow decommission and release. The [regressions](../scripts/test_maintenance.py) also terminate the writer process after each of the 22 effects. A duplicate attempt and a fresh plan at each completed stage both produce zero extra effects. Missing evidence stops recovery even when the final content matches.

The configuration backups exclude secret values, active sessions, approval material and executable bodies. They retain stable dependencies, credential aliases, routing settings, definition fingerprints and retired fixture identities. The [adapter](../adapters/overcut/maintenance.py) needs the original Git files to reconstruct disabled copies. The baseline checkpoint and the later retirement checkpoint are distinct. A backup cannot choose which one is trusted.

Each restore stops halfway through, after 22 verified resources for the baseline and 21 for the later checkpoint. On restart, compare existing files, fill missing outputs and write the completion record last. Refuse a modified file, unexpected object, missing dependency or stale checkpoint. Repeating a complete restore writes nothing. No run, comment, push or approval is replayed.

## Before any real use

Prove that the target can pause all relevant entry paths, preserve in-flight work, report exact completion and support the required version transition. Inspect outstanding drafts and queued events separately. A partial version mismatch is safe in this model only while the entire affected execution path is isolated. Without that proof, leave the live configuration unchanged.

Recovery reconstructs structured references. Opaque scripts and prompts may retain old assumptions about identity, branches and versions. Review them, rebind repository access and credentials independently, then test the disabled copies before considering separate activation. See [ownership recovery](FAC_OWNERSHIP.md), [security acceptance](OPERATIONS.md#security-acceptance-tests) and [decision 029](DECISIONS.md#029--retire-identities-explicitly-and-restore-inactive).
