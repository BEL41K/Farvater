"""Рисует чертежи техники, карту глубин и морское дно в web/img."""
from pathlib import Path

import contourpy
import numpy as np

OUT = Path(__file__).resolve().parent.parent / "web" / "img"
LINE, FILL, GLASS, DARK = "#a9d0ea", "#0a2742", "#12406a", "#051629"
GROUND = 262


def path(d, fill=FILL, w=2):
    return f'<path d="{d}" fill="{fill}" stroke-width="{w}"/>'


def line(d, w=1.2, o=.6):
    return f'<path d="{d}" fill="none" stroke-width="{w}" opacity="{o}"/>'


def rect(x, y, w, h, fill=FILL, sw=1.5):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke-width="{sw}"/>'


def wheel(x, r, lugs=8):
    y = GROUND - r
    s = f'<circle cx="{x}" cy="{y}" r="{r}" fill="{DARK}" stroke-width="2"/>'
    s += f'<circle cx="{x}" cy="{y}" r="{r*.62:.1f}" fill="{FILL}" stroke-width="1.5"/>'
    s += f'<circle cx="{x}" cy="{y}" r="{r*.2:.1f}" fill="{DARK}" stroke-width="1.2"/>'
    for k in range(lugs):
        a = 2 * np.pi * k / lugs
        s += f'<circle cx="{x + r*.42*np.cos(a):.1f}" cy="{y + r*.42*np.sin(a):.1f}" r="1.5" fill="{LINE}" stroke="none"/>'
    return s


def save(name, body):
    ground = f'<path d="M20 {GROUND}H620" stroke-width="1" opacity=".5"/>'
    marks = "".join(f'<path d="M{x} {GROUND}v6" stroke-width="1" opacity=".5"/>' for x in range(20, 621, 20))
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 290" fill="none" stroke="{LINE}" '
        f'stroke-linejoin="miter">{ground}{marks}{body}</svg>\n', encoding="utf-8")


def tractor(name, roof, nose):
    """Седельный тягач. roof — верх обтекателя, nose — вынос бампера."""
    f = 120 - nose
    s = rect(290, 206, 250, 16) + path("M400 206L412 192H500L520 206Z") + line("M420 198H492")
    s += rect(318, 214, 70, 30) + line("M318 224H388M334 214V244M372 214V244")
    s += path(f"M{f} 244V150L{f+16} 92L{f+40} {roof+18}L{f+90} {roof}H296V222H{f+116}L{f+104} 206H{f+40}L{f+28} 244Z")
    s += path(f"M{f+10} 146L{f+24} 98H{f+66}V146Z", GLASS, 1.5)
    s += path(f"M{f+74} 98H{f+128}V150H{f+74}Z", GLASS, 1.5)
    s += line(f"M{f+70} 92V206M{f+134} 92V214M{f+16} 92H296M{f} 160H296M{f+134} 190H296M{f+110} 164H{f+126}")
    s += line(f"M{f+44} {roof+20}H296M{f+4} 176H{f+34}M{f+4} 184H{f+34}M{f+4} 192H{f+34}")
    s += rect(f + 2, 214, 22, 12, GLASS, 1.2) + path(f"M{f-10} 100H{f+2}V138H{f-10}Z", FILL, 1.5) + line(f"M{f+2} 104L{f+20} 98")
    s += path(f"M300 222V{roof+20}H308V222Z", FILL, 1.2)
    s += wheel(f + 72, 35) + wheel(462, 35)
    save(name, s)


def van(name, top, length):
    r = 96 + length
    s = path(f"M86 240V196L104 178L168 160L214 {top+14}L236 {top}H{r-8}L{r} {top+10}V240Z")
    s += path(f"M176 160L216 {top+20}H238V160Z", GLASS, 1.5) + path(f"M246 {top+20}H300V160H246Z", GLASS, 1.5)
    s += line(f"M242 {top+8}V232M306 {top+8}V232M168 166H{r}M{r-120} {top+8}V166M306 {top+14}H{r-6}M418 {top+14}V232")
    s += line(f"M254 174H272M318 174H336M100 214H{r}M306 {top+50}H{r-8}")
    s += path("M90 194L106 180H126L118 196Z", GLASS, 1.2) + rect(78, 224, 60, 18) + rect(r - 8, 170, 8, 34, GLASS, 1.2)
    s += path("M222 150V132H234V150Z", FILL, 1.2)
    s += wheel(168, 29, 6) + wheel(r - 92, 29, 6)
    save(name, s)


def bus(name, x0, x1, doors, top):
    s = path(f"M{x0} 240V{top+34}L{x0+12} {top+6}H{x1-6}L{x1} {top+14}V240Z") + rect(x0 + 60, top - 8, (x1 - x0) * .4, 14)
    s += path(f"M{x0+6} 178V{top+38}L{x0+16} {top+26}H{x0+34}V178Z", GLASS, 1.5) + rect(x0 + 14, top + 10, 60, 12, DARK, 1.2)
    x = x0 + 42
    step = 56
    n = 0
    while x + step < x1 - 6:
        if n in doors:
            s += rect(x, top + 26, step - 6, 206 - top, FILL, 1.5)
            s += rect(x + 4, top + 32, 19, 188 - top, GLASS, 1.2) + rect(x + 27, top + 32, 19, 188 - top, GLASS, 1.2)
        else:
            s += rect(x, top + 26, step - 6, 62, GLASS, 1.5) + line(f"M{x} {top+42}H{x+step-6}")
        x += step
        n += 1
    s += line(f"M{x0} 196H{x1}M{x0} 222H{x1}") + path(f"M{x0-10} {top+36}H{x0-2}V{top+64}H{x0-10}Z", FILL, 1.2)
    s += rect(x0 + 2, 204, 16, 10, GLASS, 1.2)
    return name, s


