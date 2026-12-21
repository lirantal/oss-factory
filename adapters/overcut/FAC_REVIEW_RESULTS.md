# Review pilot · 21 December 2026

> Historical results at the pilot revision. [Phase 3](PLANNING.md) now defaults to compatibility and revises the optional wording. Use the recorded tool revision to reproduce these original diffs.

**Recommend proceeding to read-only planning after maintainer review. Hold publication for all three parents.** One rule now changes three complete exports. The proposed wording can change supervisor decisions. Neither runtime equivalence nor safe publication has been proved. No automation was run or changed.

Base `577363176e45a82143c72097a44b7ce0faf72abd` · Tool and fixtures `84c04eb71e45dd59d29d48ab4429bfd73e58ab46` · [Protocol](FAC_PILOT.md) · [Decision 020](../../docs/DECISIONS.md#020--compile-one-review-pass-in-shadow-proposed-fac-phases-12)

## Comparison

B is the indexed published export. C is the locally rendered export, including wrapper and references. L is the parsed committed export read via MCP. Each version ID below is identical in B and L. Counts are changed JSON paths. Object key order and JSON serialization whitespace are immaterial. Array order, string contents, missing fields, nulls and types matter.

| Parent | Published version and ID | Active | Parent draft edits | B → C | B → L | L → C |
|---|---|---|---|---|---|---|
| Issue to PR | 10 · `cmxw4gg3q00bsqlcy9lgfrdnf` | yes | no | 1 | 0 | 1 |
| PR to Ready | 8 · `cmxwxoktt00skqlcykvhgx8nh` | yes | no | 1 | 0 | 1 |
| PR to Merge | 3 · `cmxw4gm9d00awn5v7syubkr28` | yes | no | 1 | 0 | 1 |

The only changed path is `/orchestration/definition/instructions`. Below are the **complete changed spans**, in parent order, for both B → C and L → C. No other text or prompt changes. No version-only drift.

```diff
issue-to-pr-implementation
- After a PR exists, run Code Review. If it identifies actionable fixes, run Fix Review Comments and then review again within the limits.
+ After a PR exists, run Code Review. For review findings, run Fix Review Comments at most once per review and only immediately after a successful Code Review on the exact current head. Require actionable, unresolved findings with a clear, scoped fix within the remaining limits. If review is inconclusive or the fix is unsafe, stop and explain the blocker. Review a confirmed changed head again within the limits. A patch alone remains unresolved until applied.
pr-to-ready
- Run Fix Review Comments only directly after a successful Code Review that reports actionable findings with a clear and scoped fix.
+ For review findings, run Fix Review Comments at most once per review and only immediately after a successful Code Review on the exact current head. Require actionable, unresolved findings with a clear, scoped fix within the remaining limits. If review is inconclusive or the fix is unsafe, stop and explain the blocker.
pr-to-merge
- After scope passes, run Code Review and inspect the output for the exact reviewed head SHA and actionable findings. After each successful fix push or change in the current head, run Code Review again. Dispatch Fix Review Comments only immediately after a successful review with a clear actionable finding. Use at most two fix passes.
+ After scope passes, run Code Review and inspect the output for the exact reviewed head SHA and actionable findings. After each successful fix push or change in the current head, run Code Review again. For review findings, run Fix Review Comments at most once per review and only immediately after a successful Code Review on the exact current head. Require actionable, unresolved findings with a clear, scoped fix within the remaining limits. If review is inconclusive or the fix is unsafe, stop and explain the blocker. Use at most two fix passes.
```

- **Issue** has the largest possible behavioral change. It makes eligibility, head confirmation, the blocked outcome and unapplied patch handling explicit. Check that the added stop does not prevent a legitimate retry. The shared restriction applies to review findings. The separate marked-issue path still sends persistent blockers to the fixer and requires review, fresh security verification and checks. Existing PR reuse, design reuse and breakdown remain intact.
- **Ready** already asks for a direct successor and a clear scoped fix. The added per-review bound and explicit stop could make the supervisor stop earlier. Green CI must precede review again after a push. Both fixers consume the same five attempts. Only the immediate qualified denial permits one isolated delivery. An undelivered patch ends blocked pending fresh authorization. No merge.
- **Merge** retains its direct successor, two attempts, patch wait, changed-head review, fresh approval, one extra wait window and final verifier. The new scope, unresolved and stop language may narrow eligibility. Only a confirmed GitHub merge SHA completes the request.

None of these differences is classified as purely editorial. No second supervisor, independent budget, event, trigger, tool or credential grant is introduced. A manipulated finding can still influence supervisor routing and proposed code. Existing deterministic receivers remain essential.

## Ownership register and example

[Format 1](review-ownership.json) binds the selected project and stable parent keys to the indexed source and published IDs. SHA-256 covers each entire baseline file as bytes and each decoded slot as UTF-8. Slots are ordered, disjoint, unique half-open Unicode character ranges within instructions. They must match once. [Renderer](review.py) rejects stale pins or a missing, duplicated, overlapping or reordered slot. New fields need explicit review before repinning. Change interpretation only through a versioned migration with old and new ranges reviewed together. No implicit adoption on sync.

| Field or subtree | Lifecycle owner and evidence |
|---|---|
| `spec/phases.json` pass and caller policies, `spec/factory.json` routes | Maintainer-authored portable intent. Independent validator checks membership, edges, evidence, limits and standalone isolation. |
| Instruction slots in the register | Shadow only. Maintainers own proposed policy and adapter wording. Issue generates pass and clean, Ready pass, pushed, patch, clean and report, Merge pass, patch and clean. Combined pass slots include surrounding caller text. All slots except pass reproduce the baseline exactly. |
| Remaining instruction ranges, goal, definition name, gates, defaultModelKey where present, autoApprove, limits, entryTriggers, allowedWorkflows | Published owner, preserved verbatim in parsed JSON. Includes non-Review instructions, security, CI and merge exceptions. No added defaults. |
| `_formatVersion`, `orchestration.name`, `refs.workflows` | Native export metadata and references preserved in full. Never submit this envelope as an authoring request. |
| Manifest name, entries, workflows, limits, autoApproveThreshold and gate names | Derived by [projection](../../scripts/overcut_projection.py) from the snapshot. Lossy for full gates, instructions and absent fields. |
| IDs, versions, activation and draft presence | Provider metadata. Bind by ID and observe separately. No proposed change. |
| Parameters, grants, secret attachments, runner defaults and branch policy | External owners. See evidence limits below. Missing evidence stays unknown. |

Example — `spec/phases.json#/definitions/review/pass/eligibility` selects the shared qualifier in `review.py#fragments`. Ready combines it with its binding at `/delivery/pr-to-ready/review`. The original interval [2906, 3036) is replaced. The generated `fac-out/sources.json` maps both coordinate spaces and all preserved subtrees. `fac-out/graph.json` explains runtime routes, budgets, checks, effects and reverse workflow consumers. The graph never dispatches work.

While in shadow, make authorized manual changes through the [existing publication and sync process](README.md#sync-a-published-change). Review the updated snapshot, intent and affected hashes and ranges together. Leave candidates disposable. Never sync from a candidate or a draft.

## Reader capability and evidence

MCP discovery and schemas preceded reads. The project listing matched workspace `cmw9m5slf00ed3s4ajf9ip0im` via project link, project `cmw9m5t5h00ep3s4azldg5b48` via embedded script binding, name and SELECTED mode. Paginated lists to exhaustion and matched source IDs. For each parent, used get → export with `committed: true` → get. Parsed the returned JSON, checked full objects, first workflow (scope), ordered allowed lists and references (10, 6, 4). Rechecked the indexed workflow versions, orchestration inventory and all three parent details at the end. No movement. Live checks used direct MCP reads and in-memory comparison. [Python comparison](review_compare.py) exercises the protocol with an injected reader in fixtures. Raw responses are excluded from Git.

| Capability | Result and limit |
|---|---|
| Inventory and activation | All 18 indexed workflows and 14 orchestrations active at indexed versions. All 13 agent IDs active. Effective role configurations and runtime isolation unverified. |
| Exclusions | 29 workflows total. Outside the baseline, six inactive published, three inactive draft-only and two active draft-only. 22 orchestrations total. Four inactive published and four active draft-only excluded. No diagnostics imported. |
| Draft visibility | Code Review has unpublished changes. Protect that draft and review it separately before adoption. Detail definitions may show drafts. Never substitute those for committed exports. |
| Version discovery | Detail IDs and version history readable. No lock or atomic inventory guarantee. Parent export content verified. Dependencies checked by version and reference, without re-exporting worker bodies. |
| Parameter scope | Both project defaults matched. Effective orchestration reads matched all 14 indexed bindings. One additional standalone route override belongs to an excluded inactive published orchestration. Actual per-run repository and agent precedence untested. |
| Credentials | Five indexed secret names present, global injection off, zero agent assignments, workflow counts consistent. Counts do not prove exact attachments. No values read. Effective grants, selected repository coverage, branch permissions, model defaults and inherited tools unknown. |
| Concurrency and rollback | Conditional publication, draft preservation, exclusion of other editors and restoration of compatible versions unproved. Require a separate isolated recovery exercise before considering a writer. |

### Dependencies outside parent membership

- Verify CI and Deliver Fork Fix require **Ready v8**, the exact project, PR item, same instance and direct ancestry. Verify CI checks scope v4, its own v1 pending result, fork delivery v4 and review/CI fixers v6/v1 as applicable. Delivery checks those fixer versions and CI gate v1 on the CI path. The review predecessor is bound by workflow ID and status. Code Review is published at v3. These numbers matched version history. **A Ready v9 alone would fail both guards.** No equivalent parent pin identified for Issue or Merge. Recheck before any rollout.
- Review and fixer use the runner integration. Scope, authorization and the final merge script share the issue automation credential. Ready also depends on the CI, fork push and restricted-use runtime lookup credentials. The latter has broad Owner authority. Marked Issue verification depends on the scanner credential and pinned skill. See [grant requirements](../../docs/ACCESS.md) and [index](index.json). No new privilege is inferred.
- Issue depends on its routing-label override. Standalone review and fix remain separate consumers with separate route overrides. Explorer, rebuild tests, projection and manual sync consume the records. Dashboard or external readers beyond the repository are unknown.

## Reproduction and cost

From the repository root, with Python 3.11+ and Node, run the following offline.

```sh
python3 scripts/compile_review.py
python3 scripts/test_review.py
python3 scripts/validate.py
python3 -I scripts/test_scope.py
for suite in onboarding intake handoff rebuild analysis boundaries delivery ci_first fork_delivery scanner
do
  python3 "scripts/test_$suite.py" || exit 1
done
python3 explorer/build.py
python3 explorer/tests/build_test.py
node explorer/tests/graph_test.cjs
git diff --check
```

Passed on Python 3.14. Two fresh builds matched byte for byte. A reproduction requirement changed all three passes, requesting check links changed only Ready and standalone received no candidate. Seven pilot tests cover refusal, policy traces, preservation and comparison. Existing suites exercise exported scripts against synthetic data including stale CI, wrong scope, duplicate delivery and scanner failures. Browser checks followed the original guide, nested Review, both comparison links and the Merge route map. The public routes and templates need no change. No model, live workflow, branch write or merge was tested.

The pilot adds roughly 700 lines including tests, pins and documentation before this packet. Ten spans need maintenance to share one decision. The live copies still exist. Exact pins make manual edits visible but force review even for unrelated snapshot changes. A cheaper fallback is to retain phase validation plus three manually maintained supervisors. The mutation evidence justifies trying read-only planning. Before expanding ownership, consider keeping the seven unchanged slots observed and decide whether the stricter wording is desirable.
