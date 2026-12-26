# Access and credentials

## Evaluate the actor and the target separately

| Request | Subject | Pass criteria |
| --- | --- | --- |
| Issue marked `security-advisory-tracking` | Advisory tracking exclusion | Issue to PR intake skips the request. Standalone issue intake denies dispatch. Both leave labels and assignees untouched. |
| Reopened issue | No automatic grant | Leave labels untouched. Require a fresh explicit request after the latest reopen. |
| New issue | Issue author matching the event actor, with matching issue URL and creation time | Effective write, maintain or admin on the event repository. |
| `/issue-to-pr` or newly applied `intake-passed` | Person who commented or applied the label | Same writer policy as a new issue. |
| Standalone command or analysis label | Verified comment author or label actor | Effective write, maintain or admin on the event repository. |
| Automatic review | Opening PR author | Same writer policy, open non-draft PR. |
| Automatic merged-code scan | GitHub merge event | Paperlens only. Verify merged state, main base, merger and merge commit against GitHub. |
| PR Ready and Merge commands and public labels | Person who commented or applied the label | Human with effective write, maintain or admin on the PR's target repo. Prior contributions do not grant authority to review, push, or merge on request. |
| Standalone `/scope` or `needs-scope` | Comment author or label actor | Human with effective write, maintain or admin on the target repository. Recheck the original unedited command or active label event against GitHub. |
| Internal handoff event | Verified GitHub event actor | Exact expected newly applied label, exact configured signer `lirantal`, GitHub source, human account identity. PR routes also exclude drafts. |
| Fork delivery | Runner Git credential and fork branch | Author's maintainer-edit grant, verified exact branch and commit, and authority for the actual runner identity to push. |
| Merge | Token identity and GitHub authorization | The script verifies the exact authorized and approved head. Use a repository-scoped credential subject to branch rules. Respect branch policy and GitHub rejection. |

Owners and org members qualify through effective write rights on that repository. GitHub may report maintain as write. A triage role and ability to add a request label alone do not qualify for a PR request. On issue intake, the inactive external-contributor rule remains recorded in the implementation. It would require an account at least 90 days old and at least one independently merged or approved PR in the past 12 months in a repository with at least 20 stars that the contributor does not own. GitHub API uncertainty fails closed. The historical merged-PR rules use a cutoff before the triggering request or issue opening.

The default policy is `repository-writer`. The implementation retains `trusted-contributor` for future use. No route enables it. Prior contributions alone cannot qualify a requester. The `trusted-event` exception applies only to the automatic merged-code scan. A manual scan requires a writer. A GitHub User event excludes ordinary Bot events but cannot prove human presence. Check effective permission and request provenance independently.

## Provision GitHub tokens

Use the [GitHub PAT requirements](../spec/github-tokens.json) and their [JSON Schema](../spec/github-tokens.schema.json) when creating, replacing or reviewing credentials. Rebuild the checklist after changing repository opt-in or workflow bindings.

```sh
python3 scripts/validate.py
python3 scripts/compile_github_tokens.py
python3 scripts/compile_github_tokens.py --verify
```

Open `fac-out/github-tokens/summary.md` locally. The companion `requirements.json` contains the resolved profiles. These commands work offline. Verification checks local inputs and generated files. Only a separate check under the runtime identity can establish effective access.

