"""Rehearse adoption, conflict repair and handback with no remote or packet input."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from compile_review import ROOT
import fac_documents as documents
from fac_documents import CONSOLE, REPORTS, TRANSFER
from fac_plan import classify, digest, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import Journal, approved, identity, receipt, run, simulate_operator
from plan_review import save
from prepare_canary import evidence
from review_transfer import Mirror
from validate import require


def console(target):
    """An independent fixture operator makes the same edit before and after handback."""
    before = target.observe()
    documents.check(before)
    config = {"document": digest({"report": CONSOLE})}
    for action in ("draft", "publish"):
        op = dict(action=action, resource=TRANSFER, executor="operator")
        after = documents.effect(before, action, TRANSFER, config)
        token = digest(["console", before, action])
        target.perform(token, op, before, after, lambda: None, actor="operator")
        require(target.receipt(token) == (action, "operator", digest(before), digest(after))
                and digest(target.observe()) == digest(after), "Missing console receipt")
        before = after


def observe(target, version, text):
    state = target.observe()
    documents.check(state)
    row = state["resources"][TRANSFER]
    result = documents.read(target.path.parent, row["config"])
    require(row["version"] == version and result == {"report": text}, "Unexpected report or version")
    return result["report"]


def decide(target, action, resolution=None):
    # A fixed test decision, never a maintainer credential. Recheck the entire state under lock.
    proposal = documents.decision(target.observe(), action, resolution)
    target.decide_transfer(action, digest(proposal), resolution)
    require(target.observe()["phase"] == proposal["next"], "Transfer readback mismatch")


def publish(args):
    """Execute through the verified publication boundary, before any repository update."""
    for action in ("draft", "publish"):
        result = run(*args)
        require(result["status"] == "awaiting-operator" and result["request"]["action"] == action,
                "Unexpected operator request")
        simulate_operator(*args, result["request"])
    return run(*args)


def verified_resolution(target, plan, approval, before, revision, *, released):
    """Read-only recovery. Prove the exact prior actions even after ownership has changed."""
    operations, states, _ = approved(plan, approval, before, revision, timestamp)
    require([op["action"] for op in operations] == ["draft", "publish"]
            and plan["content"]["scope"] == [TRANSFER], "Unexpected recovery plan")
    journal = Journal(target.path.parent)
    for i, op in enumerate(operations):
        token = identity(approval, i)
        require(journal.history(token) == ["requested", "verified"]
                and target.receipt(token) == receipt(op), "Missing or inconsistent publication evidence")
    expected = states[-1]
    if released:
        for action in ("freeze", "handback"):
            decision = documents.decision(expected, action, approval)
            expected = dict(expected, phase=decision["next"])
            require(target.transfer_receipt(digest(decision)) == (action, decision["before"], digest(expected)),
                    "Missing or inconsistent transfer evidence")
    require(digest(target.observe()) == digest(expected), "Target diverged since the interruption")
    return observe(target, 3, REPORTS[1])


def resolve(target, revision):
    before = target.observe()
    directory = target.path.parent
    plan = propose(before, 2, revision, timestamp())
    args = (directory, plan, plan["artifactDigest"], before, revision)
    counts = target.counts()
    completed = publish(args)
    current = target.observe()
    require(completed["status"] == "verified" and completed["verified"] == 2
            and completed["final"] == digest(current), "Unverified resolution")
    verified_resolution(target, *args[1:], released=False)
    after = target.counts()
    effects = {k: v - counts.get(k, 0) for k, v in after.items()}
    require(effects == {"draft": 1, "publish": 1}, "Unexpected resolution effects")
    replay = run(*args)
    repeat = propose(current, 2, revision, timestamp())
    empty = run(directory, repeat, repeat["artifactDigest"], current, revision)
    require(replay["status"] == empty["status"] == "verified" and replay["effects"] == empty["effects"] == 0
            and not repeat["content"]["operations"] and target.counts() == after
            and digest(target.observe()) == digest(current), "Repeat was not empty")
    return args, dict(effects=effects, duplicateEffects=replay["effects"],
                      repeatOperations=len(repeat["content"]["operations"]), repeatEffects=empty["effects"])


def exercise(directory, intent, binding):
    baseline, desired = intent["baseline"], intent["candidate"]
    edit = {"report": CONSOLE}
    target = LocalTarget(directory, documents={TRANSFER: [baseline, desired, edit]}, binding=binding)
    with Mirror() as mirror:
        observe(target, 1, REPORTS[0])
        decide(target, "adopt")
        mirror.change_mode("shadow", "managed")
        console(target)
        observed = observe(target, 2, CONSOLE)
        comparison = classify(digest(baseline), digest(desired), digest({"report": observed}))
        require(comparison == "conflict", "Expected distinct baseline, proposal and observation")
        mirror.reject_conflict(observed)
        decide(target, "keep-git")
        previous_call, verification = resolve(target, intent["source"]["revision"])
        resolution = previous_call[2]  # Approved writer artifact digest
        mirror.record_resolution(observe(target, 3, REPORTS[1]))
        decide(target, "freeze", resolution)
        observe(target, 3, REPORTS[1])
        decide(target, "handback", resolution)
        verified_resolution(target, *previous_call[1:], released=True)
        mirror.change_mode("managed", "observed")
        # Even before any new console edit, v3 and its content no longer confer authority.
        counts = target.counts()
        try:
            run(*previous_call)
        except Blocked as exc:
            if str(exc) != "stale-or-ambiguous-state":
                raise
        else:
            raise ValueError("Old managed approval survived handback")
        require(counts == target.counts(), "Old plan caused effects")
        observe(target, 3, REPORTS[1])
        console(target)
        mirror.confirm_handback(observe(target, 4, CONSOLE))
        require(target.observe()["phase"] == "observed" and target.counts() == {"draft": 3, "publish": 3},
                "Unexpected final ownership or effect counts")
        return dict(classification=comparison, resolution="keep-git", managedImport="refused",
                    verification=verification, phase=target.observe()["phase"], previousApproval="refused",
                    observedImport="accepted", versions=[1, 2, 3, 4])


def rehearse():
    intent = evidence()
    tools = ("rehearse_ownership.py", "sync_overcut.py", "validate.py")
    binding = digest([intent, {name: Path(__file__).with_name(name).read_text() for name in tools}, CONSOLE])
    with TemporaryDirectory() as directory:
        result = exercise(Path(directory), intent, binding)
    require(digest(intent) == digest(evidence()), "Source changed during rehearsal")
    return dict(formatVersion=1, kind="offline-ownership", writable=False, remoteTarget=None,
                source=intent["source"]["revision"], binding=binding, field=TRANSFER + "/report",
                blockers=intent["origin"]["blockers"], baseline=intent["baseline"]["report"],
                desired=intent["candidate"]["report"], console=CONSOLE, result=result)


def report(packet):
    result = packet["result"]
    proof = result["verification"]
    return "\n".join([
        "# FaC · Reporting field ownership", "",
        "**Offline rehearsal passed. All decisions and edits occurred on disposable copies.**", "",
        f"Revision `{packet['source']}` · Field `{packet['field']}`", "",
        "| Version | Owner and event | Verified result |",
        "|---|---|---|",
        "| v1 | Shadow → managed | Adopted the matching baseline without publishing. |",
        "| v2 | Console edit while Git owns the field | Three-way conflict. Import refused with no file changes. |",
        "| v3 | Simulated reviewer chose Git | One draft and one publication. Verified readback and import replay. |",
        "| v3 | Freeze → observed | Ownership released without changing the value. Old approval refused. |",
        "| v4 | Same console edit after handback | Import accepted. Authored intent and review pins preserved. |",
        "", "## Conflict reviewed", "",
        "- Last verified · " + packet["baseline"], "- Git proposal · " + packet["desired"],
        "- Console · " + packet["console"], "",
        f"Duplicate effects **{proof['duplicateEffects']}** · Fresh operations **{proof['repeatOperations']}** "
        f"· Fresh effects **{proof['repeatEffects']}**", "",
        "The fixture discarded the console wording at v3 by explicit simulated decision. Handback retained v3. "
        "The v4 import leaves the fixture compiler baseline pending separate review.", "",
        "Real Review ownership remains shadow. The Ready parent still has these rollout blockers.", "",
        *["- `" + item + "`" for item in packet["blockers"]], "", f"Input fingerprint `{packet['binding']}`", ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rerun and compare both saved records")
    options = parser.parse_args(argv)
    directory = ROOT / "fac-out"
    try:
        packet = rehearse()
        files = {"ownership.json": json.dumps(packet, indent=2, sort_keys=True) + "\n",
                 "ownership.md": report(packet)}
        for name, contents in files.items():
            if options.verify:
                path = directory / name
                expected = contents.encode()
                require(not directory.is_symlink() and not path.is_symlink() and path.is_file()
                        and path.stat().st_size == len(expected) and path.read_bytes() == expected, "Changed evidence")
            else:
                save(directory, name, contents)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error, subprocess.CalledProcessError):
        print("Offline ownership rehearsal failed. Disregard prior packets and check inputs.", file=sys.stderr)
        return 2
    print("Offline ownership rehearsal passed. See fac-out/ownership.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
