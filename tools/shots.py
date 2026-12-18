"""Скриншоты для отчёта. Запуск: python tools/shots.py

Поднимает приложение на временной демо-базе; рабочая база не затрагивается.
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
PORT = 8765
URL = f"http://127.0.0.1:{PORT}/"


def output(command, env):
    done = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8")
    if done.returncode != 0:
        raise SystemExit(done.stdout + done.stderr)
    return done.stdout + done.stderr


def wait_for_server():
    for _ in range(100):
        try:
            urllib.request.urlopen(URL + "api/summary", timeout=1)
            return
        except OSError:
            time.sleep(0.2)
    raise SystemExit("Сервер не запустился")


def shoot_app(page):
    def save(name):
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=OUT / f"{name}.png")

    def show(selector, shift=0):
        page.evaluate("([s, d]) => scrollTo({top: document.querySelector(s).getBoundingClientRect().top"
                      " + scrollY - 56 + d, behavior: 'instant'})", [selector, shift])

    def check_fonts():
        page.evaluate("document.fonts.ready")
        loaded = page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family)")
        missing = {"Tektur", "Golos Text", "JetBrains Mono"} - {name.strip('"') for name in loaded}
        if missing:
            raise SystemExit("Не загрузились шрифты: " + ", ".join(sorted(missing)))

    page.set_default_timeout(30_000)
    # внешние запросы запрещены: страница обязана работать без интернета
    external = []
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith((URL, "data:"))
               else (external.append(route.request.url), route.abort()))

    # сторона клиента
    page.goto(URL)
    page.wait_for_selector("#catalog-body article")
    page.wait_for_selector("#calc-body .payment")
    save("01_client_home")
    check_fonts()
    show("#catalog")
    save("02_catalog")
    show("#calc")
    save("03_calculator")
    apply = page.locator("#apply-body form")
    apply.locator("input").first.fill("7700000000")
    apply.locator("button[type=submit]").click()
    page.wait_for_selector("#apply-body .form")
    fields = apply.locator(".form input")
    for index, value in enumerate(["ООО «Пробный рейс»", "8", "90000000"]):
        fields.nth(index).fill(value)
    show("#apply")
    save("04_client_request")
    apply.locator("button[type=submit]").click()
    page.wait_for_selector("#apply-body .done[role=status]")
    mine = page.locator("#mine-body form")
    mine.locator("input").fill("0000000003")
    mine.locator("button").click()
    page.wait_for_selector("#mine-body h3:has-text('Городские перевозки')")
    show("#mine")
    save("05_client_status")

    # сторона сотрудника
    page.goto(URL + "office")
    page.wait_for_selector("#requests-body table")
    page.wait_for_selector("#contracts-body table")
    save("06_office_summary")
    check_fonts()
    show("#requests")
    save("07_office_requests")

    show("#summary")
    page.click("#new-request")
    page.wait_for_selector("dialog .quote")
    page.fill("input[name=advance_pct]", "5")
    page.click("dialog button[type=submit]")
    page.wait_for_selector("dialog .preview .error")
    save("10_validation_error")
    page.click("dialog button[type=button]")

    page.click("#allocation-body button[type=submit]")
    page.wait_for_selector("#allocation-body table")
    page.wait_for_load_state("networkidle")
    show("#allocation")
    save("08_allocation")

    page.locator("#contracts-body tr", has_text="Просрочка").locator("button").click()
    page.wait_for_selector(".schedule")
    show(".schedule-head", -24)
    save("09_contract_schedule")

    row = page.locator("#requests-body tbody tr").filter(has=page.locator("td:text-is('B')")).first
    row.locator(".score").click()
    page.wait_for_selector("#requests-body .total")
    show("#requests-body tr.detail", -260)
    save("13_score_breakdown")

    page.goto(URL)
    page.wait_for_selector("#catalog-body article")
    page.wait_for_selector("#calc-body .payment")
    page.evaluate("scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})")
    save("14_footer")
    if external:
        raise SystemExit("Внешние запросы: " + ", ".join(external))


def shoot_text(browser, name, title, content):
    page = browser.new_page(viewport={"width": 1200, "height": 200}, device_scale_factor=2)
    page.set_content(f'<meta charset="utf-8"><body style="margin:0;padding:32px;background:#fff;color:#000;'
                     f'font:15px/1.5 Consolas,monospace"><b>{escape(title)}</b>'
                     f'<pre style="font:inherit;white-space:pre-wrap">{escape(content)}</pre>')
    page.screenshot(path=OUT / f"{name}.png", full_page=True)
    page.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "FARVATER_DB": str(Path(folder) / "shots.db"), "PYTHONIOENCODING": "utf-8"}
        tests = output([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], env)
        (ROOT / "docs" / "tests.txt").write_text(tests, encoding="utf-8")
        output([sys.executable, "-m", "app.seed"], env)
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)],
                                  cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            wait_for_server()
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="msedge")
                page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                shoot_app(page)
                shoot_text(browser, "11_tests", "python -m unittest discover -s tests -v", tests)
                shoot_text(browser, "12_benchmark", "python tools/benchmark.py",
                           (ROOT / "docs" / "benchmark.txt").read_text(encoding="utf-8"))
                browser.close()
            if errors:
                raise SystemExit("Ошибки на странице: " + "; ".join(errors))
        finally:
            server.terminate()
            server.wait()
    print(f"Готово: {OUT}")


if __name__ == "__main__":
    main()
