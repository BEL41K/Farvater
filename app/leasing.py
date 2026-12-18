"""Распределение лимита финансирования: процедурная реализация.

Деньги в целых копейках, ставки в базисных пунктах (1800 = 18 %).
Только функции, словари и кортежи.
"""
import heapq
import math

# категория: (ликвидность, выкуп в процентах от цены)
CATEGORIES = {"TRUCK": (5, 5), "VAN": (4, 5), "BUS": (3, 3), "SPECIAL": (2, 1)}
SCHEDULE_TYPES = ("ANNUITY", "LINEAR")
# класс: (минимальный балл, надбавка к базовой ставке)
GRADES = (("A", 70, 0), ("B", 50, 200), ("C", 35, 450), ("D", 0, 0))

MIN_PRICE = 100_000
MAX_MONEY = 10 ** 15
MAX_RATE_BP = 100_000
MAX_TERM = 120
MAX_ADVANCE_PCT = 90


def round_half_up(x):
    return math.floor(x + 0.5)


def build_schedule(financed, buyout, rate_bp, term, schedule_type):
    """График платежей: список кортежей (месяц, тело, проценты, остаток после платежа)."""
    i = rate_bp / 10000 / 12
    pmt = 0
    linear_part = 0
    if schedule_type == "ANNUITY":
        k = 1.0
        for _ in range(term):
            k *= 1 + i
        pmt = round_half_up((financed * k - buyout) * i / (k - 1))
    else:
        linear_part = (financed - buyout) // term

    rows = []
    balance = financed
    for month in range(1, term + 1):
        interest = round_half_up(balance * i)
        if month == term:
            principal = balance - buyout
        elif schedule_type == "ANNUITY":
            principal = pmt - interest
        else:
            principal = linear_part
        balance -= principal
        rows.append((month, principal, interest, balance))
    return rows


def grade_of(score):
    for grade, threshold, _ in GRADES:
        if score >= threshold:
            return grade
    raise ValueError("Балл не может быть отрицательным")


def markup_of(grade):
    for name, _, markup in GRADES:
        if name == grade:
            return markup
    raise ValueError(f"Неизвестный класс: {grade}")


def load_points(load):
    if load <= 10:
        return 30
    if load <= 20:
        return 22
    if load <= 35:
        return 12
    return 0


def score_parts(request, payment):
    """Части балла. payment: первый платёж графика по базовой ставке.

    Возвращает нагрузку (процент выручки, уходящий на платежи за год) и пять кортежей
    (правило, набрано, максимум).
    """
    load = payment * 12 * 100 // request["annual_revenue"]
    overdue = request["overdue_count"]
    liquidity = CATEGORIES[request["category"]][0]
    return load, (
        ("advance", min(request["advance_pct"], 40) * 25 // 40, 25),
        ("years", min(request["years_active"], 10) * 2, 20),
        ("load", load_points(load), 30),
        ("liquidity", liquidity * 3, 15),
        ("overdue", 10 if overdue == 0 else 4 if overdue == 1 else 0, 10),
    )


def score_request(request, payment):
    """Балл 0..100: сумма частей."""
    return sum(points for _, points, _ in score_parts(request, payment)[1])


def first_payment(request, base_rate_bp):
    """Сумма финансирования, выкуп и первый платёж по базовой ставке."""
    price = request["price"]
    financed = price - price * request["advance_pct"] // 100
    buyout = price * CATEGORIES[request["category"]][1] // 100
    row = build_schedule(financed, buyout, base_rate_bp, request["term"], request["schedule_type"])[0]
    return financed, buyout, row[1] + row[2]


def check_int(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Поле {name}: ожидается целое число от {low} до {high}")


def check_input(requests, stock, fund_limit, base_rate_bp):
    check_int(fund_limit, "fund_limit", 0, MAX_MONEY)
    check_int(base_rate_bp, "base_rate_bp", 1, MAX_RATE_BP)
    for vehicle_id, count in stock.items():
        check_int(count, f"stock[{vehicle_id}]", 0, 10 ** 9)
    seen = set()
    for r in requests:
        check_int(r["id"], "id", 1, MAX_MONEY)
        if r["id"] in seen:
            raise ValueError(f"Повторяющийся номер заявки: {r['id']}")
        seen.add(r["id"])
        check_int(r["vehicle_id"], "vehicle_id", 1, MAX_MONEY)
        if r["category"] not in CATEGORIES:
            raise ValueError(f"Неизвестная категория: {r['category']}")
        if r["schedule_type"] not in SCHEDULE_TYPES:
            raise ValueError(f"Неизвестный тип графика: {r['schedule_type']}")
        check_int(r["price"], "price", MIN_PRICE, MAX_MONEY // 100)
        check_int(r["advance_pct"], "advance_pct", 0, MAX_ADVANCE_PCT)
        check_int(r["term"], "term", 1, MAX_TERM)
        check_int(r["years_active"], "years_active", 0, 1000)
        check_int(r["annual_revenue"], "annual_revenue", 1, MAX_MONEY)
        check_int(r["overdue_count"], "overdue_count", 0, 10 ** 6)


def allocate(requests, stock, fund_limit, base_rate_bp):
    """Жадное распределение лимита по приоритету. Решения возвращаются в порядке id.

    Входные данные не изменяются.
    """
    check_input(requests, stock, fund_limit, base_rate_bp)
    decisions = {}   # хеш-таблица: id -> решение
    queue = []       # куча: (-балл, сумма финансирования, id, заявка)

    for r in requests:
        financed, buyout, payment = first_payment(r, base_rate_bp)
        score = score_request(r, payment)
        grade = grade_of(score)
        decisions[r["id"]] = {
            "id": r["id"], "status": "REJECTED", "score": score, "grade": grade,
            "rate_bp": 0, "financed": financed, "buyout": buyout, "payment": 0, "total_interest": 0,
        }
        if grade != "D":
            heapq.heappush(queue, (-score, financed, r["id"], r))

    left = fund_limit
    remaining = dict(stock)
    while queue:
        _, financed, request_id, r = heapq.heappop(queue)
        decision = decisions[request_id]
        rate = base_rate_bp + markup_of(decision["grade"])
        rows = build_schedule(financed, decision["buyout"], rate, r["term"], r["schedule_type"])
        decision["rate_bp"] = rate
        decision["payment"] = rows[0][1] + rows[0][2]
        decision["total_interest"] = sum(row[2] for row in rows)

        vehicle_id = r["vehicle_id"]
        if remaining.get(vehicle_id, 0) == 0:
            decision["status"] = "WAIT_STOCK"
        elif financed > left:
            decision["status"] = "WAIT_LIMIT"
        else:
            decision["status"] = "APPROVED"
            left -= financed
            remaining[vehicle_id] -= 1

    return [decisions[request_id] for request_id in sorted(decisions)]
