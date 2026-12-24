# Agent roles and execution settings · Phase 5C

FaC can reproduce all 13 saved role profiles and the 13 workflows that invoke them. The [snapshot](README.md) records agent checks on 2026-12-22 and the Issue Resolution Reporter check on 2026-12-24 and published workflow and orchestration checks on 2026-12-24. This is a local comparison against those files. Published definitions still control execution.

## Reproduce the comparison

```sh
python3 scripts/validate.py
python3 scripts/test_role.py
python3 scripts/test_role_inventory.py
python3 scripts/test_ownership.py
python3 scripts/compile_role.py
python3 scripts/compile_role.py --verify
cmp adapters/overcut/agents/secure-coding.json fac-out/secure-coding/candidate.json
```

Start with `fac-out/roles/summary.md`. The aggregate `plan.json` traces each model to roles, workflows and callers. It lists profile changes separately from workflow changes. Inspect `fac-out/<role>/graph.json` for assignments, session settings and dependencies, and the adjacent plan for native bindings and field sources. The tests compare every rendered profile and workflow to the saved bytes. Verification rebuilds the reports without writing and checks the one-hour plan window. Keep the generated files local.

## How to review an edit

| Source | Responsibility | Compatibility result |
|---|---|---|
| [Role definitions](../../spec/roles.json) | Reusable instructions, base role, model selection, explicit tools, integrations, credentials and skills | Nine fields per profile. Activation and color come from the snapshot. DevOps Engineer is the only unassigned profile. |
| [Full workflows](../../spec/workflows.json) | Code Review and Automated Ticket Triage steps, prompts, scripts and participants | Reuses the Wave B compilers. See [Code Reviewer](REVIEW_ROLE.md) for prompt mentions and delegation. |
| [Other assignments](../../spec/role-tasks.json) | Ten workflows with agent tasks. Sessions specify participants, goal, duration, signals and comment handling. | Generates agent parameters in place, preserving script bodies, prompts, triggers and native storage order. Six workflows without agents need no rendering here. |
| [Bindings](role-bindings.json) and [baseline](role-baseline.json) | Translate stable keys into native names and pin the saved evidence | The shared baseline supersedes the Code Reviewer pilot pin. Profile bytes and index metadata identify the snapshot because role records have no published version ID. |

The [ownership map](OWNERSHIP.md) covers 108 role fields. Ordered step arrays are single shadow fields. Only the agent parameters are authored for the ten additional workflows. A normal snapshot refresh can reveal drift. Review changed saved documents, bindings and usage before updating pins. Never copy a candidate over a snapshot to make the comparison pass.

## Secure Coding

The role has 23 explicit tools. They cover files, shell, issue and PR operations, CI reads, skill activation and task status. The role prepares the target and reports findings in both [merged code scanning](workflows/snyk-evo-scan-merged-code.json) and [fix verification](workflows/snyk-evo-verify-security-fix.json). The scanner runs in a separate script step. Both workflows reference `SNYK_TOKEN`. The profile has no attached credentials or custom servers. Whether the agent can access the workflow credential remains unknown.

The skill source is `lirantal/evo-skills` at `skills/snyk-evo-code-scan`, revision `66bc63d9c68b71fa06bed5dd1562ae549e14ffd8`. The [adapter](role_inventory.py) checks the import, both helper URLs and the reporting references, including the revision quoted by the scan prompt. The role renderer uses the same source in the instructions. These checks establish agreement between references. They do not fetch the skill, verify its contents or execute it.

[Disposable tests](../../scripts/test_role_inventory.py) show what would need review before a change.

- Removing `run-command` changes only `/availableTools`. Both workers and four callers can behave differently even with identical workflow bytes. Those callers are Issue to PR, standalone security scan, standalone merged scan and standalone security verification.
- Adding a file read to an unused role still appears as an access increase. No caller is affected.
- Editing the requirements session limit changes one workflow field and leaves all profiles intact. Both callers are identified.
- Changing a skill revision, native tool mapping, recorded model or assignment without updating its matching evidence fails comparison.

## Shared model and effective access

All profiles select `project-default`, recorded as Azure OpenAI `default-model`. Twelve assigned roles reach 13 workflows and all 14 orchestrations through 20 direct tasks and 13 sessions. An alias can keep its name when the underlying model changes. The snapshot cannot identify the served version.

The [portable comparison](../../scripts/fac_role.py) exercises a synthetic task with extra and missing tools, model and skill differences, and boolean presence checks for shell, files, network, environment, memory, scratchpads and credentials. Missing observations remain unknown. A tool mentioned in a prohibition, a workflow credential or an empty explicit list cannot attest to effective permissions.

Leave the real evidence open until an [isolated target](CANARY_QUALIFICATION.md) is available. Repeat the [acceptance checks](../../docs/OPERATIONS.md#security-acceptance-tests) with disposable inputs, capture the actual model version, skill content and inherited access for each relevant context, and compare against the intended grants. Keep production secrets and raw environment data out of reports. No role comparison authorizes deployment.
