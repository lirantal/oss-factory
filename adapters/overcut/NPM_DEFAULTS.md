# npm user default rollout

The [portable policy](../../spec/run-policy.json) targets OSS Maintainer Factory. The Snyk block is published and limited to one verification workflow in FaC Review Canary 26. The earlier synthetic probe remains separate. Neither covers the production project. See the [security design](../../docs/SECURITY.md#dependency-registry-defaults).

## Snyk verification

Populate `SNYK_FIREWALL_TENANT_ID` and `SNYK_FIREWALL_TOKEN` in the [Library Vault](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t8l00ex3s4a9q2op8bn/settings/vault). Use a dedicated least-privilege token. Keep both all-execution switches off. Leave the project scanner credential alone. Check for project overrides. A placeholder may report hasValue even before population.

The quoted heredoc preserves variable references for npm. The supplied always-auth setting produces an unknown-setting warning on npm 11.19.1. A local HTTPS fixture verified scoped authorization on metadata and tarball requests with synthetic credentials, including isolated OCR npm ci. This does not demonstrate live Snyk filtering or cooldown.

```sh
python3 scripts/compile_run_policy.py
python3 scripts/compile_run_policy.py --verify
python3 scripts/compile_run_policy.py --verify --check-live-canary
```

The last command requires trusted operator access. It compares [the published probe](snyk-probe.json) to the compiled production block, including attachments and selected scope. Without a pinned run ID it reports binding evidence only. After population, manually trigger FaC Snyk registry verification without a repository. The later step checks registry expansion and uses a disposable npm cache to pack tesseract.js 6.0.1 with scripts disabled. Pin the successful runId in the probe record and repeat readback. Keep the production guardrail disabled if either verification fails.

## Reproduce the synthetic test

```sh
python3 scripts/test_run_policy.py
python3 scripts/compile_run_policy.py --canary
python3 scripts/compile_run_policy.py --canary --verify
```

For a trusted operator with OVERCUT_API_TOKEN, append `--check-live-canary` to the last command. It issues a read-only GraphQL query. It checks published content, empty block secret attachments, exact single-workflow coverage, version IDs and the recorded run. CI remains offline. [Probe IDs](npm-canary.json) stay outside the deployment inventory.

On 30 December 2026, canary block v1 failed in run `cmyafsee7000h01ijfhq20jox` when HOME pointed at a missing directory. Verification stayed pending. Version 2 creates the directory. In run `cmyafstxy000b01hsa9yr4j98` the start script and subsequent independent npm check succeeded. The probe uses the impossible label conjunction used by internal workers, no repository checkout, a reserved .invalid hostname and no install. The main step compares the output of `npm config get registry` with the synthetic address. Retain this separate block for regression checks. Never expand its scope.

## Release the project default

1. Rebuild and verify the project candidate. Review `fac-out/run-policy/project.json`, membership, active versions, secret aliases and effective start policies. Stop on unexpected drift, unindexed members, duplicate bindings or conflicting secret names. The compiler does not publish.
2. Use the already published Snyk block after successful isolated verification. Publishing another version changes every current consumer, and secret assignment changes apply immediately.
3. Use MCP discovery with search_tools and describe_tools. The live catalog exposed list_blocks, get_block, list_block_versions, create_block, update_block, commit_block, restore_block_version, list_guardrails, list_workflow_guardrails, create_guardrail, update_guardrail and remove_guardrail. WorkflowDefinitionInput also accepts onStart, onFailure and onEnd. This release uses an inherited guardrail. Local lifecycle arrays remain unsupported by the projection.
4. After review, add the verified blockId to the compiled guardrail and use createGuardrail data or the corresponding MCP operation. Confirm SelectedProjects, the one project ID and OnStart. Verify effective coverage on every worker via workflowGuardrails and inspect separate direct and orchestration runs. Save block version, scope, guardrail key, sanitized run evidence and any exceptions under the adapter. Update Explorer status only after readback. Future workflows in the project inherit the setting.
5. To roll back, restore the previous reviewed block and republish, or remove the new binding if a return to the previous registry is acceptable. Hold installs if that would expose them to an unwanted registry. Verify new runs and reconcile in-flight runs separately. Removal does not undo a file already written in a running container.

[Blocks](https://docs.overcut.ai/docs/reference/blocks) · [Run guardrails](https://docs.overcut.ai/docs/governance/run-guardrails) · [Slots](https://docs.overcut.ai/docs/workflows/workflow-slots)
