# Issue to PR checkpoint candidate

This draft uses native run history as the checkpoint store. It changes Issue to PR routing and adds two workers and one tool-free role. It leaves the authorization and intake security definitions untouched, including their triggers, assets, credential bindings and receipt consumption. PR delivery and standalone callers keep their published definitions.

Generate drafts and the guided preview:

```sh
python3 scripts/compile_issue_progress.py --output fac-out/issue-progress
python3 scripts/test_issue_progress.py
python3 explorer/build.py --issue-progress --output fac-out/issue-progress-explorer
node explorer/tests/issue_progress_test.cjs
```

## What a retry can reuse

Check Issue to PR Progress runs after validation. The script verifies the active instance ID, exact item, causal worker sequence and current validator receipt through the provider. A record from another repository, issue, version or active instance cannot supply a checkpoint. It only considers a bounded page of recent instances using the same checkpoint release. It compares the earlier scope proposal and full guidance fingerprint to current data, checks the assignment, and rejects reuse across reopen. The prior pass must come from the original scope decision script or a verified progress receipt that already performed these checks.

Bounded triage captures the current preclassified issue, discussion, labels and a fixed top-ten repository issue search. It supplies that evidence to a separate role with no selected tools, secrets, skills, or servers. Its script checks the approved route, case fingerprint and current issue revision. The worker makes no label writes. The full triage workflow remains the fallback for unclassified, linked, blocked or ambiguous items, incomplete search or discussion, missing evidence, and failed workers. The new scope and triage choices never authorize a closure, transfer ownership or skip mandatory Bug Verification. A new issue or materially changed inputs run the required work again.

Only exact command-only comments from GitHub users and exact platform boilerplate from the recorded GitHub App and bot are excluded from the bounded triage snapshot. Free-form bot and contributor content remain evidence. The approved read path is limited to the two public factory repositories. GitHub reads use the public API and fall back on errors or incomplete data. A race that changes the issue or guidance while resolving a checkpoint returns to scope. Changes only to triage evidence rerun triage. The final triage script also checks freshness after the assessor completes.

## Deployment prerequisites

Keep this release in shadow until a maintainer authorizes deployment. Do not install preview IDs. Register the new role and two inactive workflows, then render reviewed drafts with `--bindings` using their real IDs and the exact version numbers planned or observed:

```json
{
  "progress": "<Checkpoint workflow ID>",
  "triage": "<Bounded triage workflow ID>",
  "agent": "<Bounded assessor role ID>",
  "parentVersion": 15,
  "versions": {"collect": 4, "assess": 1, "validate": 4, "progress": 1, "triage": 1}
}
```

Verify each version independently before activation. The scope version comes from the reviewed factory baseline. The example numbers illustrate the format and must be reconciled with current Overcut versions.

Attach `OVERCUT_ISSUE_PROGRESS_READ_TOKEN` only to the script-only checkpoint lookup. Use a dedicated project-scoped reader. It needs instance listing and inspection, workflow-run metadata and run-step inspection for completed receipts. The script pins the project, parent, workflows, versions and target, and calls only those four read operations at the fixed Overcut MCP endpoint. The token itself carries the provider's effective permissions. Verify that it cannot write, access another project or read secrets. Keep it out of the assessor, the triage worker and global execution. With no qualified reader or unreadable history, the lookup returns to ordinary scope. The issue comment and agent prose cannot select a historical source or API destination.

Check the runtime metadata, provider paging, output interpolation and isolation on a disposable issue before enabling production reuse. Exercise a scope-only checkpoint, a complete checkpoint, a stale issue, a changed duplicate candidate, an unauthorized request, and a denied intake. Verify a repeated run performs no extra label or PR writes. For existing issue instances reconcile ownership and the authorization label before retrying. This draft does not rearm an existing handoff label. Roll back by republishing the previous Issue to PR orchestration; the new workers have deliberately impossible standalone triggers. After any approved rollout, sync the published definitions and version bindings together.
