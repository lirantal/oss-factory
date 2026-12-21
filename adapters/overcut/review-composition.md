# Review composition feasibility

**Recommendation for the 2026-12-21 snapshot** — reuse Code Review and Fix Review Comments in each parent. Request an inline group before introducing a child instance. The [portable design](../../docs/REVIEW.md) defines the outcomes each parent needs.

## What is available

| Capability | Consequence for this factory |
| --- | --- |
| [Builder](https://docs.overcut.ai/docs/orchestrations/builder) with a fixed first workflow, allowed workflows, instructions, gates and limits | Keep each parent's existing authorization, scope check and workflow allowlist. Each parent can already use the same published workers. |
| [Sequential and parallel execution](https://docs.overcut.ai/docs/orchestrations/overview) | The supervisor can resume after any or all selected workflows finish. These are workflow lanes inside one instance. All three delivery parents currently allow one step at a time. Keep writes serial. |
| [Context parameters](https://docs.overcut.ai/docs/reference/context-parameters) | Select non-secret configuration per orchestration. Never infer permission, a verified revision or a causal predecessor from a parameter. |
| [Workspace Library](https://docs.overcut.ai/docs/reference/workspace-library) | Installs independent copies. Editing a template does not update three running parents. |
| [Instance monitoring](https://docs.overcut.ai/docs/orchestrations/monitoring) | Inspect step ancestry and run evidence. Visibility alone cannot enforce a safe return. |

The authoring schemas inspected for create and update point to workflow IDs. I found no documented callable child, typed orchestration return, or reusable inline phase in those schemas. This is an open product question, not proof of absence. Exported assignments, instructions and script checks have different enforcement strengths.

## Why a new event is insufficient

The active published versions of the three parents and both shared workers matched [the index](index.json) during the check. Code Review had unpublished edits. Only its committed version is relevant here.

- [Verify CI](workflows/verify-ci.json) checks PR to Ready v8, item identity, initial scope and a single chain of `causedByStepIds` in that instance. A new event or a child completion summary cannot fill a missing step.
- [Deliver Fork Fix](workflows/deliver-fork-fix.json) checks an immediate, completed, pinned fixer run and its own predecessor. Only the qualifying structured patch result allows fallback. Moving just the fixer or replacing its step with a parent summary breaks this lookup. Do not weaken the checks to support grouping.
- The Issue parent tracks an issue while Review targets a PR. A generic PR trigger would lose the original caller relationship. Standalone Review runs intake and scope and has no authority to invoke the fixer. Reusing its public trigger would create another owner.
- Publishing an edited Ready parent can itself invalidate the pinned version. Verify CI and Deliver Fork Fix must be reviewed together before even an instructions-only republication. See [rebuild notes](README.md#rebuilding-ci-first-pr-to-ready).

Offline, the exported CI script rejected a different orchestration ID and a missing child predecessor without approving runs. The isolated fork script rejected a different orchestration ID, an absent producer and a missing review ancestor without moving the local test branch. These are synthetic rejection cases. No live child was created or invoked.

## Message for the Overcut team

> We reuse Code Review and Fix Review Comments in three orchestrations. Our preferred abstraction is a versioned Review group that runs inline. We need the actual steps to remain visible to the parent because our CI and fork delivery scripts verify their direct predecessors.
>
> 1. Can we define a named group once and reuse it inline across parents? Does it preserve workflow IDs, run IDs, the parent instance, step ancestry and budgets? Can we export the grouping and stable IDs for an external explorer?
> 2. If the supported model is a child orchestration, can a parent call a pinned version without a public event, wait for it, then resume exactly once on a structured result? Can an issue parent bind a specific linked PR while preserving the authorizing event?
> 3. What trusted API fields link the parent call, child instance, producing workflow, attempt, output and resumed step? How do retries, cancellation, timeouts, duplicate completions and a changed PR head affect that link?
> 4. Can the caller retain its combined fix counter and pass only scoped access? How do version pinning, rollback, parameter precedence and credential inheritance work for in-flight instances?
> 5. Could you show a sandbox trace for Ready → green CI at H → Review → Fix → push H2 → Verify CI at H2, and a second trace where the fixer returns a fork permission denial and the parent verifies the exact fixer before delivery? Which parts are available today, in preview or planned?

Ask for a redacted definition export and the corresponding instance timeline. A visual grouping feature alone is useful if the parent execution record stays intact. A separate child requires the additional evidence above.
