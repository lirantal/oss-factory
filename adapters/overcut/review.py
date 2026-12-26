"""Overcut export-format shadow renderer. No authoring payloads or service access."""
from copy import deepcopy
from hashlib import sha256
import json

from overcut_projection import id_map, project_orchestration
from review_phase import ISSUE, READY, MERGE

PATH = "/orchestration/definition/instructions"
PROJECT = "cmw9m5t5h00ep3s4azldg5b48"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


MODES = ("compatibility", "composed")


def fragments(shared, policy, mode):
    """Return slots in source order. Only closed vocabulary reaches instructions."""
    rule = shared["pass"]
    qualifier = {"clear-scoped-current": "", "reproduced-clear-scoped-current": "reproduced, "}[rule["eligibility"]]
    maximum = {1: "once"}[rule["maxFixes"]]
    if mode not in MODES:
        raise ValueError("Unknown rendering mode")
    # Compatibility generates the historical phrasing, without reading old instructions.
    # Both modes must propagate edits to shared eligibility and Ready reporting.
    common = (
        f"For review findings, run Fix Review Comments {maximum} directly after a successful Code Review "
        f"on the exact current head when {qualifier}actionable, unresolved findings have a clear, scoped fix "
        "within the remaining limits."
    )
    compatibility = mode == "compatibility"
    clean = {
        "check-issue-completion": (
            "A PR has been opened that directly addresses the original issue, includes an implementation "
            "summary and test/validation notes, and is linked back to the issue; and either Code Review "
            "has no blocking findings or any review comments have been addressed."
        ),
        "check-ready-evidence": (
            "Only complete as ready when there is affirmative evidence that the latest exact GitHub head "
            "was reviewed, actionable findings from current and prior reviews are resolved, and the applicable required checks for that "
            "exact SHA have passed."
        ),
        "verify-and-merge-pr-to-main": (
            "Only after a fresh approval with zero actionable findings and no active review threads on the current head, dispatch Verify and Merge PR to Main."
        ),
    }[policy["clean"]]
    if policy["entry"] == "linked-implementation-pr":
        decision = (f"If it identifies {qualifier}actionable fixes, run Fix Review Comments "
                    "and then review again within the limits.") if compatibility else (
                        common + " Review the changed head again within the limits.")
        return {
            "pass": "After a PR exists, run Code Review. " + decision,
            "clean": clean,
        }
    if policy["clean"] == "check-ready-evidence":
        report = {
            "evidence-and-outstanding-checks": "Report the evidence and outstanding checks in the outcome.",
            "include-check-links": "Report the evidence and outstanding checks with check links in the outcome.",
        }[policy["report"]]
        return {
            "pass": ("Run Fix Review Comments only directly after a successful Code Review that reports "
                     f"{qualifier}actionable findings with a clear and scoped fix.") if compatibility else common,
            "pushed": "After a confirmed push run Verify CI on the new head before any further review.",
            "patch": "If fixes were posted as a patch or suggestions, report the comment URL and end blocked "
                     "for fresh authorization on a changed head.",
            "clean": clean,
            "report": report,
        }
    pushed = "After a confirmed push run Verify CI on the new head before any further review."
    if policy["pushed"] == "collect-intake-security":
        pushed = "After a confirmed push reassess intake, then verify CI on the new head before any further review."
        clean = ("For a merge attempt, dispatch Verify and Merge PR to Main only after a fresh approval "
                 "with zero actionable findings and no active review threads on the current head.")
    from fac_severity_prompts import thread_pass
    decision = thread_pass(qualifier)
    if not compatibility:
        decision = decision.replace("exact live head", "exact current head")
    return {
        "pass": "Inspect the exact reviewed head SHA and all actionable findings. " + decision
                + " Count both fixers together, at most five combined fix attempts. Never start a sixth.",
        "patch": pushed + " Never merge while a proposed fix is unapplied. For a patch, follow the fork delivery rule below.",
        "clean": clean,
    }


