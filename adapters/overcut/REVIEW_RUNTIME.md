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

## Receipt access

**Cross-run agent lookup was unavailable in the tested context.** A new project-scoped Custom role requested only `workflow_run_summary`, `workflow_run_step_thread_messages`, `workflow_run_message_detail` and `task_completed`. The creation schema accepted all four. Creation and fresh profile readback both returned only `task_completed`. There were no skills, secrets or MCP servers attached.

A separate draft named **FaC 26 receipt probe** used one direct agent step. It received the previous run and step identifiers and no marker value. It could request only that run's structured marker or return `UNAVAILABLE`. It completed with `UNAVAILABLE`. The step logs showed only the completion tool call. This is a negative capability result for that role, not a denied API request or a test of a credentialed service.

**Same-run structured output passed.** The two-step draft **FaC 26 receipt control** generated a new random marker at runtime, wrote it to the output file, and bound `RECEIPT` to `{{outputs.marker.output.marker}}` in the second script's environment. Both script exits were zero. Their returned markers matched exactly and the marker was absent from the definition. Both drafts ran without a repository or published version.

Keep the [cross-run verifier](review_handoff.py) in shadow. Same-run transport can carry a structured result to another step, but it cannot establish who produced a review or deliver evidence to a different workflow. The present architecture still needs an independently authenticated reader or a trusted step that produces a verifiable receipt. Never use the agent message, a context parameter or access through an operator session as a substitute.

## Skill activation control

The new project-scoped **FaC 26 Code Reviewer** used the candidate's CodeReview base type, default model, instructions and empty explicit tool list. Before skill assignment, its profile had no skills, secrets or MCP servers. The **FaC 26 activation probe** draft asked the role to load exactly `oss-code-review` before classifying the two metadata examples, pagination regression and rare tenant disclosure. The only allowed fallback was `SKILL_UNAVAILABLE`. The agent returned that value and called only `task_completed`. A completed run did not count as successful activation.

### Inactive source registration

The maintainer approved temporary activation for registration. Both projects were in selected-repository mode and the source was absent from the workspace inventory. Registration activated only `lirantal/oss-factory`. The next operation deactivated it. Both `useForCode` and `useForTickets` were then disabled and read back as false alongside `active=false`. Neither project selected the repository. The read-only onboarding check reported labeler template differences. No templates, labels or Actions policies were changed. This source is ineligible as an automation target without separate onboarding.

GitHub returned the same bytes as the [pinned skill](../../spec/review-severity.json). With the repository inactive, Overcut's repository scan, path-specific scan and content preview returned server errors. Direct project registration using the verified frontmatter succeeded. Readback confirmed the exact project, repository, path, revision and active skill record. The content operation still returned a server error. Only the canary Code Reviewer received the skill. Profile readback confirmed a single matching assignment, unchanged empty explicit tools, no MCP servers and no attached secrets. Registration and assignment alone do not prove content availability.

## Reading the results

The first four hosted runs all completed as manual drafts. In each case the run ID, project workflow and expected step IDs were reconciled with individual step results. The marker version list was empty after the draft. No draft establishes how the service numbers publications. Compare each published version ID, history number, committed export, run version string and returned marker before drawing any conclusion about numbering. A pair of observed increments cannot reserve the next version on another workflow.
