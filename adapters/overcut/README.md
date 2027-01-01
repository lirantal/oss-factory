# Overcut adapter

This directory records the published implementation verified on 2026-12-24. [index.json](index.json) maps the portable keys to native export files, original IDs for remapping, published version IDs, and explicit dependencies. The workflow and orchestration files use Overcut's own export format. They include commands, conditions, prompts, scripts, step graphs, and native limits. The agent files capture configuration metadata for rebuilding worker roles.

See the [project binding comparison](ENVIRONMENT.md) for selection, activation, parameters and workflow credentials. See the [Review composition assessment and questions for Overcut](review-composition.md) for the original pilot.

## Deployment inventory

**30 December 2026 · Snyk Dependency Firewall.** [Project deployment and verification](NPM_DEFAULTS.md) cover all 44 active workflows through an inherited On start guardrail. The compiled binding is separate from the workflow exports. Both authenticated install canaries passed.

**30 December 2026 · Snyk registry authentication.** A subsequent publication forwards the two dedicated firewall variables to the npm install subprocess when present. They remain excluded from the OCR command. Committed readback matched the compiled change. See [the rollout](NPM_DEFAULTS.md).

**30 December 2026 · Advisory OCR npm defaults.** The committed remediation export matches the compiled OCR change. The isolated installer now inherits the runner home and uses normal npm registry selection. Script suppression, timeouts and a disposable cache remain in effect. Synthetic tests covered the command and environment. No private advisory was run.

**26 December 2026 · Bounded PR handoff and bot assignment.** The PR target, authorization events, and review receipts use up to five consecutive GitHub pages. Code Review v6 and Fix Review Comments v12 carry the verified target through checkout. Code Review uses a comment review on factory-authored PRs regardless of the trigger type. Assess Repository Scope v11 and Authorize Intake v15 use the maintainer fallback when a PR opener is a bot. Create PR from Design v6 applies the same fallback before finalization.

A read-only replay resolved create-node-lib #49 across both timeline pages and fetched the current head of PR #69. The committed exports matched the compiled drafts. Check Issue to PR Progress v3, Assess Preclassified Issue v3, Verify CI v16 and Deliver Fork Fix v19 retain compatibility with the preceding receipts. [Implementation PR](https://github.com/lirantal/oss-factory/pull/76)

**26 December 2026 · Issue to PR review handoff.** The initial rollout used Code Review v5, Fix Review Comments v11, Create PR from Design v5, Verify CI v15 and Deliver Fork Fix v18. Review and fixes resolve the authorized issue to one verified factory PR, including for reused PRs. Fixes require a review receipt from the same orchestration instance. The builder passes the prep-context result to finalization. The bounded handoff release above records the successor versions.

A read-only replay resolved Paperlens #105 to PR #126 and fetched its exact head. Overcut version history matches the recorded definitions for the initial rollout. A fresh end-to-end production review and fix run is pending. [Implementation PR](https://github.com/lirantal/oss-factory/pull/74)

**25 December 2026 · Bug Verification v6.** For inspection verdicts, the investigator supplies a JSON-encoded array in `sources`. Each entry names a tracked text file and an inclusive range, for example `{"path":"lib/parser.js","start":12,"end":15}`. The decision script checks the checkout HEAD and reads committed blobs by object ID. It accepts up to 32 references and files up to 2 MiB. The validated array travels in `evidence.sources`. A local replay of create-node-lib #49 with the prior evidence converted to four entries returned `proceed`. A fresh run must still exercise the agent output and runtime bindings.

**24 December 2026 · Shared Advisory Intake.** The [operating guide and live evidence](advisory-pilot/NATIVE.md) cover eight selected repositories. The native supervisor calls 15 workers. Authorize Intake skips labeled advisory issues. All 34 indexed workflow versions and 15 indexed orchestration versions were checked against active Overcut objects. The advisory pilot diagnostics are excluded from the rebuild inventory. Disable the supervisor first to suspend entry. Keep the regular intake exclusion in place while tracking issues exist.

**26 December 2026 · Auto Root Cause Analysis v6.** Baseline, closure decision and closure confirmation use the verified GitHub event fallback when `trigger.id` is empty. Confirmation matches the event resolved by the decision. A read-only baseline replay against create-node-lib #49 passed with the trigger ID empty. Synthetic runs exercised the closure checks. The published definition was read back and matched the compiled draft. A fresh end-to-end production retry is pending. [Overcut workflow](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/workflows/cmwi2xrpy018jmgp1a5rm3krb/builder)

