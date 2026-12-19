"""Exercise intake and the real scanner script with no vendor API or credential."""

import hashlib, json, os, subprocess as sp, tempfile
from pathlib import Path
from regression_support import workflow
from test_intake import sample, intake, dispatch


def gate(route, change="", kind="pr"):
    auto = route == "security-scan-merged"
    f = sample(route, kind, "merged" if auto else "comment", "write")
    if change == "repo":
        for obj in (f.__dict__, f.e, f.item, f.comment):
            for k, v in obj.items():
                if isinstance(v, str):
                    obj[k] = v.replace("lirantal/paperlens", "demo/project")
        if kind == "pr":
            f.item["base"]["repo"]["full_name"] = "demo/project"
    if change == "base":
        f.item["base"]["ref"] = "release"
    if change == "stale":
        f.e["MERGE_SHA"] = "0" * 40
    if change == "event":
        f.events[0]["commit_id"] = "0" * 40
    if change == "duplicate":
        f.events *= 2
    if change == "missing":
        f.events.clear()
    if change == "merger":
        f.item["merged_by"]["login"] = "other"
    if change == "unmerged":
        f.item["merged"] = False
    if change == "short":
        f.item["merge_commit_sha"] = "abc"
    if change == "denied":
        f.role = "read"
    if change == "no-event-sha":
        f.e["MERGE_SHA"] = ""
    try:
        a = intake(f.e, f.api)
        f.e.update(PRIOR_BINDING=a["binding"], PRIOR_DECISION=a["decision"])
        if change == "revoked":
            f.role = "read"
        if change == "drift":
            f.item["title"] = "Changed"
        b = dispatch(f.e, f.api, f.api)
        return b["authorized"] and not f.posts
    except SystemExit:
        return False


def gates():
    cases = 0
    for op in ["security-scan-merged", "security-scan", "security-verify"]:
        for kind in ["issue", "pr"] if op == "security-verify" else ["pr"]:
            changes = ["", "repo", "drift"]
            if op != "security-verify":
                changes += ["base", "unmerged", "short"]
            if op == "security-scan-merged":
                changes += [
                    "event",
                    "stale",
                    "duplicate",
                    "missing",
                    "merger",
                    "no-event-sha",
                ]
            else:
                changes += ["denied", "revoked"]
            for c in changes:
                assert gate(op, c, kind) == (c in ("", "no-event-sha")), (op, c, kind)
                cases += 1
    assert not gate("security-verify", "base")
    print(cases + 1, "scanner authorization cases passed")


