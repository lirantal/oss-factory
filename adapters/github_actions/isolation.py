"""Local, disposable template fork and interrupted installation. No service or account access."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from fac_ownership import read
from fac_plan import digest
from portable_jobs import project
from .adapter import FIXTURE, KEYS, ROOT, require
from .planning import load_register

# A closed test identity. There is intentionally no schema for accepting real credentials.
STAGING = dict(target="isolated-actions-fixture", environment="staging",
               selection=dict(repository=FIXTURE, id="destination-only-17", optIn=True),
               credentialRef="fixture-only-reviewer", signer="fixture-only-signer",
               branchRules=dict(base="main", exactHead=True, bypass=False))


def verify_selection(selection):
    if not isinstance(selection, dict) or set(selection) != set(STAGING):
        raise ValueError("Require an explicit destination with no extra grants")
    for key, expected in STAGING.items():
        require(digest(selection[key]) == digest(expected), "Missing or foreign destination field · " + key)


def template(root):
    """Copy portable sources by name. Neither a full checkout nor an ignored local file enters the kit."""
    target = Path("adapters/github_actions")
    paths = ([Path("scripts") / name for name in
              ("fac_standalone.py", "fac_plan.py", "fac_ownership.py", "portable_jobs.py")]
             + [target / name for name in ("adapter.py", "programs.py", "planning.py", "replay.py",
                                            "reproduce.py", "baseline.json", "snapshots/state.json")]
             + [target / "snapshots" / (key + ".yml") for key in KEYS]
             + [Path("spec") / name for name in ("standalone.json", *(k + "-cases.json" for k in KEYS))])
    files = {}
    paths.append(target / "KIT.md")
    for relative in paths:
        path = root / relative
        require(path.resolve() == root.resolve() / relative and path.is_file(), "Invalid template source")
        files[str(relative)] = path.read_text()
    files["README.md"] = files.pop(str(target / "KIT.md"))
    files["spec/factory.json"] = json.dumps(project(read(root / "spec/factory.json")), indent=2) + "\n"
    files["destination.json"] = json.dumps(dict(active=False, target=None, credentialRef=None, signer=None,
                                                 selection=None, branchRules=None, environment=None)) + "\n"
    return files


def kit(root):
    """Build a deterministic local archive with no Git metadata or source account."""
    sources = template(root)
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, text in sorted(sources.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, text)
    return output.getvalue()


def fork(directory, sources):
    """Make a new local Git history with no source remote, hooks or inherited Git settings."""
    parent = directory / "template"
    child = directory / "fork"
    parent.mkdir()
    env = dict(HOME=str(directory), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")

    def git(root, *args):
        return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=root, env=env,
                              check=True, capture_output=True, timeout=20).stdout

    git(parent, "init", "-q", "--template=")
    for name, text in sources.items():
        path = parent / name
        require(path.resolve().is_relative_to(parent) and ".git" not in path.parts, "Invalid template filename")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(parent, "add", ".")
    git(parent, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-q", "-m", "Isolated portability template")
    git(directory, "clone", "-q", "--no-hardlinks", "--template=", str(parent), str(child))
    git(child, "remote", "remove", "origin")
    require(not git(child, "remote") and not (child / ".github").exists()
            and not (child / "adapters/overcut").exists()
            and read(child / "destination.json") == dict(active=False, target=None, signer=None, selection=None,
                                                        branchRules=None, credentialRef=None, environment=None),
            "Fork inherited deployment state")
    result = subprocess.run([sys.executable, "-I", "-B", "adapters/github_actions/reproduce.py"],
                            cwd=child, env=env, capture_output=True, text=True, check=True, timeout=120)
    require(not git(child, "status", "--porcelain"), "Fork execution modified the template")
    return child, json.loads(result.stdout)


def install(folder, selection, artifacts, receipt, interrupt=None):
    """Restore exactly two disabled fixture files. Never touch a workflow dispatch directory."""
    verify_selection(selection)
    require(folder.name == "inactive" and folder.is_dir() and folder.resolve() == folder
            and ".github" not in folder.parts and set(artifacts) == set(KEYS), "Invalid fixture destination")
    hashes = {k: sha256(raw).hexdigest() for k, raw in artifacts.items()}
    require(digest([selection, hashes]) == receipt, "Stale staging approval")
    baseline = load_register(ROOT / "baseline.json")
    require(all(hashes[k] == baseline[k]["sha256"] for k in KEYS), "Unreviewed fixture content")
    files = {k + ".yml": artifacts[k] for k in KEYS}
    files["verified.json"] = json.dumps(dict(receipt=receipt, active=False, credentials=[], deployable=False)).encode()
    present = {p.name for p in folder.iterdir()}
    require(present <= files.keys() and ("verified.json" not in present or present == files.keys()),
            "Unexpected installation state")
    def matches(name):
        path = folder / name
        return (not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1
                and path.read_bytes() == files[name])
    require(all(matches(k) for k in present), "Conflicting destination file")
    for name, raw in files.items():
        if name in present:
            continue
        if name == "verified.json":
            require(all(matches(k) for k in files if k != name), "Failed installation readback")
        with TemporaryDirectory(dir=folder.parent) as tmp:
            staged = Path(tmp) / "record"
            staged.write_bytes(raw)
            os.link(staged, folder / name)
        require(matches(name), "Failed installation readback")
        if interrupt:
            interrupt(name)
    return len(files) - len(present)


def rehearse(root, plans, archive):
    with ZipFile(BytesIO(archive)) as bundle:
        sources = {name: bundle.read(name).decode() for name in bundle.namelist()}
        require(sources == template(root) and len(sources) == len(bundle.infolist()), "Template archive mismatch")
    with TemporaryDirectory() as name:
        directory = Path(name).resolve()
        child, result = fork(directory, sources)
        expected = {k: dict(contract=p["contractDigest"], workflow=p["desired"]["sha256"],
                            cases=len(p["cases"]), results=digest(p["cases"])) for k, p in plans.items()}
        require(result == dict(jobs=expected, deployable=False, bound=False), "Fork changed the contract")
        folder = directory / "inactive"
        folder.mkdir()
        artifacts = {k: (child / "adapters/github_actions/snapshots" / (k + ".yml")).read_bytes() for k in KEYS}
        receipt = digest([STAGING, {k: expected[k]["workflow"] for k in KEYS}])

        def loss(filename):
            if filename == KEYS[0] + ".yml":
                raise TimeoutError

        try:
            install(folder, STAGING, artifacts, receipt, loss)
        except TimeoutError:
            require(len(list(folder.iterdir())) == 1, "Unexpected interruption point")
        else:
            raise ValueError("No simulated interruption")
        retry = install(folder, STAGING, artifacts, receipt)
        repeat = install(folder, STAGING, artifacts, receipt)
        require(retry == 2 and repeat == 0, "Installation did not converge")
        return dict(templateDigest=digest(sources), independent=result, retained=1, resumedWorkflows=1,
                    repeatWrites=repeat, active=False, deployable=False)
