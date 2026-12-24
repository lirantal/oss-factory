# Project bindings · Phase 5D

FaC can compare the settings needed to run the saved factory even when those settings are missing from workflow exports. The offline comparison found zero differences for the recorded scope. Overcut continues to control execution. No project setting has transferred to Git.

## Reproduce locally

```sh
python3 scripts/validate.py
python3 scripts/test_onboarding.py
python3 scripts/test_environment.py
python3 scripts/test_binding_fixture.py
python3 scripts/test_ownership.py
python3 scripts/compile_environment.py
python3 scripts/compile_environment.py --verify
```

Start with `fac-out/environment/summary.md`. The graph lists script references, parameter use by step, direct entries, callers and dependencies affected by deactivation. The candidate maps settings to native IDs for comparison only. It is neither a complete inventory of the account nor an API request. The plan binds the inputs, records changed paths and flags unknowns. Verification rebuilds all four files alongside the plan without rewriting them and checks the one-hour plan window. Keep these files local.

## Evidence and ownership

| Setting | Desired source | Saved comparison |
|---|---|---|
| Project selection | [Environment](../../spec/environment.json) requires explicit opt-in and selected access | [Index](index.json) records SELECTED. The comparison covers Paperlens and create-node-lib only. It does not enumerate all listeners. |
| Activation | Explicit booleans for each stable key | The [deployment inventory](README.md#deployment-inventory) records 19 active workflows and 14 active orchestrations on 2026-12-24. The [baseline](environment-baseline.json) ties these observations to published versions. The 13 agent files record active profiles. See the deployment inventory for the latest check. |
| Project parameters | [Manifest](../../spec/factory.json) defaults and orchestration overrides | The index supplies the saved settings. The compiler translates stable parent keys to source IDs and finds parameter references in workflow steps. |
| Workflow credential references | Environment aliases select workflow keys. The manifest describes the required grants. | The baseline maps each alias to a credential name. Index attachments, manifest references and script locations are cross-checked. Secret values remain external. |

Repository selection, publication, activation and credential coverage are independent. An unused active profile has no assigned task. An inactive diagnostic outside the rebuild inventory stays excluded. A profile render preserves observed activation while the separate project report can propose a change. Neither path can enable anything.

The [adapter](environment.py) checks project, identity, version, policy and [role inventory](ROLE_INVENTORY.md) pins before comparing settings. A snapshot refresh leaves authored environment intent and the pins alone. Review new published versions, recheck activation and attachments independently and update the evidence together. Never infer activation from a commit or clear a mismatch by copying the candidate into the index.

## Repository onboarding

On 2026-12-22 the project settings showed `lirantal/create-node-lib` (GitHub repository ID `80343110`) listening to events for code and tickets. The maintainer confirmed selection for both the issue automation and CI approval tokens. No Overcut setting, permission or workflow was changed during onboarding.

[PR #68](https://github.com/lirantal/create-node-lib/pull/68) installed the two metadata-only labeler files. On [main at 754045c](https://github.com/lirantal/create-node-lib/commit/754045c07315fdf471756cd5542f1c462edfa54f), the onboarding script verified both file hashes, five labels and the Actions policy scoped to `.github/workflows/labeler.yml` (ID `38470`). The read-only repeat returned exit 0. This verifies setup. A production command still needs to establish effective token access and end-to-end behavior.

The manifest's `tested` list and the baseline's `verifiedSelections` record this onboarding scope. Treat the two-repository projection as a comparison only. Never use it to replace the full project selection. The public Explorer omits repository inventory and continues to show the separate Paperlens security scope.

## Routing and access

Direct workflow triggers use the two project defaults. An orchestration override takes precedence for that parent only. The eleven standalone jobs override `standalone_intake_route`. Issue to PR alone sets `issue_to_pr_manages_routing_labels` to the string `true`. The other contexts retain the string `false`. A route can choose a worker but cannot establish requester authority. Four security entry filters retain Paperlens scope, including the main branch requirement for automatic merged scans.

| Reference | Workflows | Potentially affected orchestrations |
|---|---:|---:|
| Issue automation | 5 | 14 |
| Scanner | 2 | 4 |
| Fork push | 1 | 1 |
| Fork evidence | 2 | 1 |
| CI approval | 1 | 1 |

The 11 attachments reach nine distinct workflows. Impact includes direct authorizers that signal parents through labels. A reference in a script describes intended use. It cannot establish vault coverage, prove agent isolation or limit a broadly privileged token to those operations. An upstream binding grants no implied fork access. See [credential inventory](../../docs/ACCESS.md#credentials-inventory).

## Rehearsal and recovery

The [fixture](../../scripts/fac_binding_fixture.py) uses an invented project, repository ID, branch head and numbered credential generations. It has no client, credentials or write path to a provider. The [onboarding tests](../../scripts/test_onboarding.py) run the existing labeler procedure against a mocked API. They separately check for a pending template PR. The fixture does not change the live onboarding command.

1. Reject an unregistered repository. Require selected mode, explicit opt-in, successful onboarding at the same identity and revision, and no pending template PR. Selection alone leaves the fixture inactive.
2. Confirm each credential's identity, scope, consumer list and isolation flags. Check routing settings before activation. The new repository cannot inherit Paperlens scan eligibility.
3. Stage a replacement under the same alias. Simulate incomplete readback, restore the previous generation and retry. Retire the previous generation only after matching readback. Reject stale generations.
4. Revoke the scanner reference. The simulation marks two workflows and four parents affected while standalone Review remains available. Revocation also invalidates pending replacements. The check conservatively flags dependencies. Effects on running instances remain unverified.
5. Deactivate, revoke the remaining fixture grants and detach. Repeated configuration, successful rotation and detachment produce zero additional effects.

The baseline rehearsal runs only for an unchanged comparison. A changed candidate receives its own diff and no baseline rehearsal credit. The [tests](../../scripts/test_environment.py) exercise detachment, grant reassignment, disabled dependencies, drift and altered reports on disposable copies.

## Evidence still needed

The compiler does not verify immutable GitHub repository IDs or the full live project selection. The saved records cannot establish today's active versions, resolved parameter values, global injection, effective grants or revocation. On an [isolated target](CANARY_QUALIFICATION.md), verify these independently with fresh identities, disposable credentials and sanitized receipts. Check ongoing instances before deactivation or detachment. Keep the [onboarding checkpoint](../../docs/OPERATIONS.md#onboard-a-public-repository) and [incident procedure](../../docs/OPERATIONS.md#suspected-exposure-or-unauthorized-action) in force. A successful offline comparison grants no rollout authority.
