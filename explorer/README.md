# OSS Factory Explorer

The public site at [lirantal.github.io/oss-factory](https://lirantal.github.io/oss-factory/) deploys from `main` through GitHub Pages. The build uses [the portable factory spec](../spec/factory.json) and versioned files in [templates](templates/). It takes no runtime credentials or vendor API access.

## Inventory and relationships

The published manifest supplies workflows, allowed orchestration members, entry points, ordered step participants and a reverse list of workflows for every agent. The snapshot retains unassigned agents with an empty `usedBy` list. Agent keys are portable identifiers. Private instructions, provider IDs, credentials and runner settings stay outside this projection.

Open **Execution steps** in a workflow inspector to see the participants for each step. Under **Other entry points and uses**, a link marked **Authorizes** identifies a workflow that hands off to a delivery orchestration before its first worker. Those links come from the phase bindings and do not extend the allowed workflow list. Routes describe intended transitions, not recorded executions.

For a sync, compare the committed definitions and agent profiles with the [deployment inventory](../adapters/overcut/README.md#deployment-inventory), run `python3 scripts/validate.py`, then rebuild and run both Explorer suites below. Preserve the capture date when the same published versions are rechecked.

## Navigate the Explorer

Under **Orchestrations**, choose a **Delivery** path or a **Standalone** request. Expand **Workflows** to inspect individual components. Search temporarily opens both groups. The workflow inspector links back to the orchestrations that can call it. Use the panel button beside **List view** to hide or restore the inspector on desktop.

Press `/` to search both groups by name, command, label or event. Press Enter to open the first match. Choose a node and follow **What happens next** through the branches. Choose a **Scenario** and use the previous, next and restart buttons. The walkthrough illustrates the snapshot without running any automation. Switch to **Full graph** to see the same step among the alternatives, or choose **All branches** to clear the highlighting.

**List view** shows the same visible nodes as the diagram and opens by default on phones. Choose **Browse** for navigation on small screens. Switch to **Diagram** to pin a connection or follow a handoff. **Export SVG** saves the diagram for the current section from either view.

Copy the address bar to share a selection. For example, [inspect the requirements workflow](https://lirantal.github.io/oss-factory/?view=journey&section=routing&node=requirements). Links preserve the mode, scenario, visit number, grouping, highlight, expanded card, layers, issue section and selection. Existing section and node links open the full graph. Zoom and pinned edges stay local.

## Follow a delivery scenario

[Issue to PR](https://lirantal.github.io/oss-factory/?view=journey), [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready) and [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge) start in **Single path**. Both modes use swimlanes. Pick a scenario and select a step for its incoming evidence and next actions. Step numbers show the order of the example. A card with two numbers in Full graph is visited twice. The legend describes the visible cards and connections. Dashed green lines indicate events and dotted lines carry evidence. Select a line to inspect the transition.

- In Issue to PR, **Reuse a posted design** follows a command through intake, scope and triage. The supervisor sends a design link to Create PR from Design. Opening the draft can trigger CI. The worker implements, validates and finalizes the PR before the supervisor calls Code Review. For a separate `/pr` request, open the standalone trace from the worker inspector.
- In PR to Ready, try [Fork patch](https://lirantal.github.io/oss-factory/?view=ready&path=patch). The contributor needs to apply the patch before review can resume. A ready result leaves the PR open.
- In PR to Merge, try [Head changed](https://lirantal.github.io/oss-factory/?view=merge&path=stale). A fresh review and verification on the new head precede the merge.

Switching to **Full graph** selects **All branches** so you can see the branches, waits and return paths together. Choose a **Scenario** to trace one route, or select **All branches** again to clear the trace. **Highlight** filters component types independently. [Issue to PR Overview](https://lirantal.github.io/oss-factory/?view=journey&mode=full&layers=factory,ci) joins intake, analysis and PR delivery. Follow the design handoff into implementation or the existing PR branch directly to review.

Single paths wrap as the canvas width changes. Desktop diagrams start at a readable scale. Scroll or drag through the lanes, use the minimap to jump to another section, or choose **Fit width** or **Fit** for an overview. The top-left panel button toggles navigation. **Focus canvas** hides both panels. Both modes support list view, Pencil and SVG export.

## Inspect responsibility and evidence

- **By phase** follows delivery from request to outcome. **By actor** groups the same cards by responsibility. A mixed workflow stays together. Select **+** to see the sequence of scripts, agent sessions and repository operations.
- **Highlight** picks out a component category without removing its neighbors. **AI agents** and **Scripts** both include mixed workflows. The count refers to matching cards. **Possible writes** identifies workflows with documented GitHub effects.
- **Architecture** counts distinct workflows and AI roles in the visible section and lists possible outcomes and writes. Select a workflow to see the agent roles, inputs, outputs and next actions. **Permissions and access** describes declared credential scopes. Runner integrations and target repository settings determine effective access.
- Try [the second review after a head change](https://lirantal.github.io/oss-factory/?view=merge&mode=swim&path=stale&step=9&node=again&expand=1). Head A and Head B are illustrative revisions. Previous approval and CI evidence cannot establish readiness on the new head. Switch to **Full graph** to see where the loop returns to Code Review.

## Compare PR lifecycle layers

Open [Issue to PR · Delivery](https://lirantal.github.io/oss-factory/?view=journey&section=delivery&layers=factory,ci,governance,post), [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready&layers=factory,ci,governance,post) or [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge&layers=factory,ci,governance,post) with all layers shown. Open **Layers** and choose **Show all**. Select individual layers to compare them. The address bar, list and SVG export reflect your selection.

- Swimlanes include factory steps by default and show extra layers where they apply to the selected scenario. In the full PR graphs, **OSS Factory** controls the detailed factory path. In the full Issue to PR graph, the factory stays visible and layers are available in Delivery and Overview. Opening a PR can start checks alongside review. Intake and Routing have no PR checks.
- **Repository CI** shows parallel work triggered by repository events. Open **Node CI** for the job steps. Follow **Checks for this head** to the existing readiness or merge decision. Issue to PR has no general CI gate. Trace **New head · refresh evidence** to see why a pushed fix needs fresh checks and review.
- **GitHub governance** separates reviewer assignment from approval and branch requirements. The reference had CODEOWNERS and no active protection on main. Its independent squash automation is described under **Merge eligibility**.
- **After merge** begins with a confirmed merge. Ready leaves the PR open. Main pushes drive CI and release evaluation. The separate merged-PR scan remains limited to Paperlens and event delivery during an active orchestration is unresolved ([#10](https://github.com/lirantal/oss-factory/issues/10)).

[The shared desired state](../spec/pr-lifecycle.json) uses a pinned Paperlens example. Update it when the intended standard changes. There is no per-repository inventory or background synchronization. For example, pre-merge security checks are a proposed addition. Layer selection changes only the illustration and cannot impose or waive a check. Verify actual repository rules and run evidence separately.

## Color and Pencil diagrams

**Color** is the default. Choose **Pencil** beside **Export SVG** for graphite outlines, hatched shadows and paper texture. The legend uses icons in this mode. The current style follows the diagram link, so adding `&style=pencil` to a view URL opens it in Pencil mode. Toggling styles preserves zoom, section and trace progress.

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

Open `http://localhost:8080/`. The build itself needs Python 3 and uses the standard library. Node is for checking the compiled graph. The ignored `explorer/dist/` contains the complete deployable static artifact. Set `--output` to build to a different clean directory or `--spec` to preview another copy of the portable manifest. Identical inputs produce identical files.

## Spec and templates

- `build.py` projects the public spec into browser data. It exposes workflow names and steps, trigger predicates, agent role names, orchestration entries and route rules, and selected display policies.
- `templates/flows.js` lays out the guided Issue to PR, PR to Ready, PR to Merge and security views. The catalog and the **View declared routes** graphs are generated from the spec. The three orchestration guides use authored layouts with paths tied to the spec.
- `templates/swimlanes.js` defines shared scenario visits and responsive layout. It projects cards and transitions from `templates/full-lanes.js`. Keep lifecycle examples in `templates/pr-layers.js` so parallel jobs retain independent edges.
- `templates/components.js` classifies execution from spec step kinds, groups cards by responsibility and describes workflow effects and branch conditions. Review these descriptions alongside [the workflow catalog](../docs/WORKFLOWS.md) when behavior changes. The build projects only the scope and permission lists from credential bindings.
- `templates/app.js` implements the inspector, trace controls, view links, route highlighting, zoom and pan, and SVG export. Use `?view=merge` for a direct link to PR to Merge.
- `templates/index.html` and `templates/styles.css` provide the shell and visual design.

## Review Explorer changes in a pull request

Workflow execution steps, trigger predicates, catalog entries, and declared routes rebuild from the spec. In each guided orchestration, the **Factory contract** check verifies that every declared route has a connected path, including labeled and command entry points and the first workflow. A missing or stale route fails the check with its source, destination, and condition.

When a PR adds, removes, or changes a route in a guided orchestration, update its diagram in `templates/flows.js` in the same PR. Update the route mapping with the exact spec condition and the ordered diagram nodes that show that path. Update the visible condition, handoff, and affected examples as needed. Use the same process for a changed entry or new workflow in an existing guide. Ordinary execution steps appear in the workflow inspector automatically.

After the checks pass, download **workflow-explorer-preview** from the PR’s **Factory contract** Actions run. Extract it and run `python3 -m http.server 8080 --directory <extracted-directory>` to inspect the interactive diagram before merging.

A change merged into `main` rebuilds the Explorer and publishes the resulting artifact. The GitHub Actions deployment history links it to the commit. A failed check prevents that run from deploying. Use the repository history and the spec to investigate drift. The Pages artifact contains only Explorer assets, not native workflow exports or the full factory manifest.

## Explore an orchestration by phase

The default diagram still opens in Single path. Choose [Nested canvas](https://lirantal.github.io/oss-factory/phases.html) to open multiple phases, expand workflows and inspect individual steps. Use **All step types** to filter by script, agent, agent session or repository action. The filter preserves the original step numbers. Select a workflow to follow its outgoing branches in the inspector. Expand a stop condition to read the outcome.

[Route map](https://lirantal.github.io/oss-factory/phases.html#map) highlights example paths. Select a station to open its workflow. The map simplifies routing and omits some stops and retries.

[Phase definitions](../spec/phases.json) group the three delivery paths and identify the workflow that authorizes each one. These are logical groups inside the existing supervisor. Select **Review** and follow the comparison links to see how each parent handles a clean review or a push. Standalone paths show their own intake, optional scope check and single worker. Standalone review never inherits a fixer.

The snapshot supplies membership, step order, execution kinds and declared transitions. The Issue to PR layout combines Scope with Triage and shows the separate security check inside the Review panel. Its map uses curated example paths. Other maps show declared transitions, selectable one at a time. Use the inspector for stop conditions. Keep the authored layout, conditional outcomes and examples in `phases.js` and the step explanations in `phase-model.js` aligned with the spec and supervisor instructions.
