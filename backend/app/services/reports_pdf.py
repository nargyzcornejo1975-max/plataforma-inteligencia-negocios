"""PDF de los reportes: portada con cifras, hallazgos, gráficas vectoriales y tablas. Tono pleno = observado; gris y discontinuo = pronosticado."""
import io
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Frame, KeepTogether, NextPageTemplate, PageTemplate, Paragraph, Spacer, Table, TableStyle

from .reports import SHAPES, Chart, Report, Section, label, show, totals

INK, GRAY, MID, LINE, SOFT = (HexColor(c) for c in ("#161616", "#5C5C5C", "#9A9A9A", "#D6D6D6", "#F2F2F2"))
SIZE, SIDE, BAND = landscape(letter), 42, 96
WIDTH = SIZE[0] - 2 * SIDE
MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split()
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=11, textColor=GRAY)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=13, leading=17, spaceAfter=3)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10.5)
MAX_ROWS = 400


def fit(s: str, w: float, size: float, font="Helvetica") -> str:
    if stringWidth(s, font, size) <= w:
        return s
    while s and stringWidth(s + "…", font, size) > w:
        s = s[:-1]
    return s.rstrip() + "…"


def mark(shape: str, x: float, y: float, r: float = 3):
    """Marca de riesgo centrada en (x, y)."""
    if shape == "t":
        return Polygon([x - r, y - r * .85, x + r, y - r * .85, x, y + r], fillColor=INK, strokeColor=None)
    if shape == "d":
        return Polygon([x - r, y, x, y + r, x + r, y, x, y - r], fillColor=GRAY, strokeColor=None)
    return Circle(x, y, r * .85, fillColor=INK if shape == "o" else white, strokeColor=INK if shape == "o" else GRAY, strokeWidth=.9)


# ---------------------------------------------------------------- gráficas
def scale(top: float) -> list[float]:
    """Cuatro o cinco divisiones redondas que cubren el máximo."""
    raw, p = top / 4 if top > 0 else 1, 1.0
    while p * 10 <= raw:
        p *= 10
    while p > raw:
        p /= 10
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw)
    out = [0.0]
    while out[-1] < top:
        out.append(out[-1] + step)
    return out if len(out) > 1 else [0.0, step]


def short(fmt: str, v: float) -> str:
    s = "$" if fmt == "money" else ""
    if fmt == "pct":
        return f"{v:.0f}%"
    return f"{s}{v / 1e6:g} M" if v >= 1e6 else f"{s}{v / 1e3:g} mil" if v >= 1e3 else f"{s}{v:g}"


def line_chart(c: Chart, w: float, h: float) -> Drawing:
    d, left, base, top = Drawing(w, h), 48, 20, h - 16
    pts = c.data
    ticks = scale(max(max(v for v in p[1:] if v is not None) for p in pts))
    first, span = pts[0][0], max((pts[-1][0] - pts[0][0]).days, 1)
    X = lambda t: left + (w - left - 8) * (t - first).days / span
    Y = lambda v: base + (top - base) * v / ticks[-1]
    for t in ticks:
        d.add(Line(left, Y(t), w - 8, Y(t), strokeColor=MID if t == 0 else LINE, strokeWidth=.5))
        d.add(String(left - 6, Y(t) - 2.6, short(c.fmt, t), fontName="Helvetica", fontSize=7.5, fillColor=GRAY, textAnchor="end"))
    n = max(1, round(len(pts) / 8))
    for p in pts[::n]:
        if X(p[0]) < w - 24:
            year = f" {p[0].year}" if span > 400 else ""
            d.add(String(X(p[0]), 7, f"{p[0].day} {MONTHS[p[0].month - 1]}{year}", fontName="Helvetica", fontSize=7.5, fillColor=GRAY, textAnchor="middle" if p is not pts[0] else "start"))
    band = [p for p in pts if p[3] is not None]
    if band:
        xs = [(X(p[0]), Y(max(p[3], 0))) for p in band] + [(X(p[0]), Y(min(p[4], ticks[-1]))) for p in reversed(band)]
        d.add(Polygon([v for q in xs for v in q], fillColor=HexColor("#E6E6E6"), strokeColor=None))
    obs, fc = [p for p in pts if p[1] is not None], [p for p in pts if p[2] is not None]
    if fc and obs:
        x = X(obs[-1][0])
        d.add(Line(x, base, x, top + 4, strokeColor=MID, strokeWidth=.6))
        d.add(String(x - 5, top + 7, "Observado", fontName="Helvetica-Bold", fontSize=8, fillColor=INK, textAnchor="end"))
        d.add(String(x + 5, top + 7, "Pronóstico", fontName="Helvetica", fontSize=8, fillColor=GRAY))
        d.add(PolyLine([X(obs[-1][0]), Y(obs[-1][1])] + [v for p in fc for v in (X(p[0]), Y(p[2]))], strokeColor=GRAY, strokeWidth=1.4, strokeDashArray=[4, 2.5]))
    if len(obs) > 1:
        d.add(PolyLine([v for p in obs for v in (X(p[0]), Y(p[1]))], strokeColor=INK, strokeWidth=1.6, strokeLineJoin=1))
    elif obs:
        d.add(Circle(X(obs[0][0]), Y(obs[0][1]), 2.5, fillColor=INK, strokeColor=None))
    return d


