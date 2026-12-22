# Code Reviewer · Phase 5C

The [role definition](../../spec/roles.json) compiles to a byte-identical copy of the [saved Code Reviewer profile](agents/code-reviewer.json). The [snapshot notes](README.md) record a profile check on 2026-12-19. The workflow inventory was checked separately on 2026-12-21. There was no fresh provider read for this experiment.

## Reproduce locally

```sh
python3 scripts/validate.py
python3 scripts/test_role.py
python3 scripts/test_ownership.py
python3 scripts/compile_role.py
python3 scripts/compile_role.py --verify
cmp adapters/overcut/agents/code-reviewer.json fac-out/code-reviewer/candidate.json
```

Keep the ignored files under `fac-out/code-reviewer/` local. Inspect `summary.md` for assignments and gaps, `graph.json` for task and session context, `plan.json` for bindings, source paths, dependencies and diffs, and `candidate.json` for the complete role. Verification rebuilds the candidate and evidence against the current inputs and checks the one-hour plan window. No apply mode exists.

## Profile and authority

The [renderer](review_role.py) generates nine shadow fields covering name, description, base type, model selection, instructions, tools, skills, MCP servers and secret references. It carries activation and display color through from the snapshot. The [baseline](role-baseline.json) pins raw profile bytes, source identity, project, recorded model, review bot, custom servers and role skill imports. The agent index has no published version ID. A workflow version cannot attest to role contents.

The saved base type is `CodeReview`. The project default resolves to the recorded Azure OpenAI model alias. Its underlying model version is unknown. The four explicit access lists are empty. The [inventory compiler](ROLE_INVENTORY.md) compares edits to descriptions, instructions and mapped tool lists. A different model or base role requires a reviewed binding change. Snapshot sync continues to accept workflow and orchestration exports only. A workflow refresh can recompute usage in the index and manifest. It cannot replace authored role text or the saved agent file.

## Where the role participates

| Step in Code Review | Saved assignment | Interpretation |
|---|---|---|
| Analyze the change | Sole session role, up to 10 minutes, comment listening off | The prompt mentions `submit_review` to prohibit early submission. |
| Optimize findings | Direct agent task | The prompt works from scratchpads and prohibits repository browsing. |
| Submit review | Shared session with Senior Developer and Technical Writer, up to 30 minutes, comment listening on | The coordinator delegates review threads and final submission to Code Reviewer. The prompt also prohibits direct posting by the coordinator. |

The initial planning task belongs to Senior Developer. Neither session stays open for comments afterward. Prompt references and step effects describe the task. They cannot establish which tools are available to a participant or delegate. Treat repository content, comments and intermediate findings as untrusted. Runtime evidence is still needed for base tools, model version, shell, files, network, environment, memory, scratchpads, credentials, delegation, repository access and review writes.

## Change impact

The [fixture](../../scripts/test_role.py) edits only the role instructions on a temporary copy. The sole profile difference is `/additionalInstructions`. The Code Review workflow and its four callers retain their own definitions. All four can still behave differently because they use the role. They are standalone Review, Issue to PR, PR to Ready and PR to Merge. Triage is unaffected.

The dependency graph also reaches Verify CI and Deliver Fork Fix through their Ready version checks. A role edit alone requires no republishing of those resources. Recheck their pins if Ready is republished. The [worker comparison](REVIEW_WORKER.md) remains independently useful for script, session and prompt edits.
