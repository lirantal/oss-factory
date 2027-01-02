# Advisory Intake · published native orchestration

The [supervisor](../orchestrations/advisory-intake.json) routes between 15 script workers and Design and Implement Advisory Fix. The [index](../index.json) pins published IDs and versions. The [compiler](../native_advisory.py) uses the [target and gate configuration](../../../spec/advisory-native.json), [transition table](../../../spec/advisory-intake.json) and [worker code](../native_worker.py). The separate discovery experiments do not drive this supervisor.

On 2 January 2027, the advisory collector and validator moved to v2. Bind moved to v16, Verification to v18, and the other 13 guarded workers to v15. The release compares tracker fields and bounded discussion directly to detect edits even when GitHub's issue timestamp stays the same. The committed scripts matched the tested drafts, and Advisory Intake and its wake timer were restored after readback. The tracker cases were replayed offline against the committed scripts.

## How to invoke it

Create an **open tracking issue with the label already attached**. A suitable title is `Security Advisory: GHSA-xxxx-xxxx-xxxx`. The owner then posts exactly `/advisory-intake GHSA-xxxx-xxxx-xxxx` in an unedited issue comment. Use one issue per advisory. GHSA identifiers and progress comments are public. Keep descriptions, private discussions and evidence off the tracking issue.

Each worker checks the selected repository, numeric repository and owner IDs, base branch, open labeled issue, original command author and unmodified comment against GitHub. It reads the advisory from that repository. The issue PAT is bound to script workers. Entry uses the owner command. Deferred stages use a scheduled readiness check and GitHub label events. Scope is limited to the eight reviewed selections. A changed repository name or default branch requires updating the binding and republishing. Never grant the general PR merge policy to an advisory target by inference.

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

GitHub draft reports with an accepted submission need no separate confirmation. For triage, the owner can record a private advisory comment such as `/advisory-evidence {"command":71,"verification":"confirmed"}` using the actual command comment ID. Use `disproved` for a negative finding. An unresolved disposition stops after remediation preparation. Optional metadata, scope citations, release tag and package overrides stay private. A retry with a new command needs fresh command-specific evidence unless GitHub already records acceptance.

Keep the issue body empty. When there is no linked PR, Check Advisory Evidence sends a case-bound task, full Markdown and available screenshots through private orchestration assets. A dedicated read-only designer checks validated evidence and receives local screenshot transcription. The implementation step receives the defensive plan after raw evidence cleanup. The report and screenshots stay off the public issue. See the [current evidence handoff](../ADVISORY_EVIDENCE.md). The observations below record earlier platform and workflow checks.

After READY, the evidence worker rechecks GitHub. It requires a unique ready prbuilder/advisory-<issue> PR with the full tracking URL, matching repository and base, code and test additions. The worker posts the exact PR URL privately even if a design is already present. Where no private design exists it records a short summary based on the PR title and head SHA. The detailed plan stays in the private design step. File checks do not establish test quality. A report without a confirmed disposition ends as remediation-prepared. A confirmed report can continue to metadata and disclosure. A disproved report takes the negative path before design.

An automatic confirmation requires a private task marker tied to the command, issue and base SHA, the same-repository prbuilder/advisory-<issue> branch, an open PR by the owner or Overcut bot, and a before/after unit test statement naming the exact PR head. This is a trusted author assertion in the PR body. It does not independently establish exploitability. Missing evidence leaves the disposition pending. Existing private findings and accepted submissions remain supported.

The merge worker reads current commit statuses and check runs for the pinned SHA. It requires clean GitHub mergeability, successful statuses and successful, skipped or neutral checks. An empty result is allowed. Unreadable or truncated results cannot authorize merging. Failed or pending checks keep the case queued for a green rerun. The worker does not configure or bypass repository protections.

After verifying the merged fix and any required release and patched version, the publication worker posts the PR-linked thanks inside the advisory before publishing. The thank worker reuses the confirmed acknowledgment before closing the tracker. If a published advisory rejects a new comment with HTTP 422, the worker rechecks the description for edits, appends the acknowledgment with the verified public PR URL and reads back the result before closing. Other failures leave the issue open. No acknowledgment is posted on the public issue.

The current instance completes as pending on a wait. The scheduled [readiness workflow](../workflows/advisory-wake.json) checks open tracked issues with advisory-wait-ci, advisory-wait-release or advisory-wait-cve every 15 minutes. Only CI and release waits create labels. The publication label also routes recovery for already published reports. The timer checks those reports against the merged fix and applicable patched version. A submitted CVE request is sufficient for publication and the reporter gets the thank-you comment without waiting for GitHub to assign a CVE. The timer verifies the original command and pinned PR before removing the applicable label. The owner label removal event starts a new native instance at merge, release or publication. If GitHub already shows publication, the timer verifies the exact merged correction and original command receipts before removing the stale wait label. Authorization routes any such resume to publication readback, then thanks the reporter with the PR URL and confirms closure of the tracking issue. It never republishes. The timer also scans open trackers without wait labels. After 10 minutes of inactivity following publication, it adds and removes the legacy publication label to recover a missed event through the same native entry. An existing matching thank-you is reused if closure failed. Multiple wait labels or three publication label removals since publication require private review. Comment and closure failures report the operation and HTTP status without returning GitHub response data. Never manually remove a wait label to force progress. The default release lookup uses the latest stable release and verifies ancestry. Supply a tag override if a different release first shipped the fix. Confirm ambiguous writes privately before retrying. The positive path has fixture coverage only.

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

