# Access and credentials

## Evaluate the actor and the target separately

| Request | Subject | Pass criteria |
| --- | --- | --- |
| New issue | Issue author from the GitHub event and issue | Human with write, maintain or admin on the target repo, **or** a prior merged PR in the same repo, **or** a prior merged PR in a searchable repo owned by the configured maintainer (`lirantal`). A mere prior issue, open PR, or org membership is insufficient. |
| `/issue-to-pr` or newly applied `intake-passed` | Person who commented or applied the label | Same three checks as a new issue. Contribution history is evaluated for the requester. |
| PR Ready and Merge commands and public labels | Person who commented or applied the label | Human with effective write, maintain or admin on the PR's target repo. Prior contributions do not grant authority to review, push, or merge on request. |
| Standalone `/scope` or `needs-scope` | Comment author or label actor | Human with effective write, maintain or admin on the target repository. Recheck the original unedited command or active label event against GitHub. |
| Internal handoff event | Verified GitHub event actor | Exact expected newly applied label, exact configured signer `lirantal`, GitHub source, human account identity. PR routes also exclude drafts. |
| Fork delivery | Runner Git credential and fork branch | Author's maintainer-edit grant, verified exact branch and commit, and authority for the actual runner identity to push. |
| Merge | Token identity and GitHub authorization | The script verifies the exact authorized and approved head. Use a repository-scoped credential subject to branch rules. Respect branch policy and GitHub rejection. |

Owners and org members qualify through effective write rights on that repository. GitHub may report maintain as write. A triage role and ability to add a request label alone do not qualify for a PR request. On issue intake, the inactive external-contributor rule remains recorded in the implementation. It would require an account at least 90 days old and at least one independently merged or approved PR in the past 12 months in a repository with at least 20 stars that the contributor does not own. GitHub API uncertainty fails closed. The historical merged-PR rules use a cutoff before the triggering request or issue opening.

The access gate applies to the orchestrated entries above. Standalone worker triggers such as `/review`, `/fix-review`, `/pr` and analysis labels have their own published trigger filters. They do not independently call the shared repository-role gate. Keep their platform and repository access controls in mind when porting or enabling them.

## Review a credential grant

For each privileged action, record the requesting actor, authorizing rule, executing identity, selected repositories, required permissions and actual grants. Check the intersection of project attachment and credential coverage for the event target. Never infer fork write access from upstream rights. Review automatic entries separately from manual requests.

A shared token carries its full grants wherever it is available. For example, a label writer using the merge PAT inherits contents write. Prefer dedicated grants when practical. If a workflow combines inference and scripts, verify the [runtime isolation boundary](SECURITY.md#prompt-injection-and-agent-isolation) before attaching the credential. Recheck all consumers on rotation. Use the [incident procedure](OPERATIONS.md#suspected-exposure-or-unauthorized-action) for suspected leaks.

## Credentials inventory

| Secret or integration | Purpose | Requirements |
| --- | --- | --- |
| `GITHUB_ISSUE_AUTOMATION_TOKEN` | Shared GitHub fine-grained PAT for Issue Intake, Assess Repository Scope, both PR authorizers, and final PR merge | Owner `lirantal` for the current handoff configuration. Only selected repositories. Issues, Pull requests and Contents **read/write**. Administration **read** for branch rules and protection, Commit statuses **read**. Current token recipe also includes Actions, Repository security advisories, Code scanning alerts, and Dependabot alerts **read**. Metadata read is included by GitHub. |
| GitHub App / runner integration | GitHub webhooks, repository and PR access, Git clone and branch push when allowed, reviews and comments | Install on enabled repos and grant required integration permissions. Registered workspaces and selected project repos are separate from PAT access. The runner does not automatically carry upstream credentials to arbitrary forks. |
| `SNYK_TOKEN` | Defensive Evo scan and remediation verification | Scoped credential for the scanner account, attached only to the two scan workflows. Pin and verify scanner inputs and revision. |
| `PAPERLENS_INTAKE_GITHUB_TOKEN` | Legacy vault entry | No workflow or agent attachment in the observed project. Exclude it from a new deployment. |

Attach the PAT explicitly by workflow name. Only scripts should use it. Scope combines credentialed scripts with a Custom agent. Do not attach credentials, shell, files, GitHub tools, skills or MCP servers to that role. Check effective runtime tools and secret isolation with a synthetic canary on rebuild. Overcut can supply internal coordination tools even with no explicit tools selected. Contents write became necessary when PR to Merge was added. Actions and security scopes were requested for read access; those scopes do not by themselves create a new automation. Current config queries the public GitHub Checks API without credentials if the fine-grained PAT is denied for a public repo. Private-repo Checks access needs a separately verified integration or the merge step blocks. The script runtime's label credential is distinct from the runner's Git credential and from the review bot identity.

## Rotation

Create the replacement and verify its selected owner, repositories and scopes. Replace the value in the existing Vault entry without changing the name. Verify intake and PR label writes, checks and policy reads, then verify merge on a maintainer-approved test PR when appropriate. Revoke the old credential only after the replacement succeeds. Record date, owner, scope, attachments, and validation result. Keep token text and copies out of this repository.

[GitHub fine-grained token reference](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) · [GitHub repository permission lookup](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user) · [Checks API](https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference)
