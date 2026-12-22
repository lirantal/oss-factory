"""Resolve the two jobs from an account-free projection of the factory manifest."""
from fac_ownership import read
from fac_standalone import JOBS, contract, resolve


class UnsupportedGate(ValueError):
    pass


def project(spec):
    """Allowlist policy inputs. No identity, repository, agent, grant or adapter index is copied."""
    issue = spec["access"]["issue"]
    access = {kind: {k: spec["access"][kind][k] for k in ("human", "effectiveRoles")} for kind in ("pr", "issue")}
    access["standalone"] = dict(policy=spec["access"]["standalone"]["policy"])
    access["issue"].update(policy=issue["policy"], alternativeEvidence=issue["alternativeEvidence"],
                           externalContributorRule=dict(enabled=issue["externalContributorRule"]["enabled"]),
                           trustedContributor=dict(enabled=issue["trustedContributor"]["enabled"]))
    parents = {k: {f: spec["orchestrations"][k][f] for f in ("workflows", "routes", "gates", "autoApproveThreshold")}
               for k in JOBS}
    workers = {k: {f: spec["workflows"][k][f] for f in ("triggers", "credentials")}
               for k in ("code-review", "automated-ticket-triage")}
    parameters = [dict(key=p["key"], default=p["default"], overrides={k: p["overrides"][k] for k in JOBS})
                  for p in spec["parameters"] if p["key"] == "standalone_intake_route"]
    return dict(access=access, orchestrations=parents, workflows=workers, parameters=parameters)


def contracts(root):
    folder = root / "spec"
    spec = project(read(folder / "factory.json"))
    if any(p["gates"] for p in spec["orchestrations"].values()):
        raise UnsupportedGate("Unsupported gate. Require a tested deterministic mapping before extending this profile.")
    jobs = read(folder / "standalone.json")
    return {k: contract(resolve(spec, jobs, k), read(folder / (k + "-cases.json"))) for k in JOBS}
