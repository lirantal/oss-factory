# Architecture

This is the execution model for the OSS factory instance. See [FaC architecture](FAC_ARCHITECTURE.md) for the software that maintains it and [the contributor guide](CONTRIBUTING.md) for how to change either layer.

The factory accepts GitHub events, validates who requested consequential work, and hands a single tracked issue or pull request to an orchestration. A workflow does one job and produces evidence. An orchestration selects reusable workflows and decides whether to progress, retry, wait, or finish.

The [security architecture](SECURITY.md) describes what can cross each boundary. Apply the [handoff contract](SECURITY.md#handoff-contract) whenever a step, workflow or supervisor consumes a result from another component.

| Boundary | Contract |
| --- | --- |
| Event adapter | Normalize provider, event, repository, item kind and number, actor type and login, command text or **newly applied** label, and current head when available. Validate webhook authenticity and deduplicate deliveries. |
| Authorization | Use the event sender for manual requests. Use the issue author for issue opening. Check effective repository access against GitHub. Write a purpose-specific handoff using the expected service identity. |
| Orchestration | Track an item by provider, repository and item ID. Run Assess Repository Scope after the trusted handoff. Continue only on a verified pass. Reuse existing posted evidence when current. Maintain one driver per item so internally generated labels do not dispatch duplicate jobs. |
| Workflows | Check out exact Git refs. Keep structured outputs such as verdict, checked-out SHA, findings, delivery outcome, blocker, and merge SHA. Publish evidence on the relevant GitHub item. |
| Execution | Built-in GitHub integration handles agent Git and API work. Deterministic shell steps use scoped credentials and bind event data through environment variables. |
| Authority for completion | GitHub confirms branch state and merge. The repository's branch policy and CI govern the exact commit. A workflow or agent summary alone is insufficient. |

## Scope assessment

A script authenticates the request and snapshots the proposal and target repository guidance. The Repository Scope Assessor receives that evidence as untrusted data and returns a classification, supporting passage ID, reason and case ID. A second script validates the result, resolves the passage against current guidance and owns all GitHub writes. This keeps the assessment inside one workflow without an external callback, a reader account or a token in the prompt.

Overcut fixes the first workflow at entry. The supervisor interprets the validated output for the next route. Preserve this distinction when migrating. A successful workflow run alone can also mean closure or uncertainty. A single-job request starts with Authorize Intake. These short orchestrations reuse workers without giving them the intake credential. They do not run the scope assessor.

## Deployment scope

The [environment](../spec/environment.json) records the repositories onboarded into this factory. Other project listeners are outside this inventory. GitHub access and runtime credential selection need separate checks.

| Repository | Verified scope |
| --- | --- |
| `lirantal/paperlens` | Existing production workflows and the repository-specific security scan on `main`. |
| `lirantal/create-node-lib` | Project attachment for code and tickets, [labeler onboarding](https://github.com/lirantal/create-node-lib/pull/68) and GitHub settings on `main`. The maintainer confirmed both token selections. Runtime merge authority still needs a successful run. |

Issue and PR gates resolve the target repository dynamically. Adding a target leaves the scanner's explicit Paperlens filters unchanged.

## State and handoffs

Public request labels and slash commands start an authorization workflow. The internal handoff labels are `issue-to-pr-authorized`, `pr-to-ready-authorized` and `pr-to-merge-authorized`. The recipient checks the exact label event and trusted service identity. The GitHub automation account currently stamps them as `lirantal`. A label already present does not emit a fresh event. Avoid removing and reapplying internal markers while an instance is active.

Routing labels reflect current issue work. Waiting labels expose missing input. Workflow results and posted comments retain outcome details. A PR patch awaiting application is a waiting state. A subsequent head needs fresh review and checks.

For a new vendor, demonstrate event consumption, actor binding, permissions, branch identity, output mapping, and an immutable merge precondition before enabling writes. The agent assignments suggest capability boundaries; prompts and tool names are supplied by the adapter.
