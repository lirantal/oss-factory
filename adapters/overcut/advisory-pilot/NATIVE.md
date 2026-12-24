# Advisory Intake · published native orchestration

The [supervisor](../orchestrations/advisory-intake.json) routes between 15 script workers. The [index](../index.json) pins published IDs and versions. The [compiler](../native_advisory.py) uses the [target and gate configuration](../../../spec/advisory-native.json), [transition table](../../../spec/advisory-intake.json) and [worker code](../native_worker.py). The separate discovery experiments do not drive this supervisor.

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

## Owner evidence and approval

The command starts intake. It does not authorize arbitrary mutations. Workers read the latest unedited owner comment inside the advisory beginning with `/advisory-evidence ` followed by JSON. The numeric `command` is the **GitHub issue comment ID**, not the issue number. Put all applicable fields in the latest matching comment. Never include secrets. The evidence comment is read during a run and does not wake a waiting instance.

For the synthetic negative case the owner supplied this evidence privately immediately after invoking the command.

```
/advisory-evidence {"command":8046923230,"verification":"disproved","decline":true}
```

A missing or inconclusive assessment blocks progress. Review the current instance before retrying. A new command needs fresh evidence tied to its ID. The supervisor has a 336-hour idle limit. Review ambiguous writes against GitHub before retrying, particularly pending CVE requests. Multiple tracking issues for the same advisory are not globally deduplicated.

| Stage | Contract |
| --- | --- |
| Scope | Owner assessment in `scope`. Exclusion requires `policy_sha` and exact quotations in `citations` keyed by path for both SECURITY.md and THREAT_MODEL.md. Missing evidence continues as unclear. |
| Verification | Independent `verification` of confirmed or disproved. No report content is executed. |
| Decline | Requires `decline: true`. Post a private explanation once and confirm it before closing. |
| Metadata and acceptance | Require `accept: true` and `metadata` containing approved edits or an empty object. Allowed edits cover the CVSS vector, CWE IDs and complete affected package list with vulnerable ranges. Confirm draft state. |
| CVE | Use an assigned CVE, acknowledge a verified pending request with `cve_pending: true`, or explicitly authorize one request with `request_cve: true`. |
| Public fix | A prepared same-repository `fix/` branch, reviewed `head`, `regression_passed_for` that SHA and `public_approved: true` authorize opening or reusing a PR. The worker does not author fixes or tests. |
| Merge | Requires `merge_approved_for` the head SHA, a clean PR, strict required checks and admin enforcement. GitHub enforces the SHA precondition. |
| Release | All current targets require a stable GitHub release. Supply `tag` and `package`. Verify ancestry before recording the patched version. Multiple packages require review. |
| Disclosure | Requires a CVE, confirmed patched version and `publish: true`. Check publication before thanking the reporter with the merged PR link. |

The supervisor retains approval gates for advisory changes, public exposure and disclosure. These positive-path operations have synthetic test coverage only. Do not authorize them for test data.

## Live verification

On [issue #837](https://github.com/lirantal/daloradius/issues/837), ordinary intake returned `dispatch=skip` with reason `security-advisory-tracking`. No Issue to PR instance started. The first advisory instance stopped after the explanation because the runner could not map the stage ID to its display name. We cancelled that instance, published explicit stage/result mappings and [invoked the command again](https://github.com/lirantal/daloradius/issues/837#issuecomment-8046923230).

Instance `cmy22trsd30xq4eptlor8wob2` completed on version `cmy22thkc00fxn0amhd2ak1rt`.

1. [Authorize Advisory](https://app.overcut.ai/r/460134f0-5426-4092-b079-841fb43091dd) returned bound.
2. [Assess Advisory Scope](https://app.overcut.ai/r/a631160e-10e5-4f7c-9123-2c4847ab57d1) returned unclear.
3. [Check Advisory Evidence](https://app.overcut.ai/r/c77463e1-037f-48b5-be4c-640ba1af8dd5) returned disproved.
4. [Explain Unconfirmed Report](https://app.overcut.ai/r/f6af3239-8a96-4b6f-86a7-b6e257169f65) confirmed the existing explanation.
5. [Close Declined Advisory](https://app.overcut.ai/r/727502c2-3beb-4c33-aa7e-d379398478e7) returned closed.

Independent GitHub readback confirmed one explanation, closed state, no CVE, no publication and only the tracking label. The test issue was closed after verification. Temporary credential checks were removed. See also the [earlier isolated routing check](routing-836/README.md).
