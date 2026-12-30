"""Compile the requested project default or a separate synthetic canary."""
import argparse
import json
import os
import sys
from pathlib import Path

from fac_run_policy import resolve
from fac_plan import digest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "adapters/overcut"))
from npm_defaults import CANARY, render


def build(endpoint, canary=False):
    factory = json.loads((ROOT / "spec/factory.json").read_text())
    policy = resolve(ROOT, factory)
    native = render(policy, endpoint, canary=canary)
    inventory = json.loads((ROOT / "adapters/overcut/index.json").read_text())
    if canary:
        probe = json.loads((ROOT / "adapters/overcut/npm-canary.json").read_text())
        native["guardrail"]["workflowIds"] = [probe["workflowId"]]
    else:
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
    args = parser.parse_args()
    if args.check_live_canary and not (args.canary and args.verify):
        parser.error("Live readback requires --canary --verify")
    endpoint = CANARY if args.canary else os.environ.get("FAC_NPM_REGISTRY")
    if not endpoint:
        parser.error("Set FAC_NPM_REGISTRY to the approved credential-free HTTPS URL")
    plan = build(endpoint, args.canary)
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
    print(f"{plan['target']} · {len(plan['workflows'])} indexed workflows · {out.name}")