A correctly formatted request can still hold with `insufficient-context` if the published intake assessor sees only tracker discussion for a case with no correction PR. The [private intake candidate](../ADVISORY_EVIDENCE.md#private-intake-security-candidate) uses the private report for that assessment. Keep the tracker body blank.

A bare `/advisory-intake` can start the supervisor. The collector returns `review` with `unverified-request` and stops before assessment, even when the tracking issue title contains the ID. The workflow can display a successful execution or a completed heading while the intake is held. Check the collector receipt for the intake result.

If the prior instance is still held, end it before retrying. The repository owner can then post a new, unedited `/advisory-intake GHSA-xxxx-xxxx-xxxx` comment with the actual ID. Check that collection returns `ready`, assessment follows, and validation returns `clear` before advisory authorization. Review any further hold privately.

To preview clearer hold explanations, run `python3 scripts/compile_intake_security.py --advisory-status --output fac-out/advisory-status`. The preview changes the supervisor explanation and still requires a fresh authorized request after a hold. Verify the status text on a synthetic request before publishing. The platform may still supply its own completion heading.

A successful script run can return a hold. No verification job is queued. The advisory supervisor requests completion with a blocked outcome on missing prerequisites. Existing waiting instances are unchanged. In the live #838 check, ordinary authorization skipped dispatch and one advisory instance stopped at verification. The blank-body regression test checks both that hold and the subsequent design check without making writes. The new completion behavior still needs a live run.

## Dedicated remediation rehearsal

Overcut run `cmy25tj2u000f01js1ko88ucz` passed nine script-worker tests with synthetic GitHub responses and no attached secrets. The temporary draft was removed. The blank tracker test exercises task creation without a patch, a simulated ready PR, idempotent private summary and refusal of acceptance without a disposition. The agent brief transfer, code changes and publication of a real PR by this workflow remain unverified.

## Continuation rehearsal

Overcut run `cmy2ps6ni000001k495iuf1ah` passed eleven isolated script tests using simulated GitHub responses. The positive fixture covered regression confirmation, failed then green checks, a later containing release, delayed CVE assignment, publication and thanks, with one merge and one CVE request. The live scheduled workflow completed an empty scan with zero errors. Actual removal-event delivery and the positive path on a real report remain unverified.

## Historical supervisor brief failure

The #840 retry reached a terminal blocked outcome. In instance `cmy2rhuk349to4epturvqw0di`, [evidence](https://app.overcut.ai/r/9bcd8e16-6e4c-43d3-b2fa-4552be58330b) retained the private task in step result data. The [design step](https://app.overcut.ai/r/c871a74b-15e1-42d1-857d-587a69cc6a9a) received a null brief and could not read the upstream data. A successful evidence receipt and a completed instance do not demonstrate delivery. Never retry solely to recover this condition.

The replacement uses the orchestration asset directory. The receiver rejects mismatched case IDs and absent or malformed files. The design agent checks the recorded revision against its checkout. The PAT remains isolated in the evidence workflow. Never use public comments or shared project parameters to deliver the task.

## Private transport test

Two isolated synthetic runs on the closed routing fixture used temporary workflows without credentials. For the second pair, [sender](https://app.overcut.ai/r/5705760e-52b5-4d42-b1fb-865c5c7c79d0) and [reader](https://app.overcut.ai/r/faa58ab7-ba01-4133-a8e4-54f6d909d998), the production validator accepted the fixture. The agent returned the expected case fields and a new random nonce matching the sender's digest. The temporary label, workflows and orchestration were removed. Local tests separately cover swapped command, issue, advisory and repository, invalid paths, missing asset, extra fields and overwrite refusal.

## Live asset and release evidence

The [owner command](https://github.com/lirantal/daloradius/issues/840#issuecomment-8061976809) started instance `cmy2rx5u94b7u4eptbbwhztzi`. The [receiver](https://app.overcut.ai/r/7305f28b-2c1e-440e-935e-f29ecfea0a14) validated the asset, read it and opened [PR #841](https://github.com/lirantal/daloradius/pull/841). The report moved to draft and the CVE request was recorded. The merge succeeded but the worker held on readback because the 2026-03-10 pull response omitted merge_commit_sha. The worker now resolves one distinct merged event commit and rejects ambiguous events. A separate restricted invocation checked the exact head and merge and queued release waiting on the original tracker. Release 2.4 did not contain the fix. This run does not verify release-event delivery, publication or thanks.

## Release readiness preflight

The scheduled reader and resumed bind must use the release readback path to resolve the actual merge commit from issue events. The public-fix path intentionally returns before that lookup. Overcut rehearsal `cmy2sfo85000401hydi6fgu42` used case #840 with a simulated latest release 2.5 at master and intercepted every write. The worker resolved the merge, selected resume-release, simulated fixed-version update and queued the CVE wait. A simulated CVE then selected resume-publish and publication. Real label delivery and GitHub write acceptance remain unverified.

### Maintainer assignment

Authorization adds the Task Assigner maintainer to the tracking issue after binding
the command and advisory. Verification adds the same maintainer to the unique
validated remediation PR, including bot-created PRs. The original trigger still
identifies the issue, so verification uses the checked PR number instead.
Both operations preserve existing assignees. The worker receipt reports
`assignment` as `added`, `present` or `unconfirmed`. A missing assignment
does not delay remediation. Scheduled resumes skip assignment.
