# Issue to PR checkpoints

Issue to PR v16 requires fresh Bug Verification in the current instance after actionable bug triage. Check Issue to PR Progress v4 and Assess Preclassified Issue v4 accept compatible v15 scope and triage receipts. Previous verification runs remain context only. Automated Ticket Triage v8 recommends fresh verification even when an older RCA or design exists.

Issue to PR uses native run history as the checkpoint store. The checkpoint workers share one tool-free assessor. The authorization and intake security sequence still runs for each new request.

Generate drafts and the guided preview:

```sh
python3 scripts/compile_issue_progress.py --output fac-out/issue-progress
python3 scripts/test_issue_progress.py
python3 explorer/build.py --issue-progress --output fac-out/issue-progress-explorer
node explorer/tests/issue_progress_test.cjs
```

## What a retry can reuse

Check Issue to PR Progress runs after validation. The script verifies the active instance ID, exact item, causal worker sequence and current validator receipt through the provider. It considers a bounded page of earlier terminal instances for the same repository and issue with a compatible checkpoint release. It compares the earlier scope proposal and full guidance fingerprint to current data, checks the assignment, and rejects reuse across reopen. The prior pass must come from the original scope decision script or a verified progress receipt that already performed these checks.

Bounded triage captures the current preclassified issue, discussion, labels and a fixed top-ten repository issue search. It supplies that evidence to a separate role with no selected tools, secrets, skills, or servers. Its script checks the approved route, case fingerprint and current issue revision. The worker makes no label writes. The full triage workflow remains the fallback for unclassified, linked, blocked or ambiguous items, incomplete search or discussion, missing evidence, and failed workers. The new scope and triage choices never authorize a closure, transfer ownership or skip mandatory Bug Verification. A new issue or materially changed inputs run the required work again.

Only exact command-only comments from GitHub users and exact platform boilerplate from the recorded GitHub App and bot are excluded from the bounded triage snapshot. Free-form bot and contributor content remain evidence. The approved read path is limited to the two public factory repositories. GitHub reads use the public API and fall back on errors or incomplete data. A race that changes the issue or guidance while resolving a checkpoint returns to scope. Changes only to triage evidence rerun triage. The final triage script also checks freshness after the assessor completes.

## Deployment prerequisites

For a new deployment, use reviewed drafts with the real Overcut IDs. Register the new role and two inactive workflows, then render reviewed drafts with `--bindings` using their real IDs and the exact version numbers planned or observed:

```json
{
  "progress": "<Checkpoint workflow ID>",
  "triage": "<Bounded triage workflow ID>",
  "agent": "<Bounded assessor role ID>",
  "parentVersion": 16,
  "versions": {"collect": 4, "assess": 1, "validate": 4, "progress": 4, "triage": 4},
  "historySecret": "OVERCUT_FORK_DELIVERY_TOKEN"
}
```

Verify each version independently before activation. The scope version comes from the reviewed factory baseline. The example numbers illustrate the format and must be reconciled with current Overcut versions.

The preferred credential is `OVERCUT_ISSUE_PROGRESS_READ_TOKEN`, attached only to the script-only checkpoint lookup. Use a dedicated reader scoped to this project. It needs instance listing and inspection, workflow-run metadata and run-step inspection for completed receipts. Start with `orchestration.view`, `orchestration.instance.view`, `workflow.view` and `workflow.run.view`. Verify the effective identity and absence of writes, other-project access or secret access.

The current factory explicitly reuses the existing Vault entry `OVERCUT_FORK_DELIVERY_TOKEN` as a maintainer-approved exception. Set `"historySecret": "OVERCUT_FORK_DELIVERY_TOKEN"` in the deployment bindings and attach only that entry to Check Issue to PR Progress. With no override the compiler uses the dedicated read-only credential name. The existing token has Owner privileges. Giving another editable workflow access increases the impact of a compromised editor or script. Keep global availability off and keep the token out of the assessor and triage worker. The trusted script pins the project, parent, workflows, versions and target and permits only the four reads at the fixed Overcut MCP endpoint. Those code checks do not narrow the underlying token grants. Replace the exception with the project-scoped reader when available.

Missing credentials or unreadable history fall back to ordinary scope. Issue comments and agent prose cannot select a historical source or API destination.

Check the runtime metadata, provider paging, output interpolation and isolation on a disposable issue before enabling production reuse. Exercise a scope-only checkpoint, a complete checkpoint, a stale issue, a changed duplicate candidate, an unauthorized request, and a denied intake. Verify a repeated run performs no extra label or PR writes. For existing issue instances reconcile ownership and the authorization label before retrying. Remove any leftover handoff label after reconciling the active instance so a fresh command can emit a new label event. Roll back by republishing the previous Issue to PR orchestration; the new workers have deliberately impossible standalone triggers. After any approved rollout, sync the published definitions and version bindings together.

The production Vault smoke run verified the four history reads. A new issue retry is required to verify checkpoint reuse end to end. [Overcut smoke run](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/cmy4c6kud000001m60fume9a2)
