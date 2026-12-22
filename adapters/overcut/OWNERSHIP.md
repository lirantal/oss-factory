# Who can change a snapshot field?

[The ownership map](field-ownership.json) governs what [snapshot sync](README.md#sync-a-published-change) may import. Today the published definitions still govern execution. Shadow mode covers ten delivery Review spans, twelve standalone fields, four fields apiece for [Triage](STANDALONE.md) and [Code Review](REVIEW_WORKER.md), ten more workflow step arrays and [nine fields on each of 12 roles](ROLE_INVENTORY.md). No syncable field has transferred to Git.

The [project comparison](ENVIRONMENT.md) reads settings outside the native export surface. Sync cannot refresh the environment definition or its activation evidence. A new published version requires a separate activation check. Credential values are external.

| Mode | What sync may do |
|---|---|
| `observed` | Refresh the published value. This is the default within the existing import scope. |
| `shadow` | Refresh the published value while keeping Git's candidate and reviewed pins separate. |
| `managed` | Carry the same value through a refresh. Refuse any change to Git's value. |
| `external` | Preserve the reference controlled by its separate owner. Never import secret values. |

## A claim in format 1

This **synthetic example** would protect one manifest limit while allowing a change to its sibling `idleTimeoutHours`.

```json
{
  "surface": "manifest",
  "section": "orchestrations",
  "key": "pr-to-ready",
  "path": "/limits/maxActiveInstances",
  "mode": "managed"
}
```

Each rule names one existing location. The target must match the adapter and the [Review register](review-ownership.json). The index binds stable keys to source IDs and canonical files. The bundle cannot supply a policy.

- `export` starts at a native workflow, orchestration or saved agent document. Agent documents participate in field checks. Snapshot imports still accept only workflows and orchestrations. Use `/orchestration/definition/limits/maxActiveInstances` for the native counterpart above.
- `manifest` and `index` start at the named workflow, orchestration or agent row. A claim covers that location only. Review all representations during adoption. A projection can omit or normalize a native value.
- Paths use JSON Pointer escaping for object keys. Claim a whole ordered array, never a numeric position within it. Comparison preserves types, nulls, array order and literal text. Object key order and JSON formatting are immaterial.
- For Review instructions, use either one whole-field mode or a complete `slots` map of observed, shadow and managed spans. A managed span must occur exactly once at its reviewed Unicode offsets and match its recorded digest. Moving, duplicating or losing it requires review. Text outside the span may change if those checks still pass.
- Missing files, unbound paths, unknown formats, duplicate keys and overlapping claims fail validation. Sync never expands the set of generated manifest fields based on the map. Access, routes, credentials and the phase model stay authored. Capture dates are sync bookkeeping.

## When a refresh conflicts

Sync checks the complete proposed batch, including indirectly recomputed agent usage. A conflict names the mode and field without displaying either value. No export, index entry, verification date or manifest field is copied back on refusal. There is no partial merge or force option. Use an isolated checkout with one sync process. The final multi-file copy has no crash transaction or writer lock.

1. Preserve the observation privately. Compare the last verified baseline, the Git value and the published change at the reported path. Check version pins and dependencies.
2. Resolve the drift under the [maintenance procedure](PLANNING.md). A Git change, a restore and an ownership handback each need their own review. Never weaken a claim or advance a pin to make an import pass.
3. Recapture and retry after reconciliation. Run `python3 scripts/validate.py`, `python3 scripts/test_ownership.py` and `python3 scripts/plan_review.py --offline --preview`. A legitimate shadow refresh can invalidate the compiler's separately pinned baseline. Inspect the full native diff before rebinding it.

The planner reports ownership for each Review span. A mixed or otherwise non-shadow parent needs explicit adoption review before the existing shadow rehearsal can use it. This map cannot enable a writer or authorize a deployment.

## Disposable handback exercise

Run the [offline ownership lifecycle](../../docs/FAC_OWNERSHIP.md). The [import mirror](review_transfer.py) creates its own temporary directory and copies only repository JSON inputs. The simulated writer receives the isolated reporting field. It never receives an indexed parent.

At v2, the ordinary importer rejects the console replacement. After independently verifying the v3 resolution, the exercise models a separately reviewed Git edit on the copy. It checks the complete reconstructed export against the compiled Ready proposal, advances only the copied intent and corresponding baseline evidence, then exercises normal sync and recompilation. This fixture step grants no override to snapshot sync.

After the freeze and release, only Ready's `report` slot becomes observed on the copy. The identical console edit at v4 imports without advancing the copied compiler pins. Compilation must then report stale evidence. The real map, exports, spec and pins remain untouched.