def bar_chart(c: Chart, w: float, row: float = 17) -> Drawing:
    d = Drawing(w, row * len(c.data))
    names = min(max(stringWidth(n, "Helvetica", 8.5) for n, _ in c.data) + 10, w * .42)
    vals = max(stringWidth(show(c.fmt, v), "Helvetica-Bold", 8.5) for _, v in c.data) + 8
    top = max(v for _, v in c.data) or 1
    for i, (n, v) in enumerate(c.data):
        y = row * (len(c.data) - 1 - i)
        L = max((w - names - vals) * v / top, 1)
        d.add(String(0, y + 5, fit(n, names - 8, 8.5), fontName="Helvetica", fontSize=8.5, fillColor=INK))
        d.add(Rect(names, y + 2.5, L, row - 6, fillColor=INK if v == top else HexColor("#767676"), strokeColor=None, rx=1.5, ry=1.5))
        d.add(String(names + L + 5, y + 5, show(c.fmt, v), fontName="Helvetica-Bold", fontSize=8.5, fillColor=INK))
    return d


def goal_chart(c: Chart, w: float, row: float = 27) -> Drawing:
    """Lo vendido en tono pleno, lo pronosticado en gris y la meta como línea vertical."""
    rs = [r for r in c.data if r["target"]]
    d = Drawing(w, row * len(rs) + 16)
    names = max(stringWidth(r["branch"], "Helvetica", 8.5) for r in rs) + 12
    top = max(max(r["target"], r["projected_close"]) for r in rs)
    k = (w - names - 48) / top
    for i, r in enumerate(rs):
        y = row * (len(rs) - 1 - i) + 6
        a, b, m = names + r["actual"] * k, names + r["projected_close"] * k, names + r["target"] * k
        d.add(String(0, y + 3, r["branch"], fontName="Helvetica", fontSize=8.5, fillColor=INK))
        d.add(Rect(names, y, a - names, 11, fillColor=INK, strokeColor=None))
        d.add(Rect(a + 1, y, max(b - a - 1, 0), 11, fillColor=HexColor("#BDBDBD"), strokeColor=None))
        d.add(Line(m, y - 4, m, y + 15, strokeColor=INK, strokeWidth=1.6))
        d.add(String(max(b, m) + 6, y + 2.5, show("pct", r["projected_attainment_pct"]), fontName="Helvetica-Bold", fontSize=8.5, fillColor=INK))
    y, x = row * len(rs) + 8, names
    for kind, t in ((INK, "Vendido"), (HexColor("#BDBDBD"), "Pronosticado"), (None, "Meta")):
        d.add(Rect(x, y, 8, 6, fillColor=kind, strokeColor=None) if kind else Line(x + 4, y - 2, x + 4, y + 8, strokeColor=INK, strokeWidth=1.6))
        d.add(String(x + 12, y, t, fontName="Helvetica", fontSize=7.5, fillColor=GRAY))
        x += 24 + stringWidth(t, "Helvetica", 7.5)
    return d


def chart(c: Chart, w: float, h: float = 185) -> list:
    if not c.data or (c.kind == "goals" and not any(r["target"] for r in c.data)):
        return []
    draw = line_chart(c, w, h) if c.kind == "line" else bar_chart(c, w) if c.kind == "bars" else goal_chart(c, w)
    return [Paragraph(escape(c.title), H2), Spacer(1, 3), draw] + ([Paragraph(escape(c.note), SMALL)] if c.note else [])


# ---------------------------------------------------------------- piezas
def tiles(kpis) -> Table:
    w = WIDTH / len(kpis)
    size = 19.0
    while size > 12 and any(stringWidth(v, "Helvetica-Bold", size) > w - 20 for _, v, _ in kpis):
        size -= .5
    fig = ParagraphStyle("fig", parent=BODY, fontName="Helvetica-Bold", fontSize=size, leading=size + 4)
    t = Table([[Paragraph(escape(k), SMALL) for k, _, _ in kpis], [Paragraph(escape(v), fig) for _, v, _ in kpis], [Paragraph(escape(n), SMALL) for *_, n in kpis]], colWidths=[w] * len(kpis))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 11), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                           ("TOPPADDING", (0, 0), (-1, 0), 9), ("TOPPADDING", (0, 1), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, 1), 1), ("BOTTOMPADDING", (0, 2), (-1, 2), 9),
                           *[("LINEBEFORE", (i, 0), (i, -1), 3, white) for i in range(1, len(kpis))]]))
    return t


