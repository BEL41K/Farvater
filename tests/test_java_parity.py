import random
import unittest

from app import java_bridge, leasing


def random_cases(count, seed=2026):
    """Случайные заявки и остатки с фиксированным seed."""
    rnd = random.Random(seed)
    requests = []
    for request_id in range(1, count + 1):
        price = rnd.randrange(900_000_00, 25_000_000_00)
        requests.append({
            "id": request_id,
            "vehicle_id": rnd.randint(1, 40),
            "category": rnd.choice(sorted(leasing.CATEGORIES)),
            "price": price,
            "advance_pct": rnd.randint(10, 49),
            "term": rnd.randint(12, 60),
            "schedule_type": rnd.choice(leasing.SCHEDULE_TYPES),
            "years_active": rnd.randint(0, 20),
            "annual_revenue": rnd.randrange(2_000_000_00, 400_000_000_00),
            "overdue_count": rnd.choice((0, 0, 0, 1, 2, 3)),
        })
    stock = {vehicle_id: rnd.randint(0, 8) for vehicle_id in range(1, 41)}
    return requests, stock


class ParityTest(unittest.TestCase):
    def test_500_random_requests_match_exactly(self):
        requests, stock = random_cases(500)
        args = (requests, stock, 500_000_000_00, 1800)
        expected = leasing.allocate(*args)
        self.assertEqual({d["status"] for d in expected},
                         {"APPROVED", "WAIT_LIMIT", "WAIT_STOCK", "REJECTED"})
        self.assertEqual(java_bridge.allocate(*args), expected)

    def test_empty(self):
        self.assertEqual(java_bridge.allocate([], {}, 100, 1800), [])

    def test_error_is_reported(self):
        with self.assertRaises(java_bridge.JavaError):
            java_bridge.allocate([], {}, -1, 1800)


if __name__ == "__main__":
    unittest.main()
