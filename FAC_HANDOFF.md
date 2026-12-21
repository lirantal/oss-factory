# Factory as Code · Review decision pending

The [founding documents](https://github.com/lirantal/oss-factory/pull/31) are on main. The pilot is **local only** on `work/fac-review-pilot`, based on `577363176e45a82143c72097a44b7ce0faf72abd`. Preserve the untracked fork-delivery experiment. Use `git log -1 --format=%H` for the handoff commit at the branch tip.

| Commit | Evidence |
|---|---|
| `5fb11e3` | Phase format, resolver, invariants and decision 020 |
| `3c31f04` | Ownership register, native renderer and local CLI |
| `84c04eb` | Comparison and seven offline pilot tests |
| `2ba420d122cded9e46597ee8c886b3e59074f12f` | [Review packet, exact instruction diffs and reproduction](adapters/overcut/FAC_REVIEW_RESULTS.md) |

All three published exports matched the snapshot before considering candidates. One changed instruction span per candidate. Indexed versions stayed stable through final reads. Existing offline suites, Explorer builds, graph checks and browser walkthrough passed. Only read operations in Overcut. No live run, snapshot update, push, PR or deployment.

**Decision requested** · Is the stricter common wording worth carrying into read-only planning? Consider narrowing ownership to the three changed slots. Ready v8 is pinned by two consumers. Code Review has a draft. Effective grants, runner isolation, supervisor interpretation, concurrency controls and recovery remain unproved.

## Continue from the local branch

```text
Read AGENTS.md, FAC_THESIS.md, FAC_PLAN.md, docs/FAC_ARCHITECTURE.md, docs/REVIEW.md and the pilot packet on work/fac-review-pilot. Verify history and status. Preserve unrelated work. Run python3 scripts/compile_review.py and python3 scripts/test_review.py. Review the three diffs with the maintainer. Stop for their decision if it is still pending.

Only after explicit approval for Phase 3, start with offline table-driven classification of the B/C/L combinations, unknown evidence, draft conflicts and version-only drift using the existing comparison fixtures. Keep plans read-only. No writer, remote changes, live runs, snapshot refresh, push, PR or deployment.
```

<details>
<summary>Original pilot assignment · completed through comparison</summary>

```text
We are continuing lirantal/oss-factory, the OSS Maintainer Factory. We call this evolution FaC, Factory as Code. If opening the parent workspace, cd into oss-factory. Read AGENTS.md first. Check the current branch, status and history. Preserve unrelated edits and untracked experiments. Fetch origin/main and start a new local work/ branch from its latest commit for the read-only Review pilot. Record the base SHA.

Read FAC_THESIS.md for the original rationale and FAC_PLAN.md for the roadmap. Read docs/FAC_ARCHITECTURE.md, docs/REVIEW.md, adapters/overcut/FAC_PILOT.md and the repository's architecture, access, security and operations guidance. Treat the transcript as history. Check actual files and current published state before trusting old counts or version claims.

Your assignment is to execute Phases 1 and 2 through the first read-only Review comparison. Start with a short assessment of what already exists, the proposed ownership boundary and missing evidence. Then implement and test the smallest useful version in reviewable local commits. Do not stop after drafting another plan.

Use the existing spec/phases.json, spec/factory.json, scripts/review_phase.py, adapter exports and projection code. Define one shared Review pass and bind it to Issue to PR, PR to Ready and PR to Merge. Keep each caller's entry, budget, completion, exact-head checks, CI, security, patch and merge responsibilities intact. Preserve the current single-instance chain. Standalone review must never inherit the fixer. Keep portable intent separate from Overcut-specific rendering.

Generate all three complete native candidates locally, with a source map identifying generated and preserved fields. Prove real reuse with common and caller-only input mutations. Run offline regressions, validate the spec and verify Explorer impact. Use read-only Overcut MCP calls to compare against committed published versions, checking versions before and after export. Separate current drafts, activation, out-of-band settings and pin dependencies. Show baseline versus candidate, live versus baseline and live versus candidate. Keep private evidence outside Git. If live access is missing, finish the offline work and label the missing comparison explicitly.

Stop after presenting the exact safe diffs, tests, risks and go/no-go recommendation. Do not change anything in Overcut, run automations, overwrite snapshots, push a branch, open a PR or deploy anything in this assignment. Do not build the writer yet. Update the plan and leave a concise handoff with commit IDs, evidence, remaining decisions and the next executable task.
```

</details>
