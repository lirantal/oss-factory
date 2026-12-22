# Code Review workflow · Phase 5B

[The workflow](../../spec/workflows.json) and [prompts](../../spec/review-prompts.json) generate one six-step worker shared by four callers. [The renderer](review_worker.py) uses the same [assembly and comparison code](workflow_shadow.py) as triage. The full candidate matched the 2026-12-21 saved export byte for byte. This is an offline comparison. Published versions still govern execution.

## Reproduce

```sh
python3 scripts/validate.py
python3 scripts/test_review_worker.py
python3 scripts/test_workflow.py
python3 scripts/test_ownership.py
python3 scripts/compile_workflow.py
python3 scripts/compile_workflow.py --verify
cmp adapters/overcut/workflows/code-review.json fac-out/code-review/candidate.json
```

Inspect `fac-out/code-review/summary.md`, `graph.json` and `plan.json` locally. The graph resolves the three delivery policies from the Review phase and standalone completion from the job. The plan binds the [baseline](review-workflow-baseline.json), caller exports and versions, 12 dependency fingerprints, source revision and exact checkout script digest. The four shadow fields are steps, flow, triggers and agent references. Format, names, priority and task outcome settings stay observed. The contradictory label predicates preserve the absence of direct worker entry.

## What changes together

| Offline edit on a disposable copy | Native differences | Callers to review |
|---|---|---|
| Shared head guidance | Planning, analysis and submission instructions | All four |
| Optimization wording | Optimization instruction only | All four |
| Append a comment to the checkout script | Checkout script only | All four |

The parent payloads can remain unchanged when a shared worker changes. Review the worker plan together with the parent plans. A snapshot refresh can update the saved prompt and script while leaving the authored files untouched. Review any changed pins before rebinding. Keep native candidates out of indexed exports.

## Checkout and submission evidence

The script accepts the repository and PR number from the trigger. It fetches the PR head, detaches at the fetched commit, saves `refs/overcut/reviewed-head` and writes the SHA to the step output. The [offline fixture](../../scripts/test_review_worker.py) executes only the reviewed script digest, with a temporary home and file-only Git transport. It uses a disposable local repository and synthetic PR ref. Invalid repositories, invalid numbers and missing refs fail without producing a new result in a fresh directory.

When the ref moved from A to B, the existing checkout stayed at A. A new invocation fetched B successfully. The script has no caller-supplied expected SHA. The reference check rejected both a stale A at posting and a fresh B for an invocation expecting A. The three prompts that receive the SHA instruct the agents to stop on stale context. The optimizer consumes prior findings. No deterministic comparison at the final write was observed.

The [reference check](../../scripts/fac_review_worker.py) expects one successful final submission attributed to the same caller, request, target, head, instance and attempt. Tests cover approval, comment and requested changes, plus missing, repeated, failed, misattributed and stale results. These are synthetic receipts. They cannot establish that a real review was submitted exactly once or that no comment was posted before a failure.

## Access and session settings

Review analysis uses the Code Reviewer for ten minutes with comment listening disabled. Submission uses the Code Reviewer, Senior Developer and Technical Writer for up to thirty minutes with listening enabled. Neither session stays open for comments afterward. Preserve the existing stop signals. Treat PR text, diffs, comments and intermediate findings as untrusted. Mentions of tool names in prompts include prohibitions and confer no grants.

The saved workflow lists no attached credential. All three saved profiles use the default model and list no additional tools, skills, MCP servers or secrets. The base roles, project defaults and runtime may supply access. The worker can fetch repository content, post review threads and submit reviews. Its actual access, including shell, network, memory and delegation, remains unverified. The [Phase 5C role comparison](REVIEW_ROLE.md) traces the Code Reviewer profile to its three assignments. No live checkout, agent run, publication or activation was performed.
