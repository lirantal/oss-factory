"""Portable v1 contract for a project-wide npm default."""
import json
import re


def stable_key(key):
    return isinstance(key, str) and re.fullmatch("[a-z][a-z0-9-]{0,47}", key)


def resolve(root, factory):
    policy = json.loads((root / "spec/run-policy.json").read_text())
    if (not isinstance(policy, dict) or set(policy) != {"formatVersion", "groups", "bindings"}
            or type(policy["formatVersion"]) is not int or policy["formatVersion"] != 1
            or not isinstance(policy["groups"], dict) or len(policy["groups"]) != 1
            or not isinstance(policy["bindings"], list) or len(policy["bindings"]) != 1):
        raise ValueError("Expected one project default in run policy v1")
    binding, = policy["bindings"]
    group, = policy["groups"]
    if (not stable_key(group) or not isinstance(binding, dict) or not stable_key(binding.get("key"))
            or binding != dict(key=binding["key"], group=group, scope="project", phase="start")):
        raise ValueError("Invalid or unresolved project start binding")
    body = policy["groups"][group]
    if (not isinstance(body, dict) or set(body) != {"steps"}
            or not isinstance(body["steps"], list) or len(body["steps"]) != 1):
        raise ValueError("Expected one setup script")
    step, = body["steps"]
    if (not isinstance(step, dict) or not stable_key(step.get("key"))
            or step != dict(key=step["key"], kind="script", registryProfile="dependency-firewall")):
        raise ValueError("Unsupported run policy step or registry profile")
    return dict(policy, workflows=sorted(factory["workflows"]),
                callers=sorted(k for k, parent in factory["orchestrations"].items()
                               if parent["workflows"]))
