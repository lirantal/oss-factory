"""Portable v1 contract for a project-wide npm default."""
import json


def resolve(root, factory):
    policy = json.loads((root / "spec/run-policy.json").read_text())
    if (set(policy) != {"formatVersion", "groups", "bindings"}
            or type(policy["formatVersion"]) is not int or policy["formatVersion"] != 1
            or policy["groups"] != {"npm-defaults": {"steps": [
                {"key": "configure-npm", "kind": "script", "registryProfile": "dependency-firewall"}]}}
            or policy["bindings"] != [{"key": "npm-at-start", "phase": "start",
                                       "group": "npm-defaults", "scope": "project"}]):
        raise ValueError("Unsupported run policy or registry profile")
    return dict(policy, workflows=sorted(factory["workflows"]),
                callers=sorted(k for k, parent in factory["orchestrations"].items()
                               if parent["workflows"]))
