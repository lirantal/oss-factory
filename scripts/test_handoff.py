"""Offline acceptance model for issue #4. No production claim store or worker."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import unittest

from test_intake import dispatch, intake, sample


def authorize(f):
    first = intake(f.e, f.api)
    f.e.update(PRIOR_BINDING=first["binding"], PRIOR_DECISION=first["decision"])
    return dispatch(f.e, f.api, f.api)


def current(f, receipt, producer, expected):
    # The expected producer must come from trusted execution metadata.
    if producer != expected or not all(producer):
        return False
    try:
        return receipt == authorize(f) and receipt["authorized"]
    except SystemExit:
        return False


def claim(path, receipt):
    # One active owner per item. Never free a consumed request on completion.
    item = (receipt["repository"].lower(), receipt["itemType"], receipt["number"])
    key = (*item, receipt["operation"], receipt["requestId"])
    with closing(sqlite3.connect(path)) as db:
        with db:
            return db.execute(
                "INSERT OR IGNORE INTO requests VALUES (?, ?, ?, ?, ?, 1)", key
            ).rowcount == 1


class Handoff(unittest.TestCase):
    def setUp(self):
        self.f = sample("requirements", "issue", "comment", "write")
        self.receipt = authorize(self.f)
        self.source = ("instance", "intake", "version", "run", "attempt", "route")

    def valid(self):
        return current(self.f, self.receipt, self.source, self.source)

    def test_producer(self):
        self.assertTrue(self.valid())
        for index in range(len(self.source)):
            other = list(self.source)
            other[index] = "different"
            self.assertFalse(current(self.f, self.receipt, tuple(other), self.source))

    def test_revocation_after_dispatch(self):
        self.f.role = "read"
        self.assertFalse(self.valid())

    def test_comment_edit(self):
        self.f.comment["body"] += " more"
        self.assertFalse(self.valid())

    def test_issue_revision(self):
        self.f.item["body"] += " more"
        self.assertFalse(self.valid())

    def test_head_change(self):
        self.f = sample("review", "pr", "comment", "write")
        self.receipt = authorize(self.f)
        self.f.item["head"]["sha"] = "d" * 40
        self.assertFalse(self.valid())

    def test_new_label_application(self):
        self.f = sample("requirements", "issue", "label", "write")
        self.receipt = authorize(self.f)
        self.f.events[0]["id"] += 1
        self.assertFalse(self.valid())
        self.assertNotEqual(authorize(self.f)["requestId"], self.receipt["requestId"])

    def test_concurrent_delivery_and_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "claims.db"
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    CREATE TABLE requests(repo, kind, number, operation, request, active,
                        PRIMARY KEY(repo, kind, number, operation, request));
                    CREATE UNIQUE INDEX owner ON requests(repo, kind, number)
                        WHERE active = 1;
                """)
                barrier = Barrier(2)

                def race(receipt):
                    barrier.wait(timeout=5)
                    return claim(path, receipt)

                self.f.e["EVENT"] = "another-delivery"
                replay = authorize(self.f)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    wins = list(pool.map(race, [self.receipt, replay]))
                self.assertEqual(sum(wins), 1)
                self.f.e["COMMENT_ID"] = "46"
                self.f.comment["id"] = 46
                fresh = authorize(self.f)
                self.assertFalse(claim(path, fresh))
                # A crash after posting leaves ownership in doubt. Reconcile
                # the existing post before releasing the single fixture owner.
                self.assertFalse(claim(path, replay))
                with db:
                    db.execute("UPDATE requests SET active = 0")
                self.assertFalse(claim(path, replay))
                self.assertTrue(claim(path, fresh))


if __name__ == "__main__":
    unittest.main()
