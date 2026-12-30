"""Build a standalone Explorer from the portable factory specification."""

import argparse
import base64
import json
import shutil
import sys
from pathlib import Path


DIRECTORY = Path(__file__).resolve().parent
ROOT = DIRECTORY.parent
TEMPLATES = DIRECTORY / "templates"
sys.path.insert(0, str(ROOT / "scripts"))
from compile_run_policy import build as build_run_policy
from npm_deployment import snapshot as deployment_snapshot
from pr_merge_outcomes import DISPOSITIONS, load as load_merge_outcomes
ASSETS = ("app.js", "phases.html", "phases.css", "phases.js", "phase-model.js", "canvas-model.js", "phase-details.js", "canvas.js", "flows.js", "pr-layers.js", "swimlanes.js", "full-lanes.js", "components.js", "relationships.js", "index.html", "styles.css")


def adapt_filter(rule):
    for join in ("and", "or"):
        if join in rule:
            return {"join": join, "rules": [adapt_filter(child) for child in rule[join]]}
    return rule


def adapt_trigger(trigger):
    result = {key: value for key, value in trigger.items() if key not in {"filter", "first"}}
    if "filter" in trigger:
        result["conditions"] = adapt_filter(trigger["filter"])
    if "first" in trigger:
        result["firstWorkflowId"] = trigger["first"]
    return result


def orchestration(key, row):
    limits = row["limits"]
    return {
        "id": key,
        "name": row["name"],
        "entryTriggers": [adapt_trigger(trigger) for trigger in row["entries"]],
        "allowedWorkflowIds": row["workflows"],
        "routes": row["routes"],
        "limits": {"steps": limits["maxSteps"], "parallel": limits["maxParallelSteps"],
                   "repeats": limits["maxRepeatsPerWorkflow"]},
    }


def to_snapshot(spec):
    workflows = spec["workflows"]
    # Project documented scopes only. Keep credential identifiers and the
    # native runner configuration outside the public site.
    grants = {item["key"]: item for item in spec["credentials"]}
    published = [
        {
            "id": key,
            "name": row["name"],
            "triggers": [adapt_trigger(trigger) for trigger in row["triggers"]],
            "steps": [{"name": step["key"], "action": step["kind"],
                       "agentIds": row["stepAgents"][step["key"]]
                       if step["kind"] in ("agent", "agent-session") else []}
                      for step in row["executionOrder"]],
            "agentIds": row["agents"],
            "agents": [spec["agents"][agent]["name"] for agent in row["agents"]],
            "declaredAccess": [
                {field: grants[key][field] for field in ("scope", "read", "readWrite")
                 if field in grants[key]} for key in row["credentials"]
            ],
            "orchestrationOnly": not row["triggers"],
        }
        for key, row in workflows.items()
    ]
    orchestrations = {key: orchestration(key, row) for key, row in spec["orchestrations"].items()}
    issue, ready, merge = (spec["labels"][key] for key in ("issue", "ready", "merge"))
    role_names = ", ".join(spec["access"]["pr"]["effectiveRoles"][:-1]) + " or " + spec["access"]["pr"]["effectiveRoles"][-1]
    issue_access = spec["access"]["issue"]
    intake_rules = [
        "Human with " + ", ".join(issue_access["effectiveRoles"]) + " access on the target repository"
    ]
    rule_titles = {
        "prior-merged-pr-in-target-repo": "Prior merged PR in the target repository",
        "prior-merged-pr-in-maintainer-owned-repo": "Prior merged PR in a repository owned by "
        + issue_access["maintainerOwner"],
    }
    intake_rules.extend(rule_titles.get(rule, rule) for rule in issue_access["alternativeEvidence"])
    stage_by_label = {stage["active"]: stage for stage in spec["labels"]["routing"]}
    stages = []
    for workflow in published:
        standalone = [item for key, item in spec["orchestrations"].items()
                      if key.startswith("standalone-") and item["routes"][-1]["to"] == workflow["id"]]
        entries = [entry for item in standalone for entry in item["entries"]]
        workflow["requestTriggers"] = [adapt_trigger(t) for t in entries]
        for trigger in workflows[workflow["id"]]["triggers"] + entries:
            predicate = trigger.get("filter", {})
            rules = predicate.get("and", [predicate])
            for rule in rules:
                if rule.get("field") == "label.added" and rule.get("value") in stage_by_label:
                    stage = stage_by_label[rule["value"]]
                    stages.append({"workflow": workflow["id"], "label": stage["active"],
                                   "waiting": stage["waiting"], "result": "Output recorded on the issue"})
    policy = spec["merge"]
    target_branch = ("the repository default branch" if policy["baseBranch"] == "repository-default"
                     else policy["baseBranch"])
    return {
        "phaseModel": json.loads((ROOT / "spec/phases.json").read_text(encoding="utf-8")),
        "lifecycle": json.loads((ROOT / "spec/pr-lifecycle.json").read_text(encoding="utf-8")),
        "projectName": spec["projectName"],
        "verifiedAt": spec["verifiedDate"],
        "agents": {key: {"name": agent["name"], "usedBy": agent["usedBy"]}
                   for key, agent in spec["agents"].items()},
        "workflows": published,
        "orchestrations": orchestrations,
        "repositories": {"securityScanScope": spec["repositories"]["securityScanScope"]},
        "intake": {
            "firstOpening": issue_access["firstOpening"],
            "reopen": issue_access["reopen"],
            "workflow": "github-issue-intake", "handoffLabel": issue["authorized"],
            "reviewLabel": issue["review"], "passLabel": issue["request"], "rules": intake_rules,
            "externalRuleEnabled": issue_access["externalContributorRule"]["enabled"],
        },
        "orchestration": orchestrations["issue-to-pr-implementation"],
        "prToReady": {
            **orchestrations["pr-to-ready"], "authorizationWorkflow": "authorize-pr-to-ready",
            "requestLabel": ready["request"], "handoffLabel": ready["authorized"],
            "access": f"The requester needs {role_names} access on the PR's target repo.",
        },
        "prToMerge": {
            **orchestrations["pr-to-merge"], "authorizationWorkflow": "authorize-pr-to-merge",
            "mergeWorkflow": "verify-and-merge-pr-to-main",
            "requestLabel": merge["request"], "handoffLabel": merge["authorized"],
            "access": f"The requester needs {role_names} access on the target repo. The PR must target {target_branch}.",
            "baseBranch": target_branch,
            "ci": policy,
            "outcomes": [row | {"dispositionLabel": DISPOSITIONS[row["disposition"]]}
                         for row in load_merge_outcomes(ROOT, spec)],
        },
        "stages": stages,
        "routing": {
            "stop": "Wait for missing information or stop when there is no actionable work.",
            "labelOwnership": "The orchestration owns labels for its tracked issue while a run is active.",
            "security": spec["access"]["delivery"]["verify"],
            "scan": spec["access"]["delivery"]["scan"],
            "patch": spec["access"]["delivery"]["patch"],
        },
    }


