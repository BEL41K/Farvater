"""SQLite: подключение, схема, запросы и прикладные операции."""
import calendar
import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from app import java_bridge, leasing

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = Path(__file__).with_name("schema.sql")
DB_PATH = Path(os.environ.get("FARVATER_DB", ROOT / "data" / "farvater.db"))

DEFAULT_FUND_LIMIT = 40_000_000_00  # копейки
DEFAULT_RATE_BP = 1800
ENGINES = {"python": leasing.allocate, "java": java_bridge.allocate}
PENDING = "('NEW', 'WAIT_LIMIT', 'WAIT_STOCK')"


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def connect(path=None):
    path = Path(path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    # транзакции открываются явно в transaction()
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn):
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))


@contextmanager
def transaction(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def rows(conn, sql, params=()):
    return [dict(row) for row in conn.execute(sql, params)]


def add_months(day, months):
    month0 = day.month - 1 + months
    year, month = day.year + month0 // 12, month0 % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


# Справочники и заявки

def list_clients(conn):
    return rows(conn, "SELECT * FROM clients ORDER BY name")


def list_vehicles(conn):
    """Техника с наименьшим платежом «от»: аванс 49 %, 60 месяцев, аннуитет, базовая ставка."""
    vehicles = rows(conn, "SELECT * FROM vehicles ORDER BY category, model")
    for v in vehicles:
        v["from_payment"] = estimate(v, 49, 60, "ANNUITY", DEFAULT_RATE_BP)["payment"]
    return vehicles


def estimate(vehicle, advance_pct, term_months, schedule_type, rate_bp):
    """Расчёт по технике без клиента: без балла и надбавки."""
    price = vehicle["price"]
    financed = price - price * advance_pct // 100
    buyout = price * leasing.CATEGORIES[vehicle["category"]][1] // 100
    schedule = leasing.build_schedule(financed, buyout, rate_bp, term_months, schedule_type)
    return {"score": None, "grade": None, "rate_bp": rate_bp, "price": price, "advance": price - financed,
            "financed": financed, "buyout": buyout, "payment": schedule[0][1] + schedule[0][2],
            "total_interest": sum(row[2] for row in schedule), "schedule": schedule_rows(schedule)}


def schedule_rows(schedule):
    return [{"period_no": m, "principal": p, "interest": i, "balance": b} for m, p, i, b in schedule]


# Клиентская сторона

def create_client(conn, inn, name, years_active, annual_revenue):
    with transaction(conn):
        if conn.execute("SELECT 1 FROM clients WHERE inn = ?", (inn,)).fetchone():
            raise Conflict("Клиент с таким ИНН уже зарегистрирован")
        client_id = conn.execute(
            "INSERT INTO clients (inn, name, years_active, annual_revenue) VALUES (?, ?, ?, ?)",
            (inn, name, years_active, annual_revenue)).lastrowid
    return {"id": client_id, "inn": inn, "name": name}


def client_view(conn, inn):
    """То, что видит клиент: без балла, класса и просрочек из анкеты."""
    client = conn.execute("SELECT id, inn, name FROM clients WHERE inn = ?", (inn,)).fetchone()
    if client is None:
        raise NotFound("Клиент с таким ИНН не найден")
    requests = rows(conn, """
        SELECT r.id, v.model, v.category, r.price, r.advance_pct, r.term_months, r.schedule_type, r.status,
               r.created_at, k.id AS contract_id, k.number AS contract_number
        FROM requests r
        JOIN vehicles v ON v.id = r.vehicle_id
        LEFT JOIN contracts k ON k.request_id = r.id
        WHERE r.client_id = ?
        ORDER BY r.id DESC""", (client["id"],))
    today = date.today().isoformat()
    for r in requests:
        contract_id = r.pop("contract_id")
        found = rows(conn, "SELECT due_date, principal + interest AS amount, due_date < ? AS overdue FROM payments"
                           " WHERE contract_id = ? AND paid_at IS NULL ORDER BY period_no LIMIT 1",
                     (today, contract_id))
        r["next_payment"] = found[0] if found else None
    return {"client": dict(client), "requests": requests}


REQUEST_SELECT = """
SELECT r.*, c.name AS client, v.model, v.category
FROM requests r
JOIN clients c ON c.id = r.client_id
JOIN vehicles v ON v.id = r.vehicle_id
"""


def list_requests(conn, status=None):
    if status:
        return rows(conn, REQUEST_SELECT + " WHERE r.status = ? ORDER BY r.id DESC", (status,))
    return rows(conn, REQUEST_SELECT + " ORDER BY r.id DESC")


def score_breakdown(conn, request_id):
    """Из чего сложился балл заявки. Только для сотрудника."""
    found = rows(conn, """
        SELECT r.score, r.grade, r.price, r.advance_pct, r.term_months AS term, r.schedule_type, v.category,
               c.years_active, c.annual_revenue, c.overdue_count, a.base_rate_bp
        FROM requests r
        JOIN clients c ON c.id = r.client_id
        JOIN vehicles v ON v.id = r.vehicle_id
        LEFT JOIN allocation_runs a ON a.id = r.run_id
        WHERE r.id = ?""", (request_id,))
    if not found:
        raise NotFound("Заявка не найдена")
    r = found[0]
    if r["score"] is None:
        raise Conflict("Балл появится после распределения")
    load, parts = leasing.score_parts(r, leasing.first_payment(r, r["base_rate_bp"])[2])
    values = {"advance": r["advance_pct"], "years": r["years_active"], "load": load,
              "liquidity": r["category"], "overdue": r["overdue_count"]}
    thresholds = {name: threshold for name, threshold, _ in leasing.GRADES}
    rejected = r["grade"] == "D"
    markup = None if rejected else leasing.markup_of(r["grade"])
    return {
        "score": r["score"], "grade": r["grade"],
        "threshold": thresholds["C"] if rejected else thresholds[r["grade"]],
        "base_rate_bp": r["base_rate_bp"], "markup_bp": markup,
        "rate_bp": None if rejected else r["base_rate_bp"] + markup,
        "parts": [{"rule": rule, "value": values[rule], "points": points, "max": top}
                  for rule, points, top in parts],
    }


def client_and_vehicle(conn, client_id, vehicle_id):
    client = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
    vehicle = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
    if client is None:
        raise NotFound("Клиент не найден")
    if vehicle is None:
        raise NotFound("Техника не найдена")
    return client, vehicle


def create_request(conn, client_id, vehicle_id, advance_pct, term_months, schedule_type):
    with transaction(conn):
        _, vehicle = client_and_vehicle(conn, client_id, vehicle_id)
        cursor = conn.execute(
            "INSERT INTO requests (client_id, vehicle_id, price, advance_pct, term_months, schedule_type)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (client_id, vehicle_id, vehicle["price"], advance_pct, term_months, schedule_type))
    return dict(conn.execute(REQUEST_SELECT + " WHERE r.id = ?", (cursor.lastrowid,)).fetchone())


def quote(conn, client_id, vehicle_id, advance_pct, term_months, schedule_type,
          base_rate_bp=DEFAULT_RATE_BP):
    """Предварительный расчёт без записи в БД. Без client_id балла и надбавки нет."""
    if client_id is None:
        vehicle = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        if vehicle is None:
            raise NotFound("Техника не найдена")
        return estimate(vehicle, advance_pct, term_months, schedule_type, base_rate_bp)
    client, vehicle = client_and_vehicle(conn, client_id, vehicle_id)
    item = {"id": 1, "vehicle_id": vehicle_id, "category": vehicle["category"], "price": vehicle["price"],
            "advance_pct": advance_pct, "term": term_months, "schedule_type": schedule_type,
            "years_active": client["years_active"], "annual_revenue": client["annual_revenue"],
            "overdue_count": client["overdue_count"]}
    d = leasing.allocate([item], {vehicle_id: 1}, leasing.MAX_MONEY, base_rate_bp)[0]
    schedule = []
    if d["grade"] != "D":
        schedule = schedule_rows(leasing.build_schedule(
            d["financed"], d["buyout"], d["rate_bp"], term_months, schedule_type))
    return {"score": d["score"], "grade": d["grade"], "rate_bp": d["rate_bp"], "price": vehicle["price"],
            "advance": vehicle["price"] - d["financed"], "financed": d["financed"], "buyout": d["buyout"],
            "payment": d["payment"], "total_interest": d["total_interest"], "schedule": schedule}


# Распределение

def pending_input(conn):
    """Заявки, ждущие решения, и остатки техники в формате алгоритма."""
    requests = rows(conn, f"""
        SELECT r.id, r.vehicle_id, v.category, r.price, r.advance_pct, r.term_months AS term,
               r.schedule_type, c.years_active, c.annual_revenue, c.overdue_count
        FROM requests r
        JOIN clients c ON c.id = r.client_id
        JOIN vehicles v ON v.id = r.vehicle_id
        WHERE r.status IN {PENDING}
        ORDER BY r.id""")
    stock = {row["id"]: row["stock"] for row in conn.execute("SELECT id, stock FROM vehicles")}
    return requests, stock


def create_contract(conn, item, decision, signed_at):
    contract_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM contracts").fetchone()[0]
    conn.execute(
        "INSERT INTO contracts (id, number, request_id, rate_bp, financed, buyout, signed_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (contract_id, f"ЛД-{signed_at.year}-{contract_id:06d}", item["id"], decision["rate_bp"],
         decision["financed"], decision["buyout"], signed_at.isoformat()))
    schedule = leasing.build_schedule(decision["financed"], decision["buyout"], decision["rate_bp"],
                                      item["term"], item["schedule_type"])
    conn.executemany(
        "INSERT INTO payments (contract_id, period_no, due_date, principal, interest) VALUES (?, ?, ?, ?, ?)",
        [(contract_id, month, add_months(signed_at, month).isoformat(), principal, interest)
         for month, principal, interest, _ in schedule])


def run_allocation(conn, fund_limit, base_rate_bp, engine="python", signed_at=None):
    """Распределяет лимит и записывает всё одной транзакцией."""
    signed_at = signed_at or date.today()
    with transaction(conn):
        requests, stock = pending_input(conn)
        if not requests:
            raise Conflict("Нет заявок для распределения: добавьте новую заявку")
        decisions = ENGINES[engine](requests, stock, fund_limit, base_rate_bp)
        run_id = conn.execute(
            "INSERT INTO allocation_runs (engine, fund_limit, base_rate_bp) VALUES (?, ?, ?)",
            (engine, fund_limit, base_rate_bp)).lastrowid
        items = {item["id"]: item for item in requests}
        used = 0
        for d in decisions:
            conn.execute("UPDATE requests SET status = ?, score = ?, grade = ?, run_id = ? WHERE id = ?",
                         (d["status"], d["score"], d["grade"], run_id, d["id"]))
            if d["status"] == "APPROVED":
                item = items[d["id"]]
                create_contract(conn, item, d, signed_at)
                conn.execute("UPDATE vehicles SET stock = stock - 1 WHERE id = ?", (item["vehicle_id"],))
                used += d["financed"]
        conn.execute("UPDATE allocation_runs SET fund_used = ? WHERE id = ?", (used, run_id))

    names = {r["id"]: r for r in list_requests(conn)}
    # порядок приоритета: отказы в конце
    decisions.sort(key=lambda d: (d["status"] == "REJECTED", -d["score"], d["financed"], d["id"]))
    for d in decisions:
        d["client"] = names[d["id"]]["client"]
        d["model"] = names[d["id"]]["model"]
    return {"run_id": run_id, "engine": engine, "fund_limit": fund_limit, "fund_used": used,
            "base_rate_bp": base_rate_bp, "decisions": decisions}


# Договоры и платежи

CONTRACT_SELECT = """
SELECT k.*, c.name AS client, v.model, v.category, r.advance_pct, r.term_months, r.schedule_type, r.grade,
       (SELECT COUNT(*) FROM payments p WHERE p.contract_id = k.id AND p.paid_at IS NOT NULL) AS paid_count,
       (SELECT COUNT(*) FROM payments p WHERE p.contract_id = k.id AND p.paid_at IS NULL
                                          AND p.due_date < :today) AS overdue_count
FROM contracts k
JOIN requests r ON r.id = k.request_id
JOIN clients c ON c.id = r.client_id
JOIN vehicles v ON v.id = r.vehicle_id
"""


def list_contracts(conn):
    return rows(conn, CONTRACT_SELECT + " ORDER BY k.id DESC", {"today": date.today().isoformat()})


def get_contract(conn, contract_id):
    today = date.today().isoformat()
    found = rows(conn, CONTRACT_SELECT + " WHERE k.id = :id", {"today": today, "id": contract_id})
    if not found:
        raise NotFound("Договор не найден")
    contract = found[0]
    contract["payments"] = rows(
        conn, "SELECT period_no, due_date, principal, interest, paid_at,"
              " (paid_at IS NULL AND due_date < ?) AS overdue"
              " FROM payments WHERE contract_id = ? ORDER BY period_no", (today, contract_id))
    return contract


def pay_next(conn, contract_id):
    """Отмечает ближайший неоплаченный платёж."""
    with transaction(conn):
        if conn.execute("SELECT 1 FROM contracts WHERE id = ?", (contract_id,)).fetchone() is None:
            raise NotFound("Договор не найден")
        row = conn.execute("SELECT MIN(period_no) FROM payments WHERE contract_id = ? AND paid_at IS NULL",
                           (contract_id,)).fetchone()
        if row[0] is None:
            raise Conflict("Все платежи по договору уже оплачены")
        conn.execute("UPDATE payments SET paid_at = ? WHERE contract_id = ? AND period_no = ?",
                     (date.today().isoformat(), contract_id, row[0]))
    return get_contract(conn, contract_id)


def summary(conn):
    statuses = {s: 0 for s in ("NEW", "APPROVED", "WAIT_LIMIT", "WAIT_STOCK", "REJECTED")}
    for row in conn.execute("SELECT status, COUNT(*) FROM requests GROUP BY status"):
        statuses[row[0]] = row[1]
    financed, active = conn.execute("""
        SELECT COALESCE(SUM(financed), 0), COUNT(*) FROM contracts k
        WHERE EXISTS (SELECT 1 FROM payments p WHERE p.contract_id = k.id AND p.paid_at IS NULL)""").fetchone()
    overdue = conn.execute("SELECT COUNT(*) FROM payments WHERE paid_at IS NULL AND due_date < ?",
                           (date.today().isoformat(),)).fetchone()[0]
    last = rows(conn, "SELECT * FROM allocation_runs ORDER BY id DESC LIMIT 1")
    by_category = {row["category"]: row for row in conn.execute("""
        SELECT v.category, COUNT(*) AS contracts, SUM(k.financed) AS financed
        FROM contracts k
        JOIN requests r ON r.id = k.request_id
        JOIN vehicles v ON v.id = r.vehicle_id
        WHERE EXISTS (SELECT 1 FROM payments p WHERE p.contract_id = k.id AND p.paid_at IS NULL)
        GROUP BY v.category""")}
    categories = [{"category": name,
                   "contracts": by_category[name]["contracts"] if name in by_category else 0,
                   "financed": by_category[name]["financed"] if name in by_category else 0}
                  for name in leasing.CATEGORIES]
    # по дате: просроченные оказываются первыми
    upcoming = rows(conn, """
        SELECT p.contract_id, k.number, c.name AS client, v.model, v.category, p.due_date,
               p.principal + p.interest AS amount, p.due_date < ? AS overdue
        FROM payments p
        JOIN contracts k ON k.id = p.contract_id
        JOIN requests r ON r.id = k.request_id
        JOIN clients c ON c.id = r.client_id
        JOIN vehicles v ON v.id = r.vehicle_id
        WHERE p.paid_at IS NULL
        ORDER BY p.due_date, p.contract_id
        LIMIT 6""", (date.today().isoformat(),))
    return {"statuses": statuses, "financed": financed, "active_contracts": active,
            "in_work": statuses["NEW"] + statuses["WAIT_LIMIT"] + statuses["WAIT_STOCK"],
            "categories": categories, "upcoming": upcoming,
            "overdue_payments": overdue, "last_run": last[0] if last else None,
            "defaults": {"fund_limit": DEFAULT_FUND_LIMIT, "base_rate_bp": DEFAULT_RATE_BP}}
