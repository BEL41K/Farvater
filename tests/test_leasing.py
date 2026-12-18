import copy
import unittest

from app import leasing


def request(request_id=1, **changes):
    r = {"id": request_id, "vehicle_id": 1, "category": "TRUCK", "price": 1_000_000_00,
         "advance_pct": 20, "term": 36, "schedule_type": "ANNUITY", "years_active": 10,
         "annual_revenue": 100_000_000_00, "overdue_count": 0}
    r.update(changes)
    return r


class ScheduleTest(unittest.TestCase):
    def check(self, schedule_type, term):
        financed, buyout = 812_345_67, 50_000_01
        rows = leasing.build_schedule(financed, buyout, 2250, term, schedule_type)
        self.assertEqual(len(rows), term)
        self.assertEqual(sum(r[1] for r in rows) + buyout, financed)
        self.assertEqual(rows[-1][3], buyout)
        self.assertTrue(all(r[1] >= 0 and r[2] >= 0 and r[3] >= 0 for r in rows))
        return rows

    def test_annuity(self):
        for term in (12, 60):
            rows = self.check("ANNUITY", term)
            payments = {r[1] + r[2] for r in rows[:-1]}
            self.assertEqual(len(payments), 1, "аннуитетный платёж постоянен")

    def test_linear(self):
        for term in (12, 60):
            rows = self.check("LINEAR", term)
            self.assertEqual(len({r[1] for r in rows[:-1]}), 1, "тело долга гасится равными частями")

    def test_rounding_half_up(self):
        self.assertEqual(leasing.round_half_up(2.5), 3)
        self.assertEqual(leasing.round_half_up(2.4999), 2)


class ScoringTest(unittest.TestCase):
    def test_grade_borders(self):
        for score, grade in ((34, "D"), (35, "C"), (49, "C"), (50, "B"), (69, "B"), (70, "A")):
            with self.subTest(score=score):
                self.assertEqual(leasing.grade_of(score), grade)

    def test_load_borders(self):
        for load, points in ((10, 30), (11, 22), (20, 22), (21, 12), (35, 12), (36, 0)):
            with self.subTest(load=load):
                # выручка 1200, поэтому нагрузка равна платежу
                r = request(annual_revenue=1200, advance_pct=0, years_active=0, overdue_count=2)
                self.assertEqual(leasing.score_request(r, load), points + 15)

    def test_parts(self):
        r = request(advance_pct=45, years_active=25, overdue_count=1)
        self.assertEqual(leasing.score_request(r, 0), 25 + 20 + 30 + 15 + 4)


class AllocateTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(leasing.allocate([], {}, 10 ** 9, 1800), [])

    def test_smaller_request_fits_after_refusal(self):
        big = request(1, price=5_000_000_00, advance_pct=40)
        small = request(2, price=1_000_000_00, advance_pct=20)
        result = leasing.allocate([big, small], {1: 5}, 900_000_00, 1800)
        self.assertGreater(result[0]["score"], result[1]["score"])
        self.assertEqual([d["status"] for d in result], ["WAIT_LIMIT", "APPROVED"])
        self.assertGreater(result[0]["payment"], 0)

    def test_stock_shortage(self):
        result = leasing.allocate([request(1), request(2)], {1: 1}, 10 ** 12, 1800)
        self.assertEqual([d["status"] for d in result], ["APPROVED", "WAIT_STOCK"])

    def test_equal_score_smaller_sum_then_id(self):
        requests = [request(3), request(2), request(1, price=2_000_000_00)]
        result = leasing.allocate(requests, {1: 1}, 10 ** 12, 1800)
        self.assertEqual(len({d["score"] for d in result}), 1)
        self.assertEqual([d["id"] for d in result], [1, 2, 3])
        self.assertEqual([d["status"] for d in result], ["WAIT_STOCK", "APPROVED", "WAIT_STOCK"])

    def test_rejected_has_no_rate(self):
        bad = request(category="SPECIAL", advance_pct=10, years_active=0,
                      annual_revenue=1_000_00, overdue_count=3)
        d = leasing.allocate([bad], {1: 1}, 10 ** 12, 1800)[0]
        self.assertEqual((d["status"], d["grade"], d["rate_bp"], d["payment"], d["total_interest"]),
                         ("REJECTED", "D", 0, 0, 0))

    def test_input_not_changed(self):
        requests, stock = [request(1), request(2)], {1: 1}
        before = copy.deepcopy((requests, stock))
        leasing.allocate(requests, stock, 10 ** 12, 1800)
        self.assertEqual((requests, stock), before)

    def test_bad_input(self):
        cases = (
            ([request()], {1: 1}, -1, 1800),
            ([request()], {1: 1}, 100, 0),
            ([request()], {1: -1}, 100, 1800),
            ([request(), request()], {1: 1}, 100, 1800),
            ([request(price=0)], {1: 1}, 100, 1800),
            ([request(term=0)], {1: 1}, 100, 1800),
            ([request(category="BOAT")], {1: 1}, 100, 1800),
            ([request(schedule_type="OTHER")], {1: 1}, 100, 1800),
            ([request(annual_revenue=0)], {1: 1}, 100, 1800),
            ([request(advance_pct=20.0)], {1: 1}, 100, 1800),
        )
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                leasing.allocate(*case)


if __name__ == "__main__":
    unittest.main()