def scanner(root):
    root = Path(root).resolve()
    repo = root / "paperlens"
    repo.mkdir()
    h = root / ".handoff/evo"
    h.mkdir(parents=True)
    bin = root / "bin"
    bin.mkdir()
    env = dict(
        PATH=str(bin) + ":" + os.environ["PATH"],
        HOME=str(root),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ALLOW_PROTOCOL="file",
        OC_OUTPUT_FILE=str(root / "result"),
        SNYK_TOKEN="nonfunctional-fixture",
        FAKE=str(bin / "cli"),
    )

    def git(*args):
        return sp.check_output(
            ["git", "-C", repo, *args], env=env, text=True, stderr=sp.PIPE
        ).strip()

    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", repo.as_uri())

    def commit(content):
        (repo / "sample.txt").write_text(content)
        git("add", "sample.txt")
        git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        return git("rev-parse", "HEAD")

    a = commit("example line\n")
    b = commit("header\nexample line\n")
    # Only synthetic stub output is written. Never fetch the CLI or contact Snyk.
    (bin / "api").write_text(
        (Path(__file__).with_name("fixtures") / "scanner_api.py").read_text()
    )
    (bin / "curl").write_text("""#!/bin/sh
case "$*" in *api.github.com*) exec "$(dirname "$0")/api" "$@";; esac
while [ "$1" != "-o" ]; do shift || exit 1; done
case "$2" in
*/summarize-results.sh) echo 'test -s "$1" && { test "$2" = 0 || test "$2" = 1; }' > "$2";;
*/install-snyk-cli.sh) echo 'echo "$FAKE"' > "$2";;
*) echo 'exit 0' > "$2";;
esac
""")
    (bin / "cli").write_text("""#!/bin/sh
if [ "$1" = "--version" ]; then echo fixture; exit 0; fi
touch "$HOME/scan-started"
for arg; do case "$arg" in --json-file-output=*) printf '%s' "$DATA" > "${arg#*=}";; esac; done
exit "$RC"
""")
    for f in bin.iterdir():
        f.chmod(0o755)
    s1, s2 = [
        next(s["params"] for s in workflow(w) if s["id"] == "run-evo")
        for w in ("snyk-evo-scan-merged-code", "snyk-evo-verify-security-fix")
    ]
    assert s1["script"] == s2["script"]

    def scan(data, sha=a, rc=1, verify=False, ok=True, scenario="", **kw):
        config = s2 if verify else s1
        env.update(config["env"], DATA=json.dumps(data), RC=str(rc))
        target = dict(
            mode=env["SCAN_MODE"], repository="lirantal/paperlens", revision=sha
        )
        web = "https://github.com/lirantal/paperlens"
        url = web + "/pull/23"
        env.update(
            EVENT_PR="23",
            EVENT_REPO="lirantal/paperlens",
            EVENT_ISSUE="",
            EVENT_MERGE="" if verify else sha,
        )
        target.update(pullRequestNumber=23, pullRequestUrl=url)
        ident = dict(
            version=1, repository="lirantal/paperlens", rule="fixture", anchors=[]
        )
        fp = hashlib.sha256(
            json.dumps(ident, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if verify:
            target.update(
                issueNumber=13,
                issueUrl=web + "/issues/13",
                expectedFingerprint=fp,
                originalIdentity=ident,
            )
        pr = dict(
            number=23,
            id=17,
            html_url=url,
            base=dict(ref="main", repo=dict(id=1, full_name="lirantal/paperlens")),
            head=dict(sha=sha, repo=dict(id=2)),
            merged=not verify,
            merged_at=None if verify else "2026-03-01",
            state="open" if verify else "closed",
            merge_commit_sha=sha,
            body="proposal",
        )
        item = dict(
            id=4,
            number=13,
            html_url=web + "/issues/13",
            state="open",
            body="<!-- security-finding:v1:" + fp + " -->",
        )
        event = dict(
            event="cross-referenced",
            source=dict(issue=dict(pull_request={}, html_url=url, state="open")),
        )
        history = [event]
        if scenario == "wrong-event":
            env["EVENT_REPO"] = "other/repo"
        if scenario == "wrong-number":
            env["EVENT_PR"] = "24"
        if scenario == "wrong-base":
            pr["base"]["ref"] = "release"
        if scenario == "wrong-url":
            target["pullRequestUrl"] = url + "0"
        if scenario == "unmerged":
            pr["merged"] = False
        if scenario == "closed":
            pr["state"] = "closed"
        if scenario == "missing":
            env["EVENT_PR"] = ""
        if scenario == "stale":
            target["revision"] = a if verify else b
        if scenario == "wrong-marker":
            item["body"] = ""
        if scenario == "wrong-identity":
            ident["rule"] = "modified"
        if scenario == "wrong-issue":
            target["issueNumber"] = 14
        if scenario in ("issue", "issue-other", "owner", "stranger"):
            env.update(
                EVENT_PR="", EVENT_ISSUE="14" if scenario == "issue-other" else "13"
            )
        if scenario in ("owner", "stranger"):
            history = [
                dict(
                    event="commented",
                    author_association="OWNER" if scenario == "owner" else "NONE",
                    body=url,
                )
            ]
        if scenario == "ambiguous":
            history.append(
                dict(
                    event="cross-referenced",
                    source=dict(
                        issue=dict(pull_request={}, html_url=url + "0", state="open")
                    ),
                )
            )
        if scenario == "incomplete":
            history *= 100
        if scenario == "unlinked":
            history = []
        fake = {
            "pulls/23": pr,
            "issues/13": item,
            "issues/13/timeline?per_page=100": history,
            "move": {"before": 2, "after": 3}.get(scenario, 0),
            "fail": scenario == "unavailable",
        }
        (bin / "response").write_text(json.dumps(fake))
        (bin / "calls").write_text("")
        target.update(kw)
        (h / "target.json").write_text(json.dumps(target))
        result = root / "result"
        result.unlink(missing_ok=True)
        started = root / "scan-started"
        started.unlink(missing_ok=True)
        p = sp.run(
            ["bash", "-c", config["script"]],
            env=env,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=25,
        )
        assert (p.returncode == 0) == ok, (scenario, kw, p.stderr[-300:])
        if scenario:
            assert started.exists() == (ok or scenario == "after"), scenario
        if not ok:
            assert not result.exists()
            return
        summary = json.loads(result.read_text())
        assert started.exists() and (bin / "calls").read_text() == "PPP"
        assert summary["revision"] == git("rev-parse", "HEAD") == sha
        assert "private-fixture" not in result.read_text()
        return json.loads((h / "findings.json").read_text())

    def finding(line=1, file="sample.txt"):
        return dict(
            title="Synthetic observation",
            rule_id="TEST",
            locations=[dict(file_path=file, from_line=line)],
            description="private-fixture",
        )

    first = scan(dict(findings=[finding()]))
    second = scan(dict(findings=[finding(2)]), b, verify=True)
    assert first["findings"][0]["marker"] == second["findings"][0]["marker"]
    assert scan(dict(findings=[]), b, rc=0, verify=True)["outcome"] == "clean"
    for data in (
        {},
        dict(findings=[finding(), finding()]),
        dict(findings=[finding(99)]),
        dict(findings=[finding(file="../bad")]),
    ):
        scan(data, ok=False)
    for options in [
        dict(repository="demo/project"),
        dict(mode="verification"),
        dict(revision="abc"),
        dict(rc=2),
        dict(revision="0" * 40),
    ]:
        scan(dict(findings=[]), ok=False, **options)
    print(
        "12 scanner executions passed including synthetic detection, verification, redaction and failure stops"
    )
    assert scan(dict(findings=[]), rc=1)["outcome"] == "clean"

    for case in (
        "wrong-event",
        "wrong-number",
        "wrong-base",
        "unavailable",
        "stale",
        "before",
        "after",
        "missing",
        "wrong-url",
        "unmerged",
    ):
        scan(dict(findings=[]), sha=a, rc=0, ok=False, scenario=case)
    for case in ("issue", "owner"):
        scan(dict(findings=[]), sha=b, rc=0, verify=True, scenario=case)
    for case in (
        "wrong-event",
        "wrong-number",
        "wrong-base",
        "unavailable",
        "stale",
        "before",
        "after",
        "wrong-url",
        "closed",
        "wrong-marker",
        "wrong-identity",
        "wrong-issue",
        "ambiguous",
        "unlinked",
        "incomplete",
        "stranger",
        "issue-other",
    ):
        scan(dict(findings=[]), sha=b, rc=0, ok=False, verify=True, scenario=case)
    print("42 total scanner runs passed with local substitutes for vendor services")


if __name__ == "__main__":
    gates()
    with tempfile.TemporaryDirectory() as tmp:
        scanner(tmp)
