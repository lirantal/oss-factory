# Factory as Code architecture

**Status** · Implemented in part. [Current coverage](../FAC_PLAN.md#where-we-are) · [Development guide](CONTRIBUTING.md) · [Thesis](../FAC_THESIS.md) · [Implementation plan](../FAC_PLAN.md) · [Current architecture](ARCHITECTURE.md)

## The decision

A maintainer should be able to change a shared policy once, see exactly which deployed objects would change, and choose which revision to roll out. Git will own desired behavior one field at a time. The runner continues to own execution. A fresh observation tells us what is deployed. Only evidence from a particular run and its target system tells us what actually happened.

The [OSS factory](ARCHITECTURE.md) is one consumer of this system. Keep selected repositories, workflow policy and deployment records with the instance. Reusable algorithms and adapter implementations can later ship as a versioned tool under [decision 031](DECISIONS.md#031--keep-the-factory-instance-distinct-from-the-fac-system). Existing publication and [snapshot synchronization](OPERATIONS.md#configuration-sync) remain in force. Merging this document, changing the spec or deploying the Explorer grants no permission to change a running factory.

## A maintainer's workflow

1. Change a phase, caller policy or target binding on a branch. State which behavior should change and which invariant must survive.
2. Build locally without credentials. CI repeats the build, runs synthetic paths, reports affected consumers and renders the proposed Explorer.
3. A trusted reader compares the candidate against a fresh inventory and the last verified baseline. Review exact configuration differences alongside the behavioral explanation.
4. After merge, rebuild from the protected revision and recheck the target. A maintainer approves a specific plan for a specific environment. A changed plan requires a new decision.
5. A separate writer applies only approved changes, reads back every result and records evidence. The next identical plan should be empty. An observed difference opens a reconciliation decision.

Today the first two steps cover selected resources. The Review planner can compare supplied observations. Unattended reads remain unqualified and steps 4–5 run only in simulation. The interfaces below describe the target design. Use the [current commands](CONTRIBUTING.md#deliver-a-change) for actual work.

## Data flow

```mermaid
flowchart LR
  A[Authored intent] --> V[Validate and resolve]
  B[Target bindings and capabilities] --> V
  V --> G[Resolved factory graph]
  G --> E[Explorer and scenario tests]
  G --> C[Adapter render]
  S[Reviewed baseline] --> C
  C --> P[Plan]
  S --> P
  R[Read published state] --> P
  P --> H{Approve exact plan}
  H -->|Approved and still current| W[Adapter writer]
  W --> T[Target]
  T --> R
  R --> J[Verified deployment record]
  J -->|Reviewed adoption| S
```

The baseline supplies preserved fields during migration. The compiler never silently takes desired values from a fresh observation. Otherwise a manual edit could approve itself.

## Ownership and storage

| Record | Purpose and owner | Proposed home |
|---|---|---|
| Portable intent | Maintainers author stable resource keys, phases, outcomes, caller policy, required capabilities and invariants | Versioned files under `spec/` |
| Current manifest | Mixed today. Authored policy and declared routes coexist with projected fields. Classify before migrating. | [factory.json](../spec/factory.json) |
| Target binding | Adapter maps keys to real objects and environments. Include native behavior, explicit exceptions and version pins. | `adapters/<target>/` with only safe metadata committed |
| Resolved graph | Compiler expands references and records the source of every edge, condition and permission requirement | Disposable build output |
| Published baseline | Reviewed native exports and projection tied to verified versions. Initially imported from existing snapshots. | Adapter directory, separate from authored input |
| Observation | Reader captures current published versions, active state, draft presence, settings and completeness | Restricted temporary storage, short retention |
| Plan | Immutable proposed operations, preconditions, risk and exact redacted changes | Restricted review artifact plus safe summary |
| Deployment record | Append-only attempt history and verified postconditions per target | Protected durable storage with a sanitized repository reference |
| Runtime evidence | Runner and source control provide attempts, checks, approvals, receipts and outcomes | Existing restricted systems, linked by reference |

Use a machine-readable ownership map per target, resource kind, stable key and field path. Every relevant field has exactly one writer. Reject overlapping ownership, unmapped references and silent deletion. Where a provider replaces a whole object, the plan covers the whole payload even for a one-field change.

| Mode | Authority | Permitted operations |
|---|---|---|
| Observed | Published platform value | Read and sync through today's reviewed process |
| Shadow | Platform value, with an independent Git candidate | Generate, compare and explain differences |
| Managed | Reviewed Git intent for named fields | Plan and explicitly apply with preconditions |
| External | Another owner, such as a vault | Verify required references or report unknown |

Move observed → shadow → managed by reviewed change with an owner, baseline, test evidence and recovery procedure. A failed experiment can leave shadow without a remote write. To relinquish managed ownership, freeze writes, capture current state, reconcile outstanding changes and approve the handback. Mark derived files read-only for humans. [Decision 027](DECISIONS.md#027--protect-git-intent-during-snapshot-import) applies to every import path. Resolve claims from the reviewed repository before processing updates. Compare the complete proposed batch with the existing protected values, including generated projections and indirect dependencies. Preserve unchanged values and allow unrelated refreshes. Refuse a conflict before replacing any repository file. Keep the observation separate for reconciliation.

[Decision 028](DECISIONS.md#028--invalidate-outstanding-approvals-when-authority-changes) binds the writer to current ownership. Freeze and release invalidate prior approvals even when the version and content stay unchanged. The [offline handback](FAC_OWNERSHIP.md) checks this before the next external edit.

The [maintenance rehearsal](FAC_MAINTENANCE.md) applies these rules across replacement, retirement and recovery. A retired identity stays recorded. Restore configuration without restoring authority. Verify every caller and version dependency before reopening an entry path.

## Portable model

- **[Role](../spec/roles.json)** describes reusable instructions, a base role, model selection and explicitly attached capabilities. Participants and session settings belong to [workflow definitions](../spec/workflows.json) or [task assignments](../spec/role-tasks.json), with one source per workflow. Trace model aliases and pinned skill sources through their consumers. Compare effective access separately using runtime evidence. A declared tool, a prompt mention and a capability observed in a session each convey different information.
- **Workflow** identifies a job, ordered steps, roles, side effects, required permissions and evidence. Preserve native scripts and prompts where translation would be lossy.
- **Phase** names a reusable set of workflows, admissible entries, exits and caller obligations. It carries no implicit trigger, permission, independent retry allowance or execution instance.
- **Orchestration** owns item identity, authorization, allowed jobs, control flow, budgets and completion. It binds phase exits to its next decisions. Display order never authorizes dispatch.
- **Policy** states constraints and evidence requirements. Identify how each is enforced, by a platform constraint, a deterministic check, supervisor instructions or a human. A model recommendation cannot satisfy a mandatory technical check.
- **Credential requirements** describe a capability separately from its consumers and live grants. This factory owns the [GitHub token profiles](../spec/github-tokens.json) and [schema](../spec/github-tokens.schema.json). The final verifier reads branch rules with Metadata read and classic branch protection with Administration read. These checks apply to every selected merge target. FaC resolves profiles against repository opt-in, workflow consumers and adapter secret names to produce a [provisioning checklist](ACCESS.md#provision-github-tokens). Only names and grant requirements enter the build. Issuance, storage and evidence of actual access stay outside the compiler.
- **Target** binds the portable keys to a particular environment, repository scope and adapter. The [environment definition](../spec/environment.json) separates explicit opt-in, activation and credential consumers. Resolve project defaults and overrides from the manifest per caller. Treat repository visibility, project selection and actual credential coverage as separate observations. A target can require additional constraints. Unsupported mandatory behavior blocks deployment.

Start with [phases.json](../spec/phases.json) and the existing route vocabulary. Introduce format versions, a validator and explicit migrations when adding fields. Use stable keys for identity, human names for display and explicit remaps for renames. Treat missing, null and default values separately. Require a migration diff for changed interpretations. Reject cycles in phase expansion and resource dependencies. Permit intentional bounded execution loops such as review after a new head.

### Example of a reusable boundary

[Review](REVIEW.md) owns Code Review and at most one eligible Fix Review Comments invocation per pass. It returns evidence to the same parent. A confirmed push changes the head. Ready must verify CI on the new head, while Issue and Merge require a fresh review. The caller retains the budget, security verification, patch handling and merge authority. Standalone review only reviews. The Explorer may display adjacent jobs together without making them members of the shared capability.

A compiler must distinguish an ordered workflow step, an allowed transition, an instructed decision and a verified outcome. Record provenance for each. A path shown in a diagram is never proof that a runner enforces it.

## Interfaces and trust

| Interface | Inputs → outputs | Constraint |
|---|---|---|
| Validate and resolve | Authored files, schema versions, ownership → typed graph and diagnostics | Pure, deterministic, no network or ambient configuration |
| Describe capabilities | Adapter version and environment → supported properties and evidence | Report native, equivalent with evidence, advisory only, unsupported or unknown |
| Render | Graph, bindings, reviewed preserved fields → complete native candidates and source map | No live reads or write credentials |
| Observe | Explicit target and allowlist → versioned records, active flags, drafts and omissions | Read-only access. Incomplete reads stay visible. |
| Normalize and diff | Baseline, candidates and observation → field changes and operational impact | Document every ignored field and default. Preserve unknown fields. |
| Plan | Diff, dependency closure, capabilities and preconditions → immutable ordered operations | No remote mutations, including drafts |
| Apply | Approved plan and matching fresh state → per-operation receipts | Separate privileged process. No arbitrary payloads from PRs. |
| Verify and recover | Receipts, observation and approved baseline → verified result or blocked recovery | Re-read before retrying. Preserve failure evidence. |

Keep the CLI thin and reuse the repository's Python tooling. Build the first adapter directly. Extract common interfaces only when a second implementation or test double needs them. Do not introduce a service, scheduler, agent runtime, general expression language or state database for the read-only experiment.

## Planning and drift

Compare three representations at the same target and ownership scope. Let **B** be the last verified baseline, **D** the desired candidate and **O** a fresh observation. The initial baseline is an explicit import with provenance. A missing baseline requires adoption review.

| Observation | Classification | Action |
|---|---|---|
| B = D = O | No change | Zero writes |
| B = O and D differs | Intended change | Plan affected operations |
| B = D and O differs | Out-of-band edit | Stop and offer adoption or explicit repair |
| D = O and B differs | Already converged | Verify provenance and reconcile the record without publishing |
| All three differ | Conflict | Explain both diffs, resolve and replan |
| Missing evidence, unexpected object or draft | Unknown or unmanaged | Inventory separately. Block affected writes until resolved. |

Use both native and normalized diffs. Ignore a field only with a tested justification. Never normalize away prompt wording, script bytes, condition order with semantic effects, approval rules, targets, identities, permissions or version pins. A version change with identical normalized content still invalidates an old plan. Unknown drift in a full-replacement payload blocks the write. Never infer deletion from absence.

A plan binds the source revision, schema and tool versions, environment identity, creator, observation time and expiry, target versions, draft and activation state, dependency versions, payload fingerprints, ordered operations, risk summary, verification checks and recovery strategy. Separate volatile run metadata from deterministic plan content. Use a standard digest library for artifact identity. Trust comes from protected provenance and approval. Changing the payload, environment or preconditions invalidates approval.

## Safe deployment and recovery

**Recovery invariant** · After any interruption, establish which approved effects occurred from independent evidence and fresh state. Verify every dependency at each intermediate step. Perform only the remaining work. A repeated submission and a new plan for the same desired state must both cause zero additional effects. If the evidence is ambiguous, preserve the last verified state and reconcile before continuing.

The [offline writer drill](FAC_SIMULATION.md) exercises this protocol with a synthetic target. It keeps the planning envelope portable while the fixture owns its versioning, pin compatibility and conditional update semantics. Real runner capabilities still need independent evidence.

- Serialize writers per environment. Locking our own process cannot exclude a simultaneous console edit. Require version-conditional updates or a verified alternative giving equivalent exclusion. If neither exists, keep that operation manual. A read followed by an unconditional write is vulnerable to races.
- Treat create, edit draft, publish, activate, deactivate, bind credentials and delete as distinct actions. Initially support updates to explicitly adopted resources only. Never take over an existing human draft or silently publish unrelated changes.
- Compute the dependency closure including reverse references and embedded version pins. A scope selection cannot omit required companions. Block incompatible intermediate states, including circular version dependencies, unless an isolated staged transition is demonstrated.
- Before a write, persist the intended operation, expected version and attempt identity. After a timeout, inspect the target before retry. Adopt an already-matching result only with trusted evidence. Stop when the outcome is ambiguous. Never issue a blind second publish.
- Order changes by dependencies. Drain conflicting work and enable public triggers last when needed. Do not assume transactional updates across resources. Journal planned, attempted, verified, failed, unknown and skipped operations. Stop dependent work after any failure.
- Verify exact published content, active version, settings, bindings and relevant runtime behavior independently. A successful API response alone does not close the deployment.
- Rollback is a fresh, reviewed plan against current state. Validate compatibility, pins and active instances first. If restoring old content is unsafe, contain the affected entry point with explicit authorization and roll forward. Configuration recovery cannot undo comments, pushes, approvals or merges.

## Security and public artifacts

Follow [Access](ACCESS.md), [Security](SECURITY.md) and [Operations](OPERATIONS.md). Validate untrusted repository input as data. Do not evaluate scripts, prompts or templates to render a plan. A fork PR can use synthetic fixtures and sanitized committed exports only. Keep privileged observation and deployment on protected code with separate identities. Never execute candidate PR code with deployment secrets.

Plans and logs may contain confidential data even without tokens. Keep raw exports, private findings, prompts containing private context, role grants and run evidence subject to explicit projection and retention rules. Store secret references, never values. Permit only allowlisted fields in public summaries and the Explorer. Test redaction on validation errors, partial failures and debug output. Credential changes, broader repository scope and weakened enforcement require a separate human decision.

## Portability test

[The first two-target exercise](STANDALONE.md#portability-results) distinguishes three claims. The renderer can express a rule, the local execution of a generated step can match the expected trace, and an independent runtime can establish that the observation is trustworthy. The first two have offline evidence for the selected jobs. Runtime authority remains open. [Decision 030](DECISIONS.md#030--measure-portability-per-guarantee) requires an explicit account of any losses.

A second adapter must prove the same contract on synthetic inputs, including denials and recovery. Report losses explicitly. If a platform can only express a mandatory gate as supervisor prose, stop. Keep target-specific extensions namespaced and test what happens when another adapter encounters them. A fork must start with unbound identities, no credentials, no active triggers and a deliberate destination mapping. Never inherit the original maintainer's authority.
