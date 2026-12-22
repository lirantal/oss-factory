# First non-production canary · Overcut qualification

**21 December 2026 · No eligible target visible.** The connected workspace contained only the production factory. The [offline packet](../../docs/FAC_CANARY.md) stays unbound. No project, draft, grant, trigger, token or deployment was created or changed.

## Evidence from the read-only inspection

| Question | Observed | Decision |
|---|---|---|
| Is there an isolated project? | Two `list_projects` calls returned the same single project. Workspace Settings → Projects also showed one. Its ID matches the production [ownership register](review-ownership.json). | Exclude it, including inactive objects within it. This result covers the connected workspace only. |
| Would a new project start isolated? | The `create_project` schema accepts name and color and documents initial access to all workspace repositories. A bounded `list_repositories(activeOnly=true, take=1)` returned an active repository. | The default creates real exposure here. The production project's `SELECTED` setting does not carry over. |
| Can we prove effective permissions? | The signed-in UI showed workspace Owner access. The connector catalog exposed no effective-grants check. | No evidence of a limited canary principal. UI membership does not attest to connector identity, exclusion of other sessions or inherited access on a future target. |
| Can we attribute an existing publication? | Three historical `WorkflowVersion` creation IDs in Workspace Settings → Audit trail matched indexed versions for Verify CI, Fix CI Failures and Deliver Fork Fix. `list_workflow_versions` for Verify CI and `list_orchestration_versions` for Ready returned the indexed IDs with committer IDs and timestamps. | Useful evidence for assisted verification. We did not prove a draft revision, an orchestration audit event, an attempt identifier or a canary publication. |
| Can the interface prevent races? | The six update, commit and restore schemas in the [writer comparison](WRITER.md) still lack an expected revision and idempotency key. Restore selects a historical draft source. | Keep publication operator-assisted. Establish an exclusive edit window and preserve drafts. Reconcile ambiguous outcomes before retrying. |

Project and version comparisons used IDs. No private account identifiers, raw responses, event payloads, credentials or commit messages belong in this record. No execution history or private run logs were needed.

## Recommended target

Prefer a **dedicated empty workspace** with one disposable project, no connected repositories or provider integrations, no delivery credentials and a demonstrably limited operator. Confirm that such a workspace is available before planning setup. No second workspace was verified.

A separate project in this workspace is a fallback if the maintainer accepts the initial `ALL` exposure. Under separate setup authorization, keep it empty, immediately switch Project settings → Project repositories to **Selected repositories only**, and verify **No repositories selected**. Leave it empty through the access review. A workspace repository list cannot prove project selection. Check inherited team roles, Library access and shared event sources separately. The shared Library itself is excluded.

See Overcut's [project boundaries and inherited permissions](https://docs.overcut.ai/docs/concepts/multi-project-workspaces), [repository selection procedure](https://docs.overcut.ai/docs/get-started/repositories), [shared Library](https://docs.overcut.ai/docs/reference/workspace-library) and [audit reference](https://docs.overcut.ai/docs/reference/audit-trail).

## Native field selection

The local `/report` fixture is a sentence. The production Ready parent is never a deployment candidate for this exercise.

- The inspected `create_orchestration` schema requires at least one allowed workflow and one entry trigger. A new orchestration cannot represent the inert one-field exercise directly.
- The workflow schema requires a name, steps and flow. An agent instruction requires an agent reference. The schema alone cannot establish that a disabled, triggerless, dependency-free object can be published and restored. A manual trigger is still a trigger.
- First confirm a supported inert mapping through documentation or provider evidence. If none exists, propose a separately scoped metadata-only version test on an isolated object. Such a test would establish publication mechanics only. Do not add an executable dependency or weaken the reporting acceptance criteria silently.

## Recheck when a target is available

1. Compare fresh workspace and project identities to the production binding and the reviewed disposable target. Verify the empty repository selection in the UI. Check actual team and principal grants, inherited roles, integrations, project and Library credentials and tools. Keep identifiers and evidence private.
2. Review the project inventory with `list_workflows`, `list_orchestrations`, `list_channels`, `list_custom_events_for_project`, `list_workflow_runs` and `list_orchestration_instances`. Cover all pages, including drafts, schedules and paused instances. Establish no executable paths, traffic, consumers or pending work. Check workspace-wide events even with zero repositories. Missing visibility remains unknown.
3. Record the exact native field and full document, baseline version, draft status, disabled state, editor exclusion, independent audit access and recovery owner. If provisioning is needed, scope that decision separately from a publication. Verify the entire object again after provisioning.
4. Only after separate approval, follow the [canary protocol](../../docs/FAC_CANARY.md). For verification, correlate the committed version with its parent, committer, timestamp, [audit event](https://docs.overcut.ai/docs/reference/audit-trail), approved attempt and full readback. Check zero activity and recovery independently. A matching message or version number alone is insufficient.
