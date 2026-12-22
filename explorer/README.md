# OSS Factory Explorer

The public site at [lirantal.github.io/oss-factory](https://lirantal.github.io/oss-factory/) deploys from `main` through GitHub Pages. The build uses [the portable factory spec](../spec/factory.json) and versioned files in [templates](templates/). It takes no runtime credentials or vendor API access.

## Inventory and relationships

The published manifest supplies workflows, allowed orchestration members, entry points, ordered step participants and a reverse list of workflows for every agent. The snapshot retains unassigned agents with an empty `usedBy` list. Agent keys are portable identifiers. Private instructions, provider IDs, credentials and runner settings stay outside this projection.

Open **Execution steps** in a workflow inspector to see the participants for each step. Under **Other entry points and uses**, a link marked **Authorizes** identifies a workflow that hands off to a delivery orchestration before its first worker. Those links come from the phase bindings and do not extend the allowed workflow list. Routes describe intended transitions, not recorded executions.

For a sync, compare the committed definitions and agent profiles with the [deployment inventory](../adapters/overcut/README.md#deployment-inventory), run `python3 scripts/validate.py`, then rebuild and run both Explorer suites below. Preserve the capture date when the same published versions are rechecked.

## Navigate the Explorer

Choose a delivery or standalone orchestration in the sidebar. Expand **Workflows** or **Agents** to browse the other two catalogs. Press `/` to search all three groups by name, command, label or event. Press Enter to open the first match. Clear the search to restore the groups you had open.

The number beside each agent counts its assigned workflows. Select [Code Reviewer](https://lirantal.github.io/oss-factory/?agent=code-reviewer) to see its steps in Code Review. Step numbers follow the workflow order. Select a teammate in a shared session to inspect their assignments. Agents with zero workflows stay visible.

Under **Orchestrations**, select a heading to open that orchestration or a workflow beneath it to go straight to that step in the route. [Senior Developer](https://lirantal.github.io/oss-factory/?agent=senior-developer) has several paths into Issue to PR. An **Allowed worker** can run inside the orchestration. An **Authorization handoff** checks the request before delivery begins. Use **Back to selection** to return to the canvas inspector. Share the URL to reopen an agent with that canvas context.

All 14 orchestrations open in **Phases**. The three canvas views share the sidebar, inspector, selected workflow and scenario position. Switch views to ask different questions about the same selection.

| Canvas | What can I learn? | Controls |
| --- | --- | --- |
| [Phases](https://lirantal.github.io/oss-factory/?view=journey&mode=phases) | What happens during Intake, Plan, Implement or Review? | Expand phases independently, open workflows and choose a step to see its participants. **Workflows** opens every phase. **All steps** opens the workflows too. **Collapse all** returns to phase headings. |
| [Full graph](https://lirantal.github.io/oss-factory/?view=journey&mode=full) | What caused this handoff, wait or retry? | Follow branches by phase. Select a line to pin a transition and inspect its conditions. Use **+** on delivery workflows to see the ordered steps. |
| [Route map](https://lirantal.github.io/oss-factory/?view=journey&mode=map) | Which workflows does this route visit? | Select a station for its inspector. **Open in Phases** takes you to that workflow. The schematic omits intermediate decisions, external jobs and some stops and retries. |

Phases opens at **85%** for each orchestration. Select an expanded phase’s heading to collapse it, or open a collapsed phase and choose **Fit this phase** in the inspector to read its details. Use **Fit** to return to the whole orchestration. Expanding a workflow keeps the current zoom.

Lightning marks the GitHub event, slash command or label that starts intake. Dashed badges identify GitHub labels, including the trusted handoff. Follow the labeled arrows between workflows. A dashed path shows an alternative such as an existing plan going straight to Implement or an existing PR going straight to Review. Select a gray shortcut to jump to a workflow or an amber chip to inspect a wait or stop. Green boxes show outcomes.

In Issue to PR, follow **New head** from Fix Review Comments back to Code Review. Ordinary PRs can finish after a clean review. Marked Paperlens remediations take a separate verification path. In PR to Ready a pushed fix returns to CI. Standalone review has no fix loop.

**Scenario** works in all three views. Start with **All branches** or choose an example and use the previous, next and restart buttons. Numbers are positions in the full example, including events and decisions. A workflow with two numbers is visited twice. The explanation and inspector identify the current step even if it falls between stations. These are illustrations of the snapshot. No automation runs.

**Highlight** emphasizes matching components in Phases and Full graph. Collapsed headings count matches. Expand a phase to see the corresponding workflows or decisions. AI agents includes agent sessions. Scripts and repository actions use the recorded step kinds. Possible writes identifies workflows with documented GitHub effects.

**Layers** adds context to the three delivery guides. Phases shows a compact link to each enabled track. Full graph shows its events, jobs and connections. Route map hides both Layers and Highlight and remembers the settings. Removing a layer clears a scenario that depends on it.

Select **Architecture** for a count of workflows and roles, outcomes and possible writes. The inspector describes declared permissions and inputs. Effective access depends on runner integrations and repository settings.

**List view** opens by default on phones. Choose **Browse** for navigation and **Diagram** to see the canvas. Scroll or drag through the diagram, jump with the minimap or choose **Fit width** or **Fit**. The panel buttons toggle navigation and the inspector. **Focus canvas** hides both. SVG export works from the list and the diagram.

### Share a view

Copy the address bar to share a view, node, scenario visit, expanded phases, workflow steps, highlight, layers and style. Browser Back returns to the previous orchestration or canvas. Zoom and pinned edges stay local. Old `phases.html` bookmarks open the corresponding main Explorer view. Older section and node links still select Full graph.

Single path and By actor are available for comparison on delivery guides with `?experimental=1`. Ordinary Single path links resolve to the same scenario in Full graph, including repeated visits. By actor links default to phase grouping.

## Follow a delivery scenario

- In [Issue to PR](https://lirantal.github.io/oss-factory/?view=journey&mode=phases&example=normal), follow **Reuse a posted design** through intake, scope and triage. The supervisor sends a design link to Create PR from Design. A draft can trigger CI. The worker implements, validates and finalizes the PR before Code Review.
- In [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready&mode=map&example=patch), follow **Fork patch**. The contributor must apply the patch before review can resume. A ready result leaves the PR open.
- In [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge&mode=phases&example=stale&step=9&node=review), start at the second Code Review visit. Switch to Full graph to see why a new head needs fresh review and verification.

[Phase definitions](../spec/phases.json) group existing workflows. Issue to PR combines Scope with Triage and includes the separate security check inside Review. Select **Review** to compare how each delivery parent handles a clean review, a push and the fix budget. Standalone requests show intake, an optional scope check and one worker. Standalone review never inherits a fixer.

## Compare PR lifecycle layers

Open [Issue to PR · Delivery](https://lirantal.github.io/oss-factory/?view=journey&section=delivery&layers=factory,ci,governance,post), [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready&layers=factory,ci,governance,post) or [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge&layers=factory,ci,governance,post) with all layers shown. Open **Layers** and choose **Show all**. Select individual layers to compare them. The address bar, list and SVG export reflect your selection.

- The factory remains visible. In Issue to PR, Full graph offers layers under Delivery and Overview. Opening a PR can start repository checks alongside review. Intake and Routing have no PR checks.
- **Repository CI** shows parallel work triggered by repository events. Open **Node CI** for the job steps. Follow **Checks for this head** to the existing readiness or merge decision. Issue to PR has no general CI gate. Trace **New head · refresh evidence** to see why a pushed fix needs fresh checks and review.
- **GitHub governance** separates reviewer assignment from approval and branch requirements. The reference had CODEOWNERS and no active protection on main. Its independent squash automation is described under **Merge eligibility**.
- **After merge** begins with a confirmed merge. Ready leaves the PR open. Main pushes drive CI and release evaluation. The separate merged-PR scan remains limited to Paperlens and event delivery during an active orchestration is unresolved ([#10](https://github.com/lirantal/oss-factory/issues/10)).

[The shared desired state](../spec/pr-lifecycle.json) uses a pinned Paperlens example. Update it when the intended standard changes. There is no per-repository inventory or background synchronization. For example, pre-merge security checks are a proposed addition. Layer selection changes only the illustration and cannot impose or waive a check. Verify actual repository rules and run evidence separately.

## Color and Pencil diagrams

**Color** is the default. Choose **Pencil** beside **Export SVG** for a monochrome diagram with handwritten labels. Full graph adds hatched shadows. The current style follows the diagram link, so adding `&style=pencil` to a view URL opens it in Pencil mode. Toggling styles preserves zoom, section and trace progress.

Export saves the whole visible section in the selected style, including highlighted paths. Pencil files end in `-pencil.svg` and embed the unmodified [Patrick Hand typeface](https://github.com/google/fonts/tree/main/ofl/patrickhand) and its [SIL Open Font License](fonts/OFL.txt). The static build packages them in `pencil.js` for offline use. Open the SVG in a browser to see the embedded font and paper grain. Some vector editors substitute fonts or skip SVG filters.

## Trace one standalone job

Search for `needs-requirements` and select **Generate Requirements** under **Orchestrations → Standalone**. The label and `/requirements` command lead to the same intake workflow. Choose the authorized label example under **Scenario** and advance through the worker to the expected issue update. Switch to the denied example and confirm the path stops before the worker. The supervisor still controls the second step.

## Rebuild locally

From the repository root:

```sh
python3 explorer/build.py
python3 explorer/tests/build_test.py
node explorer/tests/graph_test.cjs
python3 -m http.server 8080 --directory explorer/dist
```

Open `http://localhost:8080/`. For an interactive regression check after building, run `python3 explorer/tests/browser_test.py` with Chrome or Chromium installed. Set `CHROME` to the executable path if needed. This check uses a temporary browser profile, a loopback server and a copy of the static files. It exercises all orchestrations, visits, links, responsive controls and SVG export.

The build itself needs Python 3 and uses the standard library. Node is for checking the compiled graph. The ignored `explorer/dist/` contains the complete deployable static artifact. Set `--output` to build to a different clean directory or `--spec` to preview another copy of the portable manifest. Identical inputs produce identical files.

## Spec and templates

- `build.py` projects the public spec into browser data. It exposes workflow names and steps, trigger predicates, agent role names, orchestration entries and route rules, and selected display policies.
- `templates/relationships.js` joins direct step assignments to allowed workers and authorization handoffs using portable IDs. The agent and workflow inspectors share this lookup.
- `templates/flows.js` lays out the guided Issue to PR, PR to Ready, PR to Merge and security views. The catalog and the **View declared routes** graphs are generated from the spec. The three orchestration guides use authored layouts with paths tied to the spec.
- `templates/swimlanes.js` defines shared scenario visits and responsive layout. It projects cards and transitions from `templates/full-lanes.js`. Keep lifecycle examples in `templates/pr-layers.js` so parallel jobs retain independent edges.
- `templates/canvas-model.js` maps workflow identities to graph nodes, scenario visits and phase groups. Keep grouping and step descriptions in `templates/phase-model.js` and explanations of conditions, shortcuts and stops in `templates/phase-details.js`.
- `templates/canvas.js` renders expandable Phases. `templates/phases.js` draws Route map, including the curated Issue to PR station layout. Keep station order and shortcuts aligned with the Issue guide. Other maps use declared links. `templates/phases.html` redirects older bookmarks within the same published or candidate build.
- `templates/components.js` classifies execution from spec step kinds, groups cards by responsibility and describes workflow effects and branch conditions. Review these descriptions alongside [the workflow catalog](../docs/WORKFLOWS.md) when behavior changes. The build projects only the scope and permission lists from credential bindings.
- `templates/app.js` implements the inspector, trace controls, view links, route highlighting, zoom and pan, and SVG export. Use `?view=merge` for a direct link to PR to Merge.
- `templates/index.html` and `templates/styles.css` provide the shell and visual design.

## Review Explorer changes in a pull request

Workflow execution steps, trigger predicates, catalog entries, and declared routes rebuild from the spec. In each guided orchestration, the **Factory contract** check verifies that every declared route has a connected path, including labeled and command entry points and the first workflow. A missing or stale route fails the check with its source, destination, and condition.

When a PR adds, removes, or changes a route in a guided orchestration, update its diagram in `templates/flows.js` in the same PR. Update the route mapping with the exact spec condition and the ordered diagram nodes that show that path. Update the visible condition, handoff, and affected examples as needed. Use the same process for a changed entry or new workflow in an existing guide. Ordinary execution steps appear in the workflow inspector automatically.

After the checks pass, download **workflow-explorer-preview** from the PR’s **Factory contract** Actions run. Extract it and run `python3 -m http.server 8080 --directory <extracted-directory>` to inspect the interactive diagram before merging.

A change merged into `main` rebuilds the Explorer and publishes the resulting artifact. The GitHub Actions deployment history links it to the commit. A failed check prevents that run from deploying. Use the repository history and the spec to investigate drift. The Pages artifact contains only Explorer assets, not native workflow exports or the full factory manifest.
