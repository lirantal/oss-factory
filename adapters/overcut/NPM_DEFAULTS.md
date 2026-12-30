# npm user default rollout

The [portable policy](../../spec/run-policy.json) targets OSS Maintainer Factory. The [production guardrail](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/guardrails/cmyahomo90192cx8hhhooshg0) applies the Snyk block in On start to this project, including future workflows. On 30 December 2026, all 44 active workflows matched the compiled binding and priority. The [deployment record](npm-deployment.json) pins the block revision, reviewed scope and worker identities. The separate canaries remain isolated. Production jobs were not triggered for verification.

Run the following from a trusted checkout with operator access to repeat the comparison. The live check reads the block, Vault binding names, probe runs, project membership and effective rules on each worker. It fails on drift and never writes. Refresh the saved receipt after reviewing changes. The public Explorer shows the observation date and covered workers from the saved record. See the [security design](../../docs/SECURITY.md#dependency-registry-defaults).

```sh
python3 scripts/compile_run_policy.py
python3 scripts/compile_run_policy.py --verify --check-live-project
```

## Snyk verification

Maintain `SNYK_FIREWALL_TENANT_ID` and `SNYK_FIREWALL_TOKEN` in the [Library Vault](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t8l00ex3s4a9q2op8bn/settings/vault). Use a dedicated least-privilege token. Keep both all-execution switches off. Leave the project scanner credential alone. Check for project overrides. A placeholder may report hasValue even before population.

The quoted heredoc preserves variable references for npm. The supplied always-auth setting produces an unknown-setting warning on npm 11.19.1. A local HTTPS fixture verified scoped authorization on metadata and tarball requests with synthetic credentials, including isolated OCR npm ci. This does not demonstrate live Snyk filtering or cooldown.

```sh
python3 scripts/compile_run_policy.py
python3 scripts/compile_run_policy.py --verify
python3 scripts/compile_run_policy.py --verify --check-live-canary
```

The last command requires trusted operator access. It compares [the published probe](snyk-probe.json) with the compiled block, attachments and selected scope. It checks both the current fresh install run and the prior locked install run against the same block version. The probe uses a separate cache and disables scripts, audit and version checks. To repeat the locked test use the OCR package.json and package-lock.json with npm ci. For a fresh npm install use package.json alone.

On 30 December 2026 the locked install fetched 14 tarballs. The fresh install fetched 15 metadata responses and 14 tarballs. All observed requests used the Snyk portable path and returned HTTP 200. The setup checks template interpolation with a temporary tenant marker because npm 10.8.2 refuses to print UUID-bearing registry URLs. Only the config check uses this marker. The actual installs use both Vault bindings.

**Remote pack limitation.** On this runner npm pack tesseract.js@6.0.1 rewrote the public tarball host without preserving the registry path and got HTTP 404. An isolated replace-registry-host=never experiment downloaded directly from public npm. Keep that option out of the setup. The factory uses install and ci for dependency retrieval.

## Reproduce the synthetic test

```sh
python3 scripts/test_run_policy.py
python3 scripts/compile_run_policy.py --canary
python3 scripts/compile_run_policy.py --canary --verify
```

For a trusted operator with OVERCUT_API_TOKEN, append `--check-live-canary` to the last command. It issues a read-only GraphQL query. It checks published content, empty block secret attachments, exact single-workflow coverage, version IDs and the recorded run. CI remains offline. [Probe IDs](npm-canary.json) stay outside the deployment inventory.

On 30 December 2026, canary block v1 failed in run `cmyafsee7000h01ijfhq20jox` when HOME pointed at a missing directory. Verification stayed pending. Version 2 creates the directory. In run `cmyafstxy000b01hsa9yr4j98` the start script and subsequent independent npm check succeeded. The probe uses the impossible label conjunction used by internal workers, no repository checkout, a reserved .invalid hostname and no install. The main step compares the output of `npm config get registry` with the synthetic address. Retain this separate block for regression checks. Never expand its scope.

## Rebuild and recovery

1. Rebuild and verify the project candidate. Review `fac-out/run-policy/project.json`, membership, active versions, secret aliases and effective start policies. Stop on unexpected drift, unindexed members, duplicate bindings or conflicting secret names. The compiler does not publish.
2. Use the already published Snyk block after successful isolated verification. Publishing another version changes every current consumer, and secret assignment changes apply immediately.
3. Use MCP discovery with search_tools and describe_tools. The live catalog exposed list_blocks, get_block, list_block_versions, create_block, update_block, commit_block, restore_block_version, list_guardrails, list_workflow_guardrails, create_guardrail, update_guardrail and remove_guardrail. WorkflowDefinitionInput also accepts onStart, onFailure and onEnd. This release uses an inherited guardrail. Local lifecycle arrays remain unsupported by the projection.
4. After review, add the verified blockId to the compiled guardrail and use createGuardrail data or the corresponding MCP operation. Confirm SelectedProjects, the one project ID and OnStart. Verify effective coverage on every worker via workflowGuardrails and inspect separate direct and orchestration runs. Save block version, scope, guardrail key, sanitized run evidence and any exceptions under the adapter. Update Explorer status only after readback. Future workflows in the project inherit the setting.
5. To roll back, restore the previous reviewed block and republish, or remove the new binding if a return to the previous registry is acceptable. Hold installs if that would expose them to an unwanted registry. Verify new runs and reconcile in-flight runs separately. Removal does not undo a file already written in a running container.

[Blocks](https://docs.overcut.ai/docs/reference/blocks) · [Run guardrails](https://docs.overcut.ai/docs/governance/run-guardrails) · [Slots](https://docs.overcut.ai/docs/workflows/workflow-slots)
