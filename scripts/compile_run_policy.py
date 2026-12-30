"""Compile the requested project default or a separate synthetic canary."""
import argparse
import json
import sys
from pathlib import Path

from fac_run_policy import resolve
from fac_plan import digest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters/overcut"))
from npm_defaults import CANARY, FIREWALL_SECRETS, render


def build(endpoint=None, canary=False):
    factory = json.loads((ROOT / "spec/factory.json").read_text())
    policy = resolve(ROOT, factory)
    native = render(policy, endpoint, canary=canary)
    inventory = json.loads((ROOT / "adapters/overcut/index.json").read_text())
    if canary:
        probe = json.loads((ROOT / "adapters/overcut/npm-canary.json").read_text())
        native["guardrail"]["workflowIds"] = [probe["workflowId"]]
    else:
        native["librarySecrets"] = list(FIREWALL_SECRETS)
        bindings = json.loads((ROOT / "adapters/overcut/environment-baseline.json").read_text())
        native["guardrail"]["projectIds"] = [bindings["projectId"]]
    return dict(native, target="canary" if canary else factory["projectName"],
                policyDigest=digest(policy), inventoryDigest=digest(inventory),
                workflows=[] if canary else policy["workflows"],
                callers=[] if canary else policy["callers"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--check-live-canary", action="store_true",
                        help="Read the pinned probe via Overcut GraphQL, no mutations")
    parser.add_argument("--check-live-project", action="store_true",
                        help="Verify the production binding and each workflow, read only")
    args = parser.parse_args()
    if args.check_live_project and (args.canary or not args.verify):
        parser.error("Project readback requires --verify without --canary")
    if args.check_live_canary and not args.verify:
        parser.error("Live readback requires --verify")
    plan = build(CANARY if args.canary else None, args.canary)
    out = ROOT / "fac-out/run-policy" / ("canary.json" if args.canary else "project.json")
    payload = json.dumps(plan, indent=2) + "\n"
    if args.verify:
        if out.read_text() != payload:
            raise SystemExit("Stale run policy candidate")
    else:
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_text(payload)
    if args.check_live_canary:
        from npm_probe import verify
        verify(plan)
    if args.check_live_project:
        from npm_deployment import check_project
        check_project(plan)
    print(f"{plan['target']} · {len(plan['workflows'])} indexed workflows · {out.name}")
