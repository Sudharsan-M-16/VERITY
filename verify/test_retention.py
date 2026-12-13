import json
import unittest

from verify.retention import plan, unique


def fixture(now):
    archive = {"000000020000000000000001": "a"*64, "00000002.history": "b"*64}
    return dict(schema="verity-retention-1", complete=True, replication_healthy=True,
                archive_healthy=True, system="123", archive=archive, chains=[
                    dict(id=f"base{i}", system="123", timeline=2, epoch=now-i*86400,
                         manifest=str(i)*64, receipt_checkpoint="f"*64,
                         start="0/1000000", end="0/1100000", required=archive.copy(),
                         hold=False, restore_verified=True, receipts_verified=True,
                         wal_verified=True) for i in (2, 0, 1)])


class RetentionTest(unittest.TestCase):
    def test_only_review_oldest(self):
        self.assertEqual(plan(fixture(200000), 200000),
                         dict(retain=["base0", "base1"], review_only=["base2"], retain_all_wal=True))

    def test_block_expiry(self):
        for change in (
            lambda r: r.update(replication_healthy=False),
            lambda r: r.update(complete=False),
            lambda r: r.update(archive_healthy=False),
            lambda r: r["archive"].pop("000000020000000000000001"),
            lambda r: r["archive"].update({"00000002.history": "d"*64}),
            lambda r: r["chains"][0]["required"].pop("00000002.history"),
            lambda r: r["chains"][0].update(hold=True),
            lambda r: r["chains"][1].update(restore_verified=False),
            lambda r: r["chains"][2].update(receipts_verified=False),
            lambda r: r["chains"][1].update(manifest="2"*64),
            lambda r: r["chains"][1].update(system="321"),
            lambda r: r["chains"][1].update(end="0/FFFFFF"),
            lambda r: r.update(chains=r["chains"][:1]),
        ):
            report = fixture(200000)
            change(report)
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan(report, 200000)
        with self.assertRaises(ValueError):
            plan(fixture(200000), 286401)
        with self.assertRaises(ValueError):
            json.loads('{"hold":true,"hold":false}', object_pairs_hook=unique)
