# Standalone Review · shadow comparison

The [portable contract](../../docs/STANDALONE.md) targets one existing orchestration. [The renderer](review_standalone.py) generates six shadow fields from the job and reviewed workflow bindings. It preserves the format, names, gates and approval threshold from the pinned export. The historical instructions are rendered with the same wording. The automatic draft predicate uses the native string `"false"` and projects back to a Boolean.

| Generated field | Input |
|---|---|
| Goal and instructions | Entry, operation, policy, completion and ordered workflow names |
| Entry triggers | Human GitHub PR comment and non-draft opening, both bound to intake |
| Limits | Authored serial execution budget, repeat cap, timeouts and concurrency |
| Allowed workflows and workflow references | Intake, scope and Code Review in order, resolved through the index |

## Reproduce locally

```sh
python3 scripts/validate.py
python3 scripts/test_standalone.py
python3 -I scripts/test_scope.py
python3 scripts/test_ownership.py
python3 scripts/compile_standalone.py
python3 scripts/compile_standalone.py --verify
python3 explorer/build.py
node explorer/tests/graph_test.cjs
```

The ignored `fac-out/standalone-review/` directory contains the full `candidate.json`, expanded portable `contract.json`, `summary.md` and `plan.json`. Verification rebuilds from the current revision, source digest and local snapshot within the one-hour plan window. Keep native files local. There is no apply mode.

**First comparison** · The complete candidate reproduced the 2026-12-21 snapshot byte for byte. All 30 reference traces passed with the round-tripped entry filters. Explorer tested the same entries. Nine requests exercised the saved intake implementation and seven exercised scope against fake APIs. A disposable change to `maxActiveInstances` from 25 to 10 produced only that field change. The three delivery parents keep their existing ownership and rules.

**Drift** · The [baseline](standalone-baseline.json) binds the project, parent identity, published version, export bytes and 15 fingerprints covering three workflows, four agents and eight policy or binding inputs. The planner reuses the conservative Review dependency set, including shared project policy. A changed binding, dependency or snapshot requires review. Snapshot sync can still refresh all six [shadow fields](field-ownership.json) while retaining the authored job and pins. Inspect the actual published version and full dependency changes before rebinding. Never copy the candidate into an export.

**Access and evidence** · Intake and scope use `GITHUB_ISSUE_AUTOMATION_TOKEN`. The plan lists its declared access on selected repositories. Scope can label, comment and close a PR. Code Review has no directly attached credential or public worker trigger. Live inherited access, activation, drafts and actual runtime behavior remain unverified. The checkout captures a head SHA. Binding it to intake, attributing final outputs to an instance and attempt, and refusing stale posts still rely in part on supervisor or agent guidance. The negative traces specify the required behavior for portability. They cannot prove the runner enforces those conditions.
