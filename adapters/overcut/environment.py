"""Compare project settings omitted from native exports, using only reviewed local records."""
import re

from fac_environment import SECTIONS, dependencies, impact, resolve
from fac_ownership import read
from fac_plan import digest
from overcut_projection import id_map, ordered_steps, project_orchestration
from review import PROJECT
from review_compare import differences
from role_inventory import inspect


def snapshot(adapter, spec, index, model):
    lock = read(adapter / "environment-baseline.json")
    names = lock["credentialNames"]
    if (type(lock["formatVersion"]) is not int or lock["formatVersion"] != 1
            or lock["projectId"] != PROJECT or index["project"] != spec["projectName"]
            or lock["captured"] != index["captured"] or index["captured"] != spec["verifiedDate"]
            or index["projectRepositoryMode"] != "SELECTED" or lock["indexDigest"] != digest(index)
            or lock["policy"] != {k: digest(spec[k]) for k in ("repositories", "credentials", "identities")}
            or lock["verifiedSelections"] != spec["repositories"]["tested"]
            or names.keys() != model["credentials"].keys()
            or sorted(names.values()) != sorted(r["key"] for r in spec["credentials"])
            or len(set(names.values())) != len(names)):
        raise ValueError("Project, inventory, policy or credential binding drift")
    folder = adapter.parents[1] / "spec"
    pins, _, docs, _ = inspect(adapter, spec, index, read(folder / "roles.json"), read(folder / "role-tasks.json"))
    if digest(pins) != lock["roleBaselineDigest"] or any(d["secrets"] for d in docs["agents"].values()):
        raise ValueError("Changed role pins or agent credential attachment")
    if lock["activeVersions"] != {s: {k: r["publishedVersionId"] for k, r in index[s].items()}
                                  for s in ("workflows", "orchestrations")}:
        raise ValueError("Missing or stale activation evidence")
    ids = id_map(index["workflows"])
    for key, archive in docs["orchestrations"].items():
        if differences(project_orchestration(archive, ids)["entries"], spec["orchestrations"][key]["entries"]):
            raise ValueError("Entry filter drift")
    for name in names.values():
        if not any(name in row["secrets"] for row in index["workflows"].values()):
            raise ValueError("Unbound credential reference")
    return lock, docs


def references(workflows, names, index):
    """Record only the locations of known references. Never interpolate a template or run a step."""
    params = {row["key"]: {} for row in index["parameters"]}
    credentials = {k: {} for k in names}
    for key, doc in workflows.items():
        for step in ordered_steps(doc["workflow"]["definition"]):
            for param in set(re.findall(r"{{params\.([a-z_]+)}}", str(step))):
                if param not in params:
                    raise ValueError("Unbound parameter reference")
                params[param].setdefault(key, []).append(step["id"])
            for alias, name in names.items():
                view = str(step)
                source = step["params"].get("script", "")
                if key == "assess-intake-security" and name == "GITHUB_INTAKE_SECURITY_READ_TOKEN":
                    absent = 'return "GITHUB_INTAKE_SECURITY_READ_TOKEN" not in env'
                    view = view.replace(absent, "")
                    source = source.replace(absent, "")
                if name in view:
                    if step["action"] != "script.run" or name not in source:
                        raise ValueError("Unexpected credential reference outside script")
                    credentials[alias].setdefault(key, []).append(step["id"])
        if sorted(names[a] for a, uses in credentials.items() if key in uses) != sorted(index["workflows"][key]["secrets"]):
            raise ValueError("Script references and workflow attachments disagree")
    return params, credentials


def native(index, selected, active, params, attachments):
    """Comparison projection only. Native object IDs are scoped to this project."""
    def ids(section, values):
        return {index[section][k]["sourceId"]: v for k, v in values.items()}
    return dict(projectId=PROJECT, repositoryMode=index["projectRepositoryMode"], repositories=selected,
                activation={s: ids(s, active[s]) for s in SECTIONS},
                parameters={p["key"]: dict(default=p["default"], overrides=ids("orchestrations", p["overrides"]))
                            for p in params},
                workflowCredentials=ids("workflows", {k: sorted(v) for k, v in attachments.items()}))


def build(root):
    adapter = root / "adapters/overcut"
    index, spec, model = [read(p) for p in (adapter / "index.json", root / "spec/factory.json",
                                            root / "spec/environment.json")]
    graph = resolve(spec, model)
    lock, docs = snapshot(adapter, spec, index, model)
    names = lock["credentialNames"]
    params, uses = references(docs["workflows"], names, index)
    saved = {s: dict.fromkeys(keys, True) for s, keys in lock["activeVersions"].items()}
    saved["agents"] = {k: v["active"] for k, v in docs["agents"].items()}
    baseline = native(index, lock["verifiedSelections"], saved, index["parameters"],
                      {k: v["secrets"] for k, v in index["workflows"].items()})
    desired = {key: [names[a] for a, rows in model["credentials"].items() if key in rows]
               for key in spec["workflows"]}
    candidate = native(index, graph["selected"], graph["activation"], spec["parameters"], desired)
    paths = differences(baseline, candidate)
    changes = {}
    edges = dependencies(spec)
    for alias, row in graph["credentials"].items():
        before, after = set(uses[alias]), set(row["workflows"])
        row["scriptSteps"] = uses[alias]
        if before != after:
            changes[alias] = dict(added=sorted(after - before), removed=sorted(before - after),
                                  affected=impact(before ^ after, edges))
    graph["parameterSteps"] = params
    graph["repositories"] = model["repositories"]
    graph["inventoryOnly"] = sorted(set(spec["repositories"]["workspaceInventory"]) - set(lock["verifiedSelections"]))
    activation = {s + "/" + k: v for s in SECTIONS for k, v in graph["activation"][s].items() if saved[s][k] != v}
    risks = []
    if baseline["repositories"] != candidate["repositories"]:
        risks.append("repository-selection")
    if activation:
        risks.append("activation")
    if graph["affectedByDeactivation"]:
        risks.append("active-dependent")
    if changes:
        risks.append("credential-access")
    if baseline["parameters"] != candidate["parameters"]:
        risks.append("routing")
    plan = dict(formatVersion=1, mode="shadow", evidence="offline", deployable=False,
                captured=lock["captured"], baselineDigest=digest(baseline), candidateDigest=digest(candidate),
                graphDigest=digest(graph), paths=paths, risks=risks, activationChanges=activation,
                credentialChanges=changes, credentialNames=names,
                sources=dict(repositories="spec/environment.json#/repositories",
                             activation="spec/environment.json#/activation", parameters="spec/factory.json#/parameters",
                             workflowCredentials="spec/environment.json#/credentials"),
                unknown=["immutable-repository-id", "complete-project-selection", "current-activation",
                         "effective-parameter-values", "credential-coverage", "global-injection", "inherited-access"])
    return candidate, graph, plan
