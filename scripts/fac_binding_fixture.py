"""In-memory project fixture. Only symbolic generations and synthetic identities exist here."""
from copy import deepcopy

from fac_plan import digest


TARGET = dict(project="fixture-project", repository="owner/example", repositoryId="fixture-repository",
              branch="main", head="a" * 40)


def check_onboarding(observed, decision, receipt):
    """An exit code applies to exactly one public repository at one revision."""
    if (observed != TARGET or decision != dict(target=TARGET, optIn=True, mode="selected")
            or decision["optIn"] is not True or receipt != dict(target=TARGET, exitCode=0, pendingPR=False)
            or type(receipt["exitCode"]) is not int or receipt["pendingPR"] is not False):
        raise ValueError("Missing opt-in or stale or incomplete onboarding evidence")


class BindingFixture:
    """Exercise selection, activation and credential cutover independently of publication."""

    def __init__(self, graph, scopes):
        self.graph = deepcopy(graph)
        self.scopes = deepcopy(scopes)
        if graph["credentials"].keys() != scopes.keys() or graph["affectedByDeactivation"]:
            raise ValueError("Incomplete fixture inputs")
        self.selected = self.active = False
        self.generations = {}
        self.pending = {}
        self.revoked = set()
        self.events = []

    def select(self, observed, decision, receipt):
        check_onboarding(observed, decision, receipt)
        if not self.selected:
            self.selected = True
            self.events.append("select")

    def expected(self, alias, generation):
        return dict(target=TARGET.copy(), alias=alias, generation=generation,
                    owner="fixture-owner", scope=digest(self.scopes[alias]),
                    consumers=self.graph["credentials"][alias]["workflows"].copy(),
                    globalInjection=False, agentAccess=False)

    def stage(self, proof):
        alias, generation = proof["alias"], proof["generation"]
        if (not self.selected or alias not in self.scopes or type(generation) is not int or generation < 1
                or digest(proof) != digest(self.expected(alias, generation))
                or (alias, generation) in self.revoked):
            raise ValueError("Wrong target, consumer, grant or revoked generation")
        current = self.generations.get(alias, 0)
        if generation == current or self.pending.get(alias) == generation:
            return
        if generation != current + 1 or alias in self.pending:
            raise ValueError("Stale credential generation")
        self.pending[alias] = generation
        self.events.append("stage")

    def confirm(self, alias, generation, readback):
        """Simulate cutover and readback. On failure retain the previous assignment."""
        if (type(generation) is not int or generation != self.pending.get(alias)
                or not self.selected or (alias, generation) in self.revoked):
            raise ValueError("No matching staged generation")
        previous = self.generations.get(alias)
        self.generations[alias] = generation
        self.events.append("switch")
        try:
            verified = digest(readback) == digest(self.expected(alias, generation))
        except (ValueError, TypeError):
            verified = False
        if not verified:
            if previous is None:
                del self.generations[alias]
            else:
                self.generations[alias] = previous
            self.events.append("restore")
            raise ValueError("Failed replacement readback")
        del self.pending[alias]
        self.events.append("verify")
        if previous is not None:
            self.revoked.add((alias, previous))
            self.events.append("revoke-previous")

    def bind(self, alias, generation):
        proof = self.expected(alias, generation)
        self.stage(proof)
        if self.pending.get(alias) == generation:
            self.confirm(alias, generation, proof)

    def blocked(self):
        affected = set()
        for key, binding in self.graph["credentials"].items():
            if key not in self.generations:
                affected.update("workflows/" + k for k in binding["workflows"])
                affected.update("orchestrations/" + k for k in binding["parents"])
        return sorted(affected)

    def activate(self, observed, settings):
        if (observed != TARGET or not self.selected or self.blocked() or self.pending
                or digest(settings) != digest(self.graph["effectiveParameters"])):
            raise ValueError("Activation prerequisites incomplete")
        if not self.active:
            self.active = True
            self.events.append("activate")

    def eligible(self, observed, section, key):
        """Binding prerequisites only. This never authorizes an event or grants fork access."""
        if observed != TARGET or not self.selected or not self.active:
            return False
        if ((section == "orchestrations" and key in self.graph["scanEntries"]) or
                (section == "workflows" and key in self.graph["credentials"]["scanner"]["workflows"])):
            scope = self.graph["scanScope"]
            if observed["repository"] != scope["repository"] or observed["branch"] != scope["baseBranch"]:
                return False
        return (self.graph["activation"][section][key]
                and section + "/" + key not in self.blocked())

    def revoke(self, alias):
        for records in (self.pending, self.generations):
            if alias in records:
                self.revoked.add((alias, records.pop(alias)))
                self.events.append("revoke")

    def detach(self):
        if self.active:
            self.active = False
            self.events.append("deactivate")
        for alias in self.scopes:
            self.revoke(alias)
        if self.selected:
            self.selected = False
            self.events.append("detach")


def rehearsal(graph, scopes):
    fixture = BindingFixture(graph, scopes)
    settings = graph["effectiveParameters"]
    decision = dict(target=TARGET, optIn=True, mode="selected")
    receipt = dict(target=TARGET, exitCode=0, pendingPR=False)
    if fixture.eligible(TARGET, "orchestrations", "standalone-review"):
        raise ValueError("Unregistered target accepted")

    def configure():
        fixture.select(TARGET, decision, receipt)
        for key in scopes:
            fixture.bind(key, 1)
        fixture.activate(TARGET, settings)

    configure()
    if not fixture.eligible(TARGET, "orchestrations", "standalone-review"):
        raise ValueError("Missing synthetic activation")
    if any(fixture.eligible(TARGET, "orchestrations", k) for k in graph["scanEntries"]):
        raise ValueError("Onboarding widened scan scope")
    initial = len(fixture.events)
    configure()
    repeat = len(fixture.events) - initial
    alias = "issue-automation"
    proof = fixture.expected(alias, 2)
    fixture.stage(proof)
    try:
        fixture.confirm(alias, 2, dict(proof, consumers=[]))
    except ValueError:
        if fixture.generations[alias] != 1 or fixture.events[-1] != "restore":
            raise
    else:
        raise ValueError("Incomplete credential readback accepted")
    fixture.bind(alias, 2)
    if (alias, 1) not in fixture.revoked or fixture.generations[alias] != 2:
        raise ValueError("Incomplete credential rotation")
    rotated = len(fixture.events)
    fixture.bind(alias, 2)
    repeat += len(fixture.events) - rotated
    fixture.revoke("scanner")
    blocked = fixture.blocked()
    if (fixture.eligible(TARGET, "orchestrations", "issue-to-pr-implementation")
            or not fixture.eligible(TARGET, "orchestrations", "standalone-review")):
        raise ValueError("Wrong revocation impact")
    fixture.detach()
    detached = len(fixture.events)
    fixture.detach()
    repeat += len(fixture.events) - detached
    if repeat or fixture.active or fixture.selected or fixture.generations or fixture.pending:
        raise ValueError("Fixture did not converge")
    return dict(evidence="synthetic", deployable=False, events=fixture.events, blockedAfterScannerRevocation=blocked,
                repeatedEffects=repeat, finalState="detached")