**25 December 2026 · Bug Verification v5.** The baseline hashes each structured input separately and binds the resulting map to the case ID. Decision and closure confirmation compare the repository, issue ID and number, event, actor, default branch, commit SHA, title and body exactly. Comments and issue activity timestamps do not participate. Trigger edit checks and the final pre-closure freshness check still apply. Diagnostics list changed field names only. A read-only local replay against #49 with a fresh case ID and the prior investigation evidence returned `proceed`. A live v5 retry remains pending.

**25 December 2026 · Bug Verification v4.** When `trigger.id` is empty, the verifier checks the original GitHub command or authorization label event and derives `comment-<id>` or `label-<id>`. The decision step repeats the lookup before comparing the case. Missing or conflicting identity stops verification. Each script now reports which check failed without printing evidence values. The active committed export matched the tested definition after publication. The comment and label paths have synthetic coverage. A live retry of create-node-lib #49 remains pending.

**24 December 2026 · Resolved issues.** Bug Verification and Auto Root Cause Analysis now use Issue Resolution Reporter. The new Custom agent selects only `read_ticket`, `add_comment_to_ticket`, `update_ticket` and `task_completed`. No attached secrets, skills or MCP servers. Both Issue to PR Implementation and Standalone Auto Root Cause Analysis require the confirmed outcome for successful closure.

The RCA coordinator returns its exceptional resolution request in `rca-session.message`. The decision script binds it to the original snapshot and a bot-authored analysis. Verification uses its existing structured evidence. Only `decide.output.route=close` requests a write. The reporter verifies the explanation before requesting the state change. After reading back the closure, the reporter adds `no-action-needed` to the fresh label set. The final script checks the GitHub issue, closing actor, bot comment, marker, timestamp, default branch SHA, outcome label and preservation of labels present at decision time. A concurrent label addition is allowed. On a partial failure inspect the issue before repairing labels. Do not replay closure. A missing link or unsupported state change is a blocker. Reconcile actual state before any manual recovery.

Live canary checks still needed include session output formatting, issue tool support for closing, effective grants, comment identity and timing. Public API rate limits and incomplete history can block the worker. A failure after writing does not prove the issue stayed open. To roll back, restore both prior worker versions and supervisor versions, then sync the published exports.

**24 December 2026 · Bug Verification.** Published the orchestration-only verifier, Automated Ticket Triage, Create PR from Design and Issue to PR Implementation. Checked each committed export and version after publication. The existing inactive Standalone Review on PR Open remains outside the index. The new worker uses Senior Developer with no added secrets. Its two scripts use public GitHub reads for the two selected repositories. Review that allowlist on onboarding. Missing access, API limits or failed checks block progress.

For a runtime canary, use a separately authorized synthetic issue and confirm baseline output, the actual checkout SHA, agent output field interpolation and final `decide.output`. Verify effective tool, network and credential isolation before executing repository code. Exercise a stale HEAD and an existing design. The supervisor interprets the validated route. Neither the model's claims nor isolation have been independently attested. To roll back, restore and publish the previous parent first, then restore the two shared workers and sync each changed version.

