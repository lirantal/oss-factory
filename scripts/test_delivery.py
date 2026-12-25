"""Run exported checkout and delivery scripts against disposable file remotes only."""

import json, os, subprocess as sp, tempfile
from pathlib import Path
from regression_support import workflow

steps = {s["id"]: s["params"] for s in workflow("fix-review-comments")}
assert steps["checkout-pr-head"]["script"].startswith("set -e")
assert (
    steps["deliver-fix"]["env"]["CHECKOUT_HEAD"]
    == "{{outputs.checkout-pr-head.output.head}}"
)
assert (
    steps["deliver-fix"]["env"]["CHECKOUT_BINDING"]
    == "{{outputs.checkout-pr-head.output.binding}}"
)
checkout = steps["checkout-pr-head"]["script"]
deliver = steps["deliver-fix"]["script"]
source = "def dates(values):\n    return sorted(values, reverse=True)\n"
fixed = "def dates(values):\n    return sorted(values)\n"


def suite(tmp):
    root = Path(tmp).resolve()
    repo = root / "job" / "src"
    repo.mkdir(parents=True)
    bin = root / "bin"
    bin.mkdir()
    out = root / "out"
    env = dict(
        PATH=str(bin) + ":" + os.environ["PATH"],
        HOME=str(root),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ALLOW_PROTOCOL="file",
        GIT_AUTHOR_NAME="Fixture",
        GIT_COMMITTER_NAME="Fixture",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_EMAIL="test@example.invalid",
        GIT_AUTHOR_DATE="2026-01-01T01:00:00Z",
        GIT_COMMITTER_DATE="2026-01-01T01:00:00Z",
        PR_REPO="demo/project",
        PR_NUMBER="23",
        REVIEW_SCOPE="existing",
        REVIEW_FINGERPRINT="existing",
        OC_OUTPUT_FILE=str(out),
    )

    def run(*cmd, ok=True, stdin=None):
        p = sp.run(
            cmd,
            input=stdin,
            cwd=repo,
            env=env,
            timeout=20,
            capture_output=True,
            text=True,
        )
        if ok and p.returncode:
            raise RuntimeError(p.stderr)
        return p

    def git(*args):
        return run("git", *args).stdout.strip()

    def commit(text, msg):
        (repo / "dates.py").write_text(text)
        git("add", ".")
        git("commit", "-qm", msg)
        return git("rev-parse", "HEAD")

    curl = bin / "curl"
    curl.write_text(
        '#!/bin/sh\nif test -f "$HOME/first"; then mv "$HOME/first" "$HOME/later"; elif test -f "$HOME/later"; then exit 22; fi\ntest "$FAILMETA" != yes || exit 22\nprintf "%s" "$PRDATA"\n'
    )
    curl.chmod(0o755)
    git("init", "-q", "-b", "main")
    git("config", "url." + root.as_uri() + "/.insteadOf", "https://github.com/")
    for r in ("demo/project", "xgbtxy/paperlens"):
        git("init", "--bare", "-q", str(root / (r + ".git")))
    up = "https://github.com/demo/project.git"
    fork = "https://github.com/xgbtxy/paperlens.git"
    branch = "refs/heads/change"
    prref = "refs/pull/23/head"
    a = commit(source, "Propose sorted dates")
    for url, ref in [
        (up, prref),
        (up, "refs/heads/main"),
        (fork, branch),
        (up, branch),
    ]:
        git("push", "-q", url, a + ":" + ref)

    def metadata(
        remote="xgbtxy/paperlens",
        edits=True,
        ref="change",
        sha=a,
        state="open",
        meta=True,
        number=23,
        label="pr-to-merge-authorized",
    ):
        env.update(
            FAILMETA="no" if meta else "yes",
            PRDATA=json.dumps(
                dict(
                    id=234,
                    number=number,
                    merged=False, draft=False, labels=[dict(name=label)],
                    base=dict(repo=dict(full_name="demo/project", id=1, default_branch="main"), ref="main"),
                    state=state,
                    head=dict(
                        sha=sha,
                        ref=ref,
                        repo=dict(
                            full_name=remote,
                            default_branch="main",
                            id=1 if remote == "demo/project" else 2,
                        ),
                    ),
                    maintainer_can_modify=edits,
                )
            ),
        )

    def get(sha, **kw):
        metadata(sha=sha, **kw)
        run("bash", "-c", checkout)
        snap = json.loads(out.read_text())
        assert snap["head"] == git("rev-parse", "HEAD") == sha
        assert run("git", "symbolic-ref", "-q", "HEAD", ok=False).returncode
        env.update(CHECKOUT_BINDING=snap["binding"], CHECKOUT_HEAD=snap["head"])

    def verify(status, script=deliver, **kw):
        metadata(**kw)
        out.unlink(missing_ok=True)
        run("bash", "-c", script)
        v = json.loads(out.read_text())
        assert v["status"] == status, (status, v)
        print(status, v["reason"][:36])

    for change in (
        dict(sha="0" * 40),
        dict(number=24),
        dict(state="closed"),
        dict(meta=False),
    ):
        metadata(**change)
        assert run("bash", "-c", checkout, ok=False).returncode, change
    get(a, edits=False)
    verify("no-changes", edits=False)
    b = commit(fixed, "Order dates oldest first")

    def tip(url):
        return git("ls-remote", url, branch).split()[0]

    verify("blocked", meta=False)
    verify("blocked", edits=True)
    verify("blocked", ref="other", edits=False)
    verify("blocked", number=24)
    (root / "first").touch()
    verify("blocked", edits=False)
    (root / "later").unlink()
    assert not (root / "job/.overcut-pr-delivery/fixes.patch").exists()
    ci = next(s["params"] for s in workflow("fix-ci-failures") if s["id"] == "deliver-fix")
    assert ci["env"]["CI_LABEL"] == "{{trigger.trigger.label}}"
    env["CI_LABEL"] = "pr-to-merge-authorized"
    verify("blocked", ci["script"], edits=False, label="pr-to-ready-authorized")
    verify("patch", ci["script"], edits=False)
    verify("patch", edits=False)
    patch = root / "job/.overcut-pr-delivery/fixes.patch"
    git("apply", "--check", "--reverse", str(patch))
    git("checkout", "-q", "--detach", a)
    git("apply", str(patch))
    assert (repo / "dates.py").read_text() == fixed
    git("apply", "--reverse", str(patch))
    git("checkout", "-q", "--detach", b)
    get(a, ref="main")
    git("checkout", "-q", "--detach", b)
    verify("patch", ref="main")
    get(a)
    git("checkout", "-q", "--detach", b)
    verify("blocked", state="closed")
    verify("blocked", sha=b)
    verify("blocked", meta=False)
    assert tip(fork) == a
    git(
        "config",
        "--file",
        str(root / "xgbtxy/paperlens.git/config"),
        "receive.denyCurrentBranch",
        "refuse",
    )
    hook = root / "xgbtxy/paperlens.git/hooks/pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    verify("patch")
    assert tip(fork) == a
    assert "forkDelivery" not in json.loads(out.read_text())
    hook.unlink()
    # Intercept only push. The rest of the checkout and verification uses real file remotes.
    import shutil
    wrapper = bin / "git"
    wrapper.write_text(f"""#!/bin/sh
case " $* " in
  *" push "*) echo "$FAIL_PUSH" >&2; exit 128 ;;
esac
exec "{shutil.which('git')}" "$@"
""")
    wrapper.chmod(0o755)
    for message, eligible in [
        ("fatal: could not read Username for 'https://github.com': terminal prompts disabled", True),
        ("fatal: could not read Username for 'https://github.com/xgbtxy/paperlens.git': terminal prompts disabled", True),
        ("fatal: could not read Username for 'https://github.com/other/paperlens.git': terminal prompts disabled", False),
        ("fatal: could not read Username for 'https://github.com/xgbtxy/paperlensXgit': terminal prompts disabled", False),
        ("fatal: could not read Username for 'https://github.com/xgbtxy/paperlens.git': terminal prompts disabled\nremote: GH006: protected branch", False),
        ("remote: Permission to xgbtxy/paperlens.git denied to some-user.", True),
        ("remote: Write access to repository not granted.", True),
        ("fatal: The requested URL returned error: 403", False),
        ("remote: GH006: Protected branch update failed", False),
        ("fatal: timed out", False),
        ("non-fast-forward", False),
    ]:
        env["FAIL_PUSH"] = message
        verify("patch")
        record = json.loads(out.read_text())
        assert ("forkDelivery" in record) == eligible
        if eligible:
            import base64, hashlib
            ticket = record["forkDelivery"]
            assert ticket["head"] == a and ticket["tree"] == git("rev-parse", b + "^{tree}")
            assert base64.b64decode(ticket["patch"]) == patch.read_bytes()
            assert ticket["digest"] == hashlib.sha256(patch.read_bytes()).hexdigest()
    wrapper.unlink()
    verify("pushed")
    assert tip(fork) == b and tip(up) == a
    verify("blocked")
    get(a, remote="demo/project", edits=False)
    git("checkout", "-q", "--detach", b)
    verify("pushed", remote="demo/project", edits=False)
    assert tip(up) == b and git("ls-remote", up, "refs/heads/main").split()[0] == a
    git("push", "-q", up, b + ":" + prref)
    get(b)
    run(
        "python3",
        "-I",
        "-c",
        (repo / "dates.py").read_text() + "assert dates([2,1])==[1,2]",
    )
    assert git("rev-parse", "refs/overcut/reviewed-head") == b != a
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / ".github/workflows/demo.yml").write_text("name: fixture\n")
    commit(fixed, "Workflow edit")
    verify("blocked", sha=b)
    print("heads", a, b)
    print("4 checkout rejections and 27 delivery cases passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        suite(tmp)
