# FaC pilot · Compile Review without publishing

[Roadmap](../../FAC_PLAN.md) · [Architecture](../../docs/FAC_ARCHITECTURE.md) · [Prior feasibility assessment](review-composition.md) · [Current adapter procedure](README.md#sync-a-published-change)

## Question and scope

Can one authored review pass render into three existing Overcut parent definitions while keeping the same supervisor, workflow identities, execution ancestry and caller-specific behavior?

Use the three stable parent keys below. Render complete candidate **orchestration definitions** locally. A complete export includes a wrapper and references that may differ from the authoring API input. Identify each representation in the report. Never pass an export blindly to an update method.

| Parent | Required entry and behavior | Must remain outside the shared pass |
|---|---|---|
| `issue-to-pr-implementation` | Review the linked implementation PR or a verified existing one. Return after a confirmed head change for another review. | Issue ownership, design reuse, breakdown, marked remediation checks and the security-specific return to fixing |
| `pr-to-ready` | Require green CI on the current head. After confirmed delivery return immediately to Verify CI. | Scope, CI approval, CI fixes, combined five-fix counter, one eligible fork fallback and fresh authorization after a blocked patch |
| `pr-to-merge` | Review after positive scope. Re-review after an applied fix or a changed head. | Two-fix limit, fresh approval, one extra wait window, branch and CI checks, expected-SHA merge and GitHub confirmation |

The shared pass is Code Review and at most one eligible Fix Review Comments invocation. Preserve the [full contract](../../docs/REVIEW.md). A single pass returning a result is a design abstraction. It does not imply a new child run.

## Evidence and constraints

The native UI experiment used unpublished Review lab drafts. The Allowed workflows picker in each parent showed the same two fixtures. Searching for Review pass produced no match. A control search for a published parent found its authorization workflow only. The workflow editor exposed no child-orchestration action. Draft exports contained workflow references. No child execution was demonstrated. Treat the result as evidence about the tested interface and revisit if the platform changes.

The synthetic drafts are outside the baseline. An active flag with no published version does not make a draft a production definition. Keep diagnostics, experiments and unpublished changes out of candidates. Do not edit or clean them up during this pilot.

[Verify CI](workflows/verify-ci.json) and [Deliver Fork Fix](workflows/deliver-fork-fix.json) validate parent and producer identities, versions and causal history. Review the [rebuild constraints](README.md#rebuilding-ci-first-pr-to-ready). Even changing only supervisor text may require a new parent version and coordinated script changes. Report that dependency as a blocker for future deployment. Do not relax the checks or regenerate those scripts in this pilot.

## Suggested implementation sequence

1. **Inspect the actual inputs.** Read [index.json](index.json), the three native exports, [factory.json](../../spec/factory.json), [phases.json](../../spec/phases.json) and [review_phase.py](../../scripts/review_phase.py). Record the Git revision and indexed published versions. Confirm which clauses exist only in supervisor prose. Trace the exact-head, patch, repeat and security exceptions.
2. **Classify fields.** The current [projection](../../scripts/overcut_projection.py) extracts selected fields. Gate names alone cannot reconstruct gates. Routes do not contain the full instructions. Keep [sync](../../scripts/sync_overcut.py) one-way for the verified snapshot. Never write candidate content to indexed exports.
3. **Author an independent shared rule.** Add only the minimum missing portable semantics to the existing phase definition. Store target-specific wording and parent-specific surrounding text in reviewed adapter inputs. Use stable, explicit slots. If extracting spans from a pinned baseline, require an exact match once and fail on changed or ambiguous content. Do not parse arbitrary future English to infer policy.
4. **Resolve outcomes.** Validate entry evidence, eligible findings, budgets, next steps, patch and blocked outcomes. Distinguish actual native constraints from supervisor guidance. Emit the common fragment and caller-specific clauses with locations back to their inputs. Preserve instruction ordering, punctuation, whitespace and line endings where possible.
5. **Render offline.** Use the pinned reviewed export for preserved fields. Render the owned instruction portions from independent intent. Verify complete workflow membership, first workflow IDs and references. Preserve exact native array order unless a specific equivalence has a test. Never use a fresh target read as a hidden input to rendering.
6. **Prove it is a compiler.** Modify one supported common input in memory and show the expected three changed fragments. Modify a valid caller-only input and show one changed candidate. Invalid changes should fail validation. Copying the baseline unchanged, keeping three independent copies of the same rule, or comparing only projected JSON fails this test.
7. **Observe live state.** Follow the read-only protocol below. Compare all three candidates even when indexed version IDs match. Never run the sync writer to make the comparison clean.
8. **Report and stop.** Present all differences, unknowns and affected dependencies. No draft, publish, activate, deactivate, trigger, grant, parameter update, installation or deployment step belongs in the pilot.

## Initial ownership proposal

| Field or concern | Pilot treatment |
|---|---|
| Shared Review rule and caller outcome clauses | Shadow generation with source spans. Review the full resulting instructions. |
| Goal, non-Review clauses, names, model, gates, confidence, limits, triggers and workflow references | Preserve from the pinned export. Independently verify known contract fields. Flag every difference. |
| Native object IDs, version IDs, active flags, draft status | Observe and bind to the target. Do not emit as desired changes. |
| Parameter definitions, overrides, secret attachment names and externally configured defaults | Check separately where readable. Report omitted or unavailable evidence. No secret value reads. |
| Workflow scripts, role configuration, raw scan evidence and unsafe diagnostics | Outside rendering scope. Inspect relevant dependencies through approved evidence only. |

Keep Unknown as an explicit state. If a new field appears, report its path and classify before considering deployment.

## Live read-only protocol

- Resolve the intended workspace and project using the existing adapter index, project listing and registered source IDs. Do not choose by name alone. Paginate the inventory. Keep a separate ledger of unrelated, inactive and draft-only objects.
- Use the supported MCP discovery and schema steps. Restrict collection to read and export methods. Record current published version, activation and presence of draft edits separately. A detail call can expose draft content.
- For each parent, read the version, request `export_orchestration` with `committed: true`, parse its JSON and re-read the version. Resolve workflow references and recheck relevant published dependencies. Repeat the whole-set version check at the end to catch changes between reads.
- Reject missing exports, partial data, wrong scope, mismatched refs or moving versions. On a transient failure retry a bounded fresh capture. Never substitute a draft for a missing committed export. Do not treat a stable read as a future write lock.
- Read externally stored settings only when supported and authorized. An unavailable setting remains unknown. Preserve human draft presence as a separate warning or deployment blocker even when published content matches.
- Use restricted temporary storage outside the public tree. Keep only sanitized metadata and synthetic fixtures in Git. Do not copy raw responses into CI logs or chat.

## Required test cases

| Fixture | Expected result |
|---|---|
| Same inputs, clean rebuild, different filesystem paths | Byte-identical candidate files and deterministic operation list |
| Common rule changed, Ready-only change, standalone control | Three affected callers, one affected caller, zero standalone changes respectively |
| Wrong signer, wrong item, missing scope or stale revision | No additional authority inferred from a review outcome |
| Green CI at H1, push H2 in Ready | Verify CI at H2 before further review. No inherited H1 approval. |
| Fifth combined fix consumed or two Merge fixes consumed | No sixth Ready fix or third Merge fix |
| Patch only, fork denial, stale producer, duplicate delivery | Only the qualified direct Ready fallback remains eligible. Missing ancestry blocks delivery. |
| Marked issue with stale or persistent findings | Reverify stale evidence or use the specific remediation loop. Never infer success from ordinary approval. |
| Merge head changes or checks keep waiting | Fresh review for changed head. Respect wait bounds and preserve the final verifier. |
| Unknown field, changed gate, activation drift or unrelated draft | Report separately. No overwrite, normalization trick or auto-adoption. |
| Missing workflow mapping, split version read or noncommitted export | Block or report incomplete. Never claim live parity. |

Run the repository's existing validation, rebuild, CI-first, fork delivery, handoff, scope, scanner and other relevant suites. Add direct tests for compiler behavior. A synthetic policy trace tests the design. An executed fixture tests the exported script. Neither proves a live supervisor's future decisions.

## Review packet

Deliver a short summary and restricted details. For each parent include the baseline and observed versions, active and draft status, generated and preserved field paths, exact native content diff, semantic impact, unknown settings, proof source, dependent pins and recommendation. Include the tool revision and reproduction commands. Show even a zero diff explicitly. Mark live comparison incomplete if evidence is missing.

Finish with one decision for the maintainer. Proceed to planning, revise the abstraction, or keep the existing model. A vote to proceed with planning does not authorize publication.