def findings(items) -> list:
    rows, mixed = [], len({k for k, _ in items}) > 1
    for kind, text in items:
        d = Drawing(9, 9)
        d.add(mark("o" if kind == "observado" else "r", 4, 5.2, 3.4))
        rows.append([d, Paragraph((f"<b>{'Observado' if kind == 'observado' else 'Pronóstico'}.</b> " if mixed else "") + escape(text), BODY)])
    t = Table(rows, colWidths=[16, WIDTH - 16], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                                                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("TOPPADDING", (0, 0), (0, -1), 5)]))
    return [Paragraph("Lo principal", H2), t]


def share_cell(v, top) -> Drawing:
    d = Drawing(82, 8)
    if v is not None:
        d.add(Rect(0, 2.6, 44, 6, fillColor=SOFT, strokeColor=None))
        d.add(Rect(0, 2.6, 44 * max(v, 0) / top if top else 0, 6, fillColor=HexColor("#767676"), strokeColor=None))
    d.add(String(82, 2.6, show("share", v), fontName="Helvetica", fontSize=8, fillColor=INK, textAnchor="end"))
    return d


def tag_cell(v) -> Drawing:
    t = label(v) if v else "–"
    d = Drawing(12 + stringWidth(t, "Helvetica", 8), 8)
    if SHAPES.get(v):
        d.add(mark(SHAPES[v], 3.5, 5.6))
    d.add(String(11 if SHAPES.get(v) else 0, 2.6, t, fontName="Helvetica", fontSize=8, fillColor=INK))
    return d


