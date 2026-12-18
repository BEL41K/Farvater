-- Физическая модель данных (SQLite 3). Деньги хранятся в копейках, ставки в базисных пунктах.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clients (
    id              INTEGER PRIMARY KEY,
    inn             TEXT    NOT NULL UNIQUE CHECK (length(inn) IN (10, 12)),
    name            TEXT    NOT NULL,
    years_active    INTEGER NOT NULL CHECK (years_active >= 0),
    annual_revenue  INTEGER NOT NULL CHECK (annual_revenue > 0),
    overdue_count   INTEGER NOT NULL DEFAULT 0 CHECK (overdue_count >= 0)
);

CREATE TABLE IF NOT EXISTS vehicles (
    id        INTEGER PRIMARY KEY,
    model     TEXT    NOT NULL UNIQUE,
    category  TEXT    NOT NULL CHECK (category IN ('TRUCK', 'VAN', 'BUS', 'SPECIAL')),
    price     INTEGER NOT NULL CHECK (price > 0),
    stock     INTEGER NOT NULL CHECK (stock >= 0)
);

-- Один запуск распределения лимита финансирования
CREATE TABLE IF NOT EXISTS allocation_runs (
    id            INTEGER PRIMARY KEY,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    engine        TEXT    NOT NULL CHECK (engine IN ('python', 'java')),
    fund_limit    INTEGER NOT NULL CHECK (fund_limit > 0),
    base_rate_bp  INTEGER NOT NULL CHECK (base_rate_bp > 0),
    fund_used     INTEGER NOT NULL DEFAULT 0 CHECK (fund_used BETWEEN 0 AND fund_limit)
);

CREATE TABLE IF NOT EXISTS requests (
    id             INTEGER PRIMARY KEY,
    client_id      INTEGER NOT NULL REFERENCES clients(id),
    vehicle_id     INTEGER NOT NULL REFERENCES vehicles(id),
    price          INTEGER NOT NULL CHECK (price > 0),          -- цена на дату заявки
    advance_pct    INTEGER NOT NULL CHECK (advance_pct BETWEEN 10 AND 49),
    term_months    INTEGER NOT NULL CHECK (term_months BETWEEN 12 AND 60),
    schedule_type  TEXT    NOT NULL CHECK (schedule_type IN ('ANNUITY', 'LINEAR')),
    status         TEXT    NOT NULL DEFAULT 'NEW'
                   CHECK (status IN ('NEW', 'APPROVED', 'WAIT_LIMIT', 'WAIT_STOCK', 'REJECTED')),
    score          INTEGER CHECK (score BETWEEN 0 AND 100),
    grade          TEXT    CHECK (grade IN ('A', 'B', 'C', 'D')),
    run_id         INTEGER REFERENCES allocation_runs(id),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS contracts (
    id          INTEGER PRIMARY KEY,
    number      TEXT    NOT NULL UNIQUE,                        -- ЛД-2026-000001
    request_id  INTEGER NOT NULL UNIQUE REFERENCES requests(id),
    rate_bp     INTEGER NOT NULL CHECK (rate_bp > 0),
    financed    INTEGER NOT NULL CHECK (financed > 0),
    buyout      INTEGER NOT NULL CHECK (buyout >= 0),
    signed_at   TEXT    NOT NULL DEFAULT (date('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS payments (
    contract_id  INTEGER NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    period_no    INTEGER NOT NULL CHECK (period_no >= 1),
    due_date     TEXT    NOT NULL,
    principal    INTEGER NOT NULL,
    interest     INTEGER NOT NULL CHECK (interest >= 0),
    paid_at      TEXT,
    PRIMARY KEY (contract_id, period_no)
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS ix_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS ix_payments_due ON payments(due_date) WHERE paid_at IS NULL;
