"""Диаграммы для отчёта: SVG -> docs/diagrams/*.svg и *.png. Запуск: python tools/diagrams.py"""
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"

DEFS = """<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="11" markerHeight="11" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 1 10 5 0 9z"/></marker>
<marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 1 11 6 1 11" fill="none" stroke="#000" stroke-width="1.3"/></marker>
<marker id="triangle" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="15" markerHeight="15" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 1 13 7 1 13z" fill="#fff" stroke="#000" stroke-width="1.3"/></marker>
<marker id="diamond" viewBox="0 0 18 10" refX="1" refY="5" markerWidth="18" markerHeight="10" markerUnits="userSpaceOnUse" orient="auto"><path d="M1 5 9 1 17 5 9 9z"/></marker>
</defs>"""


def text(x, y, content, anchor="middle", size=15, weight=400, extra=""):
    """content: строка или список строк; y: базовая линия первой строки."""
    lines = content if isinstance(content, list) else [content]
    return "".join(f'<text x="{x}" y="{y + i * size * 1.25}" text-anchor="{anchor}" font-size="{size}"'
                   f' font-weight="{weight}" {extra}>{escape(line)}</text>' for i, line in enumerate(lines))


def centered(x, y, w, h, content, size=15, weight=400):
    lines = content if isinstance(content, list) else [content]
    first = y + h / 2 - (len(lines) - 1) * size * 1.25 / 2 + size * 0.35
    return text(x + w / 2, first, lines, size=size, weight=weight)


def rect(x, y, w, h, stroke=1.6):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="#000" stroke-width="{stroke}"/>'


def box(x, y, w, h, content, size=15, weight=400):
    return rect(x, y, w, h) + centered(x, y, w, h, content, size, weight)


def line(*points, end="arrow", start=None, dashed=False):
    path = " ".join(f"{x},{y}" for x, y in points)
    attrs = f' marker-end="url(#{end})"' if end else ""
    attrs += f' marker-start="url(#{start})"' if start else ""
    attrs += ' stroke-dasharray="7 5"' if dashed else ""
    return f'<polyline points="{path}" fill="none" stroke="#000" stroke-width="1.3"{attrs}/>'


def idef0_context():
    s = [rect(380, 260, 340, 190, 2), centered(380, 260, 340, 190, ["Обработать заявку", "на лизинг транспорта"], 20),
         text(710, 440, "A0", "end")]
    for y, name in ((320, "Заявка клиента"), (400, "Сведения о технике")):
        s += [line((20, y), (380, y)), text(30, y - 10, name, "start")]
    s += [line((430, 40), (430, 260)), text(420, 75, "Лизинговая политика", "end"),
          line((550, 115), (550, 260)), text(550, 75, ["Законодательство", "(164-ФЗ)"]),
          line((670, 40), (670, 260)), text(680, 75, "Лимит финансирования", "start")]
    for x, name in ((430, "Менеджер"), (550, "Риск-аналитик"), (670, "ИС «Фарватер»")):
        s += [line((x, 640), (x, 450)), text(x + 8, 610, name, "start")]
    for y, name in ((300, "Договор с графиком платежей"), (355, "Отказ"), (410, "Отчётность")):
        s += [line((720, y), (1080, y)), text(1070, y - 10, name, "end")]
    s.append(text(550, 690, "A-0. Обработка заявок на лизинг коммерческого транспорта", weight=600, size=16))
    return 1100, 710, s


