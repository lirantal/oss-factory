# OSS Factory Explorer

The public site at [lirantal.github.io/oss-factory](https://lirantal.github.io/oss-factory/) deploys from `main` through GitHub Pages. The build uses [the portable factory spec](../spec/factory.json) and versioned files in [templates](templates/). It takes no runtime credentials or vendor API access.

## Navigate the Explorer

Open **Orchestrations** for the three delivery paths. Open **Workflows** to inspect individual jobs and trace standalone requests. The workflow inspector links back to the orchestrations that can call it. Use the panel button beside **List view** to hide or restore the inspector on desktop.

Press `/` to search both groups by name, command, label or event. Press Enter to open the first match. Choose a node and follow **What happens next** through the branches. Use **Scenario** for a single path or **Full graph** and **Trace** to walk through an example among all branches. Traces are illustrations drawn from the snapshot. They do not run workflows or report live outcomes.

**List view** shows the same visible nodes as the diagram and opens by default on phones. Choose **Browse** for navigation on small screens. Switch to **Diagram** to pin a connection or follow a handoff. **Export SVG** saves the diagram for the current section from either view.

Copy the address bar to share a selection. For example, [inspect the requirements workflow](https://lirantal.github.io/oss-factory/?view=journey&section=routing&node=requirements). Links preserve the mode, scenario, layers, issue section and selected node. Existing section and node links open the full graph. Zoom, pinned edges and trace progress are local.

## Follow a delivery scenario

[Issue to PR](https://lirantal.github.io/oss-factory/?view=journey), [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready) and [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge) start in **Single path**. Both modes use swimlanes. Pick a scenario and select a step for its incoming evidence and next actions. Factory work moves across a row. Dashed lines connect GitHub events and check results.

- In Issue to PR, **Reuse a posted design** follows a command through intake, scope and triage. The supervisor sends a design link to Create PR from Design. Opening the draft can trigger CI. The worker implements, validates and finalizes the PR before the supervisor calls Code Review. For a separate `/pr` request, open the standalone trace from the worker inspector.
- In PR to Ready, try [Fork patch](https://lirantal.github.io/oss-factory/?view=ready&path=patch). The contributor needs to apply the patch before review can resume. A ready result leaves the PR open.
- In PR to Merge, try [Head changed](https://lirantal.github.io/oss-factory/?view=merge&path=stale). A fresh review and verification on the new head precede the merge.

**Full graph** keeps the same lane colors and expands the branches, waits and return paths. [Issue to PR Overview](https://lirantal.github.io/oss-factory/?view=journey&mode=full&layers=factory,ci) joins intake, analysis and PR delivery. Follow the design handoff into implementation or the existing PR branch directly to review.

Desktop diagrams open at **Fit width**. Scroll or drag through the lanes, pinch or use the zoom controls for detail, and choose **Fit** to see the entire graph. Select an edge to pin its route. **Single path** restores the previous scenario. Both modes support list view, Pencil and SVG export. The paths are examples, not live run history.

## Compare PR lifecycle layers

Open [Issue to PR · Delivery](https://lirantal.github.io/oss-factory/?view=journey&section=delivery&layers=factory,ci,governance,post), [PR to Ready](https://lirantal.github.io/oss-factory/?view=ready&layers=factory,ci,governance,post) or [PR to Merge](https://lirantal.github.io/oss-factory/?view=merge&layers=factory,ci,governance,post) with all layers shown. From the original factory guide, choose **Show all**. Select individual layers to compare them. The address bar, list and SVG export reflect your selection.

- Swimlanes include factory steps by default and show extra layers where they apply to the selected scenario. In the full PR graphs, **OSS Factory** controls the detailed factory path. In the full Issue to PR graph, the factory stays visible and layers are available in Delivery and Overview. Opening a PR can start checks alongside review. Intake and Routing have no PR checks.
- **Repository CI** shows parallel work triggered by repository events. Open **Node CI** for the job steps. Follow **Checks for this head** to the existing readiness or merge decision. Issue to PR has no general CI gate. Trace **New head · refresh evidence** to see why a pushed fix needs fresh checks and review.
- **GitHub governance** separates reviewer assignment from approval and branch requirements. The reference had CODEOWNERS and no active protection on main. Its independent squash automation is described under **Merge eligibility**.
- **After merge** begins with a confirmed merge. Ready leaves the PR open. Main pushes drive CI and release evaluation. The separate merged-PR scan remains limited to Paperlens and event delivery during an active orchestration is unresolved ([#10](https://github.com/lirantal/oss-factory/issues/10)).

[The shared desired state](../spec/pr-lifecycle.json) uses a pinned Paperlens example. Update it when the intended standard changes. There is no per-repository inventory or background synchronization. For example, pre-merge security checks are a proposed addition. Layer selection changes only the illustration and cannot impose or waive a check. Verify actual repository rules and run evidence separately.

## Color and Pencil diagrams

**Color** is the default. Choose **Pencil** beside **Export SVG** for graphite outlines, hatched shadows and paper texture. The legend uses icons in this mode. The current style follows the diagram link, so adding `&style=pencil` to a view URL opens it in Pencil mode. Toggling styles preserves zoom, section and trace progress.

Export saves the whole visible section in the selected style, including highlighted paths. Pencil files end in `-pencil.svg` and embed the unmodified [Patrick Hand typeface](https://github.com/google/fonts/tree/main/ofl/patrickhand) and its [SIL Open Font License](fonts/OFL.txt). The static build packages them in `pencil.js` for offline use. Open the SVG in a browser to see the embedded font and paper grain. Some vector editors substitute fonts or skip SVG filters.

## Trace one standalone job

Search for `needs-requirements` and select **Generate Requirements** under **Workflows**. In the inspector, select **Trace Standalone Generate Requirements**. The label and `/requirements` command lead to the same intake workflow. Choose the authorized label example under **Trace** and advance through the worker to the expected issue update. Switch to the denied example and confirm the path stops before the worker. The supervisor still controls the second step.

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
- `templates/app.js` implements the inspector, trace controls, view links, route highlighting, zoom and pan, and SVG export. Use `?view=merge` for a direct link to PR to Merge.
- `templates/index.html` and `templates/styles.css` provide the shell and visual design.

## Review Explorer changes in a pull request

Workflow execution steps, trigger predicates, catalog entries, and declared routes rebuild from the spec. In each guided orchestration, the **Factory contract** check verifies that every declared route has a connected path, including labeled and command entry points and the first workflow. A missing or stale route fails the check with its source, destination, and condition.

When a PR adds, removes, or changes a route in a guided orchestration, update its diagram in `templates/flows.js` in the same PR. Update the route mapping with the exact spec condition and the ordered diagram nodes that show that path. Update the visible condition, handoff, and affected examples as needed. Use the same process for a changed entry or new workflow in an existing guide. Ordinary execution steps appear in the workflow inspector automatically.

After the checks pass, download **workflow-explorer-preview** from the PR’s **Factory contract** Actions run. Extract it and run `python3 -m http.server 8080 --directory <extracted-directory>` to inspect the interactive diagram before merging.

A change merged into `main` rebuilds the Explorer and publishes the resulting artifact. The GitHub Actions deployment history links it to the commit. A failed check prevents that run from deploying. Use the repository history and the spec to investigate drift. The Pages artifact contains only Explorer assets, not native workflow exports or the full factory manifest.
