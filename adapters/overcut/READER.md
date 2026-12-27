# Review reader access decision

**21 December 2026 · Local policy tested. Unattended access unverified.** A maintainer can use a private receipt to compare published state with Git. Contributor builds stay offline. The reader has no role in issue handling, review, fixing or merging.

## What the provider controls

The key question is what the credential could do if the collector malfunctioned or somebody obtained the token.

- [Overcut project permissions](https://docs.overcut.ai/docs/concepts/multi-project-workspaces) add to workspace grants. A project viewer role cannot remove an existing workspace grant. The factory project access screen listed no explicit team assignments during this read-only inspection. That says nothing about inherited access.
- [MCP credentials inherit account permissions](https://docs.overcut.ai/docs/get-started/connect-your-coding-agent). The API Tokens screen also describes creator privileges. Reconnecting can rotate a token. Neither a new token for an Owner nor the [existing runtime credential](README.md#rebuilding-ci-first-pr-to-ready) solves isolation.
- Workspace Security showed custom role creation and the permissions `workflow.view` and `orchestration.view`. The built-in Workflow Run Viewers role also grants `workflow.run.view`, `orchestration.instance.view`, `agent.view`, `library.view`, `mcpServer.view`, `memory.view` and `skill.view`. The planner needs none of those seven.
- Discovery exposed 143 MCP operations and no effective grant attestation for the connected principal. Tool availability does not imply authorization. No grants, credentials, runs or schedules were created or changed. No production write was attempted.

**Preferred configuration to validate later** · Use an independent non-admin identity with no inherited access, in a dedicated team assigned only to OSS Maintainer Factory. Start with a custom role containing just the two view permissions. Check whether Overcut supports that identity and scope, including mandatory default memberships. The two grants may cover other definitions and drafts or fail to authorize committed exports. Per-object and committed-only enforcement by the provider remain unknown.

## What FaC controls

The [adapter guard](review_access.py) checks the project and the digest of the 38 baseline workflow and three parent key-to-ID bindings before contacting a transport. It verifies the public and private intake workflow bindings as separate groups. The reader retains only workflow metadata for the private advisory workers. A new ID requires a reviewed scope change. Never accept a scope, endpoint or callback from a PR or plan.

| Allowed request | Data retained by the collector |
|---|---|
| `list_workflows`, `list_orchestrations` in the fixed project, ascending by ID, ten at a time | Inventory IDs and parent version, activation and draft flags. Two sweeps, at most 100 pages per list per sweep. |
| `get_workflow` for each pinned workflow, `get_orchestration` for the three parents | Only identity, version, activation and draft presence after checking project and ID |
| `export_orchestration` for those parents, with literal `committed=true` | Published JSON for comparison inside the collector. Reject explicit contradiction, missing data and moving metadata. |

All other operations and arguments are refused before dispatch. Lists and details may deliver draft text to the transport. It must disable body and header logging. The guard discards these fields immediately. It cannot constrain other clients of the same token or prevent a modified collector from bypassing it.

For a future unattended check, run only an immutable reviewed build isolated from PR code, dependencies, caches and artifacts. Pin the workspace, service endpoint and project outside the request. Give only that collector a credential. No general agent, shell tool, repository token, runtime secrets or writer belongs in this path. Restrict egress to the provider and a private evidence destination. Use bounded timeouts, no overlapping runs and a fresh sweep after a transient failure. Drop partial evidence. Keep diagnostics generic.

## Operator-assisted comparison available now

A trusted operator verifies the target using the [pilot protocol](FAC_PILOT.md#live-read-only-protocol). Prefer `collect_receipt(call, index)` from [review_reader.py](review_reader.py) in a reviewed collection process with an authorized transport. The transport returns unwrapped results and is deliberately not bundled. Only the receipt crosses to the planner. If a complete private v1 capture already exists, reduce it on the collector side. Use a private directory outside Git.

```sh
python3 scripts/reduce_review.py /private/path/capture.json /private/path/receipt.json
python3 scripts/plan_review.py --receipt /private/path/receipt.json --preview
```

The reducer creates a new owner-only file and preserves observation time. Keep the receipt, raw capture and plan private. Remove temporary evidence after review under the operator's retention policy. The v2 receipt carries fixed bindings, versions, activation and draft flags, unmanaged counts, parent export formats and whole-document fingerprints. It excludes prompts, scripts, run data, draft bodies and unrelated IDs. A format change or incomplete observation needs investigation.

A receipt can show that content differs. When it matches neither local document, field counts are unknown. Inspect the exact diff only in the trusted environment. A receipt expires one hour from collection. It cannot authenticate itself. Even a matching receipt exits 2 with `operator-receipt-unverified`. A malformed or stale file yields unknown evidence. This concerns the quality of evidence for reconciliation and has no effect on running workflows.

## Before unattended use

With separate authorization, obtain independent effective grant evidence for the exact principal, workspace, project, inherited teams, credential and revision. Record the review date, owner and revocation procedure. Require all five reads and a complete stable sweep. Establish denials for other projects, runs, sensitive data, edits including drafts, publishing, activation, triggers, grants and secrets using provider evidence or an isolated synthetic target. Never test a production write to see whether it fails. Review extra read exposure explicitly. Verify revocation, transport isolation, private retention, rate limits and authenticated delivery including capture identity and replay protection. Recheck after role or membership changes. Until then keep checks operator-assisted.

If native permissions prove too broad, keep the receipt interface. A separately administered service could run the fixed collection itself and deliver authenticated receipts without accepting arbitrary requests. That service still carries the upstream credential's full risk. Prefer operator-assisted checks if that residual risk is unacceptable. Avoid a general proxy with Owner credentials. The offline compiler, dependency planner, Explorer and future local failure simulations need no provider identity.
