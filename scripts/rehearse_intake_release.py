"""Rehearse registration, projection and pin refresh for one split intake release."""
import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile

from compile_intake_security import ADAPTER, ROOT, candidates, qualify, read
from environment import build as environment
from fac_plan import digest
from overcut_projection import id_map, project_workflow
from review_phase import INTAKE_STEPS, resolve
from review_impact import dependency_fingerprints
from role_inventory import FIELDS
from sync_overcut import sync, write


TOKEN = "GITHUB_INTAKE_SECURITY_READ_TOKEN"
ALIAS = "intake-security-read"
KINDS = ("agents", "workflows", "orchestrations")


def binding_plan():
    registration = read(ADAPTER / "intake-registration.json")
    versions = qualify(ROOT, read(ADAPTER / "index.json"))["versions"]
    changed = ("pr-to-ready", "pr-to-merge", "assess-repository-scope", "verify-ci", "deliver-fork-fix")
    return dict(agentId=registration["agentId"], workerIds=registration["workflowIds"],
                validatorVersion=1, versions={key: versions[key] + 1 for key in changed})


def review_pins(root, baseline, bundle):
    path = root / "adapters/overcut/review-ownership.json"
    pins = read(path)
    for key, parent in pins["parents"].items():
        original = baseline[key]["orchestration"]["definition"]["instructions"]
        proposed = bundle["orchestrations"][key]["export"]["orchestration"]["definition"]["instructions"]
        for slot in parent["slots"]:
            text = original[slot["start"]:slot["end"]]
            if (not text or sha256(text.encode()).hexdigest() != slot["sha256"]
                    or proposed.count(text) != 1):
                raise ValueError(f"{key}: intake release changed owned Review text")
            slot["start"] = proposed.index(text)
            slot["end"] = slot["start"] + len(text)
    write(path, pins)


def register(root, bundle, role, registration):
    adapter, folder = root / "adapters/overcut", root / "spec"
    index, spec, environment_intent, roles, tasks, phases, ownership = [
        read(path) for path in (adapter / "index.json", folder / "factory.json", folder / "environment.json",
                                folder / "roles.json", folder / "role-tasks.json", folder / "phases.json",
                                adapter / "field-ownership.json")]
    policy = read(folder / "intake-security.json")
    role_key = policy["assessor"]["key"]
    new_agent = dict(file=f"agents/{role_key}.json", sourceId=registration["agentId"],
                     usedBy=[INTAKE_STEPS[1]], requiredForRebuild=True)
    index["agents"][role_key] = new_agent
    spec["agents"][role_key] = dict(name=role["name"], usedBy=new_agent["usedBy"])
    write(adapter / new_agent["file"], role)
    roles["roles"][role_key] = dict(name=role["name"], description=role["description"],
                                   baseRole="custom", model="project-default",
                                   instructions=role["additionalInstructions"],
                                   explicit=dict(tools=[], skills=[], integrations=[], credentials=[]))
    tasks["workflows"][INTAKE_STEPS[1]] = [dict(key="assess", kind="agent", role=role_key)]
    environment_intent["activation"]["agents"][role_key] = True
    ownership["fields"] += [dict(surface="export", section="agents", key=role_key,
                                 path="/" + field, mode="shadow") for field in FIELDS]
    ownership["fields"].append(dict(surface="export", section="workflows", key=INTAKE_STEPS[1],
                                    path="/workflow/definition/steps", mode="shadow"))
    spec["credentials"].append(dict(key=TOKEN, scope="selected repositories and advisory intake targets",
                                    readWrite=[], read=["issues", "metadata", "pull_requests", "repository_advisories"]))
    environment_intent["credentials"][ALIAS] = [INTAKE_STEPS[0], INTAKE_STEPS[2]]
    for phase, row in policy["workflows"].items():
        key = row["key"]
        observed = bundle["workflows"][key]
        if observed["sourceId"] != registration["workflowIds"][phase]:
            raise ValueError("Intake workflow ID does not match registration")
        meta = dict(file=f"workflows/{key}.json", exportedName=row["name"], sourceId=observed["sourceId"],
                    publishedVersionId=observed["publishedVersionId"],
                    agents=[role_key] if phase == "assess" else [],
                    secrets=[] if phase == "assess" else [TOKEN], standaloneFilterIntentionallyImpossible=True)
        index["workflows"][key] = meta
        spec["workflows"][key] = project_workflow(observed["export"], meta, id_map(index["agents"]))
        environment_intent["activation"]["workflows"][key] = True
        write(adapter / meta["file"], observed["export"])
    phases["definitions"]["scope"]["workflows"][:0] = INTAKE_STEPS
    for key in policy["parents"]:
        first = "advisory-bind" if key == "advisory-intake" else "assess-repository-scope"
        spec["orchestrations"][key]["routes"][:0] = [
            {"from": INTAKE_STEPS[0], "to": INTAKE_STEPS[1], "when": "ready"},
            {"from": INTAKE_STEPS[1], "to": INTAKE_STEPS[2], "when": "sealed"},
            {"from": INTAKE_STEPS[2], "to": first, "when": "clear-current-assessment"},
        ]
    lock = read(adapter / "environment-baseline.json")
    lock["credentialNames"][ALIAS] = TOKEN
    for path, data in ((adapter / "index.json", index), (adapter / "field-ownership.json", ownership),
                       (adapter / "environment-baseline.json", lock), (folder / "factory.json", spec),
                       (folder / "environment.json", environment_intent), (folder / "phases.json", phases),
                       (folder / "role-tasks.json", tasks), (folder / "roles.json", roles)):
        write(path, data)