def crane():
    s = rect(96, 204, 470, 18)
    s += path("M60 244V150L76 108H166V222H150L140 206H92L82 244Z")
    s += path("M70 152L84 114H112V152Z", GLASS, 1.5) + path("M120 114H158V152H120Z", GLASS, 1.5)
    s += line("M116 110V206M62 164H166M124 170H138M64 180H88M64 188H88") + rect(62, 214, 18, 10, GLASS, 1.2)
    s += path("M300 204V190H420V204Z") + path("M310 190V120H366L376 190Z") + path("M318 128H358L364 160H318Z", GLASS, 1.5)
    s += path("M380 190V136H486L500 152V190Z") + line("M392 148H484M392 160H492M392 172H496M430 136V190")
    s += path("M456 108L470 136L40 98V66Z") + path("M300 92L40 72V46L80 48L300 72Z", FILL, 1.5)
    s += line("M440 122L40 88M300 82L40 60M120 76V104M200 84V112M280 91V119M360 100V127")
    s += path("M372 190L336 118L346 114L386 190Z", FILL, 1.5)
    s += line("M48 98V128", 1.5, 1) + path("M42 128H54V140L48 148L42 140Z", FILL, 1.5)
    for x in (204, 540):
        s += rect(x, 196, 22, 34) + rect(x - 8, 246, 38, 8) + line(f"M{x+11} 230V246", 3, 1)
    s += wheel(116, 31) + wheel(402, 31) + wheel(470, 31)
    save("crane", s)


def backhoe():
    s = path("M180 214V166L196 150H300V214Z") + line("M196 166H290M196 176H290M196 186H290M196 196H290")
    s += path("M292 214V72L304 60H404L414 74V214Z") + path("M302 76H348V168H302Z", GLASS, 1.5) + path("M356 76H404V150H356Z", GLASS, 1.5)
    s += line("M352 70V214M292 70H414M360 166H376") + rect(222, 112, 10, 38)
    s += path("M286 150L176 160L110 206L118 216L182 174L288 166Z") + line("M262 188L166 176", 4, .9)
    s += path("M112 196L122 250L58 256L72 240L84 206Z") + line("M84 206L118 226M58 256L52 260")
    s += path("M414 190H446V222H414Z") + path("M428 190L448 62L464 62L450 196Z") + line("M438 176L464 92", 4, .9)
    s += path("M446 52L470 52L560 148L548 160L452 74Z") + line("M470 66L528 122", 4, .9)
    s += path("M540 148L566 146L572 190L548 214L512 210L522 194L540 186Z") + line("M512 210L504 216M524 212L518 220M538 214L534 222")
    s += line("M430 222L452 250", 5, 1) + rect(440, 250, 30, 8)
    s += wheel(206, 33, 6) + wheel(372, 51, 8)
    save("backhoe", s)


def depth_map():
    """Изобаты: горизонтали случайного, но повторяемого рельефа дна."""
    rng = np.random.default_rng(11)
    w, h = 1600, 1000
    x, y = np.meshgrid(np.linspace(0, w, 161), np.linspace(0, h, 101))
    z = np.zeros_like(x)
    for _ in range(26):
        cx, cy, s = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(90, 300)
        z += rng.uniform(-1, 1) * np.exp(-((x - cx) ** 2 + ((y - cy) * 1.5) ** 2) / (2 * s * s))
    gen = contourpy.contour_generator(x, y, z)
    out = []
    for k, level in enumerate(np.linspace(z.min(), z.max(), 24)[1:-1]):
        for pts in gen.lines(level):
            if len(pts) > 12:
                d = "M" + "L".join(f"{a:.0f} {b:.0f}" for a, b in pts)
                out.append(f'<path d="{d}" stroke-width="{1.6 if k % 5 == 0 else .8}"/>')
    (OUT / "depth.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" fill="none" stroke="{LINE}" '
        f'preserveAspectRatio="xMidYMid slice">{"".join(out)}</svg>\n', encoding="utf-8")


def seabed():
    """Морское дно для подвала: неровная линия грунта и слои под ней."""
    rng = np.random.default_rng(7)
    w, h = 1600, 150
    xs = np.arange(0, w + 1, 20)
    ground = 34 + 12 * np.sin(xs / 170) + 7 * np.sin(xs / 61 + 1) + rng.uniform(-3, 3, xs.size)

    def layer(ys):
        return "M" + "L".join(f"{a} {b:.0f}" for a, b in zip(xs, ys))

    out = [f'<path d="{layer(ground)}L{w} {h}H0Z" fill="{DARK}" fill-opacity=".55" stroke="none"/>',
           f'<path d="{layer(ground)}" stroke-width="1.6" opacity=".6"/>']
    for k in range(1, 8):
        drift = 4 * np.sin(xs / (90 + 23 * k) + k) + rng.uniform(-2, 2, xs.size)
        out.append(f'<path d="{layer(ground + 13 * k + drift)}" stroke-width=".8" opacity="{.34 - .03 * k:.2f}"/>')
    (OUT / "seabed.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" '
        f'stroke="{LINE}" preserveAspectRatio="xMidYMid slice">{"".join(out)}</svg>\n', encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tractor("kamaz", 48, 0)
    tractor("maz", 66, 8)
    van("gazelle", 74, 420)
    van("sollers", 86, 396)
    for name, body, wheels in (
        (*bus("liaz", 40, 604, (0, 4, 8), 84), (168, 470)),
        (*bus("paz", 100, 540, (0, 3), 92), (228, 446)),
    ):
        save(name, body + "".join(wheel(x, 29) for x in wheels))
    crane()
    backhoe()
    depth_map()
    seabed()
