# Workflow Explorer

The public site at [lirantal.github.io/oss-factory](https://lirantal.github.io/oss-factory/) deploys from `main` through GitHub Pages. The build uses [the portable factory spec](../spec/factory.json) and versioned files in [templates](templates/). It takes no runtime credentials or vendor API access.

## Navigate the Explorer

Select a view and choose a node to inspect its triggers and connected steps. Press `/` to search by workflow name, command or label. Use **Trace** to walk through an example. Traces are illustrations drawn from the snapshot. They do not run workflows or report live outcomes.

**List view** shows the same visible nodes as the diagram and opens by default on phones. Choose **Browse** for navigation on small screens. Switch to **Diagram** to pin a connection or follow a handoff. **Export SVG** saves the diagram for the current section from either view.

Copy the address bar to share a selection. For example, [inspect the requirements workflow](https://lirantal.github.io/oss-factory/?view=journey&section=routing&node=requirements). Links preserve the view, issue section and selected node. Zoom, pinned edges and trace progress are local.

## Trace one standalone job

Open the workflow catalog, select Generate Requirements, then choose the standalone trace in its inspector. Select the authorized and failed examples. The entry shows both the command and the newly applied label. The successful path shows the intake decision followed by a single worker. The failure example describes the expected stop. The supervisor still controls the second step.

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