def table(s: Section) -> list:
    rows = s.rows[:s.top or MAX_ROWS]
    head = [Paragraph(escape(s.title), H2)] + ([Paragraph(escape(s.note), SMALL)] if s.note else []) + [Spacer(1, 4)]
    if not rows:
        return [KeepTogether(head + [Paragraph("Sin registros para estos filtros.", BODY)])]
    tops = {c.key: max((r[c.key] or 0 for r in s.rows), default=0) for c in s.cols if c.fmt == "share"}
    tot = totals(s)

    def cell(c, r):
        v = r.get(c.key)
        return share_cell(v, tops[c.key]) if c.fmt == "share" else tag_cell(v) if c.fmt == "tag" else Paragraph(escape(str(v or "–")), CELL) if c.fmt == "long" else fit(show(c.fmt, v), 170, 8)
    cells = [[c.label for c in s.cols]] + [[cell(c, r) for c in s.cols] for r in rows]
    if tot:
        cells.append(["Total" if i == 0 else show(c.fmt, tot[c.key]) if c.key in tot else "" for i, c in enumerate(s.cols)])
    right = [i for i, c in enumerate(s.cols) if c.numeric]
    style = TableStyle([("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                        ("LINEBELOW", (0, 0), (-1, 0), 1.2, INK), ("LINEBELOW", (0, 1), (-1, -1), .3, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6), ("LEFTPADDING", (0, 0), (0, -1), 0), ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
                        *[("ALIGN", (i, 0), (i, -1), "RIGHT") for i in right],
                        *([("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (0, -1), (-1, -1), 1.2, INK), ("LINEBELOW", (0, -1), (-1, -1), 0, white)] if tot else [])])
    wide = [i for i, c in enumerate(s.cols) if c.fmt == "long"]
    n = len(cells) - 1

    def need(x, i, row):
        pad = 12 - 6 * (i == 0) - 6 * (i == len(s.cols) - 1)
        return pad + (0 if i in wide else x.width if isinstance(x, Drawing) else stringWidth(x, "Helvetica-Bold" if row == 0 or tot and row == n else "Helvetica", 8) + .5)
    ws = [max(need(r[i], i, k) for k, r in enumerate(cells)) for i in range(len(s.cols))]
    if wide:
        ws[wide[0]] += WIDTH - sum(ws)
    else:       # el espacio sobrante se reparte por igual; si faltara, se reduce en proporción
        spare = WIDTH - sum(ws)
        ws = [w + spare / len(ws) for w in ws] if spare > 0 else [w * WIDTH / sum(ws) for w in ws]
    out = [CondPageBreak(130), *head, Table(cells, style=style, colWidths=ws, repeatRows=1)]
    if len(s.rows) > len(rows):
        out.append(Spacer(1, 3))
        out.append(Paragraph(f"Se muestran {len(rows)} de {len(s.rows)}{'; el total incluye todos' if tot else ''}. La versión en Excel trae el detalle completo.", SMALL))
    return out


class Numbered(Canvas):
    """Guarda las páginas para escribir «Página 1 de N» cuando ya se conoce N."""

    def __init__(self, *a, foot="", **k):
        super().__init__(*a, **k)
        self.pages, self.foot = [], foot

    def showPage(self):
        self.pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        for p in self.pages:
            self.__dict__.update(p)
            self.setStrokeColor(LINE)
            self.setLineWidth(.5)
            self.line(SIDE, 34, SIZE[0] - SIDE, 34)
            self.setFont("Helvetica", 7.5)
            self.setFillColor(GRAY)
            self.drawString(SIDE, 22, self.foot)
            self.drawRightString(SIZE[0] - SIDE, 22, f"Página {self._pageNumber} de {len(self.pages)}")
            super().showPage()
        super().save()


def to_pdf(R: Report) -> bytes:
    b = io.BytesIO()

    def cover(c, _):
        W, H = SIZE
        c.saveState()
        c.setFillColor(INK)
        c.rect(0, H - BAND, W, BAND, stroke=0, fill=1)
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 23)
        c.drawString(SIDE, H - 46, R.title)
        c.setFont("Helvetica", 9.5)
        c.setFillColor(HexColor("#D0D0D0"))
        c.drawString(SIDE, H - 64, R.company)
        c.drawString(SIDE, H - 78, R.scope)
        k = 1.15
        x, y = W - SIDE - 74, H - 50
        for pts, col in (((4, 19, 9.5, 5, 12.5, 5, 7.2, 19), white), ((11.2, 5, 14.2, 5, 20, 19, 16.8, 19), HexColor("#9A9A9A"))):
            p = c.beginPath()
            for i in range(0, 8, 2):
                (p.lineTo if i else p.moveTo)(x + pts[i] * k, y + (24 - pts[i + 1]) * k)
            p.close()
            c.setFillColor(col)
            c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 14)
        c.drawRightString(W - SIDE, H - 41, "Antela")
        if R.synthetic:
            c.setFont("Helvetica-Bold", 8)
            c.setStrokeColor(HexColor("#9A9A9A"))
            c.roundRect(W - SIDE - 100, H - 82, 100, 16, 3, stroke=1, fill=0)
            c.drawCentredString(W - SIDE - 50, H - 77, "DATOS SINTÉTICOS")
        c.restoreState()

    gap = lambda n=16: Spacer(1, n)
    el: list = [NextPageTemplate("next")]
    if R.kpis:
        el += [tiles(R.kpis), gap()]
    if R.findings:
        el += [*findings(R.findings), gap()]
    if not R.sections:
        el.append(Paragraph("Aún no hay pronósticos para armar este reporte. Entrene los modelos en la pantalla Modelos y genérelo de nuevo.", BODY))
    half, pair = (WIDTH - 30) / 2, []

    def flush():
        if len(pair) == 2:
            el.extend([KeepTogether(Table([[chart(c, half) for c in pair]], colWidths=[half + 30, half], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))), gap()])
        elif pair:
            el.extend([KeepTogether(chart(pair[0], WIDTH)), gap()])
        pair.clear()
    for c in R.charts:
        if c.kind == "line":
            flush()
            if x := chart(c, WIDTH):
                el.extend([KeepTogether(x), gap()])
        elif chart(c, half):
            pair.append(c)
            if len(pair) == 2:
                flush()
    flush()
    for s in R.sections:
        el += [*table(s), gap(20)]
    if R.notes:
        el.append(KeepTogether([Paragraph("Notas", ParagraphStyle("n", parent=H2, fontSize=10, leading=14)), *[Paragraph(escape(n), SMALL) for n in R.notes]]))
    doc = BaseDocTemplate(b, pagesize=SIZE, title=f"{R.title}. {R.company}", author="Antela", lang="es-MX")
    frame = lambda top: Frame(SIDE, 44, WIDTH, SIZE[1] - 44 - top, 0, 0, 0, 0)
    doc.addPageTemplates([PageTemplate("first", [frame(BAND + 18)], onPage=cover), PageTemplate("next", [frame(38)])])
    foot = f"{R.title}. {R.company}" + (". DATOS SINTÉTICOS" if R.synthetic else "")
    doc.build(el, canvasmaker=lambda *a, **k: Numbered(*a, foot=foot, **k))
    return b.getvalue()
