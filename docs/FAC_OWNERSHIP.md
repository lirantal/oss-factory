# Rehearse ownership of one field

A maintainer needs to know when Git can make a change, how to handle a conflicting edit, and when it is safe to give control back. This drill uses the reporting example from the [offline canary](FAC_CANARY.md). Only the one-field document enters the simulated writer. An independent disposable copy of the repository data exercises the compiler and snapshot import.

## Run locally

```sh
python3 scripts/rehearse_ownership.py
python3 scripts/rehearse_ownership.py --verify
python3 scripts/test_ownership_lifecycle.py
```

Read `fac-out/ownership.md` and `fac-out/ownership.json` locally. Verification rebuilds the evidence from source, repeats the full exercise on fresh copies and checks both saved files without updating them. Exit 2 means to disregard previous results and inspect the inputs. The packet records reproducible outcomes. The temporary target, operation journal and import mirror are discarded.

The decisions are fixed test inputs. A successful run proves neither provider support nor human approval. No remote target, credential, executable job or trigger participates. The original parent and both of its version dependencies stay outside the exercise.

## Three different values

| Evidence | Reporting instruction |
|---|---|
| Last verified baseline | Report the evidence and outstanding checks in the outcome. |
| Compiled Git proposal | Report the evidence and outstanding checks with check links in the outcome. |
| Simulated console edit | Summarize the checks in the outcome. |

The conflict has no automatic winner. The simulated maintainer explicitly chooses the Git proposal to retain the evidence requirement and add links. This exercises one resolution path. Adopting the console wording would require a separate reviewed change to the authored model.

## Acceptance and recovery

| Checkpoint | Required evidence | On disagreement |
|---|---|---|
| Adopt at v1 | Shadow compilation matches the full baseline. The isolated document has no draft, execution grants or activation. Adoption changes ownership alone. | Keep shadow mode and establish a fresh baseline. |
| Conflict at v2 | An independent console edit makes all three values different. Snapshot sync refuses the exact managed field and leaves every copied file intact. No repair is eligible until the conflict decision. | Preserve all three versions and review both changes. |
| Reconcile at v3 | Bind the decision to the exact environment, inputs, field and observation. Verify one draft save and one publication through independent receipts and full readback. Recompile against the reconciled copy. | Reconcile the journal with observed state before retrying. Matching text alone cannot establish who made the change. |
| Repeat at v3 | The approved submission produces zero effects. Fresh planning produces zero operations. Repeating sync leaves the same files. | Investigate any extra action or change before release. |
| Freeze, then hand back at v3 | Exclude edits. Recheck both receipts and the version under lock. The original approval fails even though the document version and value are unchanged. No publication occurs during handback. | Keep the freeze. Recover the saved phase and verify the current state before a new decision. |
| Observe at v4 | The same console wording now imports successfully. The nine other spans remain in shadow. Git intent and reviewed pins stay intact. The changed baseline needs separate review before compilation. | Investigate unexpected scope, authority or pin changes. |

The fixture tests restart at the frozen checkpoint and rejects a competing version or missing receipt. Its local database serializes the simulated ownership decisions and edits. The repository copy and simulated target are separate stores. The exercise does not prove atomic recovery across them, durable remote exclusion or authenticated attribution.
