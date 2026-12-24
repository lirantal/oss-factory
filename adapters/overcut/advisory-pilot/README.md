# Advisory Intake pilot · lirantal/daloradius

See the [native orchestration and 15 published workers](NATIVE.md) for current implementation and validation. This page documents the separate discovery experiments.

The OSS Maintainer Factory project has a project-scoped URL-only custom event named `github_advisory_reported_v1` (ID `cmy1yxup500egce6880rynyek`). Private reporting was enabled on repository 34941695. No hook was installed. The local integration returned HTTP 403 on hook listing. The separate Overcut issue PAT could list hooks. Setup needs repository Webhooks read and write.

| Object | State | Evidence |
| --- | --- | --- |
| Advisory Intake · Synthetic Test | Published and active, zero attached project secrets | [Committed export and version](synthetic.json), successful run `135b96cc-7f81-4a09-b041-f77cfa5ede2d` |
| Advisory Intake · Private Report | Inactive draft | `cmy1yzorg00fg13baban9lwo3` |
| Advisory Intake · Command Reader | Inactive draft, every 15 minutes when enabled | `cmy1yzp7p00esn0am22mlq5s4` |
| Advisory Intake | Published native supervisor with owner slash-command entry | `cmy1yzpnn00ekce68wqzy75fj` |

Run `python3 scripts/test_advisory_pilot.py` offline. To send a hosted synthetic event with the project API token in OVERCUT_API_TOKEN, run `python3 scripts/run_advisory_pilot.py`. Check the Synthetic Test run for two entries, two declined and two complete simulated routes, and zero writes. This consumes a workflow run. The synthetic worker uses simulated GitHub reads and outcomes. Disable the synthetic workflow before enabling actual intake. No advisory, comment, CVE, release or PR is created by the test.

## Command semantics and blockers

GitHub exposes advisory comments via REST but does not advertise a repository advisory comment webhook. The scheduled reader checks open triage and draft records. An exact standalone `/advisory-intake` from owner ID 316371, unedited and at or after the configured cutoff, selects an existing record. Before activation reset the cutoff, bind a repository-scoped GITHUB_ADVISORY_READ_TOKEN with Repository security advisories read access, and verify access with a private fixture. Neither draft has a credential. The reader returns case and comment identifiers. Persist claims before enabling scheduled execution to avoid repeated dispatch. Coalesce concurrent reports by repository ID and GHSA, and treat a new authorized comment ID as a new request after completion.

Overcut's live OrchestrationEntryEventType excludes custom_event and scheduled. OrchestrationEntryTriggerInput has no customEvent field. An empty entry list failed validation. No API mutation to start an instance with an arbitrary advisory resource was exposed. Do not route private data through issue or PR comments. The native supervisor uses an issue-bound entry in draft only. The diagnostic export stays separate from the published factory rebuild index.
