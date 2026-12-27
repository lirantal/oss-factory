"""Resolve GitHub PAT requirements offline. Inputs contain names and policy only."""
import re
from urllib.parse import urlencode

from fac_ownership import read


def check_schema(value, rule, path="github-tokens"):
    """Enforce the closed object, literal and string subset used by this schema."""
    fields = rule.keys() - {"$schema", "title"}
    if fields == {"const"}:
        if type(value) is type(rule["const"]) and value == rule["const"]:
            return
    elif fields == {"type", "pattern"} and rule["type"] == "string":
        if isinstance(value, str) and re.fullmatch(rule["pattern"], value):
            return
    elif (fields == {"type", "properties", "required", "additionalProperties"}
          and rule["type"] == "object" and rule["additionalProperties"] is False
          and set(rule["required"]) == rule["properties"].keys()):
        if isinstance(value, dict) and value.keys() == rule["properties"].keys():
            for key, child in rule["properties"].items():
                check_schema(value[key], child, f"{path}.{key}")
            return
    else:
        raise ValueError(f"Unsupported token schema at {path}")
    raise ValueError(f"Invalid token requirements at {path}")


def resolve(root, spec, graph, names):
    policy = read(root / "spec/github-tokens.json")
    check_schema(policy, read(root / "spec/github-tokens.schema.json"))
    owner = policy["resourceOwner"]
    repos = graph["selected"]
    if any(not re.fullmatch(re.escape(owner) + r"/[A-Za-z0-9_.-]+", repo) for repo in repos):
        raise ValueError("Selected repository outside the GitHub token resource owner")
    inventory = {row["key"]: row for row in spec["credentials"] if row["key"].startswith("GITHUB_")}
    shadow_alias = "intake-security-read"
    shadow_key = policy["tokens"][shadow_alias]["key"]
    expected_keys = {p["key"] for p in policy["tokens"].values()}
    if set(inventory) | {shadow_key} != expected_keys:
        raise ValueError("GitHub credential inventory differs from token profiles")

    intake_workers = ["collect-intake-security", "validate-intake-security"]
    advisory_intake = read(root / "spec/intake-security.json").get("privateAdvisory", {}).get("workflows", {})
    if advisory_intake and all(row["key"] in spec["workflows"] for row in advisory_intake.values()):
        intake_workers = sorted((*intake_workers, advisory_intake["collect"]["key"],
                                 advisory_intake["validate"]["key"]))
    profiles = {}
    for alias, token in policy["tokens"].items():
        key = token["key"]
        attached = sorted(k for k, row in spec["workflows"].items() if key in row["credentials"])
        shadow = alias == shadow_alias and key not in inventory
        if shadow:
            candidate = read(root / "spec/intake-security.json")
            if (candidate["mode"] != "shadow" or candidate["key"] != "assess-intake-security"
                    or attached or alias in names or alias in graph["credentials"]):
                raise ValueError("Intake security token binding drift")
            consumers = sorted(candidate["workflows"][phase]["key"] for phase in ("collect", "validate"))
            if consumers != intake_workers:
                raise ValueError("Unexpected intake credential consumers")
        else:
            consumers = graph["credentials"][alias]["workflows"]
            if names[alias] != key or consumers != attached:
                raise ValueError(f"GitHub token binding drift for {alias}")
        if alias == shadow_alias and consumers != intake_workers:
            raise ValueError("Intake security token must stay isolated to collection and validation")
        profile = profiles[alias] = dict(token, workflows=consumers)
        if shadow:
            profile["mode"] = "shadow"
        if token["type"] == "classic":
            if consumers != ["deliver-fork-fix"]:
                raise ValueError("Classic token must stay isolated to fork delivery")
            continue
        if alias == "ci-approval" and consumers != ["verify-ci"]:
            raise ValueError("CI approval must stay isolated to Verify CI")
        # The saved inventory can describe more access than new tokens require.
        # Never copy those additional grants into the creation form.
        if not shadow:
            row = inventory[key]
            if set(row["readWrite"]) & set(row["read"]):
                raise ValueError(f"Ambiguous GitHub access levels for {alias}")
            if alias == shadow_alias and (row["readWrite"] or set(row["read"]) != set(token["permissions"])):
                raise ValueError("Intake security credential must have exactly the declared read permissions")
            for name, level in token["permissions"].items():
                if name not in row["readWrite" if level == "write" else "read"]:
                    raise ValueError(f"Credential inventory lacks {name} {level} for {alias}")
        selected = repos
        if alias in ("issue-automation", shadow_alias):
            selected = sorted(set(repos).union(spec["repositories"]["advisoryIntake"]))
            if any(not re.fullmatch(re.escape(owner) + r"/[A-Za-z0-9_.-]+", repo) for repo in selected):
                raise ValueError("Advisory repository outside token resource owner")
        profile["selectedRepositories"] = selected
        if selected:
            params = {"name": key, "target_name": owner, **token["permissions"]}
            profile["form"] = "https://github.com/settings/personal-access-tokens/new?" + urlencode(params)
    return dict(deployable=False, resourceOwner=owner, selectedRepositories=repos, tokens=profiles)
