"""Kill the writer after the target commit, then repair only the disposable Git repository."""
from contextlib import closing
import multiprocessing
import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest

import fac_documents as docs
from fac_documents import CONSOLE, REPORTS, TRANSFER
from fac_ownership import read
from fac_plan import digest, timestamp
from fac_simulation import Blocked, LocalTarget, propose
from fac_writer import identity, run
from prepare_canary import evidence
import rehearse_ownership as drill
from review_transfer import Mirror
from sync_overcut import write
from test_writer import outside_edit
from validate import require


def interrupt(directory, checkpoint):
    intent = read(directory / "intent.json")
    require(digest(intent) == checkpoint, "Changed intent")
    plan = intent["plan"]
    if intent["released"]:
        target = LocalTarget(directory)
        target.decide_transfer("handback", intent["releaseApproval"], plan["artifactDigest"])
    else:
        result = drill.publish((directory, plan, intent["approval"], intent["before"], intent["revision"]))
        require(result["status"] == "verified" and result["verified"] == 2, "Incomplete publication")
    os._exit(77)  # No cleanup, Git update, or return value from this process.


class GitMirror(Mirror):
    """No remote, inherited Git configuration, hooks or caller-provided checkout."""
    def git(self, *args):
        env = dict(PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_CEILING_DIRECTORIES=str(self.root.resolve().parent))
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "core.hooksPath=" + os.devnull, *args], cwd=self.root, env=env, text=True).strip()

    def commit(self, label):
        self.git("add", "--", "spec", "adapters", "skills")
        self.git("commit", "--no-gpg-sign", "-qm", label)

    def head(self):
        return self.git("rev-parse", "HEAD")

    def recover(self, directory, checkpoint):
        intent = read(directory / "intent.json")
        require(digest(intent) == checkpoint, "Changed intent")
        released = intent["released"]
        # Exclude competing simulated edits through the Git update. Never call a target writer.
        target = LocalTarget(directory)
        with closing(sqlite3.connect(target.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            text = drill.verified_resolution(target, intent["plan"], intent["approval"], intent["before"],
                                             intent["revision"], released=released)
            require(not self.git("status", "--porcelain"), "Uncommitted mirror edit")
            record = directory / (checkpoint + ".commit")
            if self.head() != intent["head"]:
                require(record.is_file() and read(record) == dict(head=self.head(), files=self.fingerprint())
                        and self.git("log", "-1", "--format=%P") == intent["head"], "Unexpected Git revision")
                self.verify("observed" if released else "managed")
                return 0
            require(not record.exists() and self.fingerprint() == intent["files"], "Changed Git baseline")
            if released:
                self.change_mode("managed", "observed")
            else:
                self.record_resolution(text)
            self.commit("Record handback" if released else "Record verified publication")
            write(record, dict(head=self.head(), files=self.fingerprint()))
            return 1


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = evidence()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.mirror = self.enterContext(GitMirror())
        self.mirror.git("init", "-q", "--template=")
        values = [self.source["baseline"], self.source["candidate"], {"report": CONSOLE}]
        self.target = LocalTarget(self.directory, documents={TRANSFER: values}, binding=digest(self.source))
        drill.decide(self.target, "adopt")
        self.mirror.change_mode("shadow", "managed")
        self.mirror.commit("Managed baseline")
        drill.console(self.target)
        drill.decide(self.target, "keep-git")
        before = self.target.observe()
        revision = self.source["source"]["revision"]
        plan = propose(before, 2, revision, timestamp())
        self.intent = dict(before=before, plan=plan, approval=plan["artifactDigest"], revision=revision)

    def crash(self, released=False):
        approval = None
        if released:
            resolution = self.intent["plan"]["artifactDigest"]
            drill.decide(self.target, "freeze", resolution)
            approval = digest(docs.decision(self.target.observe(), "handback", resolution))
        intent = dict(self.intent, released=released, releaseApproval=approval, head=self.mirror.head(),
                      files=self.mirror.fingerprint())
        write(self.directory / "intent.json", intent)
        checkpoint = digest(intent)
        process = multiprocessing.get_context("spawn").Process(target=interrupt, args=(self.directory, checkpoint))
        process.start()
        process.join(60)
        if process.is_alive():
            process.kill()
            process.join()
            self.fail("Writer failed to reach the interruption")
        self.assertEqual(process.exitcode, 77)
        self.assertEqual(self.mirror.head(), intent["head"])
        self.assertEqual(self.mirror.fingerprint(), intent["files"])
        self.mirror.verify("managed")
        self.target = LocalTarget(self.directory)
        self.assertEqual(self.target.observe()["phase"], "observed" if released else "resolving")
        drill.observe(self.target, 3, REPORTS[1])
        return checkpoint

    def repair(self, checkpoint, mode):
        state, counts = self.target.observe(), self.target.counts()
        self.assertEqual(self.mirror.recover(self.directory, checkpoint), 1)
        self.mirror.verify(mode)
        head = self.mirror.head()
        self.assertEqual(self.mirror.recover(self.directory, checkpoint), 0)
        self.assertEqual(self.mirror.head(), head)
        self.assertEqual(self.target.observe(), state)
        self.assertEqual(self.target.counts(), counts)
        self.assertEqual(counts, {"draft": 2, "publish": 2})  # console edit plus one repair

    def test_two_crashes_only_git_catches_up(self):
        self.repair(self.crash(), "managed")
        repeat = propose(self.target.observe(), 2, self.intent["revision"], timestamp())
        self.assertEqual(repeat["content"]["operations"], [])
        released = self.crash(released=True)
        plan = self.intent["plan"]
        # Stale Git must confer no authority even during the disagreement.
        with self.assertRaises(Blocked):
            run(self.directory, plan, plan["artifactDigest"], self.intent["before"], self.intent["revision"])
        self.repair(released, "observed")
        self.assertEqual(self.mirror.git("rev-list", "--count", "HEAD"), "3")
        self.assertEqual(self.mirror.git("diff", "--name-only", "HEAD^", "HEAD"),
                         "adapters/overcut/field-ownership.json")
        with self.assertRaises(ValueError):
            propose(self.target.observe(), 2, self.intent["revision"], timestamp())
        drill.console(self.target)
        self.mirror.confirm_handback(drill.observe(self.target, 4, CONSOLE))

    def refused(self, checkpoint, message):
        before = self.mirror.head(), self.mirror.fingerprint(), self.target.observe(), self.target.counts()
        with self.assertRaisesRegex(ValueError, message):
            self.mirror.recover(self.directory, checkpoint)
        self.assertEqual(before, (self.mirror.head(), self.mirror.fingerprint(),
                                  self.target.observe(), self.target.counts()))

    def test_matching_content_without_publication_evidence(self):
        checkpoint = self.crash()
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM effects WHERE token=?", (identity(self.intent["plan"]["artifactDigest"], 1),))
        self.refused(checkpoint, "publication evidence")

    def test_target_receipt_without_verified_journal(self):
        checkpoint = self.crash()
        with closing(sqlite3.connect(self.directory / "journal.sqlite")) as db, db:
            db.execute("DELETE FROM events WHERE status='verified' AND action='publish'")
        self.refused(checkpoint, "publication evidence")

    def test_missing_release_receipt_must_not_restore_authority(self):
        self.repair(self.crash(), "managed")
        checkpoint = self.crash(released=True)
        with closing(sqlite3.connect(self.target.path)) as db, db:
            db.execute("DELETE FROM transfers WHERE action='handback'")
        self.refused(checkpoint, "transfer evidence")
        self.assertEqual(self.target.observe()["phase"], "observed")

    def test_competing_edits_and_changed_intent(self):
        checkpoint = self.crash()
        self.refused("0" * 64, "Changed intent")
        self.mirror.phases.write_bytes(self.mirror.phases.read_bytes() + b" ")
        self.refused(checkpoint, "Uncommitted mirror edit")
        self.mirror.commit("Intervening edit")
        self.refused(checkpoint, "Unexpected Git revision")
        state = self.target.observe()
        state["resources"][TRANSFER]["version"] += 1
        outside_edit(self.target, state)
        self.refused(checkpoint, "Target diverged")


if __name__ == "__main__":
    unittest.main()
