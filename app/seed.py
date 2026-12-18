"""Демо-данные: пересоздаёт базу. Запуск: python -m app.seed

Все клиенты вымышленные, ИНН учебные (начинаются с 0000).
"""
import random
from datetime import date

from app import db

RUB = 100

# название, лет на рынке, выручка в год (руб.), просрочек
CLIENTS = (
    ("ООО «Северный маршрут»", 12, 480_000_000, 0),
    ("АО «Волга-Транзит»", 18, 920_000_000, 0),
    ("ООО «Городские перевозки»", 9, 260_000_000, 0),
    ("ООО «СтройТехПарк»", 7, 190_000_000, 1),
    ("ИП Учебный А. А.", 3, 22_000_000, 0),
    ("ООО «Маяк Логистик»", 5, 85_000_000, 0),
    ("ООО «Причал»", 2, 31_000_000, 1),
    ("ИП Примеров Б. Б.", 1, 9_000_000, 2),
    ("ООО «Фрегат Доставка»", 6, 140_000_000, 0),
    ("АО «Дорожная служба № 0»", 15, 610_000_000, 0),
    ("ООО «Новый рейс»", 0, 6_000_000, 3),
    ("ООО «Ладога Карго»", 4, 48_000_000, 1),
)

# модель, категория, цена (руб.), остаток на момент показа
VEHICLES = (
    ("КАМАЗ 54901", "TRUCK", 11_900_000, 3),
    ("МАЗ 5440", "TRUCK", 8_700_000, 2),
    ("ГАЗель NEXT фургон", "VAN", 3_100_000, 5),
    ("Sollers Atlant", "VAN", 3_600_000, 2),
    ("ЛиАЗ 5292", "BUS", 17_500_000, 1),
    ("ПАЗ Vector Next", "BUS", 6_400_000, 2),
    ("Экскаватор-погрузчик МТЗ", "SPECIAL", 5_200_000, 1),
    ("Автокран КС-55713", "SPECIAL", 13_800_000, 1),
)

# клиент, техника, аванс %, срок, график
SIGNED = (
    (1, 1, 25, 36, "ANNUITY"),
    (2, 6, 20, 48, "LINEAR"),
    (3, 3, 30, 24, "ANNUITY"),
    (10, 7, 20, 36, "LINEAR"),
    (6, 4, 35, 36, "ANNUITY"),
    (9, 2, 30, 48, "ANNUITY"),
)
NEW = (
    (2, 1, 30, 36, "ANNUITY"), (1, 5, 25, 60, "ANNUITY"), (10, 8, 20, 48, "LINEAR"),
    (3, 6, 25, 48, "ANNUITY"), (9, 3, 20, 36, "LINEAR"), (6, 2, 30, 48, "ANNUITY"),
    (4, 7, 25, 36, "ANNUITY"), (5, 3, 40, 24, "ANNUITY"), (7, 1, 10, 24, "LINEAR"),
    (8, 8, 10, 24, "ANNUITY"), (11, 7, 10, 12, "LINEAR"), (12, 2, 15, 48, "ANNUITY"),
    (1, 8, 40, 36, "LINEAR"), (2, 5, 35, 60, "ANNUITY"), (6, 4, 20, 36, "ANNUITY"),
    (10, 1, 15, 60, "LINEAR"), (3, 3, 45, 24, "ANNUITY"), (8, 1, 12, 36, "ANNUITY"),
)

MONTHS_AGO = 5


def add_requests(conn, items):
    for item in items:
        db.create_request(conn, *item)


def seed(conn, today=None):
    today = today or date.today()
    rnd = random.Random(2026)
    db.init_schema(conn)
    with db.transaction(conn):
        for number, (name, years, revenue, overdue) in enumerate(CLIENTS, 1):
            conn.execute(
                "INSERT INTO clients (id, inn, name, years_active, annual_revenue, overdue_count)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (number, f"0000{rnd.randrange(10 ** 5):05d}{number % 10}", name, years, revenue * RUB, overdue))
        for number, (model, category, price, _) in enumerate(VEHICLES, 1):
            conn.execute("INSERT INTO vehicles (id, model, category, price, stock) VALUES (?, ?, ?, ?, 10)",
                         (number, model, category, price * RUB))

    # прошлый запуск: действующие договоры
    signed_at = db.add_months(today, -MONTHS_AGO)
    add_requests(conn, SIGNED)
    db.run_allocation(conn, 100_000_000 * RUB, db.DEFAULT_RATE_BP, signed_at=signed_at)

    with db.transaction(conn):
        conn.execute("UPDATE allocation_runs SET created_at = ?", (f"{signed_at.isoformat()} 10:00:00",))
        conn.execute("UPDATE requests SET created_at = ?", (f"{signed_at.isoformat()} 09:00:00",))
        # всё, что уже наступило, оплачено, кроме последнего платежа по одному договору
        conn.execute("UPDATE payments SET paid_at = MIN(due_date, ?) WHERE due_date <= ?",
                     (today.isoformat(), today.isoformat()))
        conn.execute("UPDATE payments SET paid_at = NULL WHERE contract_id = 3 AND period_no = ?",
                     (MONTHS_AGO - 1,))
        conn.execute("UPDATE payments SET paid_at = NULL WHERE contract_id = 3 AND period_no = ?",
                     (MONTHS_AGO,))
        for number, vehicle in enumerate(VEHICLES, 1):
            conn.execute("UPDATE vehicles SET stock = ? WHERE id = ?", (vehicle[3], number))

    add_requests(conn, NEW)


def main():
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = db.DB_PATH.with_name(db.DB_PATH.name + suffix)
        path.unlink(missing_ok=True)
    conn = db.connect()
    seed(conn)
    totals = db.summary(conn)
    conn.close()
    print(f"База пересоздана: {db.DB_PATH}")
    print(f"Договоров: {totals['active_contracts']}, заявок в работе: {totals['in_work']}, "
          f"просроченных платежей: {totals['overdue_payments']}")


if __name__ == "__main__":
    main()
