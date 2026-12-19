# Maintainer runbook

## Command shortcuts

Create personal GitHub [saved replies](https://github.com/settings/replies) named **Factory · PR to Ready**, **Factory · PR to Merge** and, if useful, **Factory · Issue to PR**. Put only the literal command in each reply body.

| Saved reply body | Effect |
| --- | --- |
| `/scope` | Assess an issue or PR independently. The `needs-scope` label requests the same check. Neither starts implementation or review. |
| `/pr-to-ready` | Authorize review and fixes. Ready leaves merge under maintainer control. |
| `/pr-to-merge` | Authorize review, fixes, CI wait, and an actual merge commit into `main` when eligible. |
| `/issue-to-pr` | Authorize using issue intake rules, then scope, triage, implementation and verification as needed. |

In a comment box use `/saved-replies` or choose **Saved replies** from GitHub's slash menu. Search by saved reply title. Saved replies follow the GitHub account across repositories. Repository templates insert template text through the built-in `/template` picker. GitHub's documented PR and issue comment picker provides no repository mechanism for registering these commands as native autocomplete entries. Automation receives the comment after it is posted.

[GitHub slash commands](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/about-slash-commands) · [Creating saved replies](https://docs.github.com/en/get-started/writing-on-github/working-with-saved-replies/creating-a-saved-reply)

## Rebuild or migrate

1. Choose a staging repo and record the enabled GitHub repositories, branch protections, project membership, human access rules, service signer, review bot, secrets, rate limits, and runner capabilities. Confirm support for signed webhooks, Markdown comments and reviews, review-thread state, exact-head checkout, and atomic expected-SHA merge.
2. Install the GitHub integration and add the selected repositories for code and issues. Set up scoped secrets per [Access and credentials](ACCESS.md). Register the scanner and its pinned skill. Provision Linux with Git, Bash, curl, jq, Python 3 and GitHub CLI for scope, Python for the scanner, and the appropriate project build toolchains.
3. Create agent roles, then the workflows in [the manifest](../spec/factory.json). Configure model, tools, step inputs and outputs, timeouts, and vault attachments. Recreate context defaults and the orchestration-specific override. For Overcut use [the adapter instructions](../adapters/overcut/README.md).
4. Bring up reusable workers and the final merge verifier first. Connect orchestration handlers to their exact internal handoff labels. Turn on public triggers last. Check filter composition, duplicate delivery, ownership of label-generated events, and settings that may bypass normal branch protection before enabling repositories.
5. Run the validation matrix. Save the deployed version references and concrete run evidence in a follow-up change. A port should change adapter files for vendor-specific behavior and change the portable spec only where factory policy intentionally changes.

## Validation matrix

Run `python3 -I scripts/test_scope.py` to exercise both exported scripts with a mock GitHub client. On a live test, inspect `decide.output` for the revision, PR head, verdict, reason and evidence. Expect no downstream worker after a rejection or uncertain result. Before retrying a failed close, reconcile the label, comment marker and state in GitHub. Resolve or cancel the old instance before resetting its handoff and using the public entry again.

Run `python3 scripts/test_intake.py` to test both intake decisions and their exact label writes without contacting GitHub. A pass must write the internal orchestration label. A review result must omit it. In a staging repository, verify the real GitHub delivery and orchestration dispatch separately.

| Fixture | Expected evidence |
| --- | --- |
| Authorized issue author and a low-history outsider | Pass starts one scope check and only in-scope work reaches Triage. An outsider gets `intake-needs-review` and no orchestration. Verify approved history-only issue authors separately. |
| Manual issue command and `intake-passed` | Evaluate the requester and reject unqualified actors. A previously posted design can be reused. |
| Standalone `/scope` and `needs-scope` | Exercise both item types. Verify a recorded pass, no classification or closure on uncertainty or denied access, and one explanation plus closure on a clear conflict. |
| Four analysis request labels | Exactly one standalone job per matching event. Orchestrated execution owns the active routing label and clears it. |
| Authorized and denied PR command and label requests | The allowed human emits one trusted internal handoff. Denied and bot requests produce none. Retest for both Ready and Merge. |
| In-repo PR with no findings | Check exact SHA, posted approval, successful checks and completion. Ready leaves the PR open. |
| In-repo PR with findings | Review, scoped push to the verified feature branch, new SHA, re-review. |
| Fork with and without a writable head | Checkout the pull ref; prove push only with a usable credential. When unavailable, publish a patch/suggestions and await a new head. |
| CI pending, red, stale, or required context missing | No merge while any gate is unresolved. Retest transition back to green and rejection on a concurrent head change. |
| Authorized disposable PR into `main` | Verify a two-parent merge commit, reviewed SHA as a parent, and a body explaining the PR. Confirm actual GitHub merge result. |
| Marked scanner issue | Deduplicate by fingerprint. Verify current-head evidence, catch moved equivalent findings and regressions, and block on absent or stale scanner evidence. |

## Inspect and recover

Treat a reopen as a potential new intake event. Check whether Overcut already tracks the item before requesting standalone scope. If the result says `Missing target evidence`, compare the quoted text with the actual repository guidance. A paraphrase fails the script even if the verdict seems plausible. For `Invalid decision`, compare the returned case ID with the full snapshot revision and check the verdict enum. Keep the item open until a fresh assessment or maintainer review.

1. Find the exact triggering comment or label event, then the authorization run. A successful run should say `handoff-labeled`. Inspect the step output before attributing failure to the token.
2. Confirm the handoff label was newly applied by the signer. A repeated label add usually does not emit a new event. If no instance is active and an authorized retrigger is necessary, check the current instance and the label audit history before removing and reapplying the appropriate marker.
3. Confirm the orchestration selected the expected first workflow and checkout SHA. Follow each review, fix and merge step by run ID. Compare verification SHA with GitHub's current PR head before trusting a result.
4. GitHub `403` at label write suggests a credential scope or selected-repo issue. Verify GitHub's response and `X-Accepted-GitHub-Permissions` when logged. Distinguish this from eligibility checks, an absent fork credential, or a local script error.
5. On rollout trouble, disable intake triggers first. Let already authorized mutations finish only if appropriate. Roll back published versions and check for duplicate event subscriptions before resuming. Rotate secrets if exposed and update the records without including values.

Use the [public Workflow Explorer](https://lirantal.github.io/oss-factory/) to inspect routes. A spec change merged to `main` rebuilds and deploys the Explorer through GitHub Pages. If a policy changes how a guided route should be explained, update its [visual template](../explorer/README.md) in the same change.

## Configuration sync

Follow the [published export sync procedure](../adapters/overcut/README.md#sync-a-published-change) after changing live configuration. The daily device check catches changes made directly in Overcut. Review the sync PR for policy and documentation changes before merging.
