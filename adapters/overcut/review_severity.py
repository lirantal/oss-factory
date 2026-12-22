"""Verify the published Review severity configuration offline."""
from hashlib import sha256
import re

from compile_review import inputs
from environment import build as environment
from fac_ownership import read
from fac_plan import digest
from fac_role import ROLE
from fac_severity import validate
from review_fix import compile_fixer
from review import PATH, parse, render
from review_compare import differences
from review_phase import ISSUE, READY, MERGE, FIX, REVIEW
from review_plan import plan
from review_severity_pins import qualify
from review_role import build_all

PARAMETER = "review_fix_scope"
SCOPES = {READY: "ready-high", ISSUE: "existing", MERGE: "existing", "standalone-fix-review": "existing"}


def compiled_skill(root, policy):
    skill = policy["skill"]
    if (set(skill) != {"key", "repository", "path", "revision", "sha256", "agent"}
            or skill["key"] != "oss-code-review" or skill["agent"] != ROLE
            or skill["repository"] != "lirantal/oss-factory" or skill["path"] != "skills/oss-code-review"
            or not re.fullmatch("[0-9a-f]{40}", skill["revision"])):
        raise ValueError("Unexpected review skill binding")
    path = root / skill["path"] / "SKILL.md"
    if path.resolve() != root.resolve() / skill["path"] / "SKILL.md":
        raise ValueError("Unexpected review skill link")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != skill["sha256"]:
        raise ValueError("Review skill content drift")
    header, separator, body = raw.decode("utf-8").partition("\n---\n")
    if (not separator or not header.startswith("---\nname: oss-code-review\n")
            or not body.strip() or any(token in body for token in ("{{", "}}", "\x00"))):
        raise ValueError("Invalid review skill body")
    return body.strip()


def build(root):
    policy = read(root / "spec/review-severity.json")
    validate(policy)
    graph, spec, index, register, archives = args = inputs(root=root)
    _, _, settings = environment(root)
    roles, workers, worker_plans = build_all(root)
    baseline = roles[ROLE][0]
    parents, sources = render(*args)
    parameter = dict(key=PARAMETER, default="unbound", overrides=SCOPES)
    if (settings["paths"] or any(row[1]["paths"] for row in roles.values())
            or any(row["paths"] for row in worker_plans.values())
            or any(parents[k] != parse(raw) for k, raw in archives.items())
            or parameter not in index["parameters"]
            or {k for k, v in spec["orchestrations"].items() if FIX in v["workflows"]} != SCOPES.keys()):
        raise ValueError("Reconcile review policy or binding drift")
    rubric = compiled_skill(root, policy)
    script = root / "adapters/overcut/scripts/ready-review.py"
    if script.is_symlink():
        raise ValueError("Unexpected fixer script link")
    fixer = compile_fixer(workers[FIX], script.read_text())
    if differences(workers[FIX], fixer):
        raise ValueError("Published fixer selection differs from source")
    after = {ROLE: baseline, REVIEW: workers[REVIEW], FIX: fixer, **parents}
    changes = {k: [] for k in after}
    comparison = plan(args, "compatibility", graph["parents"], None, offline=True)
    comparison["versionQualification"] = qualify(root, index)
    # Keep the hosted control tied to its input. A later skill revision needs fresh evidence.
    trial = read(root / "adapters/overcut/review-severity-observation.json")["canary"]
    comparison["canary"] = dict(trial, evidence="historical", deployable=False,
                                sameRevision=trial["testedRevision"] == policy["skill"]["revision"])
    comparison["skillQualification"] = {
        "binding": "compiled",
        "bodySha256": sha256(rubric.encode()).hexdigest(),
        "probes": {
            REVIEW: ["read_file", "append_scratchpad"],
            "optimize-review-item": ["read_scratchpad", "write_scratchpad", "list_scratchpads"],
            "submit-review": ["read_scratchpad", "get_pull_request_diff_line_numbers",
                              "add_pull_request_review_thread", "submit_review"],
        },
        "sourceAtObservation": trial["source"],
        "effectiveAccess": "unknown",
    }
    comparison["receiptQualification"] = {
        "mode": "github-bot-review", "purpose": "ready-high-v1",
        "requires": ["current-instance-and-head", "latest-bot-review", "open-thread-check",
                     "unchanged-review-at-delivery", "selected-hunks"],
        "writeAuthority": False,
    }
    comparison.update(deployable=False, proposal="review-severity", policy=policy, paths=changes,
                      parameter=parameter, readySpans=sources[READY][PATH],
                      candidates={k: digest(v) for k, v in after.items()},
                      unverified=["delegation-and-effective-tools", "model-calibration",
                                  "first-production-thread-handoff"])
    comparison["sources"] = {
        ROLE: ["spec/roles.json"],
        REVIEW: ["spec/review-prompts.json", "scripts/fac_severity_prompts.py", "spec/review-severity.json",
                 "skills/oss-code-review/SKILL.md", "adapters/overcut/review_severity.py#compiled_skill"],
        FIX: ["spec/review-severity.json#/autoFix", "adapters/overcut/review_fix.py#compile_fixer",
              "adapters/overcut/scripts/ready-review.py"],
        READY: ["spec/phases.json", "spec/review-severity.json#/autoFix", "scripts/fac_severity_prompts.py#ready_pass"],
    }
    return after, comparison