def refresh_pins(root, bundle, versions):
    adapter = root / "adapters/overcut"
    index = read(adapter / "index.json")
    manifest = read(root / "spec/factory.json")
    ownership_path = adapter / "review-ownership.json"
    ownership = read(ownership_path)
    role_path = adapter / "role-baseline.json"
    roles = read(role_path)
    environment_path = adapter / "environment-baseline.json"
    lock = read(environment_path)
    observation_path = adapter / "review-severity-observation.json"
    observations = read(observation_path)
    for kind in KINDS:
        for key, row in index[kind].items():
            if key not in bundle.get(kind, {}) and key in roles[kind]:
                if roles[kind][key]["binding"] != digest(row):
                    raise ValueError(f"Unreviewed inventory change for {key}")
                continue
            sha = sha256((adapter / row["file"]).read_bytes()).hexdigest()
            roles[kind][key] = dict(binding=digest(row), sha256=sha)
            if kind == "orchestrations" and key in ownership["parents"]:
                ownership["parents"][key].update(publishedVersionId=row["publishedVersionId"], sha256=sha)
            if key in observations["versions"]:
                observations["versions"][key].update(number=versions[key],
                    publishedVersionId=row["publishedVersionId"], payload=digest(read(adapter / row["file"])))
    lock.update(captured=index["captured"], indexDigest=digest(index), roleBaselineDigest=digest(roles),
                policy={key: digest(manifest[key]) for key in lock["policy"]},
                activeVersions={kind: {key: row["publishedVersionId"] for key, row in index[kind].items()}
                                for kind in ("workflows", "orchestrations")})
    for path, value in ((ownership_path, ownership), (role_path, roles), (environment_path, lock),
                        (observation_path, observations)):
        write(path, value)


def refresh_review_consumers(root):
    adapter = root / "adapters/overcut"
    index = read(adapter / "index.json")
    spec = read(root / "spec/factory.json")
    phases = read(root / "spec/phases.json")
    graph = resolve(spec, phases)
    path = adapter / "review-dependencies.json"
    lock = read(path)
    lock["fingerprints"] = dependency_fingerprints(graph, index, spec, adapter)
    write(path, lock)
    for name in ("review-workflow", "triage-workflow", "standalone", "standalone-triage"):
        path = adapter / (name + "-baseline.json")
        lock = read(path)
        consumers = [key for key in lock["fingerprints"] if "/" not in key]
        lock["fingerprints"] = dependency_fingerprints({"consumers": consumers}, index, spec, adapter)
        for key, row in lock.get("callers", {}).items():
            binding = index["orchestrations"][key]
            row.update(binding=binding, sha256=sha256((adapter / binding["file"]).read_bytes()).hexdigest())
        write(path, lock)


def modeled_bundle(plan, documents):
    index = read(ADAPTER / "index.json")
    registration = read(ADAPTER / "intake-registration.json")
    registered = {key: registration["workflowIds"][phase]
                  for phase, key in zip(("collect", "assess", "validate"), INTAKE_STEPS)}
    bundle = dict(verifiedDate=index["captured"], workflows={}, orchestrations={})
    for path, archive in documents.items():
        kind, key = path.split("/")
        if kind == "agents":
            continue
        before = index[kind].get(key, {})
        bundle[kind][key] = dict(sourceId=registered.get(key) or before["sourceId"],
                                previousPublishedVersionId=before.get("publishedVersionId"),
                                publishedVersionId="c" + digest(["intake-rehearsal", key])[:24], export=archive)
    return bundle


def project_release(root, bundle, documents, plan):
    if set(bundle) != {"verifiedDate", "workflows", "orchestrations"}:
        raise ValueError("Unexpected release bundle")
    registration = read(root / "adapters/overcut/intake-registration.json")
    role = documents["agents/intake-security-assessor"]
    index = read(root / "adapters/overcut/index.json")
    previous_parents = {key: read(root / "adapters/overcut" / index["orchestrations"][key]["file"])
                        for key in ("issue-to-pr-implementation", "pr-to-ready", "pr-to-merge")}
    for kind in ("workflows", "orchestrations"):
        if {f"{kind}/{key}" for key in bundle[kind]} != {p for p in documents if p.startswith(kind + "/")}:
            raise ValueError(f"Incomplete intake release {kind}")
    register(root, bundle, role, registration)
    review_pins(root, previous_parents, bundle)
    sync(dict(verifiedDate=bundle["verifiedDate"], orchestrations=bundle["orchestrations"],
              workflows={key: row for key, row in bundle["workflows"].items() if key not in INTAKE_STEPS}), root)
    refresh_pins(root, bundle, plan["versions"])
    refresh_review_consumers(root)
    environment(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Copy the validated rehearsal snapshot into a new directory")
    parser.add_argument("--bundle", type=Path, help="Independently verified published export bundle")
    parser.add_argument("--bindings", type=Path, help="Independently verified version numbers and registered IDs")
    args = parser.parse_args()
    if bool(args.bundle) != bool(args.bindings):
        parser.error("Supply both --bundle and --bindings for a published capture")
    if not args.bundle and all(key in read(ADAPTER / "index.json")["workflows"] for key in INTAKE_STEPS):
        from validate import check
        check(ROOT)
        environment(ROOT)
        print("Published split intake snapshot and environment verified.")
        return
    plan = read(args.bindings) if args.bindings else binding_plan()
    documents = candidates(plan)
    bundle = read(args.bundle) if args.bundle else modeled_bundle(plan, documents)
    date.fromisoformat(bundle["verifiedDate"])
    with tempfile.TemporaryDirectory() as area:
        root = Path(area)
        for name in ("adapters", "spec", "skills"):
            shutil.copytree(ROOT / name, root / name)
        project_release(root, bundle, documents, plan)
        if args.output:
            shutil.copytree(root, args.output)
    print("Split intake registration, published export sync, and environment rehearsal passed.")


if __name__ == "__main__":
    main()
