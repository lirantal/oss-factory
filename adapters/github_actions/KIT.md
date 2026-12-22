# FaC standalone portability kit

Run from the extracted folder on macOS or Linux with Python 3.11+ and Ruby with its JSON and Psych libraries.

```sh
python3 -I -B adapters/github_actions/reproduce.py
```

The command resolves the two jobs from the reduced manifest, checks their recorded YAML, executes the Python step bodies in local subprocesses and compares every result and ordered path. Look for 30 Review cases, 24 Triage cases, `"bound": false` and `"deployable": false`. A mismatch exits with an error. No sign-in or network access is needed.

Inspect the cases under `spec/` and the two inert workflows in `adapters/github_actions/snapshots/`. The examples operate on synthetic evidence only. A successful trace cannot authorize a real request, attest to permissions or post a review. There is no dispatch directory, deployment command or destination binding. Leave `destination.json` unbound.