1. For each fine-grained PAT, open its [prefilled GitHub form](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens#pre-filling-fine-grained-personal-access-token-details-using-url-parameters). Verify the resource owner, display name, expiration and each permission. GitHub displays `write` as **Read and write**.
2. Manually choose **Only select repositories**. Select exactly the names in the checklist for each fine-grained PAT. The form cannot preselect individual repositories. Repository opt-in comes from [environment.json](../spec/environment.json). Workspace membership alone grants no access through this plan.
3. For isolated fork delivery, use a separate maintainer classic PAT with only [`public_repo`](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps). This broad scope can cover external contributor forks. It cannot be limited to the selected upstream repositories. Set an expiry and keep the token confined to Deliver Fork Fix.
4. Store each value directly in the secret manager using the listed key. Check the workflow attachments against the checklist. Keep values out of Git, terminals, generated reports and chats. Follow [rotation](#rotation) for replacements.

The [factory inventory](../spec/factory.json) also lists Actions write and advisory, security event and vulnerability alert reads on the shared issue credential. Those entries describe the broader recorded profile. They are neither a live grant audit nor required for new tokens. The creation forms omit those extras. Only Verify CI needs Actions write. Review existing grants separately before removing any.

## Review a credential grant

For each privileged action, record the requesting actor, authorizing rule, executing identity, selected repositories, required permissions and actual grants. Check the intersection of project attachment and credential coverage for the event target. Never infer fork write access from upstream rights. Review automatic entries separately from manual requests.

A shared token carries its full grants wherever it is available. For example, a label writer using the merge PAT inherits contents write. Prefer dedicated grants when practical. If a workflow combines inference and scripts, verify the [runtime isolation boundary](SECURITY.md#prompt-injection-and-agent-isolation) before attaching the credential. Recheck all consumers on rotation. Use the [incident procedure](OPERATIONS.md#suspected-exposure-or-unauthorized-action) for suspected leaks.

## Credentials inventory

| Secret or integration | Purpose | Requirements |
| --- | --- | --- |
| `GITHUB_ISSUE_AUTOMATION_TOKEN` | Shared GitHub fine-grained PAT for Authorize Intake, Assess Repository Scope, both PR authorizers, Verify CI for earlier-fix receipts, the advisory workers and final PR merge | Owner `lirantal` for the current handoff configuration. Only selected repositories. Issues, Pull requests, Contents and Repository security advisories **read/write**. The issue PAT covers the union of ordinary targets and advisory targets. Keep the CI token separate. Metadata **read** for branch rules, Administration **read** for classic branch protection and Commit statuses **read**. Verify CI uses its own credential. Confirm the actual grants when onboarding or rotating a token. This row lists requirements only. |
| GitHub App / runner integration | GitHub webhooks, repository and PR access, Git clone and branch push when allowed, reviews and comments | Install on enabled repos and grant required integration permissions. Registered workspaces and selected project repos are separate from PAT access. The runner does not automatically carry upstream credentials to arbitrary forks. |
| `GITHUB_FORK_PUSH_TOKEN` | Deliver Fork Fix only | Classic public_repo PAT for the maintainer. Can write across accessible public repositories. Restrict use to the verified fork branch. |
| `GITHUB_INTAKE_SECURITY_READ_TOKEN` | Read and recheck evidence in the script-only intake workflows | Fine-grained PAT for the union of opted-in repositories and advisory intake targets. Issues, Pull requests, Repository security advisories and Metadata **read only**. Keep global availability disabled. Attach only to Collect Intake Security Evidence and Validate Intake Security Assessment. Assess Intake Security is a separate workflow with no secret attachments. |
| `GITHUB_CI_AUTOMATION_TOKEN` | Verify CI only | Selected repositories, Actions **read/write** for approval and polling, Pull requests **read** for PR identity and changed files, Metadata **read**. |
| `OVERCUT_ISSUE_PROGRESS_READ_TOKEN` | Preferred credential for Check Issue to PR Progress | Project-scoped read-only identity for instance listing and inspection, run metadata and run-step receipts. Keep global availability disabled and attach only to the script-only checkpoint worker. |
| `OVERCUT_FORK_DELIVERY_TOKEN` | Verify CI, Deliver Fork Fix, Check Issue to PR Progress and the final merge verifier | Existing Owner token. The factory uses it for checkpoint reads as a maintainer-approved exception. Scripts allowlist their read operations, but a workflow editor with access to this token could exercise its Owner grants. Keep global and agent access disabled. |
| `SNYK_TOKEN` | Defensive Evo scan and remediation verification | Scoped credential for the scanner account, attached only to the two scan workflows. Pin and verify scanner inputs and revision. |
| `PAPERLENS_INTAKE_GITHUB_TOKEN` | Retired | Removed from the vault on 2026-12-19 after verifying zero workflow and agent assignments. Do not recreate it. |

Attach the PAT explicitly by workflow name. Only scripts should use it. Scope combines credentialed scripts with a Custom agent. Do not attach credentials, shell, files, GitHub tools, skills or MCP servers to that role. Check effective runtime tools and secret isolation with a synthetic canary on rebuild. Overcut can supply internal coordination tools even with no explicit tools selected. GitHub requires Contents write to [merge a pull request](https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request). Current config queries the public GitHub Checks API without credentials if the fine-grained PAT is denied for a public repo. Private-repo Checks access needs a separately verified integration or the merge step blocks. The script runtime's label credential is distinct from the runner's Git credential and from the review bot identity.

Both PR commands can reach Verify CI and Deliver Fork Fix. The command determines which authorization label must still be present. Merge also requires the repository default branch. Verify CI alone can approve eligible pull request runs. Neither fixer receives the approval credential or the isolated fork credentials. The CI fixer reads public failed-job evidence and uses the normal runner for delivery. Final merge authority remains with Verify and Merge PR to Main.

## Diagnose a blocked merge without rerunning the PR

Check the repository selection and the repository permissions on the fine-grained token used by the final verifier. A successful [branch rules lookup](https://docs.github.com/en/rest/repos/rules#get-rules-for-a-branch) requires only Metadata read. The separate [branch protection lookup](https://docs.github.com/en/rest/branches/branch-protection#get-branch-protection) requires Administration read, even to establish that a branch is unprotected. Administration write is unnecessary for this check.

For the target branch, compare both reads under the verifier identity. HTTP 200 supplies protection settings. The verifier accepts HTTP 404 only with GitHub's explicit “Branch not protected” message. HTTP 403 leaves protection unknown. Check the token's Administration grant first. If present, compare the credential binding and inspect GitHub's [permission and rate-limit diagnostics](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api). An administrator's successful read confirms the branch configuration but cannot establish the verifier's access. Keep credentials and raw response headers out of logs.

## Rotation

Create the replacement and verify its selected owner, repositories and scopes. Replace the value in the existing Vault entry without changing the name. Verify intake and PR label writes, checks and policy reads, then verify merge on a maintainer-approved test PR when appropriate. Revoke the old credential only after the replacement succeeds. Record date, owner, scope, attachments, and validation result. Keep token text and copies out of this repository.

[GitHub fine-grained token reference](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) · [GitHub repository permission lookup](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user) · [Checks API](https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference)
