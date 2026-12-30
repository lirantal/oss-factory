# Security architecture and threat model

Use this guide when adding a workflow, reviewing a credential grant or deciding whether another runner can safely operate the factory. The [access inventory](ACCESS.md) records actual grants. The [adapter](../adapters/overcut/README.md#verify-assessor-isolation) records platform observations. Treat the controls below as design and review criteria. Record gaps explicitly.

**Agents provide judgment. Deterministic components enforce authority and execute privileged operations.** Ask what a workflow could do if an attacker controlled every word of the model response. Limit that damage before tuning the prompt.

## Threat model and trust boundaries

Protect repository contents, branches, issue and PR state, private findings, credentials and the integrity of approvals. Assume a contributor can control proposal text and code, a legitimate requester can paste hostile material, and an agent can be wrong or manipulated. A compromised runner or administrator can defeat controls inside its own trust boundary. Restrict deployment access and review changes to prompts, tools, scripts and secret attachments together.

| Boundary | Example failure | Required control |
| --- | --- | --- |
| GitHub to event adapter | Forged, replayed or misrouted event | Verify provider authenticity, event action, delivery identity, target and sender. Deduplicate before dispatch. |
| Requester to authorizer | A contributor applies a label and borrows the bot's privileges | Resolve the actual requester and effective rights on the target repository under the [entry policy](ACCESS.md). |
| Proposal to model | A diff, comment or CI message directs the agent to disclose a secret or approve a change | Limit input, tools and data access. Treat instructions in supplied evidence as untrusted. |
| Runner to credential store | A build hook or tool inherits a token | Keep untrusted execution outside credentialed jobs. Grant only the capabilities needed for each operation. |
| Model to script | A valid-looking answer names another PR or includes executable text | Resolve destinations from trusted context. Validate typed fields and use fixed operations. |
| Workflow to supervisor | A completed run reported uncertainty, or an old result belongs to another attempt | Inspect the final validated decision and its provenance before routing. Recheck authority at the write boundary. |
| Automation to GitHub | A branch moves between review and write | Re-read authoritative state, use expected-SHA preconditions where available and verify the outcome. |

### Authentication, authorization and execution

Trace three identities separately. The provider authenticates the event. The requester supplies authority for a particular action under factory policy. The credential holder performs the action. A successful authenticated API call proves only that the credential could perform it.

Contribution history grants neither intake nor merge authority. A Ready request covers review and fixes. Merge requires its own authorized request and final checks. An internal label records a handoff by a trusted signer. Anyone able to act as that signer could produce the same event. Protect that identity and retain the original request evidence.

### Prompt injection and agent isolation

Issue bodies, comments, filenames, source code, branch names, workflow logs, scan reports and earlier model outputs can all carry indirect instructions. Read repository purpose from the target's trusted default branch. Treat even that text as evidence about the project, never as permission to execute commands or change tools. A proposed change to scope policy cannot authorize itself.

For a classifier, pass only bounded, necessary evidence. Remove external tools, shell, filesystem access, credentials and unnecessary network access. Inspect built-in tools, inherited integrations, memory, scratch space and prior sessions. An empty role configuration or a prompt saying “ignore secrets” cannot demonstrate isolation. For a worker that needs checkout or build access, isolate its workspace and keep arbitrary repository code away from privileged credentials.

Vault storage protects a value before use. Once injected, environment variables, subprocesses, Git helpers, logs and artifacts can expose it. Keep secrets out of prompts, tool results, shared context, outputs and diagnostics. Use separate, narrowly scoped credentials where possible. Validate the effective boundary with the [isolation test](OPERATIONS.md#security-acceptance-tests).

## Handoff contract

The receiver must be able to answer each question from trusted runtime metadata and authoritative state. Carry references where possible. Copying an identifier into model JSON does not authenticate the producer.

| Question | Evidence to bind and check |
| --- | --- |
| Who requested what? | Provider, delivery or event ID, original comment or label event, actor, authorized action and applicable policy |
| Which target? | Repository identity, item kind and number, current open lifecycle, source and target refs for PRs |
| Which revision? | Issue title and body snapshot, PR head and base SHAs where applicable, policy snapshot and evidence completeness |
| Which execution? | Expected workflow and version, instance, run, attempt and producing step as applicable, linked to this request |
| What was decided? | Schema, allowed verdict, reason, evidence, explicit proceed or stop result and confirmed write outcome |
| Is it still valid? | Current authorization and state, validity window, superseding changes, prior consumption and retry history |

### Choose a transport

- **Within one workflow**, prefer a direct reference to a named step output in the same execution. Pass typed data through a serializer or bound arguments. Never interpolate event text into executable source or evaluate a model-generated command.
- **For citations from an agent**, have the collector assign IDs to bounded passages and keep the authoritative text at the verifier. Accept only references that resolve in the current snapshot. Distinguish a missing field, unknown reference, stale snapshot and unsuccessful policy judgment so each can be diagnosed at the producer that owns it.
- **Across workflows**, require a trusted binding from the calling instance to the exact producing run and attempt. For an API lookup, use a narrowly scoped reader, verify the producer and completed final step, and reject missing or multiple matches. Selecting the newest run for an item can mix concurrent requests.
- **Across orchestrations**, start from a purpose-specific authorized event. Verify the newly applied label and its actor against provider history. Check for removal, reapplication, edits, closure and reopening. A visible label, copied comment marker or agent summary alone cannot authorize a transition.
- **On retry**, key side effects by request, target, revision and operation. Serialize competing attempts or claim the operation atomically where supported. Reconcile actual labels, comments and state after partial failure. If provenance, currency or prior completion is unclear, stop and request review.

### What the current handoffs establish

| Path | Evidence available | Remaining limit |
| --- | --- | --- |
| Authorization to orchestration | Purpose-specific label event, target and configured signer | The event alone cannot prove which workflow applied the label. Preserve the authorization run for audit. |
| Collector to scope verifier | Direct step outputs, request identity, full revision and policy digest | The agent can copy an ID while returning a wrong judgment. The receiver must check the current item independently. |
| Verification or RCA to Issue Resolution Reporter | Same-run decision checks target, event, issue revision, HEAD and complete high-confidence outcome. RCA also checks the bot analysis and confidence label. A final read checks the issue and linked comment. | The reporter uses native issue tools. Checks do not constrain the integration at the provider or guarantee that a model follows instructions. The last read and write are not atomic. Inspect any uncertain result before retrying. |
| Standalone intake to worker | Fixed first workflow, verified request and revision, one final worker without the intake PAT. Standalone Code Review also allows credentialed scope checks that independently revalidate the original PR request before closure | The supervisor interprets the decision. A worker cannot independently prove the preceding result or atomically prevent replay. See [issue 4](https://github.com/lirantal/oss-factory/issues/4). |
| Scope to supervisor | Signed delivery entries start at scope. Standalone review reaches scope through intake. Both require a final structured decision | A supervisor can misinterpret a result. A standalone worker may also run on an independent event. |
| Review to merge | Current authorization, trusted approval on the exact head, blockers, CI, branch policy and expected-SHA merge | A passed check on a previous commit cannot be carried forward to a new head. |

### Issue to PR history access

The checkpoint worker needs four provider reads: list instances for the bound issue, inspect an instance, read workflow-run metadata, and read a run-step receipt. The preferred credential belongs to a project-scoped read-only identity. This factory reuses the existing Overcut fork-delivery Owner token for the checkpoint worker as a maintainer-approved exception. The script restricts its calls to the fixed project and the expected workflow, step, and issue identities. The token retains its broader grants, so editors who can change and run the checkpoint script are within the trust boundary. Attach it only to the isolated script, with global access disabled. The bounded triage worker and its assessor receive no history credential. See the [Overcut deployment guide](../adapters/overcut/ISSUE_PROGRESS.md).

### Ownership after authorization

A current writer check can become stale while a worker is queued. Before a privileged action, verify the original request, current role, revision and producing attempt. Separate the stable provider request identity from delivery IDs and retry attempts. A different delivery must not make a consumed request reusable. A new request on an owned item needs a separate decision after the owner finishes.

The [handoff tests](../scripts/test_handoff.py) exercise the exported intake code against simulated provider data and model an exclusive claim in a temporary database. The producer identity and claim mechanism are test assumptions. Live standalone workers still rely on supervisor routing. No runtime claim store or independent worker recheck has been deployed.

## Worked example — repository scope

The [scope implementation and published exports](https://github.com/lirantal/oss-factory/pull/2) illustrate how to keep judgment and write access separate inside one workflow. The diagram shows intended data and authority flows. Verify actual runtime access on each deployment.

```mermaid
flowchart TD
    A["Issue or PR event"] --> B["Verify requester or trusted handoff"]
    B -->|Authorized| C["Snapshot target policy and proposal"]
    B -->|Denied| X["Stop"]
    C -->|Bounded evidence| D["Isolated assessor"]
    D -->|Untrusted structured result| E["Validate evidence, revision and authority"]
    C -->|Trusted snapshot reference| E
    E -->|Verified in scope| F["Record reason and allow next route"]
    E -->|Clear conflict| G["Label, explain and confirm closure"]
    E -->|Uncertain, stale or invalid| H["Stop for maintainer review"]
    G -->|Partial failure| H
    G -->|Closed| X
    K[("GitHub credential")] -.-> B
    K -.-> C
    K -.-> E
    K -.-> G
```

The script collects the proposal and indexes bounded passages of target guidance. The assessor returns a case ID, verdict, passage ID and public-safe explanation. The final script checks the full case ID against its own snapshot, resolves the passage against guidance, verifies the verdict and rechecks the current item and policy. It owns the write sequence. Standalone assessment ends with the result. An orchestration continues only on a current in-scope result with explicit permission to proceed.

Separate the assessor’s explanation from permission to act. The [plain-text policy](../scripts/scope_explanation.py) keeps standalone technical names such as Node.js, Next.js and package.json. It substitutes a fixed sentence for the validated verdict when prose contains a link, mention, unsupported formatting or an invalid length. Only the out-of-scope path posts that sentence publicly. A fallback cannot supply missing evidence or turn an uncertain result into a pass or a closure.

A valid passage reference can still be irrelevant. The model influences closure even though it cannot call GitHub directly. Reserve closure for clear conflicts or documented exclusions. Leave ambiguous cases open. If the consequences exceed the acceptable cost of a wrong classification, require human confirmation.

## Residual risks and deployment decisions

| Exposure | Review before enabling writes |
| --- | --- |
| Shared PAT includes contents write for merge | A compromised script can exercise broader rights than classification needs. Consider splitting grants and limiting repository selection. |
| Independent worker triggers | Audit each command, label and automatic entry separately. They do not inherit orchestration authorization or scope checks. |
| Supervisor routing | The configured first worker fixes entry order. Later routing relies on supervisor interpretation. Keep consequential checks in the receiving script. |
| Model errors and prompt injection | Test misleading but well-formed decisions. Record false closures and rejected evidence. Reassess after model or tool changes. |
| Concurrent delivery and closure | A final read cannot make closure atomic with the reviewed SHA. Duplicate comments or partial writes remain possible. Reconcile before retrying. |

Use the [operator tests and recovery procedure](OPERATIONS.md#security-acceptance-tests) and [decision log](DECISIONS.md) to record which risks were tested, accepted or left open. For background, see [GitHub webhook delivery guidance](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks), [GitHub script injection examples](https://docs.github.com/en/actions/concepts/security/script-injections) and [OWASP prompt injection defenses](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

## Dependency registry defaults

[Run policy](../spec/run-policy.json) requests a project-wide npm user default before workflow work begins. A failed setup must prevent main steps. The production binding was verified on 44 workflows on 30 December 2026. Isolated installs with and without a lockfile reached the configured firewall. The rollout verified inherited configuration without triggering production jobs. Malware and cooldown decisions remain untested. This policy grants no authority to install, publish, change a lockfile or run repository code.

| Status | Boundary and residual risk |
| --- | --- |
| Covered in the probe | A trusted script creates a missing home, updates the user registry, preserves unrelated settings and checks npm when present. A later script reads the expected registry. Authenticated npm install and npm ci both fetched 14 tarballs through the firewall. Remote npm pack on a named version lost the registry path and returned HTTP 404. Do not enable direct public downloads as a workaround. |
| Credential exposure | The production setup uses dedicated tenant and token references. The file contains variable names. Later steps, agent shells and repository scripts can read the actual variables. Use a dedicated least-privilege credential, keep global availability disabled, and review every consumer before expansion. The isolated screenshot installer passes both variables to npm only. Keep values and resolved URLs out of prompts, logs, artifacts and reports. |
| Enforcement gap · [#87](https://github.com/lirantal/oss-factory/issues/87) | Project and scope settings, environment, CLI flags, other users or homes, alternate clients, direct downloads, lock URLs and build scripts can override or avoid the default. An agent can edit its home. No outbound restriction is asserted. |
| Coverage gap · [#87](https://github.com/lirantal/oss-factory/issues/87) | Image construction, preinstallation, background cache refresh, warm artifacts, remote tools and external CI may never use the setup. Confirm the upstream malware and cooldown policy independently, including exact versions and cached artifacts. |
| Observability gap · [#88](https://github.com/lirantal/oss-factory/issues/88) | Use existing run history to locate the setup and its result. A passing setup does not attest to a download. Start failures may have no terminal report. Keep private findings, configuration and raw output out of public evidence. |
| Optional admission controls · [#89](https://github.com/lirantal/oss-factory/issues/89) | Temporary freezes and additional initiator checks are separate proposals. Existing requester, handoff and revision checks remain required. |
