"""Build the scope passage release and update receipt version bindings."""
import argparse
import ast
import json
from pathlib import Path

from compile_intake_security import ADAPTER, ROOT, read, step_script
from pr_delivery_candidate import FINAL, replace
from review_severity_pins import FORK, SCOPE, VERIFY, qualify
from scope_candidate import compose

PROGRESS = "check-issue-progress"
TRIAGE = "assess-preclassified-issue"
RELEASE = (SCOPE, VERIFY, FORK, FINAL, PROGRESS, TRIAGE)


def binding(script, name):
    prefix = name + " = "
    line, = [line for line in script.splitlines() if line.startswith(prefix)]
    return line, ast.literal_eval(line[len(prefix):])


def compose_release(root, index, versions):
    adapter = root / "adapters/overcut"
    if set(versions) != set(RELEASE) or any(type(v) is not int for v in versions.values()):
        raise ValueError("Supply exact publication numbers for the full scope passage release")
    before = qualify(root, index)["versions"]
    docs = {key: read(adapter / index["workflows"][key]["file"]) for key in RELEASE}
    final = step_script(docs[FINAL], "verify-and-merge")
    before[FINAL] = int(binding(final["script"], "MERGE_FINAL_VERSION")[1])
    _, checkpoint = binding(step_script(docs[PROGRESS], "progress")["script"], "PROGRESS_WORKFLOWS")
    for key, pin in ((PROGRESS, "progress"), (TRIAGE, "triage")):
        current = checkpoint[pin][1]
        before[key] = current[-1] if isinstance(current, tuple) else current
    if "PASSAGE_ID" in step_script(docs[SCOPE], "decide")["env"]:
        if versions != {key: before[key] for key in RELEASE}:
            raise ValueError("Scope passage release already published. Supply the committed version numbers.")
        return docs
    if any(versions[key] <= before[key] for key in RELEASE):
        raise ValueError("Scope passage release versions must advance")
    docs.update(compose(root, index, {key: versions[key] for key in (SCOPE, VERIFY, FORK)}, passage_ids=True))

    verify = step_script(docs[VERIFY], "verify")
    for params in (verify, final):
        for constant, key in (("MERGE_CI_VERSION", VERIFY), ("MERGE_FORK_VERSION", FORK)):
            old = f"{constant} = {str(before[key])!r}"
            params["script"] = replace(params["script"], old, f"{constant} = {str(versions[key])!r}")
        line, _ = binding(params["script"], "MERGE_FINAL_VERSION")
        params["script"] = replace(params["script"], line, f"MERGE_FINAL_VERSION = {str(versions[FINAL])!r}")
    line, history = binding(verify["script"], "HISTORY_FORK_VERSIONS")
    verify["script"] = replace(verify["script"], line,
                               f"HISTORY_FORK_VERSIONS = {history + (str(versions[FORK]),)!r}")

    for key in (PROGRESS, TRIAGE):
        for step in docs[key]["workflow"]["definition"]["steps"]:
            params = step["params"]
            if step["action"] != "script.run":
                continue
            line, pins = binding(params["script"], "PROGRESS_WORKFLOWS")
            for pin, producer in (("scope", SCOPE), ("progress", PROGRESS), ("triage", TRIAGE)):
                source_id, current = pins[pin]
                accepted = current if isinstance(current, tuple) else (current,)
                if source_id != index["workflows"][producer]["sourceId"] or accepted[-1] != before[producer]:
                    raise ValueError("Scope checkpoint version binding drifted")
                pins[pin] = (source_id, accepted + (versions[producer],))
            params["script"] = replace(params["script"], line, f"PROGRESS_WORKFLOWS = {pins!r}")

    return docs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--versions", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "fac-out/scope-passages")
    args = parser.parse_args()
    index = read(ADAPTER / "index.json")
    versions = read(args.versions)
    drafts = compose_release(ROOT, index, versions)
    output = args.output / "workflows"
    output.mkdir(parents=True, exist_ok=True)
    for key, draft in drafts.items():
        (output / (key + ".json")).write_text(json.dumps(draft, indent=2) + "\n")
    (args.output / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")
