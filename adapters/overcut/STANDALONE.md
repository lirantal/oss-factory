# Standalone Review and Triage · shadow comparison

The [portable contract](../../docs/STANDALONE.md) covers two existing orchestrations. [The renderer](review_standalone.py) generates six shadow fields per job from the job and reviewed workflow bindings. It preserves the format, names, gates and approval threshold from the pinned export. The historical instructions are rendered with the same wording. The automatic draft predicate uses the native string `"false"` and projects back to a Boolean.

| Generated field | Input |
|---|---|
| Goal and instructions | Entry, operation, policy, completion and ordered workflow names |
| Entry triggers | Human GitHub PR comment and non-draft opening for Review, human issue comment for Triage. All start with intake. |
| Limits | Authored serial execution budget, repeat cap, timeouts and concurrency |
| Allowed workflows and workflow references | Ordered intake, optional scope and worker, resolved through the index |

## Reproduce locally

```sh
python3 scripts/validate.py
python3 scripts/test_standalone.py
python3 scripts/test_workflow.py
python3 scripts/test_review_worker.py
python3 -I scripts/test_scope.py
python3 scripts/test_ownership.py
python3 scripts/compile_standalone.py
python3 scripts/compile_standalone.py --verify
python3 scripts/compile_workflow.py
python3 scripts/compile_workflow.py --verify
python3 explorer/build.py
node explorer/tests/graph_test.cjs
```

Each ignored directory under `fac-out/` for `standalone-review` and `standalone-triage` contains the full `candidate.json`, expanded portable `contract.json`, `summary.md` and `plan.json`. Verification rebuilds from the current revision, source digest and local snapshot within the one-hour plan window. Keep native files local. There is no apply mode.

## Standalone Review

The workflow compiler also emits the shared [Code Review worker](REVIEW_WORKER.md) for all four callers. Inspect its plan for changes that leave the parent definition untouched.

**First comparison** · The complete candidate reproduced the 2026-12-21 snapshot byte for byte. All 30 reference traces passed with the round-tripped entry filters. Explorer tested the same entries. Nine requests exercised the saved intake implementation and seven exercised scope against fake APIs. A disposable change to `maxActiveInstances` from 25 to 10 produced only that field change. The three delivery parents keep their existing ownership and rules.

**Drift** · The [baseline](standalone-baseline.json) binds the project, parent identity, published version, export bytes and 15 fingerprints covering three workflows, four agents and eight policy or binding inputs. The planner reuses the conservative Review dependency set, including shared project policy. A changed binding, dependency or snapshot requires review. Snapshot sync can still refresh all six [shadow fields](field-ownership.json) while retaining the authored job and pins. Inspect the actual published version and full dependency changes before rebinding. Never copy the candidate into an export.

**Access and evidence** · Intake and scope use `GITHUB_ISSUE_AUTOMATION_TOKEN`. The plan lists its declared access on selected repositories. Scope can label, comment and close a PR. Code Review has no directly attached credential or public worker trigger. Live inherited access, activation, drafts and actual runtime behavior remain unverified. The checkout captures a head SHA. Binding it to intake, attributing final outputs to an instance and attempt, and refusing stale posts still rely in part on supervisor or agent guidance. The negative traces specify the required behavior for portability. They cannot prove the runner enforces those conditions.

## Standalone Triage

The [triage baseline](standalone-triage-baseline.json) covers the existing issue-comment route, intake and one worker. All 24 Triage and 30 Review cases passed through the reference evaluator using the round-tripped entries. Explorer checked the same filters. Nine Triage cases ran the saved intake implementation with synthetic responses, including an issue edited between authorization and dispatch. An isolated concurrency edit to either parent left the other unchanged. The native worker name includes a trailing space. Keep it in references and trim only for prose.

## Shared worker

The [workflow baseline](triage-workflow-baseline.json) pins the worker bytes, both caller exports and versions, and ten dependency fingerprints. [The renderer](triage_workflow.py) generates four shadow fields. It preserves names, format, priority, evaluation, outcome settings and the context parameter description. The caller settings and all agent grants remain observed.

| Field | How parity is checked |
|---|---|
| Steps | Map the three portable action kinds to native actions, resolve the Product Manager ID and render named prompt slots. Compare the prompt and full export byte for byte. |
| Flow | Derive edges from execution order. Preserve the independent storage order of both native arrays. Project back to the three portable steps. |
| Triggers | Retain the contradictory equality and inequality rules on the same label. The projected worker has no direct entry. |
| Agent references | Resolve the indexed role and verify the profile and step agree. No credential reference is added. |

The saved `issue_to_pr_manages_routing_labels` parameter defaults to `false` and overrides only Issue to PR to `true`. The [offline tests](../../scripts/test_workflow.py) interpret the three actions with local stand-ins, check the output reference used by clone and substitute synthetic command data last. They perform no clone, model call or label update. They do not establish runner interpolation semantics or tool access.

Under `fac-out/automated-ticket-triage/`, compare `candidate.json` with the indexed export. Inspect `graph.json` for ordered intent and `plan.json` for source paths, version pins, access and caller impact. The baseline matched exactly. Editing only the prompt in a disposable copy changed one instruction and flagged both parents. Changing the maximum repository count changed one setting and flagged the same two parents. An independent parent comparison covers only its own payload. Always inspect the shared worker plan as well.

Sync may refresh the published prompt without altering the authored prompt or workflow. The next comparison requires review of the changed snapshot and caller or workflow pins. Keep candidates out of indexed exports. No live environment, inherited access, prompt behavior or actual label effects were tested.
