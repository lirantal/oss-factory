"""Exercise the committed intake implementation against a synthetic GitHub API."""

import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
export = ROOT / "adapters/overcut/workflows/github-issue-intake.json"
steps = json.loads(export.read_text())["workflow"]["definition"]["steps"]
for step in steps:
    env = step["params"]["env"]
    assert env["REVIEW_EVENT"] == "{{trigger.trigger.eventType}}"
    assert env["URL"] == "{{trigger.trigger.triggerObjectUrl}}"
    assert env["ISSUE_CREATED"] == "{{trigger.issue.createdAt}}"

scripts = {step["id"]: step["params"]["script"] for step in steps}
assert set(scripts) == {"authorize", "route"}
for script in scripts.values():
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)


def source(script):
    return script.split("<<'INTAKE'\n")[1].split("\nINTAKE")[0].rsplit("\nemit(", 1)


core, first = source(scripts["authorize"])
second_core, second = source(scripts["route"])
assert core == second_core
assert first.strip() == "intake(os.environ,read_only))"
assert second.strip() == "dispatch(os.environ,read_only,github))"
# Remove the network adapter before loading the shared implementation.
core = core[: core.index("def github(")] + core[core.index("def emit(") :]
exec(compile(core, str(export), "exec"))


class Fixture:
    def __init__(
        self,
        kind="issue",
        op="issue-to-pr",
        route="comment",
        role="write",
        actor="operator",
        typ="User",
        context="",
        repo="demo/project",
    ):
        self.role = role
        self.calls = []
        self.posts = []
        self.history = [0, 0]
        self.signer = SIGNER
        self.permission_actor = actor
        self.root = "repos/" + repo
        self.issue = self.root + "/issues/23"
        self.path = self.issue if kind == "issue" else self.root + "/pulls/23"
        user = dict(login=actor, type=typ)
        label = (
            next((k for k, v in LABELS.items() if v == op), "")
            if route == "label"
            else ""
        )
        body = "/" + op + context if route == "comment" else ""
        self.date = "2026-10-10T00:00:00Z"
        url = (
            "https://github.com/"
            + repo
            + ("/pull/" if kind == "pr" else "/issues/")
            + "23"
        )
        self.e = dict(
            REPO=repo,
            TYPE=typ,
            ACTOR=actor,
            ISSUE="23" if kind == "issue" else "",
            PR="23" if kind == "pr" else "",
            COMMENT_ID="45" if route == "comment" else "",
            COMMAND=body,
            LABEL=label,
            URL=url,
            ISSUE_CREATED=self.date,
            OPEN="enabled",
            EVENT="evt-1",
        )
        if op == "review":
            self.e["REVIEW_EVENT"] = "pull_request_opened" if route == "open" else "pull_request_commented"
        self.item = dict(
            id=660,
            number=23,
            html_url=url,
            assignees=[],
            user=user if route == "open" else dict(login="outsider", type="User"),
            title="Example",
            body="Untrusted",
            state="open",
            created_at=self.date,
            labels=[{"name": label}] if label else [],
        )
        if kind == "pr":
            self.item.update(
                base=dict(sha="a" * 40, ref="main", repo=dict(full_name=repo, id=1)),
                head=dict(sha="b" * 40, ref="work/test", repo=dict(id=2)),
                draft=False,
            )
        if route == "merged":
            self.item["merged_by"] = user
            self.e.update(NATIVE_EVENT="pull_request_merged", MERGE_SHA="c" * 40)
            self.item.update(
                state="closed",
                merged=True,
                merged_at=self.date,
                merge_commit_sha="c" * 40,
            )
        self.comment = dict(
            id=45,
            body=body,
            user=user,
            created_at=self.date,
            updated_at=self.date,
            issue_url="https://api.github.com/" + self.issue,
        )
        self.events = (
            [
                dict(
                    event="labeled",
                    actor=user,
                    created_at=self.date,
                    id=123,
                    label=dict(name=label),
                )
            ]
            if label
            else []
        )

        if route == "merged":
            self.events.append(dict(event="merged", commit_id="c" * 40))

    def api(self, p, data=None):
        self.calls.append(p)
        if data is not None:
            if p == self.issue + "/assignees":
                expected = self.item["user"]["login"] if self.e["PR"] else "lirantal"
                assert data == {"assignees": [expected]}
                self.item["assignees"] = [dict(login=expected)]
                return self.item
            self.posts.append((p, data))
            check(p == self.issue + "/labels", "Unexpected write")
            return [dict(name=n) for n in data["labels"]]
        if p == self.path:
            return self.item
        if p == self.issue + "/events?per_page=100":
            return self.events
        if p == self.root + "/issues/comments/" + str(self.comment["id"]):
            return self.comment
        if p == self.root + "/collaborators/" + self.e["ACTOR"] + "/permission":
            if self.role == "error":
                raise SystemExit("Cannot verify GitHub response")
            return dict(permission=self.role, user=dict(login=self.permission_actor))
        if p.startswith("search/issues?"):
            return dict(total_count=self.history.pop(0), incomplete_results=False)
        if p == "user":
            return dict(type="User", login=self.signer)
        if p == self.root + "/labels?per_page=100":
            return [
                dict(name=n)
                for n in (
                    "issue-to-pr-authorized",
                    "intake-passed",
                    "intake-needs-review",
                )
            ]
        raise AssertionError("Unexpected fixture API")


