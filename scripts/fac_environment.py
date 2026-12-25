"""Resolve portable project settings, dependency impact and explicit repository opt-in."""
import re

from fac_plan import closure

SECTIONS = ("workflows", "orchestrations", "agents")
ROUTE = "standalone_intake_route"
LABELS = "issue_to_pr_manages_routing_labels"
# Direct event authorizers signal these parents through labels, outside the worker lists.
HANDOFFS = {"github-issue-intake": "issue-to-pr-implementation",
            "authorize-pr-to-ready": "pr-to-ready", "authorize-pr-to-merge": "pr-to-merge"}


def parameters(rows, parents):
    expected = {ROUTE: ("issue-to-pr", {k: k.removeprefix("standalone-") for k in parents
                                        if k.startswith("standalone-")}),
                LABELS: ("false", {"issue-to-pr-implementation": "true"}),
                "review_fix_scope": ("unbound", {"pr-to-ready": "ready-high", "issue-to-pr-implementation": "existing",
                                                 "pr-to-merge": "existing", "standalone-fix-review": "existing"})}
    if not isinstance(rows, list) or len(rows) != len(expected) or {r["key"] for r in rows} != expected.keys():
        raise ValueError("Missing or ambiguous project parameter")
    effective = {k: {} for k in ["direct", *parents]}
    for row in rows:
        key = row["key"]
        if (set(row) != {"key", "default", "overrides"} or
                (row["default"], row["overrides"]) != expected[key] or row["overrides"].keys() - parents.keys()):
            raise ValueError("Unsafe routing default or override")
        for context, values in effective.items():
            override = context in row["overrides"]
            values[key] = dict(value=row["overrides"].get(context, row["default"]),
                               source="override" if override else "default")
    return effective


def dependencies(spec):
    edges = {}
    for key, row in spec["workflows"].items():
        for agent in row["agents"]:
            edges.setdefault("agents/" + agent, []).append("workflows/" + key)
    for key, row in spec["orchestrations"].items():
        for worker in row["workflows"]:
            edges.setdefault("workflows/" + worker, []).append("orchestrations/" + key)
    for worker, parent in HANDOFFS.items():
        if not spec["workflows"][worker]["triggers"] or parent not in spec["orchestrations"]:
            raise ValueError("Missing direct entry or handoff")
        edges.setdefault("workflows/" + worker, []).append("orchestrations/" + parent)
    return edges


def impact(workflows, edges):
    resources = closure(["workflows/" + w for w in workflows], edges)
    return dict(workflows=sorted(workflows), parents=[r.split("/")[1] for r in resources
                                                    if r.startswith("orchestrations/")])


def scan_entries(spec):
    scope = spec["repositories"]["securityScanScope"]
    counts = {}
    for key, parent in spec["orchestrations"].items():
        if not key.startswith("standalone-security-"):
            continue
        counts[key] = len(parent["entries"])
        for entry in parent["entries"]:
            rules = entry["filter"]["and"]
            required = [dict(field="repository", operator="equals", value=scope["repository"])]
            if key == "standalone-security-scan-merged":
                required.append(dict(field="pr.baseBranch", operator="equals", value=scope["baseBranch"]))
            if not all(rule in rules for rule in required):
                raise ValueError("Missing repository or base branch restriction")
    if counts != {"standalone-security-scan": 1, "standalone-security-scan-merged": 1,
                  "standalone-security-verify": 2}:
        raise ValueError("Unexpected security entry coverage")
    return counts


def resolve(spec, model):
    if (set(model) != {"formatVersion", "repositoryMode", "repositories", "activation", "credentials"}
            or type(model["formatVersion"]) is not int or model["formatVersion"] != 1
            or model["repositoryMode"] != "selected" or spec["repositories"]["projectAccess"] != "selected"):
        raise ValueError("Expected selected repository access")
    inventory = spec["repositories"]
    repos = model["repositories"]
    if not isinstance(repos, dict) or not repos:
        raise ValueError("Missing repository decisions")
    selected = []
    seen = set()
    merge_base = spec["merge"]["baseBranch"]
    for key, row in repos.items():
        if (not re.fullmatch("[a-z0-9-]+", key) or set(row) != {"repository", "baseBranch", "optIn"}
                or type(row["optIn"]) is not bool or row["repository"] not in inventory["workspaceInventory"]
                or row["repository"].casefold() in seen
                or not isinstance(row["baseBranch"], str) or not row["baseBranch"]
                or (merge_base != "repository-default" and row["baseBranch"] != merge_base)):
            raise ValueError("Ambiguous or unsupported repository identity")
        seen.add(row["repository"].casefold())
        if row["optIn"]:
            if row["repository"] not in inventory["tested"]:
                raise ValueError("Unverified repository requires separate onboarding")
            selected.append(row["repository"])
    active = model["activation"]
    if set(active) != set(SECTIONS) or any(
            active[k].keys() != spec[k].keys() or any(type(v) is not bool for v in active[k].values())
            for k in SECTIONS):
        raise ValueError("Activation must cover exactly the indexed resources")
    edges = dependencies(spec)
    enabled = {section + "/" + k for section in SECTIONS for k, v in active[section].items() if v}
    disabled = [section + "/" + k for section in SECTIONS for k, v in active[section].items() if not v]
    affected = sorted(enabled.intersection(closure(disabled, edges)))
    credentials = model["credentials"]
    if not isinstance(credentials, dict) or not credentials:
        raise ValueError("Missing credential bindings")
    for alias, workers in credentials.items():
        if (not re.fullmatch("[a-z][a-z-]+", alias) or not isinstance(workers, list)
                or len(workers) != len(set(workers)) or set(workers) - spec["workflows"].keys()):
            raise ValueError("Invalid workflow attachment")
    return dict(selected=sorted(selected), activation=active, affectedByDeactivation=affected,
                scanEntries=scan_entries(spec), scanScope=inventory["securityScanScope"],
                effectiveParameters=parameters(spec["parameters"], spec["orchestrations"]),
                credentials={k: impact(v, edges) for k, v in credentials.items()},
                directEntries=sorted(k for k, w in spec["workflows"].items() if w["triggers"]))
