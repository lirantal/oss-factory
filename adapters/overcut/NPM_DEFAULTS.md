# npm user default rollout

The [portable policy](../../spec/run-policy.json) targets OSS Maintainer Factory. Only the isolated FaC Review Canary 26 probe is covered by this release. No production guardrail, package download, agent session or firewall policy was tested. See the [security design](../../docs/SECURITY.md#dependency-registry-defaults).

## Reproduce

```sh
python3 scripts/test_run_policy.py
python3 scripts/compile_run_policy.py --canary
python3 scripts/compile_run_policy.py --canary --verify
```

For a trusted operator with OVERCUT_API_TOKEN, append `--check-live-canary` to the last command. It issues a read-only GraphQL query. It checks published content, empty block secret attachments, exact single-workflow coverage, version IDs and the recorded run. CI remains offline. [Probe IDs](npm-canary.json) stay outside the deployment inventory.

On 30 December 2026, canary block v1 failed in run `cmyafsee7000h01ijfhq20jox` when HOME pointed at a missing directory. Verification stayed pending. Version 2 creates the directory. In run `cmyafstxy000b01hsa9yr4j98` the start script and subsequent independent npm check succeeded. The probe uses the impossible label conjunction used by internal workers, no repository checkout, a reserved .invalid hostname and no install. The main step compares the output of `npm config get registry` with the synthetic address. Retain this separate block for regression checks. Never expand its scope.

## Release the project default

1. Obtain the approved credential-free HTTPS npm endpoint and confirm runner access. Do not embed tokens in the URL or attach secrets to this block. Later workflow steps can read block secrets. If authentication is needed, confirm the credential delivery design before promotion.
2. From a trusted checkout with the reviewed OCR release synced, supply FAC_NPM_REGISTRY through the operator environment. Run `python3 scripts/compile_run_policy.py` and repeat with `--verify`. Review the private `fac-out/run-policy/project.json` against the actual project ID, live membership, active versions and effective start policies. The compiler never publishes. Stop for drift, unindexed members, duplicate bindings, unsupported runtimes or an unreviewed endpoint.
3. Use MCP discovery with search_tools and describe_tools. The live catalog exposed list_blocks, get_block, list_block_versions, create_block, update_block, commit_block, restore_block_version, list_guardrails, list_workflow_guardrails, create_guardrail, update_guardrail and remove_guardrail. WorkflowDefinitionInput also accepts onStart, onFailure and onEnd. This release uses an inherited guardrail. Local lifecycle arrays remain unsupported by the projection.
4. For GraphQL, pass the compiled block as createBlock data in the reviewed workspace. Verify the draft, then commitBlock with the returned blockId and review message. Read currentVersion.definition and compare all steps, priority and description. Confirm empty secrets. For MCP create_block, flatten the definition into its named inputs per describe_tools. Publishing an existing shared block changes every consumer. Use a separate block for risky revisions.
5. Test the approved address on an isolated workflow with SelectedWorkflows before promotion. Verify inherited config and an allowed synthetic package through the intended service. Inspect the gateway decision separately. Test a denied fixture if available. Keep evidence free of credentials and private repository data.
6. After review, add the verified blockId to the compiled guardrail and use createGuardrail data or the corresponding MCP operation. Confirm SelectedProjects, the one project ID and OnStart. Verify effective coverage on every worker via workflowGuardrails and inspect separate direct and orchestration runs. Save block version, scope, guardrail key, sanitized run evidence and any exceptions under the adapter. Update Explorer status only after readback. Future workflows in the project inherit the setting.
7. To roll back, restore the previous reviewed block and republish, or remove the new binding if a return to the previous registry is acceptable. Hold installs if that would expose them to an unwanted registry. Verify new runs and reconcile in-flight runs separately. Removal does not undo a file already written in a running container.

[Blocks](https://docs.overcut.ai/docs/reference/blocks) · [Run guardrails](https://docs.overcut.ai/docs/governance/run-guardrails) · [Slots](https://docs.overcut.ai/docs/workflows/workflow-slots)