def suite():
    count = 0

    def verify(ok):
        nonlocal count
        assert ok, count
        count += 1

    def stop(fn, reason):
        try:
            fn()
        except SystemExit as error:
            verify(reason in str(error))
            return
        raise AssertionError("Expected stop: " + reason)

    def run(f, op="issue-to-pr", policy=None):
        return authorize(
            f.e, {op}, f.api, OVERRIDES if policy is None else {op: policy}
        )

    for trigger in ("open", "comment"):
        f = Fixture(route=trigger)
        f.item["labels"].append({"name": "security-advisory-tracking"})
        d = run(f)
        verify(not d["authorized"] and d["reason"] == "security-advisory-tracking")
        verify(route_issue(d, f.api, f.api)["dispatch"] == "skip" and not f.posts)
    f = Fixture(route="open")
    d = run(f)
    f.item["labels"].append({"name": "Security-Advisory-Tracking"})
    verify(route_issue(d, f.api, f.api)["dispatch"] == "skip" and not f.posts)

    for kind, ops in [("pr", PR), ("issue", ISSUE)]:
        for op in sorted(ops - {"security-scan"}):
            for role in ("read", "write"):
                f = Fixture(
                    kind,
                    op,
                    role=role,
                    repo="lirantal/paperlens"
                    if op.startswith("security-")
                    else "demo/project",
                )
                d = run(f, op)
                verify(
                    d["operation"] == op
                    and d["authorized"] == (role == "write")
                    and d["requester"] == "operator"
                    and not f.posts
                )
    for op in LABELS.values():
        f = Fixture("pr" if op.startswith("pr-") else "issue", op, "label")
        verify(run(f, op)["requestId"] == "label-123")
    for op in ("scope", "pr-to-ready", "pr-to-merge"):
        verify(run(Fixture("pr", op, "label"), op)["authorized"])
    for role in ("admin", "maintain", "write", "read", "triage", "none"):
        f = Fixture(route="open", role=role)
        f.history = [5, 7]
        d = run(f)
        ok = role in ("write", "maintain", "admin")
        verify(d["authorized"] == ok and f.history == [5, 7])
        routed = route_issue(d, f.api, f.api)
        verify(
            routed["labels"]
            == (
                ["issue-to-pr-authorized", "intake-passed"]
                if ok
                else ["intake-needs-review"]
            )
        )
    f = Fixture(role="read")
    verify(not route_issue(run(f), f.api, f.api)["labels"] and not f.posts)
    f = Fixture(route="open", typ="Bot")
    verify(not run(f)["authorized"] and not any("collaborators" in p for p in f.calls))
    for history, reason in [
        ([1], "merged-target"),
        ([0, 1], "merged-owner"),
        ([0, 0], "insufficient-access"),
    ]:
        f = Fixture(role="read")
        f.history = history
        verify(run(f, policy="trusted-contributor")["reason"] == reason)
    f = Fixture(
        "pr", "security-scan-merged", "merged", repo="lirantal/paperlens", typ="Bot"
    )
    verify(run(f, "security-scan-merged")["reason"] == "verified-merge")
    f.e["MERGE_SHA"] = "d" * 40
    stop(lambda: run(f, "security-scan-merged"), "merge SHA")
    stop(lambda: run(Fixture(), policy="trusted-event"), "Policy/event")
    stop(lambda: run(Fixture(), policy="other"), "Invalid policy")
    stop(lambda: run(Fixture(role="error")), "Cannot verify")
    stop(lambda: run(Fixture("pr", "security-verify"), "security-verify"), "scanner")
    stop(lambda: run(Fixture(context=" more")), "arguments")
    stop(lambda: run(Fixture(typ="Bot")), "comment event")
    f = Fixture()
    f.permission_actor = "other"
    stop(lambda: run(f), "permission")
    f = Fixture()
    f.signer = "other"
    stop(lambda: route_issue(run(f), f.api, f.api), "identity")
    verify(not f.posts)
    f = Fixture()
    f.comment["updated_at"] = "2026-10-11T00:00:00Z"
    stop(lambda: run(f), "provenance")
    f = Fixture(route="label")
    f.events[0]["actor"]["login"] = "other"
    stop(lambda: run(f), "provenance")
    f = Fixture(route="label")
    f.events.append(dict(f.events[0], event="unlabeled"))
    stop(lambda: run(f), "Inactive")
    f = Fixture()
    f.events.append(dict(event="reopened", created_at="2026-10-12T00:00:00Z"))
    stop(lambda: run(f), "provenance")
    f = Fixture("pr", "review", "open")
    f.item["draft"] = True
    stop(lambda: run(f, "review"), "Draft")
    f = Fixture("pr", "review", context="\nReview & check <types>\n/merge is data")
    f.item["draft"] = True
    verify(
        run(f, "review")["contextDigest"]
        == digest("Review & check <types>\n/merge is data")
    )
    stop(lambda: run(f, "fix-review"), "Operation mismatch")
    for cmd in ["/review-other", "some /review", "/review;echo"]:
        f.e["COMMAND"] = f.comment["body"] = cmd
        stop(
            lambda: run(f, "review"),
            "Operation mismatch" if cmd == "/review-other" else "Invalid command",
        )
    for mutation in (
        "head",
        "body",
        "permission",
        "request",
        "repository",
        "label",
        "actor",
        "base",
        "context",
    ):
        f = Fixture("pr", "review", "comment")
        d = run(f, "review")
        if mutation in ("head", "base"):
            f.item[mutation]["sha"] = "c" * 40
        if mutation == "permission":
            f.role = "read"
        if mutation == "body":
            f.item["body"] = "changed"
        if mutation == "request":
            f.e["EVENT"] = "evt-2"
        if mutation == "repository":
            f = Fixture("pr", "review", repo="other/project")
        if mutation == "label":
            f.e["LABEL"] = "pr-to-merge"
        if mutation == "actor":
            f = Fixture("pr", "review", actor="other")
        if mutation == "context":
            f.comment["body"] = f.e["COMMAND"] = "/review other"
        stop(
            lambda: consume(f.e, {"review"}, f.api, d["binding"], "allow"),
            "Conflicting" if mutation == "label" else "changed",
        )
        verify(not f.posts)
    f = Fixture(route="label")
    f.item["labels"].append({"name": "issue-to-pr-authorized"})
    verify(
        route_issue(run(f), f.api, f.api)["dispatch"] == "already-marked"
        and not f.posts
    )
    for kind, op in [("issue", "requirements"), ("pr", "review")]:
        f = Fixture(kind, op, context=" Check types\nUse <data> & quotes")
        d = run(f, op)
        verify(
            d["authorized"]
            and command(f.e["COMMAND"])[1] == "Check types\nUse <data> & quotes"
        )
        verify(consume(f.e, {op}, f.api, d["binding"], "allow") == d)
        stop(lambda: route_issue(d, f.api, f.api), "Wrong destination")
    f = Fixture("pr", "security-scan-merged", "merged", repo="lirantal/paperlens")
    f.e["COMMAND"] = "/security-scan"
    f.e["COMMENT_ID"] = "45"
    f.comment["body"] = f.e["COMMAND"]
    verify(run(f, "security-scan")["policy"] == "repository-writer")
    f = Fixture("pr", "review", "open", role="read")
    verify(not run(f, "review")["authorized"])
    f = Fixture(role="read", context="")
    f.history = [3, 5]
    f.e["POLICY"] = "trusted-contributor"
    verify(not run(f)["authorized"] and f.history == [3, 5])
    return count


