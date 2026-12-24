"""Portable custom event routing and deterministic, offline orchestration rehearsal."""
import json
from pathlib import Path
import re


def load(root=Path(__file__).resolve().parents[1]):
    plan = json.loads((root / "spec/advisory-intake.json").read_text())
    if plan["mode"] != "shadow" or plan["key"] != "advisory-intake":
        raise ValueError("Expected shadow advisory intake")
    trigger = plan["trigger"]
    if trigger != dict(slug="github_advisory_reported_v1", event="repository_advisory",
                       action="reported", resource="repository_advisory.ghsa_id"):
        raise ValueError("Unexpected advisory subscription")
    steps = plan["steps"]
    seen = set()

    def visit(node, path):
        if node in path:
            raise ValueError("Unexpected cycle")
        if node in seen:
            return
        seen.add(node)
        if node in ("declined", "complete"):
            return
        if not steps.get(node):
            raise ValueError("Unknown or empty stage")
        for target in steps[node].values():
            visit(target, path | {node})

    visit("scope", set())
    if seen != set(steps) | {"declined", "complete"}:
        raise ValueError("Incomplete or unreachable advisory route")
    return plan


def route(trigger, event, payload, repo_id, repo):
    """Extract a candidate key only. No payload field grants authority."""
    if not isinstance(payload, dict) or event != trigger["event"] or payload.get("action") != trigger["action"]:
        return None
    source = payload.get("repository")
    if (not isinstance(source, dict) or type(repo_id) is not int or repo_id <= 0
            or type(source.get("id")) is not int or source["id"] != repo_id
            or source.get("full_name") != repo):
        return None
    resource = payload
    for part in trigger["resource"].split("."):
        if not isinstance(resource, dict):
            return None
        resource = resource.get(part)
    if not isinstance(resource, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", resource):
        return None
    return trigger["slug"], repo_id, resource


def confirm(key, advisory):
    """Require an independent, repository-scoped GitHub GET before first claim."""
    return bool(key and re.fullmatch(r"GHSA-(?:[23456789cfghjmpqrvwx]{4}-){2}[23456789cfghjmpqrvwx]{4}", key[2])
                and advisory.get("ghsa_id") == key[2] and advisory.get("state") == "triage"
                and isinstance(advisory.get("submission"), dict)
                and advisory["submission"].get("accepted") is False)


def advance(plan, history, *, release_required):
    """Replay trusted stage receipts. Never call this with webhook body as history."""
    if type(release_required) is not bool:
        raise ValueError("Missing repository release policy")
    stage = "scope"
    for receipt in history:
        if receipt["stage"] != stage or stage not in plan["steps"]:
            raise ValueError("Out-of-order receipt")
        result = receipt["result"]
        if stage == "release" and (result == "exempt") == release_required:
            raise ValueError("Release policy mismatch")
        if stage == "merge":
            head = receipt.get("head")
            if (not isinstance(head, str) or not re.fullmatch("[a-f0-9]{40}", head)
                    or receipt.get("checks_passed_for") != head or receipt.get("merged_head") != head
                    or receipt.get("protections_satisfied") is not True):
                raise ValueError("Missing exact revision merge evidence")
        if stage == "release" and release_required:
            if not receipt.get("version") or receipt.get("contains_fix") is not True:
                raise ValueError("Missing fixed release evidence")
        if result not in plan["steps"][stage]:
            raise ValueError("Unknown outcome")
        stage = plan["steps"][stage][result]
    return stage


def scope_material(files):
    """Select policy text from a trusted default-branch snapshot without executing it."""
    return {path: files[path] for name in ("SECURITY.md", "THREAT_MODEL.md")
            for path in (name, ".github/" + name, "docs/" + name)
            if isinstance(files.get(path), str) and files[path].strip()}


def scope_result(files, decision, citations):
    """Only explicit exclusions grounded in both policies can take the decline route."""
    if decision == "in_scope":
        return decision
    material = scope_material(files)
    if decision != "excluded" or not isinstance(citations, dict):
        return "unclear"
    supported = {Path(path).name for path, excerpt in citations.items()
                 if path in material and isinstance(excerpt, str) and excerpt.strip()
                 and excerpt in material[path]}
    return "excluded" if supported == {"SECURITY.md", "THREAT_MODEL.md"} else "unclear"


def rehearse(plan, payload, repo_id, repo, record, claims):
    """Simulate direct ingress with a caller-owned set of previously claimed cases."""
    trigger = plan["trigger"]
    key = route(trigger, trigger["event"], payload, repo_id, repo)
    if not key or not confirm(key, record):
        return "ignored"
    if key in claims:
        return "duplicate"
    claims.add(key)
    return "scope"
