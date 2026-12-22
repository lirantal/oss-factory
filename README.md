# OSS Software Factory

This repository describes **Liran's OSS factory** and houses the **Factory as Code (FaC) system** used to maintain it. The factory automates work on selected repositories, from issue intake and triage through code review, delivery and merge. The tracked repositories are [Paperlens](https://github.com/lirantal/paperlens) and [create-node-lib](https://github.com/lirantal/create-node-lib). See [deployment scope](docs/ARCHITECTURE.md#deployment-scope) for the verification status of each. FaC validates the definitions, compiles proposed changes, traces dependencies and rehearses recovery.

**[Start here to build a workflow or agent](docs/CONTRIBUTING.md)** · [Instructions for agents](AGENTS.md) · [Current scope and handoff](FAC_HANDOFF.md)

Overcut executes published versions. The compilers run in shadow and produce local comparisons. Merging a PR here updates the repository and rebuilds the Explorer. It does not enable workflows, transfer ownership or enroll another repository. [Decision 031](docs/DECISIONS.md#031--keep-the-factory-instance-distinct-from-the-fac-system) explains why the instance and tooling live together and how they can separate later.

| Start here | What it covers |
| --- | --- |
| [Factory as Code thesis](FAC_THESIS.md) | Why the factory is moving toward declarative ownership |
| [FaC implementation plan](FAC_PLAN.md) | Six phases of evidence, limits and outstanding adoption decisions |
| [Architecture](docs/ARCHITECTURE.md) | Events, identities, state, ownership, portability |
| [Security architecture](docs/SECURITY.md) | Threat model, agent isolation, privileged operations and secure handoffs |
| [Workflow catalog](docs/WORKFLOWS.md) | Entry filters, agents, steps, labels, outputs |
| [Orchestrations](docs/ORCHESTRATIONS.md) | Single-job requests, Issue to PR, PR to Ready, PR to Merge |
| [Standalone Review and Triage](docs/STANDALONE.md) | Single-job contracts, shared triage workflow, offline comparison and portable cases |
| [Reusable Review phase](docs/REVIEW.md) | Shared review pass, six-step worker, Code Reviewer role and caller responsibilities |
| [Agent inventory](adapters/overcut/ROLE_INVENTORY.md) | Compare role instructions, tools, skills, models, session settings and affected callers offline |
| [Project bindings](adapters/overcut/ENVIRONMENT.md) | Repository opt-in, activation, routing defaults, credential impact and recovery |
| [Resource lifecycle](docs/FAC_MAINTENANCE.md) | Rehearse a shared worker replacement, drain active runs and restore disabled copies |
| [Access and credentials](docs/ACCESS.md) | Trust rules, token scopes, rotation |
| [Maintainer runbook](docs/OPERATIONS.md) | Commands, saved replies, rebuild and test plan |
| [Decision log](docs/DECISIONS.md) | Why the factory works this way, evidence, known gaps |
| [Factory manifest](spec/factory.json) | Machine-readable workflow graph, labels and references |
| [Overcut adapter](adapters/overcut/README.md) | Published definitions, agent roles, and platform mapping |

The [OSS Factory Explorer](https://lirantal.github.io/oss-factory/) is built from the factory spec and deployed by GitHub Pages. See [Explorer development and deployment](explorer/README.md) for local rebuilds and UI templates. See the [offline regression suites](docs/OPERATIONS.md#offline-regression-suites) for CI coverage and the distinction between fixture tests and agent runs. Run `python3 scripts/validate.py` before committing a change. Run `python3 scripts/test_intake.py` to exercise the exported intake pass and review paths with mocked GitHub responses. Run `python3 -I scripts/test_scope.py` for the offline scope authorization, revision and closure checks.
