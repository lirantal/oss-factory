"""Validate the portable factory manifest against the published adapter snapshot."""

import re
import subprocess
import sys
from pathlib import Path

from fac_run_policy import resolve as resolve_run_policy
from fac_events import load as load_advisory
from fac_ownership import read
from fac_environment import resolve as resolve_environment
from fac_github_tokens import resolve as resolve_github_tokens
from fac_standalone import JOBS, resolve as resolve_standalone
from fac_workflow import resolve as resolve_workflow
from fac_review_worker import resolve as resolve_review_worker
from fac_role import resolve_all as resolve_roles
from pr_merge_outcomes import load as load_merge_outcomes
from overcut_projection import id_map, ordered_steps, project_orchestration, project_workflow


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters/overcut"))
from review_ownership import load as load_ownership
from native_advisory import (PRIVATE_DESIGNER, PRIVATE_DESIGNER_MODEL, PRIVATE_DESIGNER_NAME,
                             PRIVATE_DESIGNER_TOOLS, PRIVATE_IMAGE_SERVER,
                             load_native, supervisor, definitions, remediation, continuation)

SECRET_PATTERN = re.compile(
    r"github_pat_[A-Za-z0-9_]{25,}|gh[pousr]_[A-Za-z0-9]{25,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|https://[^/\s]+:[^/\s]+@"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(root=ROOT):
    load_advisory(root)
    adapter = root / "adapters" / "overcut"
    native, plan = load_native(root)
    spec = read(root / "spec" / "factory.json")
    resolve_run_policy(root, spec)
    index = read(adapter / "index.json")
    load_merge_outcomes(root, spec)
    designer = index["agents"].get(PRIVATE_DESIGNER)
    if designer:
        profile = read(adapter / designer["file"])
        require(profile["name"] == PRIVATE_DESIGNER_NAME and profile["active"] is True
                and profile["baseAgentType"] == "Custom" and profile["modelKey"] == PRIVATE_DESIGNER_MODEL
                and set(profile["availableTools"]) == set(PRIVATE_DESIGNER_TOOLS)
                and profile["secrets"] == profile["skills"] == []
                and len(profile["mcpServers"]) == 1 and PRIVATE_IMAGE_SERVER in index["customMcpServers"],
                "Invalid private advisory designer binding")
    bindings = {k: index["workflows"]["advisory-" + k]["sourceId"] for k in native["workers"]}
    parent = supervisor(native, plan, bindings)
    intake = read(root / "spec/intake-security.json")
    registration = read(adapter / "intake-registration.json") if (adapter / "intake-registration.json").exists() else None
    intake_workers = intake["workflows"]
    split = {row["key"] for row in intake_workers.values()} & set(index["workflows"])
    if registration is not None:
        require(set(registration) == {"projectId", "agentId", "workflowIds"}
                and registration["projectId"] == "cmw9m5t5h00ep3s4azldg5b48"
                and registration["workflowIds"].keys() == intake_workers.keys()
                and all(re.fullmatch("[A-Za-z0-9]{8,80}", value)
                        for value in (registration["agentId"], *registration["workflowIds"].values()))
                and len(set([registration["agentId"], *registration["workflowIds"].values()])) == 4,
                "Invalid split intake registration")
    if split:
        from compile_intake_security import apply_intake_parent, guard_advisory_script
        require(registration and split == {row["key"] for row in intake_workers.values()},
                "Partial intake registration")
        require({phase: index["workflows"][row["key"]]["sourceId"] for phase, row in intake_workers.items()}
                == registration["workflowIds"]
                and index["agents"][intake["assessor"]["key"]]["sourceId"] == registration["agentId"],
                "Intake release ID drift")
        apply_intake_parent(parent, index, "advisory-intake", registration["workflowIds"], intake)

    private = intake["privateAdvisory"]
    private_keys = {row["key"] for row in private["workflows"].values()}
    private_gate = bool(private_keys & index["workflows"].keys())
    if private_gate:
        from compile_advisory_intake_security import bind_parent, guard_design
        require(split and designer and private_keys <= index["workflows"].keys(),
                "Partial advisory intake security registration")
        role = index["agents"].get(private["assessor"]["key"])
        require(role is not None and "advisory-intake-case-reader" in index["customMcpServers"],
                "Missing private advisory assessor or reader")
        profile = read(adapter / role["file"])
        require(profile["name"] == private["assessor"]["name"]
                and profile["active"] is True and profile["baseAgentType"] == "Custom"
                and profile["modelKey"] == PRIVATE_DESIGNER_MODEL
                and profile["availableTools"] == profile["secrets"] == profile["skills"] == []
                and len(profile["mcpServers"]) == 1,
                "Invalid advisory intake assessor isolation")
        new_ids = {phase: index["workflows"][row["key"]]["sourceId"] for phase, row in private["workflows"].items()}
        bind_parent(parent, intake, registration["workflowIds"], new_ids)
        for phase, row in private["workflows"].items():
            registration_row = index["workflows"][row["key"]]
            require(registration_row["secrets"] == ([] if phase == "assess" else ["GITHUB_INTAKE_SECURITY_READ_TOKEN"]),
                    "Invalid advisory intake workflow credentials")
            published = read(adapter / registration_row["file"])
            definition = published["workflow"]["definition"]
            require(definition["statusUpdateMethod"] == "none" and definition["allowTaskOutcome"] is False,
                    "Private intake workflow can publish a status")
            if phase == "assess":
                model, = [step for step in definition["steps"] if step["action"] == "agent.run"]
                require(model["params"]["agentId"] == role["sourceId"], "Private intake assessor binding drift")

    require(sorted(native["targets"]) == sorted(spec["repositories"]["advisoryIntake"]),
            "Advisory inventory drift")
    saved = read(adapter / index["orchestrations"]["advisory-intake"]["file"])["orchestration"]["definition"]
    require(all(saved[key] == parent[key] for key in parent),
            "Advisory supervisor drift")
    for key, worker in definitions(native, private_report=designer is not None):
        published = read(adapter / index["workflows"]["advisory-"+key]["file"])["workflow"]["definition"]
        params = worker["steps"][0]["params"]
        saved_params = published["steps"][0]["params"]
        expected = [params]
        if split:
            expected = [dict(params, script=guard_advisory_script(params["script"], intake, adapter,
                                                                 tracker_recheck=recheck))
                        for recheck in (False, True)]
        require(saved_params in expected, "Advisory worker drift")
    poll = index["workflows"][native["continuation"]["key"]]
    wake = read(adapter / poll["file"])["workflow"]["definition"]
    require(all(wake.get(k) == v for k, v in continuation(native).items()), "Advisory timer drift")
    implementation = index["workflows"][native["implementation"]]
    current = read(adapter / implementation["file"])["workflow"]["definition"]
    expected = remediation(native, index, private_report_agent=designer and designer["sourceId"])
    if private_gate:
        validate_step, = [step for step in expected["steps"] if step["id"] == "validate"]
        validate_step["params"] = guard_design(validate_step["params"], intake)
    require(not implementation["secrets"] and ordered_steps(current) == ordered_steps(expected)
            and all(current.get(k) == v for k, v in expected.items() if k not in {"flow", "steps"}),
            "Private remediation workflow drift")
    load_ownership(adapter, spec, index)
    graph = resolve_environment(spec, read(root / "spec/environment.json"))
    resolve_github_tokens(root, spec, graph, read(adapter / "environment-baseline.json")["credentialNames"])
    for section in ("workflows", "orchestrations", "agents"):
        require(spec[section].keys() == index[section].keys(), f"{section} inventory drift")
        paths = {row["file"] for row in index[section].values()}
        actual = {str(path.relative_to(adapter)) for path in (adapter / section).glob("*.json")}
        require(paths == actual, f"Unexpected or missing {section} export")
    require(spec["parameters"] == index["parameters"], "Context parameter drift")
    workflow_ids = id_map(index["workflows"])
    agent_ids = id_map(index["agents"])
    credentials = {row["key"] for row in spec["credentials"]}

    for key, item in spec["workflows"].items():
        meta = index["workflows"][key]
        archive = read(adapter / meta["file"])
        expected = project_workflow(archive, meta, agent_ids)
        require(all(item.get(k) == v for k, v in expected.items()), f"{key}: workflow projection drift")
        require(expected["agents"] == meta["agents"], f"{key}: agent index drift")
        require(set(item["credentials"]) <= credentials, f"{key}: unknown credential")
        for step in ordered_steps(archive["workflow"]["definition"]):
            if step["action"] == "script.run":
                subprocess.run(["bash", "-n"], input=step["params"]["script"], text=True, check=True)

    for key, item in spec["orchestrations"].items():
        archive = read(adapter / index["orchestrations"][key]["file"])
        expected = project_orchestration(archive, workflow_ids)
        require(all(item.get(k) == v for k, v in expected.items()), f"{key}: orchestration projection drift")
        allowed = set(item["workflows"])
        for route in item["routes"]:
            require(route["from"] in allowed and route["to"] in allowed, f"{key}: invalid route reference")
        for entry in item["entries"]:
            require(entry["first"] in allowed, f"{key}: invalid first workflow")

    phases = read(root / "spec/phases.json")
    workflows = read(root / "spec/workflows.json")
    standalone = read(root / "spec/standalone.json")
    triage_prompt = read(root / "spec/triage-prompt.json")
    triage = resolve_workflow(spec, workflows, triage_prompt)
    prompts = read(root / "spec/review-prompts.json")
    worker = resolve_review_worker(spec, workflows, prompts, phases, standalone)
    resolve_roles(spec, read(root / "spec/roles.json"), read(root / "spec/role-tasks.json"),
                  {w["key"]: w for w in (worker, triage)}, prompts["prompts"] | {triage_prompt["key"]: triage_prompt})
    for key in JOBS:
        resolve_standalone(spec, standalone, key)
    routes = {k: v for k, v in spec["orchestrations"].items() if k.startswith("standalone-")}
    parameter = next(p for p in spec["parameters"] if p["key"] == "standalone_intake_route")
    require(parameter["default"] == "issue-to-pr", "Direct issue intake must retain its own route")
    require(parameter["overrides"] == {k: k.removeprefix("standalone-") for k in routes},
            "Standalone route must match its orchestration")
    require(spec["access"]["issue"]["policy"] == "repository-writer"
            and not spec["access"]["issue"]["alternativeEvidence"], "Unexpected intake policy")
    for key, item in routes.items():
        intake = "github-issue-intake"
        review = key == "standalone-review"
        scope = "assess-repository-scope"
        require(len(item["routes"]) == (2 if review else 1), f"{key}: unexpected route count")
        target = "code-review" if review else item["routes"][0]["to"]
        worker = spec["workflows"][target]
        expected = [{"from": intake, "to": scope if review else target,
                     "when": "authorized-" + parameter["overrides"][key]}]
        if review:
            expected.append({"from": scope, "to": target, "when": "in-scope"})
        require(item["routes"] == expected
                and item["workflows"] == [intake] + [r["to"] for r in expected],
                f"{key}: unexpected standalone route")
        require(not worker["triggers"] and "GITHUB_ISSUE_AUTOMATION_TOKEN" not in worker["credentials"],
                f"{key}: direct worker trigger or intake credential")
        require(item["limits"]["maxSteps"] == len(expected) + 1 and item["limits"]["maxRepeatsPerWorkflow"] == 1,
                f"{key}: unexpected retry budget")
        for entry in item["entries"]:
            require(entry["first"] == intake, f"{key}: authorization must run first")
            rules = entry["filter"]["and"]
            require({"field": "source", "operator": "equals", "value": "Github"} in rules,
                    f"{key}: missing GitHub source")
            if key != "standalone-security-scan-merged":
                require({"field": "actor.kind", "operator": "equals", "value": "User"} in rules,
                        f"{key}: missing requester filter")

    for key, item in spec["agents"].items():
        meta = index["agents"][key]
        profile = read(adapter / meta["file"])
        require(profile["name"] == item["name"], f"{key}: agent name mismatch")
        used_by = {flow for flow, row in spec["workflows"].items() if key in row["agents"]}
        require(used_by == set(item["usedBy"]) == set(meta["usedBy"]), f"{key}: usage mismatch")

    for entry in root.rglob("*"):
        if entry.is_file() and entry.suffix in {".md", ".json"} and ".git" not in entry.parts:
            require(not SECRET_PATTERN.search(entry.read_text(encoding="utf-8")),
                    f"Potential credential in {entry.relative_to(root)}")
    print(f"Validated {len(spec['workflows'])} workflows, {len(spec['orchestrations'])} orchestrations, "
          f"{len(spec['agents'])} agents, shell syntax and credential patterns.")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
