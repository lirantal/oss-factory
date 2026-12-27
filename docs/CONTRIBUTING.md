# Building the OSS factory

Start with the maintainer's requested behavior. For example, “triage a ticket once when a writer requests it” belongs to this factory. “Show every caller affected by a worker change” belongs to Factory as Code (FaC). We keep them together so one PR can show the rule, its compiled effect and the tests that explain it.

## Two responsibilities in one checkout

| Question | Where to work | What belongs there |
|---|---|---|
| What does Liran want automated? | **Factory instance** · [catalog](WORKFLOWS.md), [routes](ORCHESTRATIONS.md), [spec](../spec/) and scenarios | Commands, consent, prompts, budgets, allowed workers, labels, repository opt-in, chosen roles and expected outcomes |
| How is this particular instance connected? | **Instance bindings and evidence** · [deployment inventory](../adapters/overcut/README.md#deployment-inventory), [index](../adapters/overcut/index.json), exports and ownership records | Target IDs, reviewed versions, credential aliases, selected settings and observed definitions |
| How do we interpret, compare and rehearse changes? | **FaC system** · [design](FAC_ARCHITECTURE.md), validators, compilers, planner, readers, simulations and tests in [scripts](../scripts/) | Reusable contracts, algorithms, dependency analysis, verification and recovery |
| How does that work in Overcut? | **FaC adapter** · [implementation](../adapters/overcut/) | Native rendering, projection, version semantics, evidence interpretation and sync safeguards |
| What will a maintainer see? | [Explorer](../explorer/README.md) | Shared rendering code plus routes and examples specific to this factory |

These are responsibilities, not package boundaries yet. Some Python modules know specific jobs and paths. The adapter directory contains both code and instance data. The [manifest](../spec/factory.json) mixes authored rules and fields projected from published exports. Check the [ownership register](../adapters/overcut/OWNERSHIP.md) before editing. A reusable rule can still be policy chosen by this factory.

**Authority today.** Overcut runs its published definitions. Git records the reviewed snapshot and proposed behavior. Shadow means we can compile and compare an edit while the published field still controls execution. No production field has transferred to Git. The selected repository list in [environment.json](../spec/environment.json) is intent. Confirm an actual attachment independently. Inclusion here, workspace membership and an installed integration are different things.

## First local run

Start from a trusted checkout. See [prerequisites and offline suites](OPERATIONS.md#offline-regression-suites). From the repository root, without service credentials, run

```sh
python3 scripts/validate.py
python3 scripts/compile_standalone.py
python3 scripts/compile_standalone.py --verify
python3 scripts/plan_review.py --offline --preview
python3 scripts/plan_review.py --offline --verify fac-out/plan.json
```

Open `fac-out/standalone-triage/summary.md` and trace `/triage` from [its job](../spec/standalone.json) through authorization to Automated Ticket Triage. It ends after one worker. Compare [its cases](../spec/standalone-triage-cases.json) with [standalone Review](../spec/standalone-review-cases.json), which adds scope assessment. Neither invokes the delivery fixer. Open `fac-out/explorer/review.html` for the separate shared Review pass in the three delivery parents. The normal Explorer shows the recorded factory.

On the original baseline the compatibility plan proposes zero changes. An offline observation of **unknown** says nothing about current drift. Exit 2 from the Review planner means inspect [blockers](../adapters/overcut/PLANNING.md) before proceeding. A changed revision, input or expired plan calls for a new comparison. Keep generated output and private evidence out of Git.

## Deliver a change

1. **Describe one event through completion.** Name the selected repositories, actor, original item and revision, authority, permitted effects, allowed workers, stop conditions and retry budget. Identify shared consumers. State one success, one refusal and one interruption or stale-input case. Reuse an existing worker when its authority fits.
2. **Find the owning source.** Use the table below. For a new resource outside compiler coverage, write the contract and synthetic cases first. Add the smallest missing validation and rendering support, or explicitly record what still needs manual comparison. Keep a proposed route out of the published inventory. Missing resources never imply retirement.
3. **Test the behavior and the machinery separately.** Check the intended difference and unchanged siblings. Exercise wrong actor, wrong target, changed revision and missing evidence where relevant. Inspect caller impact, credentials, model access and embedded version pins. Read [security](SECURITY.md) and [access](ACCESS.md) before changing authority. Test the same input again after recovery and require zero duplicate effects.
4. **Review the PR.** Run validation and relevant suites. Follow [Explorer checks](../AGENTS.md#keep-the-oss-factory-explorer-current) and inspect the affected paths. Describe the behavior change, tooling changes, affected repositories, evidence, unknowns and rollback separately. Update the catalog, routes and decisions when appropriate. Merging updates Git and rebuilds the public Explorer. It does not publish a workflow.
5. **Operate only within the requested scope.** For a separately authorized rollout, inspect current versions, drafts, dependencies and effective bindings first. Preserve human edits. Verify the published version and activation independently, then [sync the published export and projection together](../adapters/overcut/README.md#sync-a-published-change). Confirm the intended result against fresh evidence. A simulated writer cannot perform this rollout.

| Change | Start here | Local comparison and tests under `scripts/` |
|---|---|---|
| Review severity and Ready fixes | [policy](../spec/review-severity.json), [rebuild guide](../adapters/overcut/REVIEW_SEVERITY.md) | `test_ready_review.py`, `test_review_severity.py`, `compile_review_severity.py --preview`, `compile_review_severity.py --verify` |
| Delivery parent or shared Review | [phase](../spec/phases.json), caller rules in the manifest, [contract](REVIEW.md) | `plan_review.py --offline --preview`, `test_review.py`, `test_planning.py` |
| Merge outcome catalog | [outcomes](../spec/pr-merge-outcomes.json) and [runbook](ORCHESTRATIONS.md#merge-outcomes) | `pr_merge_outcomes.py --write` refreshes the runbook table. Run `test_pr_merge_outcomes.py` and the Explorer checks. |
| Standalone Review or Triage | [jobs](../spec/standalone.json), [entry and completion rules](STANDALONE.md) | `compile_standalone.py`, `test_standalone.py` |
| Code Review or Automated Ticket Triage worker | [workflows](../spec/workflows.json), [review prompts](../spec/review-prompts.json), [triage prompt](../spec/triage-prompt.json) | `compile_workflow.py`, `test_workflow.py`, `test_review_worker.py` |
| Agent, task, skill, tool or model | [roles](../spec/roles.json), [assignments](../spec/role-tasks.json), [impact](../adapters/overcut/ROLE_INVENTORY.md) | `compile_role.py`, `test_role.py`, `test_role_inventory.py` |
| Selected repository, activation or grant | [environment](../spec/environment.json), [onboarding](OPERATIONS.md#onboard-a-public-repository), [bindings](../adapters/overcut/ENVIRONMENT.md) | `compile_environment.py`, `test_environment.py`, `test_binding_fixture.py` |
| GitHub token type, permission or coverage | [requirements](../spec/github-tokens.json), [schema](../spec/github-tokens.schema.json), [provisioning](ACCESS.md#provision-github-tokens) | `test_github_tokens.py`, `compile_github_tokens.py`, repeat with `--verify` |
| Projection, ownership or replacement | [sync](../adapters/overcut/OWNERSHIP.md), [recovery](FAC_OWNERSHIP.md), [maintenance](FAC_MAINTENANCE.md) | `test_ownership.py`, `test_ownership_lifecycle.py`, `test_ownership_recovery.py`, `test_maintenance.py`, `rehearse_maintenance.py` |

Run each listed file with Python 3. Repeat the comparison commands in the table (except the Review planner, shown above) with `--verify`. Use the [full contract](../.github/workflows/factory-contract.yml) for cross-cutting changes. Existing tests include synthetic data and simulations. Keep them available for regression checks.

## Where this goes next

[Decision 031](DECISIONS.md#031--keep-the-factory-instance-distinct-from-the-fac-system) records the extraction boundary. Build requested workflows and agents here. When a new policy would require a hard-coded repository, identity, budget or prompt inside a reusable algorithm, make it an explicit input. Keep the target-specific implementation in its adapter. The [six-phase record](../FAC_PLAN.md#where-we-are) is evidence and design history. There is no requirement to repeat the research before contributing.
