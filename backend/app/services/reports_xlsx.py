"""Excel de los reportes: resumen con cifras y gráficas propias de Excel, y una hoja por tabla con formatos, filtros y totales con fórmula."""
import io
import re
import zipfile

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from .reports import SHAPES, Chart, Report, Section, label, safe, show, totals

INK, GRAY, LINE, SOFT = "161616", "5C5C5C", "D6D6D6", "F2F2F2"
FMT = {"money": '"$"#,##0;-"$"#,##0', "money2": '"$"#,##0.00', "int": "#,##0", "dec": "#,##0.0", "pct": "0.0%", "share": "0.0%", "delta": "+0.0%;-0.0%;0.0%", "pts": "+0.0;-0.0;0.0", "date": "dd/mm/yyyy"}
SIGN = {"t": "▲ ", "d": "◆ ", "o": "● ", "r": "○ "}
fill = lambda c: PatternFill("solid", fgColor=c)
font = lambda size=10, bold=False, color=INK: Font(name="Calibri", size=size, bold=bold, color=color)
WIDE = 10         # columnas del resumen


def value(c, v):
    """Los porcentajes se guardan como fracción para que sirvan en cálculos del usuario."""
    if v is None:
        return None
    if c.fmt == "tag":
        return SIGN.get(SHAPES.get(v, ""), "") + label(v)
    if c.fmt in ("pct", "share", "delta"):
        return round(v / 100, 6)
    return safe(v)


def page(ws, rows: str | None = None):
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = .4
    ws.page_margins.top, ws.page_margins.bottom = .5, .7
    ws.oddFooter.left.text, ws.oddFooter.right.text = "Antela", "Página &P de &N"
    ws.print_title_rows = rows


def band(ws, R: Report, title: str, width: int):
    """Encabezado negro en las tres primeras filas."""
    for r, (t, f) in enumerate(((title, font(18, True, "FFFFFF")), (R.company + (". DATOS SINTÉTICOS." if R.synthetic else ""), font(10, False, "D0D0D0")), (R.scope, font(10, False, "D0D0D0"))), 1):
        for c in range(1, width + 1):
            ws.cell(r, c).fill = fill(INK)
        ws.cell(r, 1, safe(t)).font = f
        ws.cell(r, 1).alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 34


