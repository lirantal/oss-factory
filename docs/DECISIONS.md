# Decision log

## 001 · Keep entry authorization deterministic

**Accepted.** A provider event is evidence of what happened; the actor's effective repository role decides access. Authorized requests create a distinct internal handoff with trusted signer provenance. Public labels are requests, since some repository roles can apply labels without code write rights. Issue intake retains the two merged-contribution rules; PR automation does not grant authority from contribution history. The external-history rule is recorded and disabled.

## 002 · Separate issue routing, PR readiness and consent to merge

**Accepted.** The issue orchestrator can plan, implement and create a PR. Ready can review and fix an existing PR. Merge is a separate explicit entry that reuses the same workers and adds a hard final verification step. Separate public commands and internal labels preserve these distinct consent boundaries. GitHub label history and workflow outputs provide an audit trail; work-in-progress labels are temporary.

## 003 · Bind every PR stage to the exact head

**Accepted.** Branch names are ambiguous across forks. Fetch the upstream pull-request ref, verify the head and source ref before pushing, and use the expected head SHA for the final merge request. The merge workflow independently checks approval, CI and branch policy. GitHub's merge response establishes success.

## 004 · Support contributor forks without substituting a PR

**Accepted.** A maintainer's approval to run and the runner's authority to push are separate. Use the verified contributor branch when GitHub allows it and the credential works. Otherwise post a patch or suggestions on the original PR. Do not force a push or create an unrelated PR to get around missing access. The new head needs review and checks.

## 005 · Share the GitHub label/merge PAT and record the scope

**Accepted for the current deployment.** The existing repository-selected Vault entry is shared across four deterministic workflows. The initial Issues-only credential failed an internal PR label write with GitHub HTTP 403. Pull requests write fixed the live handoff, and Contents write was added for actual merge. Public checks have an unauthenticated fallback because GitHub's fine-grained PAT registration does not expose a Checks scope. Keep the PAT, review bot, and Git transport identities separate when rebuilding the integration.

## 006 · Track configuration, directives and evidence as code

**Accepted.** Portable docs and the manifest live at the repository root. A snapshot of the published adapter preserves executable detail. The Explorer visualizes the configuration, and GitHub saved replies provide personal command shortcuts. These are projections and operator conveniences. They do not define trust or state transitions.

## Verified milestones

| Evidence | Finding |
| --- | --- |
| [Paperlens #110](https://github.com/lirantal/paperlens/pull/110) | Fork PR. The author enabled maintainer edits. An Overcut dry-run against the fork had credentials for the upstream only. Exact pull-ref checkout succeeded at `714ca2381965`. The earlier live authorization retry failed at the GitHub PR label write, before review or patch delivery. |
| [Paperlens #108 approval](https://github.com/lirantal/paperlens/pull/108#pullrequestreview-6393992916) | A live in-repo Ready request passed the token-based label handoff, reviewed head `617fea1c5b24`, found no actionable issues and finished with successful CI on that commit. This did not test the fix or patch branch. |
| [Paperlens #107 merge](https://github.com/lirantal/paperlens/commit/c4f086bac4826c8d1582be765e486c7074ea8262) | Live Merge request created and applied its labels, reviewed head `0cde456513c2` with zero findings, verified green CI, and created a two-parent merge into `main`. The commit body includes the PR description, link and reviewed SHA. |
| Mocked tests | Grant and denial, missing labels, stale approvals, CI pending or red, wrong check app, GitHub rejects merge, branch moves, and push/patch decision paths. These do not establish the live label-only, fix-and-rereview, or fork patch paths. |

## Known gaps to carry forward

- Merge authorization initially failed before GitHub write because the runner's jq reserves `label`. Both PR to Merge definitions now use `label_name` and #107 validated them. The published **GitHub Issue Intake** export still contains `jq --arg label` in a label payload. Treat the current-runner result as an open compatibility check. Correct and test it in a new version before relying on a fresh deployment.
- Scanner-created issue routing is not proven end to end. Its `issue_opened` event still goes through intake, where a non-human actor does not pass. Confirm the desired handling of automation-created findings before enabling autonomous remediation from scans.
- PR merge compares branch policy and current status directly. Earlier Ready completion used supervisor inference about required-looking jobs. Passing observed jobs is not proof that every branch-protection rule was identified by Ready.
- The merge verifier does not use a merge queue and cannot satisfy a required linear history with a merge commit. Use a repository compatible with the agreed merge policy or make a separate design decision.
- Capture duplicate delivery and retries on real runner events as part of onboarding. A durable internal label prevents repeat starts but makes a fresh retry an operator decision after an instance stops.
