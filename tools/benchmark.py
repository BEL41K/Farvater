"""Замеры Python и Java. Запуск: python tools/benchmark.py

Результат: docs/benchmark.json и docs/benchmark.txt.
"""
import json
import platform
import random
import statistics
import subprocess
import sys
import time
import tracemalloc
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import java_bridge, leasing  # noqa: E402
from tests.test_java_parity import random_cases  # noqa: E402

SIZES = (100, 1000, 5000, 20000, 50000)
REPEATS = 5


def median_ms(action):
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        action()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def measure(n):
    requests, _ = random_cases(n)
    rnd = random.Random(n)
    stock = {vehicle_id: rnd.randint(0, n // 40) for vehicle_id in range(1, 41)}
    args = (requests, stock, n * 2_000_000_00, 1800)
    stdin = java_bridge.encode(*args)

    expected = leasing.allocate(*args)  # прогрев
    if java_bridge.allocate(*args) != expected:
        raise SystemExit(f"n={n}: результаты Python и Java различаются")

    python_ms = median_ms(lambda: leasing.allocate(*args))
    java_call_ms = median_ms(lambda: java_bridge.allocate(*args))
    _, java_ns, java_heap, _ = java_bridge.run_java(stdin, "bench", str(REPEATS), timeout=600).split("\t")

    tracemalloc.start()
    result = leasing.allocate(*args)
    python_peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    del result

    return {"n": n, "python_ms": round(python_ms, 3), "java_ms": round(int(java_ns) / 1e6, 3),
            "java_call_ms": round(java_call_ms, 3),
            "python_peak_mb": round(python_peak / 2 ** 20, 2), "java_heap_mb": round(int(java_heap) / 2 ** 20, 2)}


def powershell(command):
    return subprocess.run(["powershell", "-NoProfile", "-Command",
                           "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + command],
                          capture_output=True, encoding="utf-8").stdout.strip()


def machine():
    java = subprocess.run(["java", "-version"], capture_output=True, text=True).stderr.split('"')[1]
    ram = int(powershell("(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"))
    return {"cpu": powershell("(Get-CimInstance Win32_Processor).Name"),
            "ram_gb": round(ram / 2 ** 30, 1),
            "os": powershell("(Get-CimInstance Win32_OperatingSystem).Caption")
                  + f" ({platform.version()})",
            "python": platform.python_version(), "java": java}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    info = machine()
    lines = [f"Процессор: {info['cpu']}", f"ОЗУ: {info['ram_gb']} ГБ", f"ОС: {info['os']}",
             f"Python {info['python']}, Java {info['java']}",
             f"Дата: {date.today():%d.%m.%Y}. Медиана {REPEATS} повторов.", "",
             f"{'n':>6} {'Python, мс':>11} {'Java, мс':>9} {'ускор.':>7} {'вызов Java, мс':>15}"
             f" {'память Py, МБ':>14} {'куча Java, МБ':>14}"]
    print("\n".join(lines), flush=True)
    results = []
    for n in SIZES:
        r = measure(n)
        results.append(r)
        lines.append(f"{r['n']:>6} {r['python_ms']:>11.2f} {r['java_ms']:>9.2f} "
                     f"{r['python_ms'] / r['java_ms']:>6.1f}x {r['java_call_ms']:>15.1f} "
                     f"{r['python_peak_mb']:>14.2f} {r['java_heap_mb']:>14.2f}")
        print(lines[-1], flush=True)
    notes = ["", "Python, мс и Java, мс: только функция allocate (у Java после 5 прогревочных запусков).",
             "Вызов Java: запуск JVM, передача данных и разбор ответа из Python.",
             "Память измерена разными методиками и напрямую не сравнима: tracemalloc считает только выделения",
             "внутри allocate, у Java это пик занятой кучи вместе с входными данными."]
    print("\n".join(notes))
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "benchmark.txt").write_text("\n".join(lines + notes) + "\n", encoding="utf-8")
    (docs / "benchmark.json").write_text(json.dumps(
        {"repeats": REPEATS, "machine": info, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    main()
