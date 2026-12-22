# FaC canary 01 · Report check links

**Offline preparation only.** The proposed canary tests whether one reporting instruction can travel from a reviewed Git change through a draft, publication, independent verification and recovery. It has no remote binding or deployment authority. A successful drill gives no evidence about a provider's effective permissions or a model's behavior.

## Reproduce and verify

Run from the repository root with Git and Python 3.11+ on Linux or macOS.

```sh
python3 scripts/prepare_canary.py
python3 scripts/prepare_canary.py --verify
python3 scripts/test_canary.py
```

The first command creates the local maintainer packet `fac-out/canary.md` and machine record `fac-out/canary.json`. The second rebuilds both comparisons and repeats both recovery drills from scratch, then checks the saved files without overwriting them. Exit 0 means the local checks passed. Exit 2 means missing, changed or unacceptable evidence. Disregard older packets after any failure. Keep the files local. The fingerprint covers the source revision, input and toolchain digests, selection evidence, exact values and example item. A digest cannot grant approval.

## Selection and ownership

The existing Review compiler offers a reporting option in Ready alone. The shared eligibility alternative would change three parents. Issue to PR governs implementation and completion. PR to Merge can lead to a merge. The source assessment derives event types, job counts and reverse pins from the validated graph. No source parent is eligible for publication in this exercise.

The factory maintainer owns the proposed exercise. The only permitted difference on a new, unbound `review-report-canary` fixture is `/report`.

```diff
- Report the evidence and outstanding checks in the outcome.
+ Report the evidence and outstanding checks with check links in the outcome.
```

Construct the object from the two reviewed values. Never clone a production object. The isolated document contains no repository, account, workflow, agent, runner, credential, trigger, external tool or consumer references. The real Ready parent stays in shadow. Verify CI and Deliver Fork Fix both require Ready v9. The packet preserves both blockers. A change to the source contract, ownership, comparison scope or reviewed pin set requires reassessment.

## What the offline evidence must show

| Check | Pass condition |
|---|---|
| Input | Current compatibility comparison is clean. The example changes only the Ready reporting span. Both other parent exports remain identical. |
| Isolation | One local document, one allowed field, one reviewed pair of values. No activation, trigger, grants, existing draft or other resources. |
| Publication | Exactly one draft save and one publication per independent forward drill. Full committed content matches the candidate. |
| Lost draft response | The target and journal establish the save. Only publication remains. |
| Lost publication response | The target and journal establish both effects. No additional publication occurs. |
| Repeat | Replay causes zero additional effects and fresh planning yields zero operations. |
| Recovery | A separate rollback plan restores the entire baseline at a new version. The local sequence is v1 → v2 → v3. A fresh plan against the restored state is empty. |
| Refusal | Unexpected access, competing edits, incorrect attribution or changed evidence prevent continuation. Preserve the last verified checkpoint. |

The synthetic operator is the sole simulated actor. The [fixture](../scripts/fac_documents.py) checks complete content by fingerprint. The [writer](../scripts/fac_writer.py) requires independent effect records. Each run uses private temporary storage that is discarded on completion.

## Proposed isolated exercise · requires separate authorization

Check the [adapter qualification record](../adapters/overcut/CANARY_QUALIFICATION.md) before selecting a target. Evaluate the environment and the native representation separately. Verify that the reporting sentence can be stored, versioned and restored without adding triggers or executable dependencies. If the only viable exercise changes metadata, give it its own scope and acceptance criteria. It cannot demonstrate reporting behavior.

The following is a future test protocol. All remote prerequisites are unverified. The first exercise is configuration-only. Keep traffic at zero and activation disabled throughout.

1. **Bind and qualify the target.** Use a new disposable environment and one inert object, separate from production, shared libraries and real repositories. Record immutable environment and object identities privately. Establish effective grants including inherited permissions, absence of delivery credentials and event sources, no active instances, independent history and reliable readback. If the provider needs a production dependency, choose a different fixture.
2. **Establish the baseline.** Any provisioning or seeding needs explicit scope. Record the disabled baseline, complete native document, version, settings, bindings, zero consumer and trigger inventory, and absence of human drafts. Review the field mapping and compare a fresh observation. Preserve the original for recovery.
3. **Approve exactly one change.** The maintainer approves the protected revision, current plan, field mapping, target, baseline version, proposed full-content fingerprint, named operator, verification owner, expiry and recovery authority. Record cleanup scope. Recheck immediately before acting. Stop if anything differs. Use a conditional operation or verified exclusive edit window. Leave unsupported mutations with the maintainer. A local lock cannot exclude console edits.
4. **Verify each boundary.** Record intent before the save. Verify draft identity, exact diff and unchanged committed state. Before publication recheck draft ownership, content, target, expiry and exclusion. After publication verify exactly one new version, the full committed content and preserved fields, actor and attempt, no draft, disabled triggers, unchanged grants and zero runs. Do not enable traffic.
5. **Observe and recover.** Proposed observation window is ten minutes after publication, with independent checks immediately and at the end. Review the entire interval for unexpected runs, edits or effects. Require zero unexplained events and an empty repeat plan. Then rehearse the separately authorized restore, repeat the same observation checks, and verify baseline equality at a new version. Record the disposition before any cleanup.

Version numbers above are local examples. Bind actual checks to observed identities. Keep only sanitized evidence including revision, plan and document fingerprints, timestamps, actor and attempt references, versions, observations, decision and recovery result. The maintainer reviews the evidence before any expansion. Success confers no production authority.

## Stop and recovery decisions

| Finding | Response |
|---|---|
| Unknown target, inherited access, enabled trigger or changed scope | Stop before any mutation. Requalify or replace the isolated target. |
| Timeout or missing response | Re-read version history, draft, actor evidence and complete content. Continue only from the first uncompleted effect with proof. Never blindly retry. |
| Matching content without actor evidence, unexpected version or competing draft | Preserve the draft and audit history. Escalate to the maintainer. Do not discard, restore over, or publish another editor's work. |
| Wrong committed payload or unexpected activity | Halt further changes. Notify the recovery owner. Contain only under explicit authority. Reconcile any external effects separately. |
| Restore needed | Re-observe the current version, pins, drafts and instances. Prepare a fresh reverse change and require rollback authority. Verify the new committed baseline and disabled state. Incompatible recovery needs a reviewed roll-forward. |
| Exercise finished | Under cleanup authority, retire only the disposable object, revoke temporary grants, check for leftovers and record the final disposition. Otherwise leave it disabled and record the outstanding cleanup owner. |

## Separate behavioral acceptance example

No runner or model was invoked. If a later test of runtime behavior is separately authorized, use only the synthetic item and reserved links in the packet in a disconnected harness. Supply one passed build and one pending lint check on the same synthetic head. Require both statuses, both exact supplied links and an explicit outstanding lint check. Reject invented links, a different head, readiness or approval claims, and any attempted external action. Do not activate the configuration canary to perform this test.
