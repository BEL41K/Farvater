"""Запуск Java-реализации: сборка при изменении исходников, обмен TSV."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "java" / "lease"
OUT = ROOT / "java" / "out"
STAMP = OUT / ".built"

REQUEST_FIELDS = ("id", "vehicle_id", "category", "price", "advance_pct", "term", "schedule_type",
                  "years_active", "annual_revenue", "overdue_count")
TEXT_FIELDS = ("status", "grade")
DECISION_FIELDS = ("id", "status", "score", "grade", "rate_bp", "financed", "buyout", "payment",
                   "total_interest")


class JavaError(RuntimeError):
    """Java не установлена, не собралась или вернула ошибку."""


def run_tool(command, stdin=None, timeout=120):
    try:
        done = subprocess.run(command, input=stdin, capture_output=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except FileNotFoundError:
        raise JavaError(f"Не найдена программа {command[0]}: установите JDK 21 или новее")
    except subprocess.TimeoutExpired:
        raise JavaError(f"{command[0]}: превышено время ожидания")
    if done.returncode != 0:
        raise JavaError(f"Ошибка Java: {done.stderr.strip()}")
    return done.stdout


def build():
    sources = sorted(SOURCES.glob("*.java"))
    newest = max(source.stat().st_mtime for source in sources)
    if STAMP.exists() and STAMP.stat().st_mtime >= newest:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    run_tool(["javac", "-encoding", "UTF-8", "-d", str(OUT), *map(str, sources)])
    STAMP.touch()


def encode(requests, stock, fund_limit, base_rate_bp):
    lines = [f"LIMIT\t{fund_limit}\t{base_rate_bp}"]
    lines += [f"STOCK\t{vehicle_id}\t{count}" for vehicle_id, count in stock.items()]
    lines += ["\t".join(["REQ", *(str(r[name]) for name in REQUEST_FIELDS)]) for r in requests]
    return "\n".join(lines) + "\n"


def run_java(stdin, *args, timeout=120):
    build()
    return run_tool(["java", "-cp", str(OUT), "lease.Main", *args], stdin, timeout)


def allocate(requests, stock, fund_limit, base_rate_bp):
    """Тот же контракт, что у leasing.allocate."""
    output = run_java(encode(requests, stock, fund_limit, base_rate_bp))
    decisions = []
    for line in output.splitlines():
        values = line.split("\t")[1:]
        decisions.append({name: value if name in TEXT_FIELDS else int(value)
                          for name, value in zip(DECISION_FIELDS, values)})
    return decisions