def idef0_decomposition():
    blocks = ((170, 170, ["Принять заявку"], "A1"), (480, 320, ["Оценить клиента"], "A2"),
              (790, 470, ["Распределить", "лимит"], "A3"), (1100, 620, ["Оформить договор", "и вести платежи"], "A4"))
    s = []
    for x, y, name, code in blocks:
        s += [rect(x, y, 220, 110, 2), centered(x, y, 220, 110, name, 18), text(x + 210, y + 100, code, "end", 14)]
    # входы
    s += [line((10, 205), (170, 205)), text(16, 195, "Заявка клиента", "start"),
          line((10, 255), (170, 255)), text(16, 245, ["Сведения о технике"], "start", 14)]
    # управление
    s += [line((260, 30), (260, 170)), line((260, 120), (590, 120), (590, 320)),
          text(268, 55, "Лизинговая политика", "start"),
          line((900, 30), (900, 470)), text(908, 55, "Лимит финансирования", "start"),
          line((1210, 30), (1210, 620)), text(1218, 55, "Законодательство (164-ФЗ)", "start")]
    # связи между функциями
    s += [line((390, 225), (425, 225), (425, 375), (480, 375)), text(417, 345, ["Зарегистрированная", "заявка"], "end", 14),
          line((700, 395), (735, 395), (735, 525), (790, 525)), text(727, 480, "Балл и класс", "end", 14),
          line((1010, 540), (1045, 540), (1045, 675), (1100, 675)), text(1037, 632, ["Одобренные", "заявки"], "end", 14)]
    # выходы
    s += [line((700, 345), (1560, 345)), text(1550, 335, "Отказ", "end"),
          line((1320, 650), (1560, 650)), text(1550, 620, ["Договор с графиком", "платежей"], "end"),
          line((1320, 705), (1560, 705)), text(1550, 695, "Отчётность", "end")]
    # механизмы: шины внизу
    s += [line((380, 900), (380, 790), end=None), line((200, 790), (1150, 790), end=None),
          line((200, 790), (200, 280)), line((1150, 790), (1150, 730)), text(388, 885, "Менеджер", "start"),
          line((620, 900), (620, 820), end=None), line((510, 820), (820, 820), end=None),
          line((510, 820), (510, 430)), line((820, 820), (820, 580)), text(628, 885, "Риск-аналитик", "start"),
          line((960, 900), (960, 850), end=None), line((230, 850), (1280, 850), end=None),
          line((230, 850), (230, 280)), line((540, 850), (540, 430)), line((850, 850), (850, 580)),
          line((1280, 850), (1280, 730)), text(968, 885, "ИС «Фарватер»", "start")]
    s.append(text(780, 945, "A0. Декомпозиция процесса обработки заявки", weight=600, size=17))
    return 1570, 965, s


def entity(x, y, title, attributes, w=270):
    h = 38 + len(attributes) * 22 + 10
    s = rect(x, y, w, h) + line((x, y + 34), (x + w, y + 34), end=None) + text(x + w / 2, y + 23, title, weight=600)
    for i, (key, name) in enumerate(attributes):
        s += text(x + 10, y + 57 + i * 22, key, "start", 12, 600)
        underline = 'text-decoration="underline"' if key.startswith("PK") else ""
        s += text(x + 56, y + 57 + i * 22, name, "start", 14, extra=underline)
    return s


def er_logical():
    s = [
        entity(30, 30, "Клиент", [("PK", "код клиента"), ("AK", "ИНН"), ("", "наименование"), ("", "лет на рынке"),
                                  ("", "годовая выручка"), ("", "число просрочек")]),
        entity(30, 300, "Техника", [("PK", "код техники"), ("AK", "модель"), ("", "категория"), ("", "цена"),
                                    ("", "остаток")]),
        entity(30, 540, "Запуск распределения", [("PK", "номер запуска"), ("", "дата и время"), ("", "движок"),
                                                 ("", "лимит"), ("", "базовая ставка"), ("", "использовано")]),
        entity(430, 170, "Заявка", [("PK", "номер заявки"), ("FK", "код клиента"), ("FK", "код техники"),
                                    ("FK", "номер запуска"), ("", "цена на дату заявки"), ("", "аванс, %"),
                                    ("", "срок, мес."), ("", "тип графика"), ("", "статус"), ("", "балл"),
                                    ("", "класс"), ("", "дата создания")]),
        entity(830, 170, "Договор", [("PK", "код договора"), ("AK", "номер договора"), ("FK AK", "номер заявки"),
                                     ("", "ставка"), ("", "сумма финансирования"), ("", "выкупной платёж"),
                                     ("", "дата подписания")]),
        entity(830, 500, "Платёж", [("PK FK", "код договора"), ("PK", "номер месяца"), ("", "срок оплаты"),
                                    ("", "тело долга"), ("", "проценты"), ("", "дата оплаты")]),
    ]

    def relation(points, a, b, label_a, label_b, name, label):
        return (line(*points, end=None) + text(*a, label_a, size=14) + text(*b, label_b, size=14)
                + text(*name, label, size=13, extra='font-style="italic"'))

    s += [
        relation([(300, 110), (365, 110), (365, 230), (430, 230)], (312, 102), (418, 222), "1", "N", (372, 170), ""),
        relation([(300, 370), (430, 370)], (312, 362), (418, 362), "1", "N", (365, 390), "предмет"),
        relation([(300, 620), (365, 620), (365, 440), (430, 440)], (312, 612), (418, 432), "0..1", "N", (365, 650), ""),
        relation([(700, 280), (830, 280)], (712, 272), (812, 272), "1", "0..1", (765, 300), "оформляется"),
        relation([(965, 372), (965, 500)], (950, 402), (950, 490), "1", "N", (1020, 446), "содержит"),
        text(358, 98, "подаёт", "start", 13, extra='font-style="italic"'),
        text(373, 540, "рассматривает", "start", 13, extra='font-style="italic"'),
    ]
    return 1130, 750, s