def sample(route, kind, via, role):
    f = Fixture(
        kind,
        route,
        via,
        role=role,
        repo="lirantal/paperlens" if route.startswith("security-") else "demo/project",
        context=" focus & verify\nsecond line",
    )
    f.e.update(INTAKE_ROUTE=route, PR_URL=f.e["URL"])
    if via == "merged":
        f.item.update(merged_by=dict(login="operator", type="User"))

    if route == "security-scan":
        f.item.update(state="closed", merged=True, merge_commit_sha="c" * 40)
    return f


def expect_stop(fn):
    try:
        fn()
    except SystemExit:
        return
    raise AssertionError("Expected rejection")


def matrix():
    count = 0
    for route in sorted(ROUTES):
        kinds = (
            ["issue", "pr"]
            if route == "security-verify"
            else [
                "pr"
                if route in PR or route == "security-scan-merged"
                else "issue"
            ]
        )
        via = (
            ["open", "comment"]
            if route == "review"
            else ["merged"]
            if route == "security-scan-merged"
            else ["comment", "label"]
            if route in LABELS.values()
            else ["comment"]
        )
        for kind in kinds:
            for event in via:
                for role in ["admin", "maintain", "write", "triage", "read", "none"]:
                    f = sample(route, kind, event, role)
                    count += 1
                    if role in ("triage", "read", "none") and event != "merged":
                        expect_stop(lambda: intake(f.e, f.api))
                    else:
                        first = intake(f.e, f.api)
                        f.e.update(
                            PRIOR_BINDING=first["binding"],
                            PRIOR_DECISION=first["decision"],
                        )
                        assert not f.item["assignees"]
                        out = dispatch(f.e, f.api, f.api)
                        assert bool(f.item["assignees"]) == (route != "review")
                        assert (
                            out["dispatch"] == "standalone"
                            and out["intakeRoute"] == route
                        )
                        if event == "comment":
                            assert out["contextDigest"] == digest(
                                "focus & verify\nsecond line"
                            )
                        f.item["body"] = "changed"
                        expect_stop(lambda: dispatch(f.e, f.api, f.api))
                        f.item["body"] = "Untrusted"
                        if event == "merged":
                            f.events.clear()
                        else:
                            f.role = "read"
                        expect_stop(lambda: dispatch(f.e, f.api, f.api))
                    assert f.calls.count(f.issue + "/assignees") == int(bool(f.item["assignees"]))
                    assert not f.posts
    assert count == 102
    for via in ("open", "comment"):
        f = sample("review", "pr", via, "write")
        first = intake(f.e, f.api)
        f.e.update(PRIOR_BINDING=first["binding"], PRIOR_DECISION=first["decision"])
        del f.e["REVIEW_EVENT"]
        expect_stop(lambda: dispatch(f.e, f.api, f.api))
        expect_stop(lambda: intake(f.e, f.api))
    f = sample("review", "pr", "open", "write")
    f.e["REVIEW_EVENT"] = "pull_request_commented"
    expect_stop(lambda: intake(f.e, f.api))
    f = sample("review", "pr", "comment", "write")
    f.item["user"] = dict(login="outsider", type="User")
    assert intake(f.e, f.api)["authorized"]
    f = sample("review", "pr", "open", "write")
    f.item["user"] = dict(login="outsider", type="User")
    expect_stop(lambda: intake(f.e, f.api))
    for changes in [
        dict(REVIEW_EVENT=""),
        dict(REVIEW_EVENT="pull_request_opened"),
        dict(REVIEW_EVENT="issue_commented"),
        dict(INTAKE_ROUTE="fix-review"),
        dict(INTAKE_ROUTE="review-opened"),
        dict(COMMENT_ID=""),
        dict(TYPE="Bot"),
        dict(COMMAND="/review-extra"),
    ]:
        f = sample("review", "pr", "comment", "write")
        f.e.update(changes)
        expect_stop(lambda: intake(f.e, f.api))
    return count


