"""Detached document fixture. Only fingerprints cross the simulated writer boundary."""
from copy import deepcopy
import json
import re
from uuid import uuid4

from fac_plan import classify, digest
from review_phase import ISSUE, READY, MERGE

# Exercise an interruption in the middle. This order carries no rollout authority.
COPIES = (ISSUE, READY, MERGE)

# Independent acceptance values. The canary may carry only this one field and no bindings.
CANARY = "review-report-canary"
REPORTS = ("Report the evidence and outstanding checks in the outcome.",
           "Report the evidence and outstanding checks with check links in the outcome.")


# A separate fixture permits one out-of-band edit. The canary stays restricted to two values.
TRANSFER = "report-ownership-fixture"
CONSOLE = "Summarize the checks in the outcome."


def scope(state):
    if set(state["documents"]) == {TRANSFER}:
        if state["documents"][TRANSFER] != [digest({"report": text}) for text in (*REPORTS, CONSOLE)]:
            raise ValueError("Unexpected transfer content")
        return (TRANSFER,)
    if set(state["documents"]) == {CANARY}:
        if state["documents"][CANARY] != [digest({"report": text}) for text in REPORTS]:
            raise ValueError("Unexpected canary content")
        return (CANARY,)
    return COPIES


KIND = "detached-documents"
CAPABILITIES = dict(conditionalDraft=False, conditionalPublish=False, operatorAudit=True)


def fingerprint(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def seed(directory, documents, binding):
    """Store inert local documents by content. They are never interpreted or dispatched."""
    refs, resources = {}, {}
    for key, pair in documents.items():
        refs[key] = []
        for document in pair:
            identity = digest(document)
            refs[key].append(identity)
            path = directory / identity
            if not path.exists():
                with path.open("x", encoding="utf-8") as output:
                    json.dump(document, output, ensure_ascii=False, sort_keys=True)
        resources[key] = dict(config={"document": refs[key][0]}, version=1, draft=None,
                              activeVersion=None, triggers=False, permissions=[])
    state = dict(target=KIND, environment=uuid4().hex, binding=binding, documents=refs,
                 resources=resources, capabilities=CAPABILITIES.copy())
    if set(documents) == {TRANSFER}:
        state["phase"] = "shadow"
    return state


def read(directory, config):
    identity = config["document"]
    if not fingerprint(identity):
        raise ValueError("Invalid document identity")
    document = json.loads((directory / identity).read_bytes())
    if digest(document) != identity:
        raise ValueError("Document readback mismatch")
    return document


def check(state):
    fields = {"target", "environment", "binding", "documents", "resources", "capabilities"}
    if "documents" in state and scope(state) == (TRANSFER,):
        fields.add("phase")
        if state.get("phase") not in ("shadow", "managed", "resolving", "frozen", "observed"):
            raise ValueError("Unknown transfer phase")
    if (set(state) != fields
            or state["target"] != KIND or not fingerprint(state["binding"])
            or not re.fullmatch("[0-9a-f]{32}", state["environment"])
            or digest(state["capabilities"]) != digest(CAPABILITIES)
            or set(state["documents"]) != set(scope(state)) or set(state["resources"]) != set(scope(state))):
        raise ValueError("Unexpected rehearsal boundary")
    for key, pair in state["documents"].items():
        row = state["resources"][key]
        if (not isinstance(pair, list) or len(pair) != (3 if key == TRANSFER else 2) or not all(map(fingerprint, pair))
                or type(row["version"]) is not int or row["version"] < 1
                or row["config"] not in [{"document": identity} for identity in pair]
                or digest(row) != digest(dict(config=row["config"], version=row["version"], draft=None,
                                              activeVersion=None, triggers=False, permissions=[]))):
            raise ValueError("Unexpected document state")


def decision(state, action, resolution=None):
    """These four synthetic reviews bind the entire settled target, including the ownership phase."""
    check(state)
    if scope(state) != (TRANSFER,):
        raise ValueError("Transfer fixture only")
    baseline, desired, console = state["documents"][TRANSFER]
    row = state["resources"][TRANSFER]
    observed = row["config"]["document"]
    choices = {
        "adopt": ("shadow", 1, baseline, "managed"),
        "keep-git": ("managed", 2, console, "resolving"),
        "freeze": ("resolving", 3, desired, "frozen"),
        "handback": ("frozen", 3, desired, "observed"),
    }
    if action not in choices or choices[action][:3] != (state["phase"], row["version"], observed):
        raise ValueError("Unsettled or out-of-order transfer")
    if action == "keep-git" and classify(baseline, desired, observed) != "conflict":
        raise ValueError("Expected three-way conflict")
    if action in ("freeze", "handback"):
        if not fingerprint(resolution):
            raise ValueError("Resolution receipt required")
    elif resolution is not None:
        raise ValueError("Unexpected resolution")
    return dict(action=action, field="/report", before=digest(state), next=choices[action][3],
                resolution=resolution)


def resolution_operations(state):
    """Reconstruct the only permitted repair to verify both independent operator receipts."""
    prior = deepcopy(state)
    prior["phase"] = "resolving"
    prior["resources"][TRANSFER].update(version=2, config={"document": prior["documents"][TRANSFER][2]})
    operations, _ = transition(prior, 2)
    return operations


def effect(before, action, key, config):
    """Publish changes the committed copy. No trigger or activation action exists."""
    after = deepcopy(before)
    row = after["resources"][key]
    previous_draft = row["draft"]
    row["draft"] = None
    check(after)
    if key == TRANSFER and before["phase"] == "frozen":
        raise ValueError("Writes frozen for handback")
    if config not in [{"document": identity} for identity in before["documents"][key]] or config == row["config"]:
        raise ValueError("Unexpected document change")
    draft = dict(config=config, baseVersion=row["version"], revision=digest([after, key, config]))
    if action == "draft" and previous_draft is None:
        row["draft"] = draft
    elif action == "publish" and previous_draft == draft:
        row.update(config=config, version=row["version"] + 1)
        check(after)
    else:
        raise ValueError("Unexpected draft or action")
    return after


def transition(before, policy):
    check(before)
    if type(policy) is not int or policy not in (1, 2):
        raise ValueError("Unknown document selection")
    if scope(before) == (TRANSFER,):
        row = before["resources"][TRANSFER]
        desired, console = before["documents"][TRANSFER][1:]
        # Only the reviewed resolution and its repeat can reach the simulated writer.
        if (before["phase"] != "resolving" or policy != 2
                or (row["version"], row["config"]["document"]) not in ((2, console), (3, desired))):
            raise ValueError("No managed resolution for this observation")
    states, operations = [before], []
    for key in scope(before):
        desired = {"document": before["documents"][key][policy - 1]}
        if before["resources"][key]["config"] == desired:
            continue
        for action in ("draft", "publish"):
            previous = states[-1]
            after = effect(previous, action, key, desired)
            operations.append(dict(action=action, executor="operator", resource=key,
                                   expectedVersion=previous["resources"][key]["version"],
                                   version=after["resources"][key]["version"],
                                   before=digest(previous), after=digest(after)))
            states.append(after)
    return operations, states
