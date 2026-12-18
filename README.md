# Фарватер

Обработка заявок на лизинг коммерческого транспорта: скоринг, распределение лимита финансирования,
договоры и графики платежей. Алгоритм реализован дважды: процедурно на Python и объектно на Java.

## Запуск

Нужны Python 3.12 и JDK 21 или новее (`java`, `javac` в PATH).

```powershell
pip install -r requirements.txt
```

```powershell
python -m app.seed
```

```powershell
python -m uvicorn app.main:app
```

Открыть http://127.0.0.1:8000. Команда `app.seed` пересоздаёт базу `data/farvater.db` с вымышленными данными.

## Проверки и материалы

| Команда | Что делает |
|---|---|
| `python -m unittest discover -s tests -v` | тесты, в том числе точная сверка Python и Java |
| `python tools/benchmark.py` | замеры, `docs/benchmark.*` |
| `python tools/diagrams.py` | диаграммы, `docs/diagrams/` |
| `python tools/shots.py` | скриншоты, `docs/screenshots/` |

Диаграммам и скриншотам нужен установленный Microsoft Edge; браузеры Playwright скачивать не нужно.

## Устройство

`app/leasing.py` алгоритм на Python, `java/lease/` алгоритм на Java, `app/java_bridge.py` вызов Java,
`app/db.py` и `app/schema.sql` база SQLite, `app/main.py` API, `web/` интерфейс.

Упрощения: НДС не учитывается; распределение жадное, соблюдает приоритет, но не гарантирует
максимального заполнения лимита.