def opening_cases():
    cases = [
        dict(URL=""),
        dict(URL="https://github.com/other/project/issues/23"),
        dict(URL="https://github.com/demo/project/issues/24"),
        dict(URL="https://api.github.com/repos/demo/project/issues/23"),
        dict(ISSUE_CREATED=""),
        dict(ISSUE_CREATED="2026-10-11T00:00:00Z"),
        dict(ACTOR="someone-else"),
    ]
    for change in cases:
        f = Fixture(route="open")
        f.e.update(INTAKE_ROUTE="issue-to-pr", ISSUE_URL=f.item["html_url"], **change)
        expect_stop(lambda: intake(f.e, f.api))
        assert not f.posts
    return len(cases)


def reopen_cases():
    at = "2026-10-12T00:00:00Z"
    later = "2026-10-12T00:00:01Z"

    def fixture(via="open", role="write"):
        f = Fixture(route=via, role=role)
        f.e["INTAKE_ROUTE"] = "issue-to-pr"
        f.events[:0] = [
            dict(event="reopened", created_at="2026-10-11T00:00:00Z"),
            dict(event="reopened", created_at=at),
        ]
        return f

    def prepare(f):
        d = intake(f.e, f.api)
        f.e.update(PRIOR_BINDING=d["binding"], PRIOR_DECISION=d["decision"])
        return d

    for role in ("read", "write", "admin", "error"):
        for actor in ("operator", "different"):
            f = fixture(role=role)
            f.e.update(ACTOR=actor, URL="", ISSUE_URL=f.item["html_url"])
            d = prepare(f)
            result = dispatch(f.e, f.api, f.api)
            assert not d["authorized"] and d["trigger"] == "issue_reopened"
            assert result["dispatch"] == "skip" and not result["passed"]
            assert result["reason"] == "explicit-request-required"
            assert result["labels"] == [] and not f.posts
            assert not any("collaborators" in path for path in f.calls)

    for via in ("comment", "label"):
        for when in ("2026-10-11T12:00:00Z", at, later):
            for role in ("read", "write"):
                f = fixture(via, role)
                if via == "comment":
                    f.comment.update(created_at=when, updated_at=when)
                else:
                    f.events[-1]["created_at"] = when
                if when <= at:
                    expect_stop(lambda: prepare(f))
                else:
                    prepare(f)
                    result = dispatch(f.e, f.api, f.api)
                    assert result["passed"] == (role == "write")
                    assert result["labels"] == (["issue-to-pr-authorized"] if role == "write" else [])
                assert len(f.posts) == int(when == later and role == "write")

    f = fixture()
    f.events.clear()
    prepare(f)
    f.events.append(dict(event="reopened", created_at=at))
    expect_stop(lambda: dispatch(f.e, f.api, f.api))
    assert not f.posts
    f = fixture()
    f.item["state"] = "closed"
    expect_stop(lambda: prepare(f))
    f = fixture()
    f.events.clear()
    f.e.update(URL="", ISSUE_URL=f.item["html_url"])
    expect_stop(lambda: prepare(f))
    f = fixture()
    f.events *= 50
    expect_stop(lambda: prepare(f))
    return 24


