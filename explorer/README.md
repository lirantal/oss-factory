# Workflow Explorer

The public site at [lirantal.github.io/oss-factory](https://lirantal.github.io/oss-factory/) deploys from `main` through GitHub Pages. The build uses [the portable factory spec](../spec/factory.json) and versioned files in [templates](templates/). It takes no runtime credentials or vendor API access.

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
- `templates/flows.js` lays out the guided Issue to PR, PR to Ready, PR to Merge and security views. The catalog and the **View declared routes** graphs are generated from the spec. Update the guided layouts and examples when a policy change needs a different visual explanation.
- `templates/app.js` implements the inspector, trace controls, view links, route highlighting, zoom and pan, and SVG export. Use `?view=merge` for a direct link to PR to Merge.
- `templates/index.html` and `templates/styles.css` provide the shell and visual design.

A change merged into `main` rebuilds the Explorer and publishes the resulting artifact. The GitHub Actions deployment history links it to the commit. A failed check prevents that run from deploying. Use the repository history and the spec to investigate drift. The Pages artifact contains only Explorer assets, not native workflow exports or the full factory manifest.