def flowchart():
    def terminator(cx, y, name):
        return (f'<rect x="{cx - 80}" y="{y}" width="160" height="44" rx="22" fill="#fff" stroke="#000" stroke-width="1.6"/>'
                + centered(cx - 80, y, 160, 44, name))

    def data(cx, y, w, h, content):
        p = f"{cx - w / 2 + 18},{y} {cx + w / 2 + 18},{y} {cx + w / 2 - 18},{y + h} {cx - w / 2 - 18},{y + h}"
        return (f'<polygon points="{p}" fill="#fff" stroke="#000" stroke-width="1.6"/>'
                + centered(cx - w / 2, y, w, h, content, 14))

    def decision(cx, cy, w, h, content):
        p = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        return (f'<polygon points="{p}" fill="#fff" stroke="#000" stroke-width="1.6"/>'
                + centered(cx - w / 2, cy - h / 2, w, h, content, 14))

    def loop(cx, y, w, h, content, begin=True):
        l, r, c = cx - w / 2, cx + w / 2, 18
        if begin:
            p = f"{l + c},{y} {r - c},{y} {r},{y + c} {r},{y + h} {l},{y + h} {l},{y + c}"
        else:
            p = f"{l},{y} {r},{y} {r},{y + h - c} {r - c},{y + h} {l + c},{y + h} {l},{y + h - c}"
        return (f'<polygon points="{p}" fill="#fff" stroke="#000" stroke-width="1.6"/>'
                + centered(l, y, w, h, content, 14))

    def process(cx, y, w, h, content):
        return box(cx - w / 2, y, w, h, content, 14)

    def connector(cx, cy):
        return f'<circle cx="{cx}" cy="{cy}" r="20" fill="#fff" stroke="#000" stroke-width="1.6"/>' + text(cx, cy + 5, "1")

    def down(x, y1, y2):
        return line((x, y1), (x, y2))

    a, b = 280, 880
    s = [terminator(a, 20, "Начало"), down(a, 64, 94),
         data(a, 94, 330, 60, ["Ввод: заявки, остатки,", "лимит, базовая ставка"]), down(a, 154, 184),
         process(a, 184, 330, 46, "Проверка входных данных"), down(a, 230, 260),
         loop(a, 260, 330, 56, ["Цикл 1", "для каждой заявки"]), down(a, 316, 346),
         process(a, 346, 360, 80, ["Сумма финансирования, выкуп,", "график по базовой ставке,", "балл и класс"]),
         down(a, 426, 456), process(a, 456, 330, 46, "Решение := «отказ»"), down(a, 502, 532),
         decision(a, 582, 230, 100, "класс ≠ D?"),
         down(a, 632, 682), text(a + 12, 660, "да", "start", 14),
         process(a, 682, 330, 60, ["Добавить в кучу с ключом", "(−балл, сумма, номер)"]), down(a, 742, 802),
         line((395, 582), (485, 582), (485, 772), (a, 772)), text(410, 574, "нет", "start", 14),
         loop(a, 802, 330, 46, "Конец цикла 1", False), down(a, 848, 890), connector(a, 910),
         connector(b, 40), down(b, 60, 94),
         loop(b, 94, 330, 56, ["Цикл 2", "пока куча не пуста"]), down(b, 150, 180),
         process(b, 180, 370, 80, ["Извлечь заявку с высшим приоритетом,", "ставка := базовая + надбавка класса,",
                                   "построить график"]), down(b, 260, 300),
         decision(b, 350, 260, 100, "техника есть?"),
         line((1010, 350), (1120, 350), (1120, 390)), text(1025, 342, "нет", "start", 14),
         process(1120, 390, 150, 60, ["«ждёт", "технику»"]),
         down(b, 400, 450), text(b + 12, 430, "да", "start", 14),
         decision(b, 510, 290, 120, ["сумма ≤ остатка", "лимита?"]),
         line((735, 510), (640, 510), (640, 620)), text(720, 502, "нет", "end", 14),
         process(640, 620, 150, 60, ["«ждёт", "лимита»"]),
         down(b, 570, 620), text(b + 12, 600, "да", "start", 14),
         process(b, 620, 260, 80, ["«одобрена»,", "уменьшить лимит", "и остаток техники"]),
         down(b, 700, 750), line((640, 680), (640, 725), (b, 725), end=None),
         line((1120, 450), (1120, 725), (b, 725), end=None),
         loop(b, 750, 330, 46, "Конец цикла 2", False), down(b, 796, 836),
         data(b, 836, 330, 60, ["Вывод решений", "в порядке номеров заявок"]), down(b, 896, 926),
         terminator(b, 926, "Конец")]
    return 1220, 990, s


