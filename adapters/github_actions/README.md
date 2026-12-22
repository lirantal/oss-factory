# GitHub Actions · Offline adapter v1

[Selection and limits](ASSESSMENT.md) · [Shared contract](../../docs/STANDALONE.md) · [Roadmap](../../FAC_PLAN.md#phase-6--test-portability)

This adapter asks whether the same standalone job still chooses the right worker and stops at the right place on another execution platform. The supported surface is **synthetic Review and Triage traces**. No repository event or hosted job is dispatched. The YAML files under [snapshots](snapshots/) are inert examples.

## Reproduce

Use a trusted checkout on macOS or Linux with Python 3.11+, Git and Ruby with JSON and Psych. No provider account, package download or service credentials are required.

```sh
python3 scripts/test_portability.py
python3 scripts/check_portability.py
python3 scripts/check_portability.py --verify
```

Read `fac-out/portability/summary.md`. The versioned `plan.json` binds the source, adapter files, cases, results and reproduction kit. Verification reruns both comparisons and the fork exercise within the local plan window. A changed input or output requires a new comparison. The command exits 2 on observed incompatibility. Do not use a previous kit after a failed check.

| Local files for each job | What to inspect |
|---|---|
| `*.contract.json` | Resolved graph, required guarantees, inputs and independently authored outcomes |
| `*.overcut.json` and `*.overcut-candidate.json` | Saved target comparison, projected entries, limits, workflow IDs, authority gaps and reference traces |
| `*.actions.json` and `*.actions.yml` | Second plan, baseline and observed versions, desired fingerprint, losses, local traces and generated workflow |

Extract `fac-standalone-kit.zip` in an empty directory to repeat just the Actions check. Its [README](KIT.md) gives the command. The kit contains a reduced policy manifest, two job definitions, both fixture suites, the local runner and two inert workflow snapshots. It excludes the original Git history, account bindings and deployment credentials. Keep local artifacts out of public previews.

## How the comparison works

The shared resolver supplies two profiles, three entry rules, five ordered workflow assignments and 54 named cases. The [first renderer](../overcut/review_standalone.py) reads saved native exports, projects them back to the manifest and evaluates synthetic traces with the portable reference implementation.

The [second renderer](adapter.py) emits a reusable workflow for each job. One job selects a synthetic event and runs serial steps. Each successor requires a fixed continue result from its predecessor. Entry selection is a guard, so it adds no worker to the trace. The [step programs](programs.py) check producer, finality, instance, attempt, repository, item, requester and revision. Review checks scope and both checkout and pre-post head evidence. Triage operates on an issue revision and has no scope step. A terminal result describes a fixture outcome. No review, closure or label write occurs.

The [reader](planning.py) observes only the two named files and their detached state register. It compares the reviewed [baseline](baseline.json), desired YAML and observed bytes, version, draft and activation separately. Missing observations stay unknown. The YAML parser uses safe loading and a canonical round trip. Extra jobs, unexpected permissions and gate changes require review. A changed program loses the guarantees associated with that step. The reader never runs an observed program.

The [local runner](replay.py) executes the exact Python programs recovered from the generated YAML after checking them against trusted sources. It models the fixed predecessor conditions, supplies only case data and policy through environment variables, and reads fixed step outputs. Expected results are withheld from those programs. The test disables the reference evaluator during Actions execution. This exercises a narrow local runner model. Hosted syntax acceptance, expression evaluation, scheduling and real events remain untested.

## What does and does not transfer

| Portable requirement | Offline result | Remaining work before a live claim |
|---|---|---|
| Entry and authority | Explicit draft review is allowed, automatic draft opening skips, read-only requests stop at intake | Authenticate the original event, requester and current target permission |
| Scope and provenance | Wrong producer, target, instance, attempt and stale or incomplete evidence stop progress | Bind trusted execution records independently of caller-supplied JSON |
| Revision and termination | A changed head or issue revision blocks success. Each worker runs at most once. | Verify checkout and submission against the actual head and attest to the issue revision before effects |
| Limits | Step count, serial order and single invocation map to a fixed chain | Active-instance limits and the two idle settings have no equivalent here. The five-minute fixture timeout only bounds the local example job on the target. |
| Extra gates and effects | Unsupported gates fail validation. No delivery or write path exists. | Provide tested deterministic mappings, isolated grants and a separate approval before widening scope |

For example, changing the standalone Review active-instance limit from 25 to 9 changes one Overcut path. The Actions YAML remains identical. The plan flags changed intent and withholds installation credit. Identical files alone cannot prove equivalent behavior.

## Fork and recovery

The [isolation exercise](isolation.py) creates a new local Git history from the kit, clones it with no shared objects, removes the remote and runs the check without the first adapter or inherited service settings. Both job contracts, YAML fingerprints and trace digests must match. The fork begins unbound, with no dispatch directory. A separate synthetic staging decision requires a destination identity, explicit repository selection, separate signer and credential reference, and branch rules. The test never accepts actual credential values or provisions an account.

The staging exercise interrupts local file installation after the first workflow. It verifies the existing bytes, adds the second file, then records completion. A repeat writes zero files. A stale approval, unexpected file or altered destination stops recovery. This establishes local recovery only. There is no hosted reader or platform writer.

## Compatibility and upgrades

1. Profile v1 supports only the two named standalone jobs, contract format 1, the reviewed step programs and the closed YAML shape. The reader rejects unknown inventory versions. There is no fallback for unsupported gates.
2. Review changes to portable intent separately from renderer and reader changes. Give new semantics or formats a new version and a migration test. Preserve the old examples for comparison. Show each path and permission difference, including changes the target cannot express.
3. Update fixture versions, source fingerprints and baseline pins only after independent review. Rerun all contract, refusal, fork and recovery tests. A failed migration leaves the prior version authoritative. Never refresh a snapshot merely to suppress drift.
4. Before supporting a hosted environment, qualify isolated staging, a fresh reader, trusted identities, branch policy and real evidence. Prove reconciliation and recovery there independently before considering a writer. Do not copy these fixtures into a live workflow directory.