def advisory_tracking_cases():
    marker = {"name": "Security-Advisory-Tracking"}
    for via in ("open", "comment", "label"):
        f = Fixture(route=via)
        f.e["INTAKE_ROUTE"] = "issue-to-pr"
        f.item["labels"].append(marker)
        decision = intake(f.e, f.api)
        assert not decision["authorized"]
        f.e.update(PRIOR_BINDING=decision["binding"], PRIOR_DECISION=decision["decision"])
        result = dispatch(f.e, f.api, f.api)
        assert result["dispatch"] == "skip" and not result["authorized"]
        assert result["labels"] == [] and not f.posts and not f.item["assignees"]

    f = sample("requirements", "issue", "comment", "write")
    decision = intake(f.e, f.api)
    assert decision["authorized"]
    f.e.update(PRIOR_BINDING=decision["binding"], PRIOR_DECISION=decision["decision"])
    f.item["labels"].append(marker)
    expect_stop(lambda: dispatch(f.e, f.api, f.api))
    expect_stop(lambda: intake(f.e, f.api))
    assert not f.posts and not f.item["assignees"]


if __name__ == "__main__":
    advisory_tracking_cases()
    print("Advisory tracking cases passed")
    print(opening_cases(), "opening mismatch cases passed")
    print(reopen_cases(), "reopen cases passed")
    print(suite(), "policy checks passed")
    print(matrix(), "standalone cases passed")
    for via in ("open", "comment", "label"):
        for role in ("read", "write"):
            fixture = sample("issue-to-pr", "issue", via, role)
            fixture.e["COMMAND"] = fixture.comment["body"] = (
                "/issue-to-pr" if via == "comment" else ""
            )
            decision = intake(fixture.e, fixture.api)
            fixture.e.update(
                PRIOR_BINDING=decision["binding"], PRIOR_DECISION=decision["decision"]
            )
            result = dispatch(fixture.e, fixture.api, fixture.api)
            assert result["passed"] == (role == "write")
            expected = ["issue-to-pr-authorized"] if role == "write" else []
            if via == "open":
                expected.append(
                    "intake-passed" if role == "write" else "intake-needs-review"
                )
            assert result["labels"] == expected
    print("6 issue routing cases passed")
