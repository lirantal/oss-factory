# Standalone jobs · Review and Triage

A maintainer can request a review without starting a delivery loop. This first [job](../spec/standalone.json) shares the Code Review worker with [delivery](REVIEW.md). It grants no permission to fix findings, push a branch, merge or start another job.

## Review a pull request

| Request or evidence | Expected path |
|---|---|
| Human opens a non-draft PR or posts `/review` on a PR | Enter authorization. The command may explicitly target a draft. Treat optional multiline context as data. |
| Automatic draft opening, bot, label, embedded command or another command | Skip. No workflow starts. |
| Changed request, closed PR, sender mismatch or insufficient access | Stop in intake. Check the original commenter or opening author for write, maintain or admin on the target repository. |
| Authorized request | Assess scope once using the same request, target and head. |
| Confirmed out of scope | Scope may label, explain and close the PR. Require confirmed closure before reporting it closed. |
| Failed, uncertain, missing, stale or conflicting scope evidence | Report the blocker and stop. A fresh request needs its own instance. |
| Current, in-scope decision with permission to proceed | Run Code Review once. Require the same head at checkout and immediately before posting. End after the worker, including on failure. |

The desired contract binds repository, item kind and number, requester, event, request, instance, attempt and head to each successful final result from its expected producer. The [reference evaluator](../scripts/fac_standalone.py) checks normalized synthetic observations. In a real adapter the trusted event and execution record must establish those facts. A model's description of its own authority cannot establish them.

## Triage an issue

The existing `/triage` command accepts a human comment on an open issue. Intake verifies the original commenter, repository, issue number, request, event and current issue revision. Write, maintain or admin access is required. Having the repository triage role alone is insufficient. Text following the command is untrusted. A label, a PR comment or opening an issue cannot start this job.

The parent invokes Automated Ticket Triage once after authorization. It has no PR scope, review or fix step. A changed issue, substituted requester, wrong route or failed authorization ends the request before the worker. Check final results against the same issue revision, producer, instance and attempt. The worker can apply labels. Separate automations can respond to label events even though this instance ends.

### First authored workflow

[Automated Ticket Triage](../spec/workflows.json) is shared with Issue to PR. Its ordered steps identify repositories, clone the selected repository and ask the Product Manager to classify the ticket. [The prompt](../spec/triage-prompt.json) uses named inputs for tools, the routing setting and the original comment. The renderer supplies their native spellings without evaluating any comment or repository text.

| Caller | Responsibility for routing labels |
|---|---|
| Standalone Triage | The worker can apply action labels when the ticket warrants investigation. |
| Issue to PR | The parent controls normal routing. The worker recommends the next step, handles stale labels and retains the existing security-remediation exception. |

A change to the shared prompt or repository selection can affect both callers even when their own definitions are unchanged. Run `python3 scripts/compile_workflow.py` and `python3 scripts/compile_workflow.py --verify` to see the candidate, resolved graph, affected callers and comparison under `fac-out/automated-ticket-triage/`. The worker has no explicitly attached credential. Label changes still require access through its tools. Local fixtures exercise bindings and order only. They cannot establish what tools a running agent inherits or which labels it will apply.

## Reuse the cases

The [Review](../spec/standalone-review-cases.json) and [Triage](../spec/standalone-triage-cases.json) fixtures define a synthetic request, identity and stage results. Each named case overrides individual fields. An identity override on a stage simulates evidence for the wrong request. The expected outcome selects an independently authored ordered path. A blocked worker has started but cannot report a successful review.

1. Run `python3 scripts/compile_standalone.py` and `python3 scripts/compile_standalone.py --verify` from the repository root.
2. Use `fac-out/standalone-review/contract.json` or `fac-out/standalone-triage/contract.json` for the portable test. Format 1 contains the resolved job, required guarantees and expanded cases. No native IDs, credentials, template syntax or live requests are needed.
3. Give each adapter the case inputs. Record each actual outcome and the ordered stable keys visited, including any extra work. Compare the results by case name against `expected`. For example, the `read-only` case expects `{"outcome":"denied","visited":["github-issue-intake"]}`.
4. Use `compare(vectors, results, evidence)` or implement the same comparison. Report missing, unexpected and mismatched cases separately from capability gaps. Each required capability needs independent evidence before marking it `verified`. A missing check, synthetic-only result or instruction remains a gap. This comparison grants no authority to run or publish.

For a second platform, start with `command`, `read-only`, `other-repository` and `head-moved`. Check the runner can preserve the original requester, refuse stale evidence and prevent a review on another revision. State unsupported guarantees explicitly before expanding coverage.

## Portability results

The [portable projection](../scripts/portable_jobs.py) gives both renderers the same two jobs, three entry rules and five ordered stage assignments. The second adapter runs its own step programs, with no access to expected outcomes. All 30 Review and 24 Triage traces matched the expected terminal outcomes and exact visited paths. These checks use normalized evidence. They establish no live permission, scope verdict or external effect.

Run `python3 scripts/check_portability.py` followed by `python3 scripts/check_portability.py --verify`. The local summary compares both targets and records capability gaps. Extract the adjacent reproduction kit to test the second profile without the source account. Review [compatibility and upgrade rules](../adapters/github_actions/README.md#compatibility-and-upgrades) before extending either job.

## Add a job

Keep the supported profiles explicit. Start with the event and authorization for the new job, permitted workers, credential consumers, budget, side effects and terminal outcomes. Give it positive, refusal and cross-job cases. Reuse the trace comparison and add job-specific validation and rendering. Preserve policy distinctions such as an issue command with no PR head. Compare the complete candidate with its snapshot, exercise one intended change in a disposable copy and check the other jobs remain unchanged. Run the Explorer entry tests with the same examples.
