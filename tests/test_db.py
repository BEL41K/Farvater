import tempfile
import unittest
from collections import Counter
from datetime import date
from pathlib import Path
from unittest import mock

from app import db, leasing, seed


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.conn = db.connect(Path(self.folder.name) / "test.db")
        seed.seed(self.conn)

    def tearDown(self):
        self.conn.close()
        self.folder.cleanup()

    def count(self, table):
        return self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def allocate(self, engine="python"):
        return db.run_allocation(self.conn, db.DEFAULT_FUND_LIMIT, db.DEFAULT_RATE_BP, engine)

    def test_seed(self):
        totals = db.summary(self.conn)
        self.assertEqual((self.count("clients"), self.count("vehicles"), self.count("requests")), (12, 8, 24))
        self.assertEqual(totals["active_contracts"], 6)
        self.assertEqual(totals["overdue_payments"], 1)
        self.assertEqual(totals["statuses"]["NEW"], 18)

    def test_default_limit_gives_all_outcomes_and_grades(self):
        result = self.allocate()
        self.assertEqual(set(Counter(d["status"] for d in result["decisions"])),
                         {"APPROVED", "WAIT_LIMIT", "WAIT_STOCK", "REJECTED"})
        self.assertEqual({d["grade"] for d in result["decisions"]}, {"A", "B", "C", "D"})
        self.assertLessEqual(result["fund_used"], db.DEFAULT_FUND_LIMIT)

    def test_repeat_does_not_duplicate_contracts(self):
        self.allocate()
        contracts, stock = self.count("contracts"), db.list_vehicles(self.conn)
        second = self.allocate("java")
        approved = sum(d["status"] == "APPROVED" for d in second["decisions"])
        self.assertEqual(self.count("contracts"), contracts + approved)
        duplicates = self.conn.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT request_id) FROM contracts").fetchone()[0]
        self.assertEqual(duplicates, 0)
        self.assertTrue(all(v["stock"] >= 0 for v in stock))

    def test_nothing_to_allocate(self):
        with db.transaction(self.conn):
            self.conn.execute("UPDATE requests SET status = 'REJECTED' WHERE status <> 'APPROVED'")
        with self.assertRaises(db.Conflict):
            self.allocate()

    def test_rollback_on_error(self):
        before = (self.count("allocation_runs"), self.count("contracts"), self.count("payments"),
                  db.list_requests(self.conn), db.list_vehicles(self.conn))
        real, calls = db.create_contract, []

        def fail_on_second(*args):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("сбой")
            real(*args)

        with mock.patch.object(db, "create_contract", fail_on_second), self.assertRaises(RuntimeError):
            self.allocate()
        after = (self.count("allocation_runs"), self.count("contracts"), self.count("payments"),
                 db.list_requests(self.conn), db.list_vehicles(self.conn))
        self.assertEqual(after, before)

    def test_payments_match_schedule(self):
        contract = db.get_contract(self.conn, 1)
        self.assertEqual(sum(p["principal"] for p in contract["payments"]) + contract["buyout"],
                         contract["financed"])
        self.assertEqual(len(contract["payments"]), contract["term_months"])

    def test_pay_next(self):
        overdue = [c for c in db.list_contracts(self.conn) if c["overdue_count"]]
        paid = db.pay_next(self.conn, overdue[0]["id"])
        self.assertEqual(paid["overdue_count"], 0)
        self.assertEqual(paid["paid_count"], overdue[0]["paid_count"] + 1)
        with self.assertRaises(db.NotFound):
            db.pay_next(self.conn, 999)

    def test_new_request_and_quote(self):
        before = self.count("requests")
        quote = db.quote(self.conn, 1, 1, 20, 36, "ANNUITY")
        self.assertEqual(self.count("requests"), before)
        self.assertEqual(len(quote["schedule"]), 36)
        self.assertEqual(quote["advance"] + quote["financed"], quote["price"])
        created = db.create_request(self.conn, 1, 1, 20, 36, "ANNUITY")
        self.assertEqual((created["status"], created["price"]), ("NEW", quote["price"]))
        with self.assertRaises(db.NotFound):
            db.create_request(self.conn, 999, 1, 20, 36, "ANNUITY")

    def test_add_months(self):
        self.assertEqual(db.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(db.add_months(date(2026, 11, 15), 3), date(2027, 2, 15))


if __name__ == "__main__":
    unittest.main()
