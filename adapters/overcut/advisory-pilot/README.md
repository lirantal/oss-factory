# Retired Advisory Intake pilot

The Overcut discovery pilot tested direct report delivery and scheduled comment polling for `lirantal/daloradius`. Its custom event, synthetic workflow, and two unpublished reader drafts were removed. The pilot never installed a GitHub webhook.

The [native Advisory Intake guide](NATIVE.md) describes the current entry point. The owner runs the advisory command on a GitHub tracking issue.

Run `python3 scripts/test_advisory_pilot.py` for the offline rehearsal. It checks the report and owner-command paths with simulated GitHub responses, exercises both decline and completion routes, and verifies zero writes.
