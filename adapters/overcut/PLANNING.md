# Review planning · read-only

[Architecture](../../docs/FAC_ARCHITECTURE.md) · [Decision 021](../../docs/DECISIONS.md#021--separate-migration-from-policy-changes) · [Historical pilot](FAC_REVIEW_RESULTS.md)

## Run it

From the repository root with Python 3.11+ and Git, run the following locally.

```sh
python3 scripts/compile_review.py
python3 scripts/plan_review.py --offline --preview
python3 scripts/plan_review.py --offline --verify fac-out/plan.json
```

Open `fac-out/explorer/review.html` to compare the three candidates with the baseline and follow the guide, nested canvas and route map. The PR preview uses the same offline command. The normal Explorer build stays separate. No API access, secrets or writer are required.

- Default **compatibility** re-creates the published phrasing in the adapter. With the reviewed inputs all three complete exports match byte for byte. Shared eligibility and Ready reporting edits still reach the appropriate callers.
- For a deliberate impact exercise run `python3 scripts/compile_review.py --mode composed`, then `python3 scripts/plan_review.py --offline --mode composed --preview`. The first command prints the exact local changed spans and writes candidates to `fac-out/composed/`. The second reports three instruction changes and exits 2 because Verify CI and Deliver Fork Fix both pin Ready v8. Their approved producer versions are recorded in [review_impact.py](review_impact.py). The proposed wording omits the pilot's extra stop. No behavior change has been accepted.
- Repeat `--select pr-to-ready` with additional parent keys to check a proposed scope. Planning always examines all three and blocks a selection that would hide another affected parent. The full impact remains visible. No selection can override a pin.
- Each run replaces `fac-out/plan.json` and `fac-out/summary.md`. Rebuild the preview with the same flags to update it. Only the summary and candidate guide are public projections. Keep the plan and input observations restricted. Never publish `fac-out/` wholesale.

| Exit | Meaning |
|---|---|
| 0 | Clean within the stated scope. Offline means Git comparison only. |
| 1 | Reviewable differences, with no blocking precondition in scope |
| 2 | Blocked, incomplete or expired. Inspect the reasons before reconciling. |
| 3 | Execution, input or binding error. Disregard previous output. |

Without an evidence flag, the planner records unknown observation and exits 2. The local contract workflow definition accepts 0 and 1, attaches a preview before failing on 2 and stops on execution errors. It does not schedule a reader.

## Plan v1 and evidence

[Portable primitives](../../scripts/fac_plan.py) classify whole objects. A fingerprint covers canonical JSON, including ordered arrays, types, nulls, literal prompts and all unknown fields. Object key order and serialization whitespace are immaterial. The compiler separately pins raw source bytes. [Adapter planning](review_plan.py) reports counts, risk categories and ownership for all three comparisons without emitting observed text. A complete-object conflict can include edits to different fields. Never silently merge them. A version-only change, draft or deactivation is reported independently of content equality.

The deterministic content binds source commit, working input digest, Python and planner versions, creator role, rendering mode, project, scope, review slots, source map and payload fingerprints, dependencies, change risks, verification and recovery. The ordered operations are requests for review. The outer envelope adds creation, observation and expiry times and an artifact digest. Use the content fingerprint to group repeated findings on the same revision. Recheck with the same mode, selection and evidence plus `--verify PATH`. Verification rebuilds from source and rejects a mismatch or expiry. The one-hour validity window is a local planning default measured from the earlier of capture and creation. Digests detect changes. Trusted provenance and approval must be established separately.

[Dependency fingerprints](review-dependencies.json) bind opaque worker exports, their metadata, referenced roles and policy inputs. [Impact analysis](review_impact.py) follows authorization, membership, independent standalone consumers, agents, credential references and the two embedded pin sets. Compute the closure even across cycles. Affected consumers are possible impacts, never an inferred safe rollout order. Risk categories are conservative review prompts. For example, instructions can affect branch selection without a structural trigger edit. A changed fingerprint requires inspection of both the native diff and declared permissions. After an accepted snapshot refresh, compare `dependency_fingerprints` against the register and review each replacement alongside any revised pin, source range and test. There is no automatic repinning.

## Observation boundary

The separate [reader](review_reader.py) accepts a protected transport returning unwrapped MCP results. It uses two paginated inventories, indexed workflow details and committed parent exports with before, after and final state checks. It has no writer or ambient transport. For an authorized capture, verify the workspace, project and selected repository mode using the [pilot protocol](FAC_PILOT.md#live-read-only-protocol). Run only reviewed protected code. Save the private result of `collect(call, index)` outside the checkout with owner-only access. Run `python3 scripts/plan_review.py --observation /absolute/private/capture.json`. A supplied file is evidence for comparison, never proof of its own authenticity. Excluded inventory is counted as unmanaged. Effective permissions, role isolation, external settings and unrelated objects are outside this comparison. No live claims about them follow.

For the original date-only receipt use `--replay-pilot /absolute/private/evidence.json`. It checks target, base, versions, zero-difference receipts and final sweep before representing the historical observations with the matching indexed exports. Raw exports were not retained. This replay always reports historical-only and remains blocked. It cannot establish current parity.

**Access review still required.** No protected reader identity, scheduled job, remote reporting or live deployment is configured by this work. Before enabling a reader, validate read-only scope, protected revision and transport, isolated output retention and redaction, rate limits and authentication outside contributor jobs. The factory maintainer owns unresolved drift. Group repeats by fingerprint, investigate changed credentials, triggers or merge checks immediately, and triage other drift before the next proposed change. A separate decision is required before sending alerts.

## Reconcile deliberately

| Finding | Maintainer action |
|---|---|
| Intended difference | Review exact candidate spans and affected consumers. Keep in shadow. |
| Drift or conflict | Preserve drafts and record evidence. **Adopt** only after explicit review of the live behavior and verified sync. **Restore** only through a separately authorized change with compatible dependencies. Rebuild the plan. |
| Converged externally | Verify provenance, version and activation. Reconcile the reviewed record without republishing. |
| Unknown, unsupported or unmanaged | **Defer** with an owner and follow-up date. Recollect missing pages or capabilities. Require explicit binding and adoption for a preexisting object. |
| Removed key | **Retire** by separate decision after reviewing consumers and in-flight work. Absence never requests deletion. |

During an emergency, preserve the before-state and actor, use the existing authorized manual process and [sync procedure](README.md#sync-a-published-change), then re-observe and review the baseline and ownership changes. Keep authored intent independent. Recovery requires a fresh plan against current state. Reverting configuration cannot undo prior comments, pushes or merges.

### Initial reader access review · 21 December 2026

The MCP catalog exposed 143 operations. Discovery provided no operation to attest the session principal's effective read-only grants. The [existing runtime credential](README.md#rebuilding-ci-first-pr-to-ready) has Owner authority and its consumers use different operations. Do not reuse it. Leave the existing daily device check untouched.

A future protected transport needs only `list_workflows`, `list_orchestrations`, `get_workflow`, `get_orchestration` and `export_orchestration` with committed reads enforced for the selected project. Detail and listing responses can contain drafts. Discard their bodies after projecting metadata. The local recording transport tests this access pattern. Before connecting a scheduler, obtain independent evidence of the principal's grants and denial of writes, including drafts, without probing production mutations. If the provider cannot isolate the identity, retain operator-assisted reads.
