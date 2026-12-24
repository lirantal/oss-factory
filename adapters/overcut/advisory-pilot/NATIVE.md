# Advisory Intake · published native orchestration

The [supervisor](../orchestrations/advisory-intake.json) routes between 15 script workers and Create PR from Design. The [index](../index.json) pins published IDs and versions. The [compiler](../native_advisory.py) uses the [target and gate configuration](../../../spec/advisory-native.json), [transition table](../../../spec/advisory-intake.json) and [worker code](../native_worker.py). The separate discovery experiments do not drive this supervisor.

## How to invoke it

Create an **open tracking issue with the label already attached**. A suitable title is `Security Advisory: GHSA-xxxx-xxxx-xxxx`. The owner then posts exactly `/advisory-intake GHSA-xxxx-xxxx-xxxx` in an unedited issue comment. Use one issue per advisory. GHSA identifiers and progress comments are public. Keep descriptions, private discussions and evidence off the tracking issue.

Each worker checks the selected repository, numeric repository and owner IDs, base branch, open labeled issue, original command author and unmodified comment against GitHub. It reads the advisory from that repository. The issue PAT is bound to script workers. There is no webhook or polling dependency. Scope is limited to the eight reviewed selections. A changed repository name or default branch requires updating the binding and republishing. Never grant the general PR merge policy to an advisory target by inference.

| Repository | Base | Private reporting observed |
| --- | --- | --- |
| boxdown | main | Enabled |
| create-node-lib | main | Enabled |
| daloradius | master | Enabled |
| daloradius-web | master | Disabled |
| discoprint | main | Disabled |
| lockfile-lint | main | Enabled |
| npq | main | Enabled |
| paperlens | main | Disabled |

All eight had the label and returned the advisory list through the issue PAT. A successful list response alone does not prove unpublished record access. Disabled reporting prevents unsolicited private submissions. Review public reporting settings independently. Only daloradius was exercised with a private record.

## Private remediation and disposition

The owner command authorizes the full lifecycle, including public PR creation, merge and publication. No separate approval prompts remain. Do not use confirmed synthetic records in production.

GitHub draft reports with an accepted submission need no separate confirmation. For triage, the owner can record a private advisory comment such as `/advisory-evidence {"command":71,"verification":"confirmed"}` using the actual command comment ID. Use `disproved` for a negative finding. Missing findings stop triage. Optional metadata, scope citations, release tag and package overrides stay private. A retry with a new command needs fresh command-specific evidence unless GitHub already records acceptance.

Keep the issue body empty. An unedited owner comment in the private advisory can record the plan from a reporter or a defensive review. A separate implementation must supply the ready prbuilder/ PR with the full issue URL. The verification worker checks the linked change and returns remediation-prepared when the report still lacks a disposition. This only records readiness. No private text passes to the shared builder, and the private path cannot start it. The worker does not generate a missing plan or patch.

For backward compatibility only, a public design on the issue can still invoke the shared builder when no private plan exists. Both formats use the same headings. For example

```md
## Remediation
Use the shared rounding helper for invoice totals.
## Acceptance criteria
Add a unit test for a fractional total and preserve integer totals.
```

Only include information suitable for public discussion. The public Bug Verification workflow can comment on and close issues. It does not process private reports. Create PR from Design receives the public task and implements the change and regression tests. The historical Open Regression Fix PR step now checks the linked ready PR, same repository, base, prbuilder branch, code and test file additions and records the head privately. File checks alone cannot prove test quality. The supervisor requires the builder's test result. Merge requires strict protected checks and the pinned head. Existing linked PRs skip creation. Changed heads require private reconciliation.

If CI, CVE assignment or a release is pending, the run can stop. Check state before invoking again. The default release lookup uses the latest stable release and verifies ancestry. Supply a tag override if a different release first shipped the fix. Confirm ambiguous writes privately before retrying. The positive path has fixture coverage only.

## Live verification

On [issue #837](https://github.com/lirantal/daloradius/issues/837), ordinary intake returned `dispatch=skip` with reason `security-advisory-tracking`. No Issue to PR instance started. The first advisory instance stopped after the explanation because the runner could not map the stage ID to its display name. We cancelled that instance, published explicit stage/result mappings and [invoked the command again](https://github.com/lirantal/daloradius/issues/837#issuecomment-8046923230).

Instance `cmy22trsd30xq4eptlor8wob2` completed on version `cmy22thkc00fxn0amhd2ak1rt`.

1. [Authorize Advisory](https://app.overcut.ai/r/460134f0-5426-4092-b079-841fb43091dd) returned bound.
2. [Assess Advisory Scope](https://app.overcut.ai/r/a631160e-10e5-4f7c-9123-2c4847ab57d1) returned unclear.
3. [Check Advisory Evidence](https://app.overcut.ai/r/c77463e1-037f-48b5-be4c-640ba1af8dd5) returned disproved.
4. [Explain Unconfirmed Report](https://app.overcut.ai/r/f6af3239-8a96-4b6f-86a7-b6e257169f65) confirmed the existing explanation.
5. [Close Declined Advisory](https://app.overcut.ai/r/727502c2-3beb-4c33-aa7e-d379398478e7) returned closed.

Independent GitHub readback confirmed one explanation, closed state, no CVE, no publication and only the tracking label. The test issue was closed after verification. Temporary credential checks were removed. See also the [earlier isolated routing check](routing-836/README.md).

## Missing prerequisites

A successful script run can return a hold. No verification job is queued. The advisory supervisor requests completion with a blocked outcome on missing prerequisites. Existing waiting instances are unchanged. In the live #838 check, ordinary authorization skipped dispatch and one advisory instance stopped at verification. The blank-body regression test checks both that hold and the subsequent design check without making writes. The new completion behavior still needs a live run.
