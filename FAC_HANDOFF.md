# Factory as Code · fresh session

Open the `oss-factory` repository in a new session with the strongest reasoning effort available. The initial documentation branch is `work/factory-as-code`, based on `285715d`. If it has since merged, start from the current main branch containing these files. The documents are the handoff. The old chat is optional.

## Paste this prompt

```text
We are continuing lirantal/oss-factory, the OSS Maintainer Factory. We call this evolution FaC, Factory as Code. Work in the oss-factory checkout. Read AGENTS.md first. Check the current branch, status and history. The founding docs were committed locally on work/factory-as-code. Preserve unrelated edits and untracked experiments. If opening the parent workspace, cd into oss-factory. Do not assume the docs are already on remote main.

Read FAC_THESIS.md for the original rationale and FAC_PLAN.md for the roadmap. Read docs/FAC_ARCHITECTURE.md, docs/REVIEW.md, adapters/overcut/FAC_PILOT.md and the repository's architecture, access, security and operations guidance. Treat the transcript as history. Check actual files and current published state before trusting old counts or version claims.

Your assignment is to execute Phases 1 and 2 through the first read-only Review comparison. Start with a short assessment of what already exists, the proposed ownership boundary and missing evidence. Then implement and test the smallest useful version in reviewable local commits. Do not stop after drafting another plan.

Use the existing spec/phases.json, spec/factory.json, scripts/review_phase.py, adapter exports and projection code. Define one shared Review pass and bind it to Issue to PR, PR to Ready and PR to Merge. Keep each caller's entry, budget, completion, exact-head checks, CI, security, patch and merge responsibilities intact. Preserve the current single-instance chain. Standalone review must never inherit the fixer. Keep portable intent separate from Overcut-specific rendering.

Generate all three complete native candidates locally, with a source map identifying generated and preserved fields. Prove real reuse with common and caller-only input mutations. Run offline regressions, validate the spec and verify Explorer impact. Use read-only Overcut MCP calls to compare against committed published versions, checking versions before and after export. Separate current drafts, activation, out-of-band settings and pin dependencies. Show baseline versus candidate, live versus baseline and live versus candidate. Keep private evidence outside Git. If live access is missing, finish the offline work and label the missing comparison explicitly.

Stop after presenting the exact safe diffs, tests, risks and go/no-go recommendation. Do not change anything in Overcut, run automations, overwrite snapshots, push a branch, open a PR or deploy anything in this assignment. Do not build the writer yet. Update the plan and leave a concise handoff with commit IDs, evidence, remaining decisions and the next executable task.
```

## After the pilot

Review the differences together before starting Phase 3. For a later session, replace the assignment paragraphs with the next accepted milestone and its authorization boundary. Carry forward outstanding evidence gaps and decisions. Do not treat the roadmap as approval for live writes.
