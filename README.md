# OSS Software Factory

This repository is the canonical design and rebuild record for the maintainer automations used on Paperlens. It separates repository policy from the software that executes it. The same factory can be rebuilt in a new account or ported to another runner.

| Start here | What it covers |
| --- | --- |
| [Factory as Code thesis](FAC_THESIS.md) | Why the factory is moving toward declarative ownership |
| [FaC implementation plan](FAC_PLAN.md) | Proposed architecture, read-only pilot, adoption milestones and decision points |
| [Architecture](docs/ARCHITECTURE.md) | Events, identities, state, ownership, portability |
| [Security architecture](docs/SECURITY.md) | Threat model, agent isolation, privileged operations and secure handoffs |
| [Workflow catalog](docs/WORKFLOWS.md) | Entry filters, agents, steps, labels, outputs |
| [Orchestrations](docs/ORCHESTRATIONS.md) | Single-job requests, Issue to PR, PR to Ready, PR to Merge |
| [Standalone Review and Triage](docs/STANDALONE.md) | Single-job contracts, shared triage workflow, offline comparison and portable cases |
| [Reusable Review phase](docs/REVIEW.md) | Shared review pass, six-step worker, Code Reviewer role and caller responsibilities |
| [Agent inventory](adapters/overcut/ROLE_INVENTORY.md) | Compare role instructions, tools, skills, models, session settings and affected callers offline |
| [Project bindings](adapters/overcut/ENVIRONMENT.md) | Repository opt-in, activation, routing defaults, credential impact and recovery |
| [Resource lifecycle](docs/FAC_MAINTENANCE.md) | Rehearse a shared worker replacement, drain active runs and restore disabled copies |
| [Two-target portability](adapters/github_actions/README.md) | Compare standalone Review and Triage on Overcut and GitHub Actions, reproduce 54 synthetic cases in a clean local fork |
| [Access and credentials](docs/ACCESS.md) | Trust rules, token scopes, rotation |
| [Maintainer runbook](docs/OPERATIONS.md) | Commands, saved replies, rebuild and test plan |
| [Decision log](docs/DECISIONS.md) | Why the factory works this way, evidence, known gaps |
| [Factory manifest](spec/factory.json) | Machine-readable workflow graph, labels and references |
| [Overcut adapter](adapters/overcut/README.md) | Published definitions, agent roles, and platform mapping |

The [OSS Factory Explorer](https://lirantal.github.io/oss-factory/) is built from the factory spec and deployed by GitHub Pages. See [Explorer development and deployment](explorer/README.md) for local rebuilds and UI templates. See the [offline regression suites](docs/OPERATIONS.md#offline-regression-suites) for CI coverage and the distinction between fixture tests and agent runs. Run `python3 scripts/validate.py` before committing a change. Run `python3 scripts/test_intake.py` to exercise the exported intake pass and review paths with mocked GitHub responses. Run `python3 -I scripts/test_scope.py` for the offline scope authorization, revision and closure checks.