def splice(original, slots, replacements, source):
    if [s["slot"] for s in slots] != list(replacements):
        raise ValueError("Missing, reordered or duplicate slot")
    result = ""
    spans = []
    cursor = 0

    def append(name, end, value, sources):
        nonlocal result, cursor
        spans.append(dict(slot=name, baseline=[cursor, end], candidate=[len(result), len(result) + len(value)],
                          sources=sources))
        result += value
        cursor = end

    for slot in slots:
        a, b, name = slot["start"], slot["end"], slot["slot"]
        if (set(slot) != {"start", "end", "slot", "sha256"} or not 0 <= cursor <= a < b <= len(original)
                or sha256(original[a:b].encode()).hexdigest() != slot["sha256"]
                or original.count(original[a:b]) != 1):
            raise ValueError("Changed, ambiguous or overlapping Review slot")
        if cursor < a:
            append("preserved", a, original[cursor:a], ["baseline"])
        sources = [source + "/review", "adapters/overcut/review.py#fragments"]
        if name == "pass":
            sources.insert(0, "spec/phases.json#/definitions/review/pass")
        append(name, b, replacements[name], sources)
    if cursor < len(original):
        append("preserved", len(original), original[cursor:], ["baseline"])
    return result, spans


def render(graph, spec, index, register, archives, mode="compatibility"):
    parents = graph["parents"]
    if (set(register) != {"formatVersion", "projectId", "parents"}
            or type(register["formatVersion"]) is not int or register["formatVersion"] != 1
            or register["projectId"] != PROJECT or index["projectRepositoryMode"] != "SELECTED"
            or set(register["parents"]) != set(parents) or set(parents) != {ISSUE, READY, MERGE}):
        raise ValueError("Unknown ownership format, target or consumer")
    for kind in ("orchestrations", "workflows"):
        rows = index[kind]
        if len(id_map(rows)) != len(rows) or any(not row["sourceId"] for row in rows.values()):
            raise ValueError("Ambiguous target identity")
    ids = id_map(index["workflows"])
    candidates, sources = {}, {}
    for key, parent in parents.items():
        row = index["orchestrations"][key]
        pin = register["parents"][key]
        if (set(pin) != {"sourceId", "publishedVersionId", "sha256", "slots"}
                or any(pin[k] != row[k] for k in ("sourceId", "publishedVersionId"))
                or row["file"] != f"orchestrations/{key}.json"
                or sha256(archives[key]).hexdigest() != pin["sha256"]):
            raise ValueError(f"{key}: review baseline or ownership changed")
        archive = parse(archives[key])
        native = archive["orchestration"]["definition"]
        expected = project_orchestration(archive, ids)
        if (archive["refs"]["workflows"] != native["allowedWorkflows"]
                or any(spec["orchestrations"][key][k] != v for k, v in expected.items())):
            raise ValueError(f"{key}: workflow reference or projection drift")
        candidate = deepcopy(archive)
        replacement = fragments(graph["review"], parent["policy"], mode)
        if key == READY:
            from fac_severity_prompts import ready_pass
            decision = ready_pass(graph["severity"])
            if graph["review"]["pass"]["eligibility"] == "reproduced-clear-scoped-current":
                decision = decision.replace("scoped, actionable", "scoped, reproduced, actionable")
            replacement["pass"] = decision if mode == "compatibility" else decision.replace("exact live head", "exact current head")
        value, spans = splice(native["instructions"], pin["slots"], replacement, parent["source"])
        if key in (READY, MERGE):
            for span in spans:
                if span["slot"] == "pass":
                    span["sources"].extend(["spec/review-severity.json#/autoFix",
                                            "scripts/fac_severity_prompts.py#ready_pass" if key == READY else
                                            "scripts/fac_severity_prompts.py#thread_pass"])
        candidate["orchestration"]["definition"]["instructions"] = value
        candidates[key] = candidate
        sources[key] = {
            "mode": mode, "baseline": "adapters/overcut/" + row["file"], "version": row["publishedVersionId"],
            "preserved": ["/_formatVersion", "/refs", "/orchestration/name"] + [
                "/orchestration/definition/" + k for k in native if k != "instructions"],
            PATH: spans,
        }
    return candidates, sources