def uml_class(x, y, w, name, members=(), stereotype=None, italic=False):
    head = 46 if stereotype else 32
    h = head + (len(members) * 18 + 12 if members else 0)
    s = rect(x, y, w, h)
    if stereotype:
        s += text(x + w / 2, y + 17, f"«{stereotype}»", size=12)
    s += text(x + w / 2, y + head - 11, name, size=15, weight=600, extra='font-style="italic"' if italic else "")
    if members:
        s += line((x, y + head), (x + w, y + head), end=None)
        for i, member in enumerate(members):
            s += text(x + 8, y + head + 20 + i * 18, member, "start", 12)
    return s


def uml_classes():
    s = [uml_class(200, 30, 250, "Vehicle", ["# price: long", "+ liquidity(): int", "+ buyoutPercent(): int",
                                             "+ financed(advancePct): long", "+ buyout(): long"], "abstract", True),
         uml_class(540, 40, 180, "VehicleFactory", ["+ create(...): Vehicle"]),
         uml_class(880, 30, 270, "PaymentSchedule", ["+ build(): List<Row>", "# principal(interest): long"],
                   "abstract", True),
         uml_class(830, 240, 180, "AnnuitySchedule", ["- payment: long"]),
         uml_class(1040, 240, 180, "LinearSchedule", ["- part: long"]),
         uml_class(200, 430, 250, "ScoringEngine", ["- rules: List<ScoringRule>", "+ score(...): int"]),
         uml_class(200, 590, 250, "ScoringRule", ["+ points(...): int"], "interface", True),
         uml_class(550, 400, 280, "FundingAllocator", ["- engine: ScoringEngine", "+ allocate(requests, stock,",
                                                       "    fundLimit, baseRateBp):", "    List<Decision>"]),
         uml_class(980, 370, 240, "LeaseRequest", ["id, vehicleId, category, price,", "advancePct, term, scheduleType,",
                                                   "yearsActive, annualRevenue,", "overdueCount"], "record"),
         uml_class(980, 530, 240, "Decision", ["id, status, score, grade,", "rateBp, financed, buyout,",
                                               "payment, totalInterest"], "record"),
         uml_class(880, 710, 200, "Grade", ["A, B, C, D", "+ of(score): Grade", "+ markupBp(): int"], "enum"),
         uml_class(1110, 710, 150, "Status", ["APPROVED", "WAIT_LIMIT", "WAIT_STOCK", "REJECTED"], "enum")]
    for x, name in enumerate(("Truck", "Van", "Bus", "SpecialVehicle")):
        left = 30 + x * 155
        s += [uml_class(left, 250, 135, name), line((left + 67, 250), (left + 67, 210), (325, 210), end=None)]
    s.append(line((325, 210), (325, 178), end="triangle"))
    s += [line((920, 240), (920, 200), (1015, 200), end=None), line((1130, 240), (1130, 200), (1015, 200), end=None),
          line((1015, 200), (1015, 124), end="triangle")]
    for i, name in enumerate(("AdvanceRule", "BusinessAgeRule", "LoadRule", "LiquidityRule", "OverdueRule")):
        left = 30 + i * 160
        s += [uml_class(left, 760, 145, name), line((left + 72, 760), (left + 72, 720), (325, 720), end=None)]
    s.append(line((325, 720), (325, 666), end="triangle", dashed=True))
    s += [line((325, 510), (325, 590), start="diamond", end="open"),
          line((550, 460), (450, 460), start="diamond", end="open"),
          line((650, 400), (650, 102), end="open", dashed=True),
          line((540, 70), (450, 70), end="open", dashed=True),
          line((770, 400), (770, 80), (880, 80), end="open", dashed=True),
          line((830, 430), (980, 430), end="open", dashed=True),
          line((830, 480), (900, 480), (900, 570), (980, 570), end="open", dashed=True),
          line((1030, 642), (1030, 710), end="open"), line((1185, 642), (1185, 710), end="open")]
    return 1280, 865, s


DIAGRAMS = {"idef0_a-0": idef0_context, "idef0_a0": idef0_decomposition, "er_logical": er_logical,
            "flowchart": flowchart, "uml_classes": uml_classes}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        for name, draw in DIAGRAMS.items():
            width, height, parts = draw()
            markup = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"'
                      f' viewBox="0 0 {width} {height}" font-family="Arial, sans-serif">{DEFS}'
                      f'<rect width="100%" height="100%" fill="#fff"/>{"".join(parts)}</svg>')
            (OUT / f"{name}.svg").write_text(markup, encoding="utf-8")
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
            page.set_content(f'<meta charset="utf-8"><body style="margin:0">{markup}')
            page.screenshot(path=OUT / f"{name}.png")
            page.close()
            print(name, width * 2, "x", height * 2)
        browser.close()


if __name__ == "__main__":
    main()
