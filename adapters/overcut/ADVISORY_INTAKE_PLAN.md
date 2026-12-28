# Advisory Intake · direct delivery experiment

[Native Advisory Intake](advisory-pilot/NATIVE.md) now owns the lifecycle. This page covers only the independent earlier delivery pilot.

**[Hosted synthetic pilot](advisory-pilot/README.md) with shadow production routing.** GitHub sends a private disclosure directly to an Overcut Custom Event. There is no receiver service. The local plan is an offline representation, not an importable published definition. The pilot targets lirantal/daloradius. No GitHub hook is active.

## Rehearse

Run `python3 scripts/plan_advisory.py demo/sample 7` from the project root to inspect the proposed filter and resource fields. In the rebuilt Explorer, expand **Walkthroughs** in the sidebar and select **Advisory Intake** to walk the [transition table](../../spec/advisory-intake.json). The preview takes synthetic outcomes. Run `python3 scripts/test_advisory.py` for executable examples with negative cases.

## Configure a dedicated event

Use one restricted project and one dedicated event URL per opted-in repository. The [GitHub definition](https://github.com/github/rest-api-description/blob/main/descriptions-next/api.github.com/api.github.com.json) calls private submission repository-advisory-reported. Subscribe to repository_advisory and filter payload.action to reported plus the exact repository ID and full name. Ignore ping and published. A repository hook sends all actions to the endpoint before filtering.

[Overcut Custom Events](https://docs.overcut.ai/docs/integrations/custom-events) document bearer, static header and URL-only authentication. GitHub cannot set those static credentials. Direct URL-only delivery exposes the entire confidential body to Overcut and the URL to hook administrators. It provides no verified GitHub signature. Overcut recommends URL-only for low-risk use. Keep the hook inactive until private retention, access, audit logs, redelivery and origin verification have been qualified. Never place the URL in Git, CLI arguments, examples or logs. Rotate it on suspected exposure.

After [base onboarding](../../docs/OPERATIONS.md#onboard-a-public-repository), check owner enablement of private vulnerability reporting and Webhooks read/write permissions. Supply FAC_ADVISORY_URL from the maintainer's secret store. Use a trusted shell with GitHub CLI tracing off.

- `./scripts/onboard-repository.sh OWNER/REPO --advisories` previews the hook.
- Append `--apply` to perform normal onboarding writes and create a missing **inactive** JSON hook. Existing hooks are never edited. Conflicting configurations fail. Pending setup exits 2. An active matching configuration exits 0 and proves configuration only.
- To suspend intake disable the dedicated hook and event. Keep native GitHub notifications enabled. Check failed deliveries and redeliver manually after recovery.

## Runtime contract still to qualify

1. Use a fixed repository binding and a read-only advisory credential to fetch the GHSA independently. Verify current repository identity, unaccepted private submission and triage state. Claim the repository ID and GHSA once in durable storage within the runner. Store delivery and sender provenance separately when available. A lock cannot replace a durable claim. The local rehearsal uses a set only.
2. Assess the repository's domain using default-branch SECURITY.md and THREAT_MODEL.md. Treat all text as data. The local scope helper checks quoted evidence, not the meaning of a policy. Continue on missing or insufficient material. Require trusted verification results. Inconclusive evidence waits. Explicit exclusion or disproof goes through a private comment before closure.
3. Compare approved CVSS vector, CWE IDs and the complete affected package and version list with GitHub. Preserve unaffected entries. Accept into draft, confirm state by readback, then request a CVE unless assigned or already requested. Test triage-to-draft and CVE issuance in the target account before relying on them.
4. A public fix and regression tests can disclose the problem before release. Keep private report text and identifiers out of public artifacts. Hand off to existing PR review and protected merge controls. Recheck the exact head and required checks. For release-bearing targets require evidence that the released package contains the merge before setting patched versions. Otherwise skip release tracking.
5. Publish only after prerequisites hold. Thank the reporter with the verified merged PR link. Reconcile each write against GitHub before retrying. A failed thank-you must never repeat publication.

The [adapter](custom_events.py) renders proposed GitHub requests only. Live execution still needs restricted credential bindings, trusted stage receipts, durable claims, PR and release integration, and a verified Overcut orchestration binding. Use a synthetic private report and a redelivery before live rollout. Do not publish a synthetic advisory or request a real CVE during testing.
