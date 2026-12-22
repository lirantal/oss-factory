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

### Two approved publications

The isolated marker workflow was the only published object. Before the first commit, its history was empty. Each publication was followed by version history, workflow readback, a committed export, a second stable read and a manual run with `useWorkingDraft=false`. Each current version ID matched the history row for the same workflow. The two IDs were distinct, the committer matched across both records and the timestamps increased.

| Committed number | Run version string | Step result | Canonical committed export SHA-256 |
|---|---|---|---|
| 1 | `"1"` | Exit 0, marker A | `29c872d67483b9177d1cb5d01b5385740f491e7b9c9d8c84afd84ccae2c72365` |
| 2 | `"2"` | Exit 0, marker B | `2d567dd8b4850da75c8ef1af1816f31e352fe1a92afe2c7636e4063b8debfef6` |

The second draft changed only the script's marker literal. While it was a draft, the committed export still matched version 1. After publication, replacing marker A with marker B in the first parsed export reproduced the entire second export. Both were manual-only with no agent references. Native readback included null options omitted by export. Compare the complete parsed export using [the planner's digest](../../scripts/fac_plan.py), without adding those options. These test records stay outside the production index and Explorer inventory.

This establishes post-publication numbering and readback on one new workflow. It does not prove preallocation, gapless numbering, orchestration version assignment or atomic publication across the two consumers. Keep the production version checks in place.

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

### Activation with a registered skill

Each attempt below used the same four synthetic cases. The manual workflows completed, but the reviewer returned `SKILL_UNAVAILABLE` in all three. The tool receipts each showed a request for `oss-code-review` and the error `Tool not found or invalid: activate_skill`.

| Canary context | Explicit tools | Result |
|---|---|---|
| Direct agent step | Empty list, same as the proposed role | Activation failed |
| Same direct draft | Only `activate_skill`, confirmed by readback | Activation failed |
| Reviewer delegated in an agent session, comment listening disabled | Empty list restored and verified | Activation failed |

The content lookup also failed on repeat. The test did not establish whether source inactivity, repository visibility or runner tool binding caused the failures. Do not enable the repository or broaden grants based on these observations.

### Direct rubric control

A separate, unpublished **FaC 26 rubric probe** used a CodeReview role with only `task_completed` explicitly selected, no skill and no attached credentials. The instruction included the verified pinned `SKILL.md` text directly. One run returned MINOR for the malformed host, MINOR for the zero-padded port, MAJOR for skipped results and BLOCKER for cross-tenant exposure. This is one synthetic calibration run with examples close to the skill's own guidance. It does not demonstrate native loading, general model accuracy or real PR handling.

The next candidate can compile the pinned rubric directly into analysis from the same source. Test that as a deliberate binding choice with unseen examples, without silently switching policies on a tool failure. The current proposal still requires activation and is ineligible for rollout.

## Final inventory

Ten manual runs completed. The marker is at version 2 and the other five workflows remain unpublished. The canary has zero selected repositories. Production still selects Paperlens alone. The production reviewer profile and skill inventory matched the prior readback. The inactive source has both purposes disabled. The canary reviewer retains the pinned assignment and the original empty explicit tool list.

The [sanitized observations](review-severity-observation.json) distinguish the registered skill from the inline control. The severity compiler labels them as historical and compares the tested revision with the current policy. The marker results cannot satisfy production version dependencies. The cross-workflow handoff remains unqualified.