def build(spec_path, destination, *, review=None, intake_security=False, advisory_evidence=None,
          issue_progress=False, advisory_intake_security=False):
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if spec.get("formatVersion") != 1:
        raise ValueError("Unsupported factory spec version")
    if destination.resolve() in {ROOT, DIRECTORY, TEMPLATES}:
        raise ValueError("Choose a separate build output directory")
    destination.mkdir(parents=True, exist_ok=True)
    expected = {*ASSETS, "pencil.js", "snapshot.js", ".nojekyll"}
    if review is not None:
        expected.add("review.html")
    if any(item.name not in expected or item.is_symlink() or not item.is_file() or item.stat().st_nlink != 1
           for item in destination.iterdir()):
        raise ValueError("Build output directory contains files outside the Explorer artifact")
    for name in ASSETS:
        shutil.copyfile(TEMPLATES / name, destination / name)
    fonts = DIRECTORY / "fonts"
    font = base64.b64encode((fonts / "PatrickHand-Regular.ttf").read_bytes()).decode("ascii")
    license_text = (fonts / "OFL.txt").read_text(encoding="utf-8")
    pencil = (TEMPLATES / "pencil.js").read_text(encoding="utf-8")
    pencil = pencil.replace('/* FONT_DATA */ ""', json.dumps(font))
    pencil = pencil.replace('/* FONT_LICENSE */ ""', json.dumps(license_text))
    (destination / "pencil.js").write_text(pencil, encoding="utf-8")
    snapshot = to_snapshot(spec)
    adapter = ROOT / "adapters/overcut"
    snapshot["runPolicy"] = deployment_snapshot(
        build_run_policy(), json.loads((adapter / "index.json").read_text())["workflows"],
        json.loads((adapter / "npm-deployment.json").read_text()))
    snapshot["advisoryPreview"] = json.loads((ROOT / "spec/advisory-intake.json").read_text())
    native = json.loads((ROOT / "spec/advisory-native.json").read_text())
    preview = snapshot["advisoryPreview"]
    preview["workers"] = native["workers"]
    preview["gates"] = {key: label for label, keys in native["gates"].items() for key in keys}
    preview["workers"][native["implementation"]] = "Design and Implement Advisory Fix"
    preview["steps"]["verification"]["needs-remediation"] = native["implementation"]
    preview["steps"]["request-cve"]["existing"] = "public-fix"
    preview["steps"][native["implementation"]] = {"ready": "verification"}
    if advisory_evidence is not None:
        candidate = json.loads(advisory_evidence.read_text(encoding="utf-8"))
        steps = candidate["workflow"]["definition"]["steps"]
        preview["privateEvidenceSteps"] = [step["name"] for step in steps]
        preview["privateEvidenceCandidate"] = True
    elif "advisory-private-designer" in spec["agents"]:
        steps = spec["workflows"][native["implementation"]]["executionOrder"]
        labels = {"validate": "Validate private task", "clone": "Clone bound repository",
                  "revision": "Verify advisory checkout", "ocr": "Transcribe private screenshots",
                  "design": "Design private remediation", "cleanup": "Remove raw evidence",
                  "implement": "Implement and test correction"}
        preview["privateEvidenceSteps"] = [labels.get(step["key"], step["key"]) for step in steps]
    preview["steps"]["bind"] = {"bound": "scope"}
    for stage in native["continuation"]["labels"]:
        preview["steps"]["bind"]["resume-" + stage] = stage
    if all(t["release"] for t in native["targets"].values()):
        preview["steps"]["release"].pop("exempt")
    published_intake = "collect-intake-security" in spec["workflows"]
    if intake_security or published_intake or advisory_intake_security:
        risk = json.loads((ROOT / "spec/intake-security.json").read_text())
        private_workers = risk["privateAdvisory"]["workflows"]
        published_private = all(row["key"] in spec["workflows"] for row in private_workers.values())
        show_private = published_private or advisory_intake_security
        snapshot["intakeSecurityPreview"] = dict(risk, published=published_intake, advisoryPrivate=show_private)
        if show_private:
            preview["privateIntake"] = {"candidate": not published_private, "entry": private_workers["collect"]["key"]}
        workers = private_workers if show_private else risk["workflows"]

        def advisory_security(suffix, on_clear):
            keys = [row["key"] + suffix for row in workers.values()]
            for key, row in zip(keys, workers.values()):
                preview["workers"][key] = row["name"]
            for key, result, following in zip(keys, ("ready", "sealed", "clear"), [*keys[1:], on_clear]):
                preview["steps"][key] = {result: following, "review": "maintainer-review"}
            return keys[0]

        preview["entry"] = advisory_security("", "bind")
        preview["steps"][native["implementation"]]["ready"] = advisory_security("-correction", "verification")
    published_progress = "check-issue-progress" in spec["workflows"]
    if issue_progress or published_progress:
        progress = json.loads((ROOT / "spec/issue-progress.json").read_text())
        snapshot["issueProgressPreview"] = dict(progress, published=published_progress)
    if review is not None:
        snapshot["candidate"] = True
        (destination / "review.html").write_text(review, encoding="utf-8")
        path = destination / "index.html"
        link = '<a href="review.html">Candidate plan</a>'
        markup = path.read_text().replace("<h1>OSS Factory Explorer</h1>", f"<h1>{link}</h1>")
        path.write_text(markup.replace("Published configuration", "Candidate"))
    data = json.dumps(snapshot, ensure_ascii=True, separators=(",", ":"))
    (destination / "snapshot.js").write_text(f"window.FACTORY_SNAPSHOT = {data};\n", encoding="utf-8")
    # Deploy this directory as static files, without Jekyll processing.
    (destination / ".nojekyll").write_bytes(b"")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=ROOT / "spec" / "factory.json")
    parser.add_argument("--output", type=Path, default=DIRECTORY / "dist")
    parser.add_argument("--intake-security", action="store_true", help="show proposed intake routing")
    parser.add_argument("--advisory-evidence", type=Path, help="show the compiled private remediation candidate")
    parser.add_argument("--advisory-intake-security", action="store_true", help="show the private intake candidate")
    parser.add_argument("--issue-progress", action="store_true", help="show proposed Issue to PR checkpoint routing")
    options = parser.parse_args()
    build(options.spec, options.output, intake_security=options.intake_security,
          advisory_evidence=options.advisory_evidence, issue_progress=options.issue_progress,
          advisory_intake_security=options.advisory_intake_security)
