# Overcut adapter

This directory records the published implementation verified on 2026-12-17. [index.json](index.json) maps the portable keys to native export files, original IDs for remapping, published version IDs, and explicit dependencies. The workflow and orchestration files use Overcut's own export format. They include commands, conditions, prompts, scripts, step graphs, and native limits. The agent files capture configuration metadata for rebuilding worker roles.

## Install in a new Overcut project

1. Install GitHub, create the project with **Selected** repository access and attach the intended repositories for code and tickets. Validate access starting with the staging repo. Paperlens is the verified production attachment. Workspace presence alone does not attach Boxdown or Discoprint to this project.
2. Set up [the required credentials](../../docs/ACCESS.md), register the pinned scan skill, and choose the equivalent model and runner. Build the roles listed in the index, using each agent file's base agent type, instructions and tool settings. `default-model` was active on Azure OpenAI in the source workspace. An empty explicit tool list in a role export should be checked against Overcut's effective defaults for that base agent type. Session coordination is built in. The DevOps Engineer and My new agent are registered but unused by the published workflows.
3. Define the string context parameter [in the index](index.json) with project default `false`. Its single known override is the string `true` on Issue to PR Implementation. Set that override after creating the destination orchestration. Register the vault entries under the same names and attach each explicitly to the workflows listed in the index. Native workflow exports may omit these attachments. Do not enable global injection.
4. Import workflow exports through Overcut's import UI or recreate the definitions using its project APIs. Remap every source agent reference in the export to the corresponding destination role. Validate workflow order using `flow`, since the JSON step collection is not ordered by execution. Keep the final merge workflow callable only as a worker; the native adapter has two contradictory conditions on the same event label because the authoring API requires at least one trigger.
5. Create orchestrations from the native definitions, remapping allowed workflows and each `firstWorkflowId` to newly created workflows. For a different signer or bot, replace identity checks in both the scripts and filters. Also update the trusted contribution owner and any intentionally Paperlens-scoped settings when the deployment calls for it. GitHub command matching is done with the exact comment-event predicate for the three authorization routes. The runner's script environment did not reliably interpolate event type or comment ID; the authorization step uses the authenticated actor from the matched event and confirms repository permission independently.
6. Run the [validation matrix](../../docs/OPERATIONS.md#validation-matrix) before publishing an operational copy. Activate the downstream workers and orchestrations before exposing public entry triggers. Inspect any auto-published version, active flag and label event audit. A source export or successful import is not evidence of an enabled or safe deployment.

## Dependencies and omissions

- No custom MCP servers were registered. Native agents depend on the built-in issue, PR, review, CI and Git tooling. Replicate those capabilities on a new vendor by role; do not translate a platform tool name into an unrestricted permission.
- Secure Coding references [the pinned Snyk Evo skill](https://github.com/lirantal/evo-skills/tree/66bc63d9c68b71fa06bed5dd1562ae549e14ffd8/skills/snyk-evo-code-scan). The exported scan scripts also reference bundled files at that revision. The platform skill-content request returned an error during capture. The dependency is pinned by repository, path, and commit in the index. Verify runner access to that upstream and review the skill contents before enabling the scan.
- Permanent artifacts exclude live logs, private scanner results, tokens and token storage, tentative drafts, and the diagnostic workflow used for #110. The source project URL and saved version IDs are provenance. No destination account should reuse source object IDs as credentials or authority.

## Verification history

- [PR to Ready #108](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxrp0e4ye8fhpf0nwkubpzct)
- [PR to Merge #107](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxrsfbznh3xypf0nidzmnk8j)
- [Read-only #110 exact-head checkout](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/runs/cmxrlbczr002q01grak30b0bl)
- [Read-only #110 fork push credential probe](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/runs/cmxrkszf5003001hvd30temtr)
- [Source project](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48)