def sheet(wb, R: Report, s: Section, cached: dict):
    name = re.sub(r"[\[\]:*?/\\]", " ", s.title)[:31]
    ws = wb.create_sheet(name)
    n, head = len(s.cols), 6
    band(ws, R, s.title, n)
    if s.note:
        ws.cell(4, 1, s.note).font = font(9, False, GRAY)
        ws.merge_cells(start_row=4, end_row=4, start_column=1, end_column=n)
        ws.cell(4, 1).alignment = Alignment(wrap_text=True, vertical="center", indent=1)
        ws.row_dimensions[4].height = 30
    for i, c in enumerate(s.cols, 1):
        h = ws.cell(head, i, c.label)
        h.font, h.fill, h.border = font(10, True), fill(SOFT), Border(bottom=Side("medium", color=INK))
        h.alignment = Alignment(horizontal="right" if c.numeric else "left", vertical="center", wrap_text=True, indent=0 if c.numeric else 1)
    ws.row_dimensions[head].height = 32
    thin = Border(bottom=Side("thin", color=LINE))
    for r, row in enumerate(s.rows, head + 1):
        for i, c in enumerate(s.cols, 1):
            x = ws.cell(r, i, value(c, row.get(c.key)))
            x.font, x.border = font(), thin
            x.alignment = Alignment(horizontal="right" if c.numeric else "left", vertical="center", wrap_text=c.fmt == "long", indent=0 if c.numeric else 1)
            if c.fmt in FMT:
                x.number_format = FMT[c.fmt]
        if big := [len(str(row.get(c.key) or "")) for c in s.cols if c.fmt == "long"]:
            ws.row_dimensions[r].height = 16 * (1 + max(big) // 88)
    first, last = head + 1, head + len(s.rows)
    tot = totals(s)
    if tot:
        col = {c.key: L(i) for i, c in enumerate(s.cols, 1)}
        for i, c in enumerate(s.cols, 1):
            x = ws.cell(last + 1, i)
            x.font, x.border = font(10, True), Border(top=Side("medium", color=INK))
            x.alignment = Alignment(horizontal="right" if c.numeric else "left")
            if i == 1:
                x.value = "Total de lo visible"
            elif c.key in tot:
                # SUBTOTAL 109 respeta los filtros: el total cambia con lo que se muestra.
                x.value = f"=SUBTOTAL(109,{L(i)}{first}:{L(i)}{last})" if c.total == "sum" else f'=IFERROR({col[c.total[0]]}{last + 1}/{col[c.total[1]]}{last + 1},"")'
                x.number_format = FMT[c.fmt]
                cached[(name, x.coordinate)] = value(c, tot[c.key])
    for i, c in enumerate(s.cols, 1):
        longest = max([len(w) for w in c.label.split()] + ([len(str(value(c, r.get(c.key)) or "")) for r in s.rows] if not c.numeric and c.fmt != "date" else [0]))
        ws.column_dimensions[L(i)].width = 80 if c.fmt == "long" else max(15 if c.numeric else 13, longest + 5, 20 if i == 1 and tot else 0)
        if c.fmt == "share" and s.rows:
            ws.conditional_formatting.add(f"{L(i)}{first}:{L(i)}{last}", DataBarRule("num", 0, "max", None, color="BDBDBD"))
    if s.rows:
        ws.auto_filter.ref = f"A{head}:{L(n)}{last}"
    else:
        ws.cell(first, 1, "Sin registros para estos filtros.").font = font(10, False, GRAY)
    ws.freeze_panes = ws.cell(first, 2)
    page(ws, f"{head}:{head}")


# ---------------------------------------------------------------- gráficas
def chart_data(ws, at: int, c: Chart) -> tuple[object, int]:
    """Escribe los datos en la hoja «Datos de gráficas» a partir de la columna `at` y devuelve la gráfica y la columna libre."""
    pct = c.fmt == "pct"
    if c.kind == "line":
        fc, lim = any(p[2] is not None for p in c.data), any(p[3] is not None for p in c.data)
        heads = ["Fecha", "Observado", *(["Pronóstico"] if fc else []), *(["Mínimo", "Máximo"] if lim else [])]
        rows = [p[:len(heads)] for p in c.data]
    elif c.kind == "goals":
        heads = ["Sucursal", "Vendido", "Pronosticado", "Meta"]
        rows = [(f"{safe(r['branch'])}, {show('pct', r['projected_attainment_pct'])} de la meta", r["actual"], r["forecast_remaining"], r["target"]) for r in c.data if r["target"]]
    else:
        heads, rows = ["Concepto", "Valor"], [(safe(n), v / 100 if pct else v) for n, v in c.data]
    ws.cell(1, at, c.title).font = font(10, True)
    for j, h in enumerate(heads):
        x = ws.cell(2, at + j, h)
        x.font, x.alignment = font(10, True, GRAY), Alignment(horizontal="right" if j else "left")
        ws.column_dimensions[L(at + j)].width = 24 if j == 0 else 14
    for i, r in enumerate(rows, 3):
        for j, v in enumerate(r):
            x = ws.cell(i, at + j, round(v, 4) if isinstance(v, float) else v)
            x.alignment = Alignment(horizontal="right" if j else "left")
            x.font, x.number_format = font(), FMT["date"] if j == 0 and c.kind == "line" else FMT[c.fmt] if j else "General"
    end = 2 + len(rows)
    ref = lambda j, head=True: Reference(ws, min_col=at + j, max_col=at + j, min_row=2 if head else 3, max_row=end)
    g = LineChart() if c.kind == "line" else BarChart()
    for j in range(1, 3 if c.kind == "goals" else len(heads)):
        g.add_data(ref(j), titles_from_data=True)
    g.set_categories(ref(0, False))
    g.title, g.style = None, 2
    g.x_axis.delete = g.y_axis.delete = False
    g.y_axis.number_format, g.y_axis.majorGridlines.spPr = {"money": '"$"#,##0', "int": "#,##0", "pct": "0%"}[c.fmt], GraphicalProperties(ln=line(LINE, .5))
    for ax in (g.x_axis, g.y_axis):
        ax.spPr = GraphicalProperties(ln=line(LINE, .75))
    if c.kind == "line":
        g.x_axis.number_format, g.x_axis.tickLblSkip, g.x_axis.tickMarkSkip = "dd/mm", max(1, len(rows) // 9), max(1, len(rows) // 9)
        for s, (color, w, dash) in zip(g.series, ((INK, 2, None), ("767676", 2, "dash"), ("BDBDBD", 1, "sysDot"), ("BDBDBD", 1, "sysDot"))):
            s.graphicalProperties = GraphicalProperties(ln=line(color, w, dash))
            s.smooth, s.marker.symbol = False, "none"
        g.legend = g.legend if len(heads) > 2 else None
    else:
        g.type, g.gapWidth = "bar", 45
        g.x_axis.scaling.orientation = "maxMin"          # el mayor arriba
        g.y_axis.crosses = "max"
        for s, color in zip(g.series, ((INK, "BDBDBD") if c.kind == "goals" else ("3A3A3A",))):
            s.graphicalProperties = GraphicalProperties(solidFill=color)
        if c.kind == "goals":
            g.grouping, g.overlap = "stacked", 100
        else:
            g.legend = None
            g.dataLabels = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False)
            g.dataLabels.numFmt = FMT[c.fmt]
            g.y_axis.delete, g.y_axis.majorGridlines = True, None
            g.y_axis.scaling.min, g.y_axis.scaling.max = min(0, *(v or 0 for _, v in rows)), 1.25 * max(v or 0 for _, v in rows)
    g.roundedCorners, g.graphical_properties = False, GraphicalProperties(ln=LineProperties(noFill=True))
    if g.legend:
        g.legend.position, g.legend.overlay = "b" if c.kind == "goals" else "t", False
    return g, at + len(heads) + 1


def line(color: str, pt: float, dash: str | None = None):
    return LineProperties(solidFill=color, w=int(pt * 12700), prstDash=dash)


def summary(wb, R: Report):
    ws = wb.active
    ws.title = "Resumen"
    for i in range(1, WIDE + 1):
        ws.column_dimensions[L(i)].width = 13.5
    band(ws, R, R.title, WIDE)
    ws["A1"].font = font(20, True, "FFFFFF")
    r, span = 5, WIDE // max(len(R.kpis), 1)
    for i, (k, v, n) in enumerate(R.kpis):
        a = 1 + i * span
        b = WIDE if i == len(R.kpis) - 1 else a + span - 1
        for j, (t, f, h) in enumerate(((k, font(9, False, GRAY), 18), (v, font(16, True), 26), (n, font(9, False, GRAY), 28))):
            for c in range(a, b + 1):
                ws.cell(r + j, c).fill = fill(SOFT)
            x = ws.cell(r + j, a, t)
            x.font, x.alignment = f, Alignment(vertical="top" if j == 2 else "center", wrap_text=j == 2, indent=1)
            if i:
                for c in (a,):
                    ws.cell(r + j, c).border = Border(left=Side("thick", color="FFFFFF"))
            ws.merge_cells(start_row=r + j, end_row=r + j, start_column=a, end_column=b)
            ws.row_dimensions[r + j].height = h
    r = 9 if R.kpis else 5

    def heading(t):
        nonlocal r
        ws.cell(r, 1, t).font = font(13, True)
        ws.row_dimensions[r].height = 22
        r += 1

    def text(t, f=None, h=17):
        nonlocal r
        x = ws.cell(r, 1, safe(t))
        x.font, x.alignment = f or font(), Alignment(wrap_text=True, vertical="center")
        ws.merge_cells(start_row=r, end_row=r, start_column=1, end_column=WIDE)
        ws.row_dimensions[r].height = h * (1 + len(t) // 135)
        r += 1
    mixed = len({k for k, _ in R.findings}) > 1
    if R.findings:
        heading("Lo principal")
        for kind, t in R.findings:
            text(f"{'●' if kind == 'observado' else '○'}{(' Observado:' if kind == 'observado' else ' Pronóstico:') if mixed else ''} {t}")
        r += 1
    if not R.sections:
        text("Aún no hay pronósticos para armar este reporte. Entrene los modelos en la pantalla Modelos y genérelo de nuevo.")
    charts = [c for c in R.charts if c.data and (c.kind != "goals" or any(x["target"] for x in c.data))]
    if charts:
        data, at, side = wb.create_sheet("Datos de gráficas"), 1, 0
        page(data)
        lines = [c for c in charts if c.kind == "line"]
        for c in [*lines, *(c for c in charts if c.kind != "line")]:
            g, at = chart_data(data, at, c)
            wide = c.kind == "line"
            if wide or not side:
                ws.row_dimensions[r].height = 22
            ws.cell(r, 1 + side * (WIDE // 2), c.title).font = font(13, True)
            g.width, g.height = (25.5, 7.2) if wide else (12.4, 7.6)
            ws.add_chart(g, f"{L(1 + side * (WIDE // 2))}{r + 1}")
            if wide or side:
                r, side = r + 17, 0
            else:
                side = 1
        r += 17 * side
    heading("Hojas de este archivo")
    for s in R.sections:
        x = ws.cell(r, 1, s.title)
        x.hyperlink = f"#'{s.title[:31]}'!A1"
        x.font = Font(name="Calibri", size=10, underline="single", color=INK)
        ws.cell(r, 5, f"{len(s.rows):,} registro{'s' if len(s.rows) != 1 else ''}").font = font(10, False, GRAY)
        r += 1
    r += 1
    if notes := [c.note for c in charts if c.note] + R.notes:
        heading("Notas")
        for n in notes:
            text(n, font(9, False, GRAY), 15)
    page(ws)
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "portrait", 1


def with_values(book: bytes, names: list[str], cached: dict) -> bytes:
    """openpyxl guarda la fórmula sin su resultado y las vistas previas mostrarían la celda vacía; aquí se agrega el valor ya calculado."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(book)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if m := re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename):
                name = names[int(m[1]) - 1]

                def put(x):
                    v = cached.get((name, x[1]))
                    return x[0] if v is None else f"{x[0][:x[0].index('</f>')]}</f><v>{v}</v>"
                data = re.sub(r'<c r="([A-Z]+\d+)"[^>]*><f>[^<]*</f><v ?(?:/>|></v>)', put, data.decode()).encode()
            dst.writestr(item, data)
    return out.getvalue()


def to_xlsx(R: Report) -> bytes:
    wb, cached = Workbook(), {}
    wb.properties.title, wb.properties.creator = f"{R.title}. {R.company}", "Antela"
    summary(wb, R)
    for s in R.sections:
        sheet(wb, R, s, cached)
    if "Datos de gráficas" in wb.sheetnames:
        wb.move_sheet("Datos de gráficas", len(wb.sheetnames))
    b = io.BytesIO()
    wb.save(b)
    return with_values(b.getvalue(), wb.sheetnames, cached)
