# Isolated Review runtime checks for #26

**2026-12-22 · FaC Review Canary 26.** This is a separate test project in the existing workspace. The findings apply only to the tested run contexts. See [the proposed behavior](REVIEW_SEVERITY.md) for the rollout dependencies.

## Isolation

The maintainer approved creation with Overcut's initial all-repositories default. While empty, the project was switched to selected repositories only. The UI confirmed zero repositories and no repository events. The project had no team assignments. Workspace roles still apply. Project and Library secret and MCP server lists were empty. The new project's agent, workflow, orchestration, skill, channel, custom event and run inventories were empty before provisioning.

Use only manual runs with no repository, ticket, comment, branch or project credential. The platform rejected a triggerless workflow and a manual trigger without a slash command. Each probe uses a distinct manual command requiring a mention. No project entry point listens to a selected repository. No production definitions are imported. Keep raw run IDs, logs and operator metadata out of Git.

## Marker control

Create a one-step manual workflow named **FaC 26 version marker**. Use a fresh random 16-character hexadecimal string in place of MARKER and a 30-second script timeout.

```sh
set -eu
printf '%s\n' '{"marker":"MARKER"}' > "$OC_OUTPUT_FILE"
```

Read back the step and project identity. Trigger with `useWorkingDraft=true` and no target. The first hosted run completed with exit code 0 and the exact expected marker in the structured step result. The uncommitted workflow had no current version ID. Its run reported an empty version string. This is the control for distinguishing a draft execution from a published version.