**23 December 2026 · Fork inspection.** [Fix Review Comments 10, Deliver Fork Fix 10 and Verify CI 7](REVIEW_RUNTIME.md#fork-inspection-release--2026-12-23) are active. Ready 10 and Merge 5 resumed with their original bindings. The release changed no credential assignments.

**22 December 2026 · Agent cleanup and inventory check.** Removed the blank, unassigned agent after checking all workflow and orchestration definitions and pending runs. Overcut now lists 12 active profiles. The saved names, model selections, instructions, explicit tools, skills, servers and agent secret lists agree. DevOps Engineer is the only unassigned profile. Keep it for future infrastructure work.

At that earlier check, all 19 active workflows and 14 active orchestrations matched their indexed published versions with no outstanding drafts. Both routing defaults and the overrides for every active orchestration match the index. For current repository coverage see the [project selection record](ENVIRONMENT.md#repository-onboarding). The five required project credentials are present and the workflow attachment counts agree. Counts alone cannot establish the exact consumers, inherited permissions or runtime behavior. The snapshot date above records the original capture.

One historical inactive orchestration is **Standalone Review on PR Open**. Its separate `standalone_intake_route` override stays outside the rebuild set. Keep this retired entry disabled. Standalone Code Review handles openings and explicit requests. The unrelated Code Review draft was discarded after comparison and the published version remained unchanged.

The `unused` entries in the index record historical exclusions. Neither the fork checkout diagnostic nor the retired intake credential is present in the current project inventory. Do not recreate them.

The six unpublished Review lab objects were removed. The subsequent cleanup discarded the Phase 8.3 and 8.4 previews and isolated fork dry run, then removed the inactive Intake probe 81, Phase 8.2 binding check, Paperlens event probe and temporary linkage diagnostics. No active definition depended on them. Retain the offline regression cases. Never recreate a live diagnostic during rebuild.

## Issue to PR intake recovery

On create-node-lib #49, two runs reported a failed Bug Verification decision after scope and triage. Earlier runs failed at baseline, including one credit overage. The checked-in Bug Verification v6 already addresses the structured source-range failure found in the earlier investigation. The 26 December retry wrote a fresh authorization label but stopped in Collect Intake Security Evidence with `unverified-request` before running Bug Verification. The public log gives the reason category. The exact rendered trigger fields need a live check.

The recovery release uses the signed GitHub label event when the Overcut delivery ID is empty. It checks the trigger kind, item, signer, current label and reopen history. The provider application ID and bot account ID are checked before excluding an exact intake status notification from the assessed snapshot. Comments with extra text, other authors, different apps or other formats remain evidence. The comment fetch still rejects a full page. The collector and validator share the same logic. The supervisor's terminal explanation leads with the blocked outcome and identifies the failing worker.

Generate local drafts with `python3 scripts/compile_intake_security.py --recovery --output fac-out/intake-recovery`. Confirm the assigned versions and deployed definitions before publishing. Pause new intake and reconcile active instances before switching the pinned versions. Test issue and PR label delivery with a disposable fixture, including the authorizer's status comment changing while intake runs. Check that real discussion edits and label reapplications cause a hold. Confirm the assessor and validator run with their separate credentials and that a blocked outcome reports its failing step.

**26 December 2026 · Published.** Collect Intake Security Evidence and Validate Intake Security Assessment are active at v3. Verify CI is active at v13, Deliver Fork Fix at v16, and Issue to PR Implementation at v14. The committed exports and version pins were read back after publication.

**26 December 2026 · Progress notification fix.** The next #49 run cleared collection and assessment. Validation saw a change because the collector's initializing notification was included in its first snapshot and excluded after Overcut edited it to the completed template. Collector and validator v4 exclude the same app's exact initializing template as well. Verify CI v14 and Deliver Fork Fix v17 pin the new versions. A read-only replay used the initializing body saved in the assessor's packet and reproduced the hold on v3. The v4 replay cleared with a simulated assessor result.

Reconcile the paused #49 instance before one fresh authorized request. Confirm the validator clears, Bug Verification v6 produces a valid `decide.output`, and GitHub shows the resulting PR if the issue remains actionable. The local replay with issue #49's GitHub history supplied a simulated assessor decision. It did not exercise live Overcut field interpolation, the agent or GitHub writes.

**Authorize Intake notification fix.** On licenseye #33 the collector captured the parallel Authorize Intake workflow's initializing notification. Overcut completed that comment before validation, triggering a false `revision-changed` hold. The recovery draft adds both fixed Authorize Intake templates to the shared collector and validator filter. The filter requires the Overcut bot account and app identity and a full template match.

Release the collector and validator together with Check Issue to PR Progress, Assess Preclassified Issue, Verify CI, Deliver Fork Fix, and Verify and Merge PR to Main. The recovery generator updates their receipt version checks. Checkpoints can still verify earlier successful receipts for reuse. The default draft assumes the next version is the current version plus one. If Overcut assigns different versions, pass `--versions` with a JSON object keyed by the affected workflow keys and regenerate the drafts. Treat the generated files as review candidates until publication and readback.

**29 December 2026 · Published.** Collector and validator v5, Check Issue to PR Progress and Assess Preclassified Issue v6, Verify CI v21, Deliver Fork Fix v24, and Verify and Merge PR to Main v11 were published together and verified from their committed exports. New entries to Issue to PR, PR to Ready, and PR to Merge were paused and then restored. The existing licenseye #33 instance remains waiting for a human decision, with zero steps in flight. No live canary was started.

**1 January 2027 · Published.** Collector and validator v6 also exclude the verified bot's exact `🔄 Preparing next steps...` template. The regression covers both Collect Intake Security Evidence and Authorize Intake changing from this template to their completion notifications. Check Issue to PR Progress and Assess Preclassified Issue v7, Verify CI v22, Deliver Fork Fix v25, and Verify and Merge PR to Main v12 were published with the updated receipt pins. The three entry points were restored after committed export readback.

**1 January 2027 · Published.** Collector and validator v7 apply the exact-template filter to the Ready and Merge authorizers' notifications on public PRs. Check Issue to PR Progress and Assess Preclassified Issue v8 use the same filter for their checkpoint snapshots. Verify CI v23, Deliver Fork Fix v26, and Verify and Merge PR to Main v13 carry the updated receipt pins. The seven committed exports matched the tested drafts before the three entry points were restored. The status transitions were replayed offline against the generated scripts.

## Offline maintenance

The [maintenance adapter](maintenance.py) reads the reviewed inventory and rebuilds disabled copies from Git. It remaps structured workflow, entry and agent IDs. The version checks inside Verify CI and Deliver Fork Fix remain opaque script text in those copies. The [rehearsal](../../docs/FAC_MAINTENANCE.md) models their dependency changes separately. No live pause, drain, publication, activation or restore capability is implied.

## Install in a new Overcut project

1. Install GitHub, create the project with **Selected** repository access and attach the intended repositories for code and tickets. Validate access starting with the staging repo. Follow the [onboarding runbook](../../docs/OPERATIONS.md#onboard-a-public-repository) for each target and verify its project attachment separately.
2. Set up [the required credentials](../../docs/ACCESS.md), register the pinned scan skill, and choose the equivalent model and runner. Build the roles listed in the index, using each agent file's base agent type, instructions and tool settings. `default-model` was active on Azure OpenAI in the source workspace. An empty explicit tool list in a role export should be checked against Overcut's effective defaults for that base agent type. Session coordination is built in. DevOps Engineer has no workflow assignments.
3. Create all three project parameters [in the index](index.json). Set `issue_to_pr_manages_routing_labels` to `false` by default and `true` only on Issue to PR Implementation. Set `standalone_intake_route` to `issue-to-pr` by default. Set `review_fix_scope` to `unbound` by default and verify the four [fixer scopes](REVIEW_SEVERITY.md#how-the-fixer-selects-work). Apply each listed orchestration override exactly. These live settings are absent from the native exports. Set that override after creating the destination orchestration. Register the vault entries under the same names and attach each explicitly to the workflows listed in the index. Native workflow exports may omit these attachments. Do not enable global injection.
4. Import workflow exports through Overcut's import UI or recreate the definitions using its project APIs. Remap every source agent reference in the export to the corresponding destination role. Validate workflow order using `flow`, since the JSON step collection is not ordered by execution. Keep the final merge workflow and single-job workers callable only from orchestrations; the native adapter has two contradictory conditions on the same event label because the authoring API requires at least one trigger.
5. Create orchestrations from the native definitions, remapping allowed workflows and each `firstWorkflowId` to newly created workflows. For a different signer or bot, replace identity checks in both the scripts and filters. Also update the trusted contribution owner and any intentionally Paperlens-scoped settings when the deployment calls for it. GitHub command matching is done with the exact comment-event predicate for the three authorization routes. The runner's script environment did not reliably interpolate event type or comment ID; the authorization step uses the authenticated actor from the matched event and confirms repository permission independently.
6. Run the [validation matrix](../../docs/OPERATIONS.md#validation-matrix) before publishing an operational copy. Activate the downstream workers and orchestrations before exposing public entry triggers. Inspect any auto-published version, active flag and label event audit. A source export or successful import is not evidence of an enabled or safe deployment.

## Authorize Intake runtime

The stable key `github-issue-intake` now maps to Authorize Intake. Install Python 3 and GitHub CLI. Bind the existing PAT only to its indexed consumers. Keep both intake scripts identical through the shared implementation, with separate final calls to authorize and dispatch. The second reads the first decision and binding through native step outputs. Only the issue-to-PR branch can write intake labels.

Use one Standalone Code Review orchestration with the `review` override. Bind `REVIEW_EVENT` to `{{trigger.trigger.eventType}}` in both intake steps and the scope snapshot and decision. Bind the scope scripts to the same `standalone_intake_route` parameter and original PR URL. Both entries use three steps in order, Authorize Intake → Assess Repository Scope → Code Review. Only a matching in-scope decision permits review. Only `pull_request_opened` and `pull_request_commented` are valid for this route. Do not infer an opening from a missing comment. Leave the former Standalone Review on PR Open disabled.

Keep the event type mandatory for standalone review. The separate `{{trigger.id}}` binding can be empty. Preserve it when supplied. Otherwise both intake and scope report the verified GitHub request key (comment ID or PR ID and creation time). The revision includes the request key and raw event ID, so changes between scope steps stop processing. [Paperlens #110](https://github.com/lirantal/paperlens/pull/110#issuecomment-7890977497) exposed the previous mismatch. The regression tests cover both event types without a provider ID.

Recreate each standalone orchestration with its own operation override, the same intake ID first and one final worker. Include the intermediate scope workflow only for standalone review. Use the nested trigger fields in the committed definitions. A missing or wrong route may fail closed or select direct intake. Verify the effective override in a real instance before enabling traffic. The override constrains routing and cannot prove authorization. The worker has no direct trigger. Two contradictory label predicates encode this platform requirement. Keep the command and label filters on the orchestration. Check for active instances and coordinate the worker and entry changes during migration.

### First openings and reopens

On a first issue opening, bind both intake steps to `{{trigger.trigger.triggerObjectUrl}}` and `{{trigger.issue.createdAt}}`. Compare them exactly with GitHub’s `html_url` and `created_at` for the event repository and issue number. The live event lacked `trigger.issue.url`. Keep that field for skip diagnostics only. Never reconstruct a missing event URL from the API response. PR openings have a separate URL binding.

The [field check](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/5b6a9ee8-9555-4cc1-a3d5-4de9db66f257) compared a real reopening with a known issue. Version 10 then verified a first opening. For an instance audit, match the worker’s `causedByStepIds` and its decision’s `basisStepIds` to the exact intake step. Inspect both run IDs and their terminal outputs. This operator view supplies no worker credential or atomic claim.

A reopen may arrive as `issue_opened`. Authorize Intake checks GitHub lifecycle history twice. The no-op result has `authorized=false`, `passed=false`, `dispatch=skip` and no label writes. Presence of a reopen prevents the automatic issue branch from granting permission. Explicit requests must postdate the most recent reopen. The URL and actor comparisons on a skip are diagnostics only. Keep them separate from mandatory verification for first openings. A full event page or unavailable history stops verification.

## Scope runtime

Install Python 3 and GitHub CLI on the script runner. Bind the workflow PAT by name and keep the Custom assessor isolated as described in [Access](../../docs/ACCESS.md). Remap the trusted login in both scripts, including comment attribution. Verify the nested live bindings `trigger.trigger.commentId`, `trigger.trigger.commentBody` and `trigger.trigger.label` in both script steps. A manual fixture alone cannot verify those fields. Keep the three internal labels exclusively on the orchestration triggers. Each entry references the same scope workflow as its first worker.

### Scope passage IDs

Scope v12 uses passage IDs for standalone scope and the four orchestrations that invoke the shared worker. The collector indexes bounded guidance passages. The assessor returns one passage ID, a case ID, a verdict, and an explanation. The verifier rechecks authorization, revision, and the guidance digest, then recovers the source text. Missing and unknown IDs fail with distinct messages. The final receipt contains the resolved text and the passage ID. See the [incident and citation decision](../../docs/DECISIONS.md#047--validate-scope-evidence-independently-of-markdown-emphasis).

Run `python3 scripts/compile_scope_passages.py --versions /path/to/versions.json` from the repository root. Supply the committed version numbers for `assess-repository-scope` (12), `verify-ci` (20), `deliver-fork-fix` (23), `verify-and-merge-pr-to-main` (10), `check-issue-progress` (5), and `assess-preclassified-issue` (5). The compiler reproduces the committed definitions under `fac-out/scope-passages`. Verify CI pins scope, CI and fork receipts. The final merge verifier pins CI and fork receipts, and both issue checkpoint workers pin scope and checkpoint receipts.

The 27 December rollout verified three hosted synthetic cases with no GitHub writes. An in-scope PR produced a proceed receipt, a documented exclusion produced a simulated closure, and an unknown reference returned a failing decision. The cutover drained affected instances, verified the coordinated commits and restored their original activation state.

## Dependencies and omissions

- No custom MCP servers were registered. Native agents depend on the built-in issue, PR, review, CI and Git tooling. Replicate those capabilities on a new vendor by role; do not translate a platform tool name into an unrestricted permission.
- Secure Coding references [the pinned Snyk Evo skill](https://github.com/lirantal/evo-skills/tree/66bc63d9c68b71fa06bed5dd1562ae549e14ffd8/skills/snyk-evo-code-scan). The exported scan scripts also reference bundled files at that revision. The platform skill-content request returned an error during capture. The dependency is pinned by repository, path, and commit in the index. Verify runner access to that upstream and review the skill contents before enabling the scan.
- Permanent artifacts exclude live logs, private scanner results, tokens and token storage, tentative drafts, and the diagnostic workflow used for #110. The source project URL and saved version IDs are provenance. No destination account should reuse source object IDs as credentials or authority.

## Scope failure handling

All four orchestration supervisors are instructed to choose `Complete` immediately on scope workflow failure or absent successful final decision, report the blocker and skip downstream work. A successful `uncertain` decision still calls for maintainer attention. This is a supervisor instruction. The authoring schema exposes no per-workflow failure transition. Existing confidence thresholds still apply. Check the instance status before requesting another run. Test on a disposable instance that a failed scope step leads to completion without a retry or downstream workflow.

## Verification history

A temporary single-orchestration probe on [Paperlens #123](https://github.com/lirantal/paperlens/pull/123) confirmed the nested event type for a [draft opening](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/d486a4fd-0873-458d-ace5-6b35e294736a) and a [marker comment](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/7b8528cb-3b36-4323-8fa2-8cc86de05701). The top-level event type was empty. This tested binding only. Production review and overlapping requests were outside the probe.

- [PR to Ready #108](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxrp0e4ye8fhpf0nwkubpzct)
- [PR to Merge #107](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxrsfbznh3xypf0nidzmnk8j)
- [Read-only #110 exact-head checkout](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/runs/cmxrlbczr002q01grak30b0bl)
- [Read-only #110 fork push credential probe](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48/runs/cmxrkszf5003001hvd30temtr)
- [Source project](https://app.overcut.ai/cmw9m5slf00ed3s4azldg5b48/cmw9m5t5h00ep3s4azldg5b48)

## Sync a published change

When a workflow or orchestration is published, capture its committed export and update this repository in the same task. A daily local Codex check also looks for versions published directly in the Overcut UI. Both paths use the same procedure.

1. Start from the latest clean `main` of `lirantal/oss-factory` and read [index.json](index.json). Through Overcut MCP, compare the indexed source IDs and version IDs to `get_workflow` and `get_orchestration`. List the published inventory as well. Report new, removed, or deactivated objects for review. Keep unpublished drafts out of the refresh.
2. For each changed known object, fetch `export_workflow` or `export_orchestration` with `committed: true`. Re-read each changed version after its export to make sure it stayed the same. A missing export, unknown dependency, or moving version blocks that refresh. Parse the returned `json` string into an object.
3. Save a temporary bundle outside the repo, keyed by the stable keys in the index. Include the expected previous version as a concurrency check. Pass a sparse bundle containing only objects that changed. A workflow entry has this shape. Orchestration entries use the same fields.

```json
{
  "verifiedDate": "2026-12-19",
  "workflows": {
    "code-review": {
      "sourceId": "<source workflow id>",
      "previousPublishedVersionId": "<version currently in index.json>",
      "publishedVersionId": "<stable committed version observed in Overcut>",
      "export": {"_formatVersion": "1.0.0", "workflow": {}, "refs": {}}
    }
  },
  "orchestrations": {}
}
```

4. Run `python3 scripts/sync_overcut.py /path/to/bundle.json`. It checks [field ownership](OWNERSHIP.md) and validates the full candidate before updating the exports, index and generated fields of `spec/factory.json` together. It projects triggers and filters, execution order, ordered step participants (`stepAgents`), distinct workflow agents, orchestration entries and limits. Access policy, labels used inside scripts, credential requirements, and explanatory routes stay authored and need review when relevant. Register new stable keys or agent profiles separately. Secret attachment bindings live in the index because native exports do not carry them.
5. Run `python3 scripts/validate.py`, `python3 scripts/test_ownership.py`, `python3 scripts/test_intake.py`, `python3 -I scripts/test_scope.py`, and `git diff --check`. Rebuild and check the [OSS Factory Explorer](../../explorer/README.md#review-explorer-changes-in-a-pull-request). Include any guided diagram and route mapping changes in the same PR. Review the diff for implementation details that require a doc or design update and for secrets or private run data. Then open a single reviewable PR for the snapshot. Use a `work/overcut-sync-<version-key>` branch and check for an existing PR for those same versions. Do not merge a sync PR automatically. If there is no published drift, no commit or PR is needed.

The daily check needs Codex Desktop, the workspace checkout, Overcut MCP, and GitHub authentication on the device. GitHub Actions validates the checked-in projection and regression fixtures. It does not connect to Overcut or need the factory token.

## Verify assessor isolation

The [scope sync](https://github.com/lirantal/oss-factory/pull/2) records the single-workflow implementation. The following observations apply to that configuration. Repeat the checks in a destination workspace before granting write access.

- **Role.** Repository Scope Assessor uses Custom and `default-model`, with no selected tools, MCP servers, skills or role secrets. The test session still exposed internal status, memory, scratchpad and completion capabilities. It exposed no shell or filesystem tools. Treat memory and scratch space as potential data paths. This observation does not establish process-level isolation or future defaults.
- **Credential boundary.** The existing PAT is attached to the workflow. The `snapshot` and `decide` scripts use GitHub CLI. The `assess` agent receives case data. Review the Vault attachment, inherited environment, integration grants, session tools and rendered inputs together. An exported role alone cannot establish what the runtime exposes.
- **Handoff.** Check the actual flow order `snapshot → assess → decide`. The verifier compares the assessor's case ID with the original snapshot revision and rechecks the policy and target. The supervisor consumes `decide.output`. A completed run can also mean uncertainty or verified closure. An operator's ability to inspect an instance through Overcut MCP does not give a runtime script a least-privilege identity or an authenticated reference to the right preceding result.

For a rebuild, use an unpublished disposable copy without production bindings. Substitute a unique, nonfunctional canary at the same attachment level. Have the control script report only a presence boolean. Inspect the effective tool list, session history and input mappings. Use the [security acceptance tests](../../docs/OPERATIONS.md#security-acceptance-tests) to exercise hostile inputs and check for unintended access or output. Record the tested version and capability observations privately where necessary. Remove the test binding and disposable copy. If access is uncertain, isolate the privileged operation in a separately verified runtime before enabling writes.

Recheck real event bindings with benign fixtures. In the tested deployment, comment and label values arrived under `trigger.trigger`. Manual fixtures missed this difference. The first live attempts stopped before downstream work. Version 2 corrected the bindings. A later ambiguous run waited for human input, and a simultaneous command appeared in the active case file without a separate run. Check instance history before retrying.

### Delivery and scanner rebuild checks

Restore the same-run checkout head and binding inputs to `deliver-fix`. The runner needs public GitHub API access for target reads. Missing metadata stops delivery. Keep Git push authorization separate from the intake secret. Both scanner modes use public reads, with the existing scanner secret reserved for the scanner workflows. Preserve the repository, issue number, PR number and optional event merge SHA bindings.

Verification reads up to 100 timeline entries and stops on a full page. The set of open same-repository PR cross-references and explicit repository-owner PR links must identify exactly the proposed PR. Historical owner links can therefore require reconciliation. The runner rechecks the manifest, current GitHub evidence and clean checkout before releasing results.

Run the [offline suites](../../docs/OPERATIONS.md#offline-regression-suites) after remapping. A staging deployment still requires real trigger resolution, credential and capability checks. Exclude the two unpublished synthetic pilot definitions from any release or rebuild. For rollback, compare the preceding index and exports and restore the matching definitions and bindings together. Retest on a disposable branch before enabling triggers.

### Rebuilding isolated fork delivery

Fix Review Comments v8 emits a patch of at most 24 KiB for eligible permission failures. Missing-username errors must identify github.com or the exact verified HTTPS fork remote. A mismatched URL or a protected-branch warning leaves the patch for manual application. Deliver Fork Fix v8 has an impossible standalone filter and one script. Attach only the two project secrets in its index entry, with global availability disabled. Anyone able to edit and execute this workflow could exercise both credentials. The Owner token is a temporary exception. The script allows only get_orchestration_instance, get_workflow_run and get_run_step on the fixed Overcut MCP endpoint. It removes both secrets from the environment before launching subprocesses and passes the GitHub PAT only for identity and push operations.

Remap the embedded project, PR to Ready, PR to Merge, delivery, fixer and review IDs in the script and fixture. Update both parent and fixer versions on rebuild or republication. The runner must supply ORCHESTRATION_INSTANCE_ID and AGENT_RUN_ID. Require the matching GitHub PR item key, a single direct fixer after review and its completed deliver-fix script. A missing or mismatched link stops delivery. The isolated script accepts public personal forks, up to 25 existing regular files with unchanged modes and no .github changes. It validates the patch tree and GitHub branch before a non-forced push. Revoke or detach both credentials to disable delivery.

The [isolated lookup](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/runs/cmxw7g9q5000201ekeust3gs9) verified a synthetic marker. The [earlier authorized push](https://github.com/xgbtxy/paperlens/commit/487b7872d879e1b688b3c64ff4b5873d605326ce) used a manually approved patch. The [first automatic attempt](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxw9eyvzdumu5bt3b2w8hrpz) stopped after the generic patch result. The earlier observed repository-qualified Git error is now covered by an offline regression test. That run did not retain stderr, so its exact error remains unconfirmed. The [next live run](https://app.overcut.ai/cmw9m5slf00ed3s4ajf9ip0im/cmw9m5t5h00ep3s4azldg5b48/orchestration-instances/cmxwc3xvhe0ih5bt3xfmwanmi) delivered two commits and reviewed both. The five-pass policy has only been exercised in the Explorer so far.

### Rebuilding CI-first PR to Ready

Follow the [review severity release guide](REVIEW_SEVERITY.md) for the pinned skill, four scope overrides, delivery checks and recovery sequence.

PR to Ready v9 and PR to Merge v4 run Verify CI v5 after Assess Repository Scope v5 and every verified push. They can route failures to Fix CI Failures v2. That worker uses the PR Review Fixer without Vault secrets and shares the delivery protocol with Fix Review Comments v8. Deliver Fork Fix v8 verifies the direct fixer and, for CI, the preceding failed gate on the reviewed SHA.

Remap project, orchestration and workflow IDs and version pins in both isolated scripts and fixtures. Publish the workers before enabling either supervisor. Keep the contradictory label filters and only attach the indexed secrets. Verify CI uses GITHUB_CI_AUTOMATION_TOKEN for GitHub and OVERCUT_FORK_DELIVERY_TOKEN for the same three Overcut reads as delivery. The latter retains Owner access and is now exposed to editors of both scripts. Neither script runs an agent or checks out contributor code. Disable automatic approvals by detaching the CI token.

The gate matches pull_request runs on the base repository, head SHA, fork and ref. Empty PR associations require a unique open source match before approval. It rechecks each run and PR before POST. Missing evidence, 100 or more matching query results or more than 3,000 changed files stop automation. It polls for up to eight minutes per invocation, with one pending recheck per head. Only completed success with no unresolved failures qualifies, allowing skipped or neutral companions. Missing runs, cancelled checks and stale heads cannot pass. Required checks still apply at readiness and merge.

### Scope explanation changes

[Scope composition](scope_candidate.py) embeds the [plain-text policy](../../scripts/scope_explanation.py) into the decision step. It verifies the indexed exports and rebinds the scope producer, CI retry and fork dependencies together. Run `python3 -I scripts/test_scope.py` and `python3 scripts/test_planning.py` from the repository root. Compare the decision script and the version-only edits to the two dependent scripts. Use the coordinated release procedure below. For recovery, republish prior behavior with fresh version numbers and recheck the entire group before reopening both entry points.

### Publishing or recovering the shared CI path

**25 December 2026.** Published Ready v12, Merge v7, Verify CI v12, Scope v10, Fix CI Failures v3, Deliver Fork Fix v15, Authorize PR to Merge v3, the final merge verifier v5 and both intake boundary workers v2. Both entry points were active on readback.

The [PR delivery policy](../../spec/pr-delivery.json) adds an exact-head check-run and commit-status read to Verify CI and checks the live default branch throughout the Merge route. For verified public repositories the read can retry unauthenticated when the CI token lacks Checks or Commit statuses access. Private repositories require read access for both APIs. This does not grant any new write permission. The final verifier independently enforces the target branch's required checks.

Run `python3 scripts/compile_pr_delivery.py` for local drafts and a candidate manifest under `fac-out/pr-delivery`. The candidate rebinds both parents, the intake validator, Scope, Verify CI, Fix CI Failures and Deliver Fork Fix together. The collector and validator both check the default branch before processing a merge request. Provide all seven version arguments for an authorized rollout if the next server versions differ from the local rehearsal. Use `python3 explorer/build.py --spec fac-out/pr-delivery/factory.json --output fac-out/pr-delivery/explorer` to inspect the proposed Ready and Merge paths. The normal public Explorer uses the published manifest.

[Merge composition](merge_ci.py) takes the CI and fork rules from Ready and the Merge review slots and limits from FaC. Rebuild with `python3 scripts/test_review.py`. Run `test_ci_first.py`, `test_delivery.py`, `test_fork_delivery.py`, `test_review_severity.py` and `test_planning.py` from the same scripts directory. Compare the scoped definitions before publishing. Fix CI Failures reads the original event label from `{{trigger.trigger.label}}` and rechecks it on the live PR before repair and delivery. Both credentialed scripts bind the instance to its exact caller ID, version and matching live label.

Drain both entry points before changing either parent or the pinned workers. Check for queued, active and waiting instances. Verify every committed export and assigned version against the proposed release. The [pin map](review_impact.py) includes Verify CI's retry, both parents and the mutual dependency with Deliver Fork Fix. Keep both parents paused if a check fails. Rebuild the affected operands against observed versions. To roll back, republish the prior definitions with new version bindings and verify again. Resume only after an exact match. Reconcile any GitHub effects separately and require fresh authorization for a changed head. [Sync the committed versions](#sync-a-published-change) and refresh the observation and ownership evidence together.

Use failed job and step metadata instead of sending raw logs to agents. The fixer uses public reads, so private data or rate limits can block diagnosis. The supervisor enforces routing and the shared fix count by instruction. Test approval, polling and a real repair on an explicitly selected PR before claiming live verification. The offline suite uses mocked API responses and local Git remotes.

### Task Assigner

On 23 December 2026, Assess Repository Scope 6 and Authorize Intake 13 added assignment to the existing privileged scripts. Verify CI 8 and Deliver Fork Fix 11 check the matching producer versions. All four were active on readback. No new trigger, supervisor choice, step budget or credential binding is required.

The scope snapshot assigns the verified original item before reading repository guidance. Standalone jobs without scope assign in the final intake dispatch. Both scripts use GITHUB_ISSUE_AUTOMATION_TOKEN with Issues and Pull requests write on selected repositories. No agent receives the token or chooses a login.

Run `python3 scripts/compile_task_assigner.py` and `python3 scripts/test_task_assigner.py`. Compare the two exports under `fac-out/task-assigner/` with their published counterparts. GitHub may omit an ineligible opener. Inspect the assignees before retrying a failed request. A rollback needs a matched set of all four workflow versions with updated receipt checks. Existing assignments remain. No live assignment was exercised during publication.
