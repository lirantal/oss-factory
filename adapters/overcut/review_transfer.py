"""Disposable import mirror for the report handback. No caller-supplied output path."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from compile_review import ROOT, inputs
from fac_documents import CONSOLE, REPORTS
from fac_ownership import read
from fac_plan import digest
from review import PATH, parse, render
from review_phase import READY
from review_rehearsal import example
from sync_overcut import sync, write
from validate import require


class Mirror(TemporaryDirectory):
    """Exercise the real sync and compiler on copies. Only this directory accepts fixture edits."""
    def __enter__(self):
        self.root = Path(super().__enter__())
        self.adapter = self.root / "adapters/overcut"
        for folder in ("spec", "adapters/overcut", "adapters/overcut/workflows",
                       "adapters/overcut/orchestrations", "adapters/overcut/agents"):
            (self.root / folder).mkdir(parents=True)
            for file in (ROOT / folder).glob("*.json"):
                shutil.copyfile(file, self.root / folder / file.name)
        for name in ("intake_security.py", "intake_security_runtime.py"):
            shutil.copyfile(ROOT / "adapters/overcut" / name, self.adapter / name)
        (self.adapter / "scripts").mkdir()
        shutil.copyfile(ROOT / "adapters/overcut/scripts/checkout-pr-head.sh",
                        self.adapter / "scripts/checkout-pr-head.sh")
        shutil.copytree(ROOT / "skills/oss-code-review", self.root / "skills/oss-code-review")
        shutil.copyfile(ROOT / "adapters/overcut/scripts/ready-review.py", self.adapter / "scripts/ready-review.py")
        self.policy = self.adapter / "field-ownership.json"
        self.pins = self.adapter / "review-ownership.json"
        self.archive = self.adapter / f"orchestrations/{READY}.json"
        self.phases = self.root / "spec/phases.json"
        self.baseline = read(self.archive)
        self.pin = read(self.pins)["parents"][READY]["slots"][-1]
        require(self.pin["slot"] == "report" and self.document(REPORTS[0]) == self.baseline,
                "Unexpected reporting baseline")
        self.verify("shadow")
        return self

    def document(self, text):
        result = deepcopy(self.baseline)
        definition = result["orchestration"]["definition"]
        original = definition["instructions"]
        definition["instructions"] = original[:self.pin["start"]] + text + original[self.pin["end"]:]
        return result

    def verify(self, mode):
        args = inputs(root=self.root)
        candidates, _ = render(*args)
        require(args[0]["reviewOwnership"][READY]["report"] == mode
                and all(digest(doc) == digest(parse(args[-1][k])) for k, doc in candidates.items()),
                "Mirror fails compiler readback")

    def change_mode(self, previous, mode):
        self.verify(previous)
        policy = read(self.policy)
        slots = next(row["slots"] for row in policy["fields"] if row["key"] == READY)
        slots["report"] = mode
        write(self.policy, policy)
        self.verify(mode)

    def fingerprint(self):
        return digest({str(p.relative_to(self.root)): sha256(p.read_bytes()).hexdigest()
                       for p in self.root.rglob("*.json")})

    def bundle(self, text, version):
        index = read(self.adapter / "index.json")
        row = index["orchestrations"][READY]
        update = dict(sourceId=row["sourceId"], previousPublishedVersionId=row["publishedVersionId"],
                      publishedVersionId=f"fixture-v{version}", export=self.document(text))
        return dict(verifiedDate=index["captured"], workflows={}, orchestrations={READY: update})

    def refresh(self, bundle):
        with redirect_stdout(StringIO()):
            sync(bundle, self.root)

    def reject_conflict(self, observed):
        before = self.fingerprint()
        try:
            self.refresh(self.bundle(observed, 2))
        except ValueError as exc:
            expected = f"Snapshot sync refused change to managed field export/orchestrations/{READY}{PATH}#report"
            if str(exc) != expected or self.fingerprint() != before:
                raise
        else:
            raise ValueError("Managed import was accepted")

    def record_resolution(self, readback):
        # A distinct, reviewed Git edit in the disposable mirror. Ordinary import cannot advance a pin.
        self.verify("managed")
        model, _ = example(read(self.phases), "ready-report")
        desired, _ = render(*inputs(root=self.root, model=model))
        bundle = self.bundle(readback, 3)
        verified = bundle["orchestrations"][READY]["export"]
        require(readback == REPORTS[1] and digest(verified) == digest(desired[READY]), "Unverified resolution")
        write(self.phases, model)
        write(self.archive, verified)
        register = read(self.pins)
        parent = register["parents"][READY]
        parent.update(publishedVersionId="fixture-v3", sha256=sha256(self.archive.read_bytes()).hexdigest())
        parent["slots"][-1].update(end=self.pin["start"] + len(readback), sha256=sha256(readback.encode()).hexdigest())
        write(self.pins, register)
        self.refresh(bundle)
        self.verify("managed")
        before = self.fingerprint()
        self.refresh(bundle)
        require(self.fingerprint() == before, "Repeated import changed files")

    def confirm_handback(self, observed):
        self.verify("observed")
        protected = [self.phases, self.policy, self.pins]
        before = [p.read_bytes() for p in protected]
        self.refresh(self.bundle(observed, 4))
        args = inputs(root=self.root)
        require(observed == CONSOLE and read(self.archive) == self.document(observed)
                and args[2]["orchestrations"][READY]["publishedVersionId"] == "fixture-v4"
                and [p.read_bytes() for p in protected] == before, "Handback sync changed intent or failed")
        try:
            render(*args)
        except ValueError as exc:
            if str(exc) != f"{READY}: review baseline or ownership changed":
                raise
        else:
            raise ValueError("Post-handback import silently rebound the compiler")
