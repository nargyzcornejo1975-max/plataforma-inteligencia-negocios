"""Contenido de los reportes. Reúne cifras de `analytics` y las describe una sola vez; reports_pdf y reports_xlsx solo las dibujan."""
import csv
import io
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from sqlalchemy.orm import Session

from . import analytics as an

KINDS = {"ventas": "Informe de ventas", "productos": "Ventas por producto", "pronostico": "Pronóstico de ventas a 30 días",
         "demanda": "Demanda prevista a 30 días", "cumplimiento": "Cumplimiento de metas", "inventario": "Recomendaciones de inventario",
         "rentabilidad": "Rentabilidad por producto", "ejecutivo": "Informe ejecutivo"}
PERMS = {"rentabilidad": "profitability.view", "inventario": "inventory.view"}
LABELS = {"critico": "Se agotará", "sin_datos": "Sin estimación", "sin_demanda": "Sin demanda", "critical": "Crítica", "high": "Alta", "medium": "Media", "low": "Baja"}
# Forma de la marca, igual que en pantalla: t = triángulo, d = rombo, o = círculo, r = anillo
SHAPES = {"alto": "t", "medio": "d", "bajo": "o", "critico": "t", "reordenar": "d", "merma": "d", "excedente": "r", "saludable": "o",
          "critical": "t", "high": "t", "medium": "d", "low": "r"}


@dataclass
class Col:
    key: str
    label: str
    fmt: str = "text"            # text, long, date, money, money2, int, dec, pct, delta, share, pts, tag
    total: object = None         # "sum", o (numerador, denominador) para una razón

    @property
    def numeric(self) -> bool:
        return self.fmt not in ("text", "long", "date", "tag")


@dataclass
class Section:
    title: str
    cols: list[Col]
    rows: list[dict]
    note: str = ""
    top: int = 0                 # en el PDF, solo los primeros; en Excel van todos


@dataclass
class Chart:
    kind: str                    # line, bars o goals
    title: str
    data: list                   # line: (fecha, observado, pronosticado, inferior, superior); bars: (nombre, valor); goals: filas de metas
    note: str = ""
    fmt: str = "money"


@dataclass
class Report:
    title: str
    company: str
    scope: str
    synthetic: bool
    kpis: list[tuple[str, str, str]] = field(default_factory=list)         # etiqueta, cifra, nota
    findings: list[tuple[str, str]] = field(default_factory=list)          # observado | pronostico | aviso, texto
    charts: list[Chart] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def dmy(d) -> str:
    return d.strftime("%d/%m/%Y") if d else "sin datos"


def safe(v):
    """Evita que un texto que empieza con =, +, - o @ se ejecute como fórmula al abrir el archivo."""
    if isinstance(v, str) and v[:1] in tuple("=+-@\t\r"):
        return "'" + v
    return round(v, 2) if isinstance(v, float) else v


def label(v: str) -> str:
    return LABELS.get(v, v[:1].upper() + v[1:])


def show(fmt: str, v) -> str:
    if v is None:
        return "–"
    if fmt == "date" or isinstance(v, date):
        return dmy(v)
    if fmt == "tag":
        return label(v)
    if fmt in ("money", "money2"):
        return f"{'-' if round(v, 2 if fmt == 'money2' else 0) < 0 else ''}${abs(v):,.{2 if fmt == 'money2' else 0}f}"
    if fmt in ("pct", "share"):
        return f"{v:,.1f}%"
    if fmt in ("delta", "pts"):
        return f"{v:+,.1f}{'%' if fmt == 'delta' else ''}"
    return f"{v:,.1f}" if fmt == "dec" else f"{v:,.0f}" if isinstance(v, (int, float)) else str(v)


money = lambda v: show("money", v)
units = lambda v: show("int", v)
total = lambda rs, k: sum(r[k] or 0 for r in rs)


def versus(c: dict, k: str = "net_sales") -> str:
    ch = c["change_pct"][k]
    return "sin año anterior completo" if ch is None else f"{ch:+.1f}% contra el año anterior"


def totals(s: Section) -> dict:
    """Fila de total. Las razones se calculan con las sumas; nunca se suman ni promedian porcentajes."""
    if len(s.rows) < 2 or not any(c.total for c in s.cols):
        return {}
    out = {c.key: total(s.rows, c.key) for c in s.cols if c.total == "sum"}
    for c in s.cols:
        if isinstance(c.total, tuple):
            a, b = c.total
            out[c.key] = 100 * out[a] / out[b] if out[b] else None
    return out


# ---------------------------------------------------------------- series
def trend(db: Session, f: an.Filters) -> Chart:
    """Venta por día en periodos cortos; en los largos, promedio diario por semana o mes, para no castigar los periodos incompletos."""
    n = (f.date_to - f.date_from).days + 1
    grain = "day" if n <= 45 else "week" if n <= 400 else "month"
    data = []
    for r in an.sales_series(db, f, grain):
        a = r["period"]
        end = a if grain == "day" else a + timedelta(days=6) if grain == "week" else (a.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        days = (min(end, f.date_to) - max(a, f.date_from)).days + 1
        data.append((max(a, f.date_from), r["net_sales"] / days, None, None, None))
    return Chart("line", {"day": "Ventas por día", "week": "Venta promedio por día, cada semana", "month": "Venta promedio por día, cada mes"}[grain], data)


def outlook(db: Session, f: an.Filters, rows: list[dict], back: int = 60) -> Chart:
    today = an.as_of(db)
    hist = an.sales_series(db, replace(f, date_from=today - timedelta(days=back - 1), date_to=today), "day")
    days: dict = {}
    for r in rows:
        days.setdefault(r["date"], []).append(r)
    one = len({r["branch_id"] for r in rows}) == 1        # los intervalos de varias sucursales no se suman
    data = [(r["period"], r["net_sales"], None, None, None) for r in hist]
    data += [(d, None, sum(r["predicted"] for r in x), x[0]["lower"] if one else None, x[0]["upper"] if one else None) for d, x in sorted(days.items())]
    feasts = ", ".join(f"{r['name']} ({r['date'].strftime('%d/%m')})" for r in an.rows(db, """SELECT event_date AS date, name FROM calendar_events
        WHERE kind='holiday' AND known_in_advance AND branch_id IS NULL AND event_date > :t AND event_date <= :u ORDER BY event_date""", t=today, u=today + timedelta(days=30)))
    band = one and rows[0]["lower"] is not None
    return Chart("line", f"Ventas de los últimos {back} días y pronóstico de 30", data,
                 " ".join(filter(None, ["La franja es el intervalo del 80%." if band else "", f"Festivos previstos: {feasts}." if feasts else ""])))


# ---------------------------------------------------------------- secciones
SALES = [Col("net_sales", "Ventas netas", "money", "sum"), Col("units", "Unidades", "int", "sum"), Col("discounts", "Descuentos", "money", "sum"),
         Col("share_pct", "Participación", "share"), Col("growth_year_pct", "Contra año anterior", "delta")]


def sales_section(db, f, by, title):
    return Section(title, [Col("name", {"branch": "Sucursal", "category": "Categoría", "product": "Producto"}[by]), *SALES], an.breakdown(db, f, by))


def goals_section(t: dict) -> Section:
    return Section("Metas por sucursal", [
        Col("branch", "Sucursal"), Col("target", "Meta", "money", "sum"), Col("actual", "Acumulado", "money", "sum"),
        Col("projected_close", "Cierre proyectado", "money", "sum"), Col("projected_attainment_pct", "Cumplimiento", "pct", ("projected_close", "target")),
        Col("gap", "Diferencia", "money", "sum"), Col("required_daily", "Venta diaria requerida", "money"),
        Col("probability", "Probabilidad", "pct"), Col("risk", "Riesgo", "tag")],
        [{**r, "probability": 100 * r["probability"] if r["probability"] is not None else None} for r in t["rows"]],
        "El cierre suma lo vendido y lo pronosticado para los días restantes. La probabilidad sale de simulaciones con los errores del modelo.")


def margin_section(rows: list[dict]) -> Section:
    return Section("Rentabilidad por producto", [
        Col("name", "Producto"), Col("net_sales", "Ventas netas", "money", "sum"), Col("cogs", "Costo de ventas", "money", "sum"),
        Col("gross_margin", "Margen bruto", "money", "sum"), Col("gross_margin_pct", "Margen", "pct", ("gross_margin", "net_sales")),
        Col("cost_deviation_pts", "Desvío de costo (pts)", "pts"), Col("projected_margin", "Margen próximos 30 días", "money", "sum")], rows,
        "El desvío compara el costo con el objetivo de la categoría: positivo significa más caro de lo previsto.")


def top_bars(title, rows, name, value, fmt="money", n=10, note=""):
    return Chart("bars", title, [(r[name], r[value]) for r in sorted(rows, key=lambda r: -(r[value] or 0))[:n] if r[value]], note, fmt)


def movers(rows: list[dict], what: str) -> list[tuple[str, str]]:
    g = sorted((r for r in rows if r["growth_year_pct"] is not None), key=lambda r: r["growth_year_pct"])
    if len(g) < 2:
        return []
    up, down = g[-1], g[0]
    out = [("observado", f"{what} con mayor crecimiento: {up['name'].removeprefix(what + ' ')}, {up['growth_year_pct']:+.1f}% contra el año anterior.")] if up["growth_year_pct"] > 0 else []
    return out + [("observado", f"{'Mayor caída' if down['growth_year_pct'] < 0 else 'Menor crecimiento'}: {down['name']}, {down['growth_year_pct']:+.1f}%.")]


# ---------------------------------------------------------------- un armador por tipo de reporte
def r_ventas(db, f, R, perms):
    c, by = an.sales_compare(db, f, "year"), an.breakdown(db, f, "branch")
    cur, wd = c["current"], an.breakdown(db, f, "weekday")
    R.kpis = [("Ventas netas", money(cur["net_sales"]), versus(c)), ("Unidades", units(cur["units"]), versus(c, "units")),
              ("Tickets", units(cur["transactions"]), versus(c, "transactions")),
              ("Ticket promedio", show("money2", cur["avg_ticket"]), versus(c, "avg_ticket")),
              ("Descuentos", money(cur["discounts"]), f"{100 * cur['discounts'] / cur['gross_sales']:.1f}% de la venta bruta" if cur["gross_sales"] else "")]
    # El promedio por día de la semana usa cuántas veces ocurrió ese día en el periodo.
    n = {i: sum((f.date_from + timedelta(days=k)).isoweekday() == i for k in range((f.date_to - f.date_from).days + 1)) for i in range(1, 8)}
    days = [(r["name"], r["net_sales"] / n[r["id"]]) for r in wd if n[r["id"]]]
    if by:
        R.findings = [("observado", f"{by[0]['name']} aporta {by[0]['share_pct']:.1f}% de las ventas, {money(by[0]['net_sales'])}.")] if len(by) > 1 else []
        R.findings += movers(by, "Sucursal")
    if len(days) == 7:
        full = dict(Lun="lunes", Mar="martes", Mié="miércoles", Jue="jueves", Vie="viernes", Sáb="sábado", Dom="domingo")
        hi, lo = max(days, key=lambda x: x[1]), min(days, key=lambda x: x[1])
        R.findings.append(("observado", f"El mejor día es {full[hi[0]]}, {money(hi[1])} en promedio; el más bajo, {full[lo[0]]}, {money(lo[1])}."))
    R.charts = [trend(db, f), Chart("bars", "Venta promedio por día de la semana", days), top_bars("Venta por categoría", an.breakdown(db, f, "category"), "name", "net_sales")]
    R.sections = [sales_section(db, f, "branch", "Ventas por sucursal"), sales_section(db, f, "category", "Ventas por categoría"),
                  sales_section(db, f, "product", "Ventas por producto")]


def r_productos(db, f, R, perms):
    s = sales_section(db, f, "product", "Ventas por producto")
    c, rs = an.sales_compare(db, f, "year"), s.rows
    acc, n80 = 0.0, 0
    for n80, r in enumerate(rs, 1):
        acc += r["share_pct"] or 0
        if acc >= 80:
            break
    R.kpis = [("Ventas netas", money(c["current"]["net_sales"]), versus(c)), ("Unidades", units(c["current"]["units"]), versus(c, "units")),
              ("Productos vendidos", units(sum(r["units"] > 0 for r in rs)), ""), ("Reúnen el 80% de la venta", f"{n80} de {len(rs)}", "productos")]
    if rs:
        R.findings = [("observado", f"El más vendido es {rs[0]['name']}: {money(rs[0]['net_sales'])}, {rs[0]['share_pct']:.1f}% del total.")] + movers(rs, "Producto")
    R.charts = [top_bars("Los 10 de mayor venta", rs, "name", "net_sales"), top_bars("Venta por categoría", an.breakdown(db, f, "category"), "name", "net_sales")]
    R.sections = [s]


def r_pronostico(db, f, R, perms):
    fc = an.sales_forecast(db, f, 30)
    rs = fc["rows"]
    if not rs:
        return
    days: dict = {}
    for r in rs:
        days[r["date"]] = days.get(r["date"], 0) + r["predicted"]
    hi, lo, tot = max(days, key=days.get), min(days, key=days.get), sum(days.values())
    test = ((fc["run"]["summary"] or {}).get("test") or {}).get("wape")
    R.kpis = [("Próximos 30 días", money(tot), f"del {dmy(min(days))} al {dmy(max(days))}"),
              ("Próximos 7 días", money(sum(r["predicted"] for r in rs if r["horizon"] <= 7)), ""),
              ("Promedio por día", money(tot / len(days)), ""),
              ("Error medido en prueba", show("pct", test), "del modelo que genera el pronóstico (WAPE)")]
    R.findings = [("pronostico", f"Día de mayor venta esperada: {dmy(hi)}, {money(days[hi])}."),
                  ("pronostico", f"Día de menor venta esperada: {dmy(lo)}, {money(days[lo])}.")]
    by = [{"name": b["branch"], "predicted": b["predicted"], "share": 100 * b["predicted"] / tot if tot else None, "daily": b["predicted"] / len(days)}
          for b in sorted(fc["totals"]["by_branch"], key=lambda b: -b["predicted"])]
    R.charts = [outlook(db, f, rs)]
    R.sections = [Section("Pronóstico por sucursal", [Col("name", "Sucursal"), Col("predicted", "Próximos 30 días", "money", "sum"),
                                                      Col("daily", "Promedio por día", "money", "sum"), Col("share", "Participación", "share")], by),
                  Section("Detalle por día", [Col("date", "Fecha", "date"), Col("branch", "Sucursal"), Col("lower", "Mínimo esperado", "money"),
                                              Col("predicted", "Pronóstico", "money", "sum"), Col("upper", "Máximo esperado", "money")], rs,
                          "Mínimo y máximo son el intervalo del 80%. No se suman: los días no fallan todos a la vez.")]


def r_demanda(db, f, R, perms):
    rs = an.demand(db, f, 30)["rows"]
    if not rs:
        return
    top = sum(r["abc"] == "A" for r in rs)
    R.kpis = [("Unidades previstas", units(total(rs, "units")), "próximos 30 días"), ("Ingreso previsto", money(total(rs, "revenue")), "próximos 30 días"),
              ("Productos clase A", f"{top} de {len(rs)}", "reúnen cerca del 70% de las unidades"),
              ("Venta perdida estimada", f"{units(total(rs, 'lost_units'))} unidades", "por faltantes en los últimos 28 días")]
    g = sorted((r for r in rs if r["trend_pct"] is not None and r["units"] >= 1), key=lambda r: r["trend_pct"])
    R.findings = [("pronostico", f"Mayor demanda: {rs[0]['name']}, {units(rs[0]['units'])} unidades.")]
    if g and g[-1]["trend_pct"] > 0:
        R.findings.append(("pronostico", f"Mayor alza frente a las últimas 4 semanas: {g[-1]['name']}, {g[-1]['trend_pct']:+.1f}%."))
    if g and g[0]["trend_pct"] < 0:
        R.findings.append(("pronostico", f"Mayor baja: {g[0]['name']}, {g[0]['trend_pct']:+.1f}%."))
    cat: dict = {}
    for r in rs:
        cat[r["category"]] = cat.get(r["category"], 0) + r["units"]
    R.charts = [top_bars("Los 10 de mayor demanda, en unidades", rs, "name", "units", "int"),
                Chart("bars", "Unidades por categoría", sorted(cat.items(), key=lambda x: -x[1]), fmt="int")]
    R.sections = [Section("Demanda por producto", [
        Col("sku", "SKU"), Col("name", "Producto"), Col("category", "Categoría"), Col("units", "Unidades", "int", "sum"), Col("revenue", "Ingreso", "money", "sum"),
        Col("trend_pct", "Tendencia", "delta"), Col("abc", "Clase"), Col("pattern", "Patrón", "tag"), Col("stockout_days", "Días con faltante", "int", "sum")], rs,
        "La tendencia compara las próximas 4 semanas con las últimas 4.")]


def r_cumplimiento(db, f, R, perms):
    t = an.targets(db, f)
    if not t["rows"]:
        return
    x, rs = t["total"], t["rows"]
    R.scope = f"Metas de {t['month'].strftime('%m/%Y')}"
    R.kpis = [("Meta del mes", money(x["target"]), ""), ("Acumulado", money(x["actual"]), f"{show('pct', x['attainment_pct'])} de la meta"),
              ("Cierre proyectado", money(x["projected_close"]), f"{show('pct', x['projected_attainment_pct'])} de la meta"),
              ("Venta diaria requerida", money(x["required_daily"]), f"se pronostican {money(x['forecast_daily'])} por día"),
              ("Días restantes", units(x["days_left"]), "")]
    for r in sorted((r for r in rs if r["gap"] is not None), key=lambda r: r["gap"]):
        R.findings.append(("pronostico", f"{r['branch']}: {'faltarían' if r['gap'] < 0 else 'superaría la meta por'} {money(abs(r['gap']))}"
                           + (" para la meta." if r["gap"] < 0 else ".")))
    R.charts = [Chart("goals", "Avance y cierre proyectado contra la meta", rs)]
    R.sections = [goals_section(t)]


def r_inventario(db, f, R, perms):
    inv = an.inventory(db, f)
    rs = sorted(inv["rows"], key=lambda r: (-r["revenue_at_risk"], -r["suggested_qty"], r["branch"], r["product"]))
    if not rs:
        return
    n = {s: sum(r["status"] == s for r in rs) for s in ("critico", "reordenar", "merma", "excedente", "saludable", "sin_demanda")}
    buy = [r for r in rs if r["suggested_qty"] > 0]
    R.kpis = [("Se agotarán", units(n["critico"]), "antes de la próxima entrega"), ("Por reordenar", units(n["reordenar"]), "bajo el punto de reorden"),
              ("Compra sugerida", money(total(buy, "purchase_cost")), f"{len(buy)} pedidos por producto y sucursal"),
              ("Venta en riesgo", money(total(rs, "revenue_at_risk")), "si no se resurte a tiempo"),
              ("Valor del inventario", money(total(rs, "stock_value")), "a costo")]
    R.findings = [("pronostico", f"{r['product']} en {r['branch']} {'ya se agotó' if r['on_hand'] <= 0 else 'se agotaría en ' + show('dec', r['coverage_days']) + ' días'}; pedir {units(r['suggested_qty'])} unidades.")
                  for r in rs if r["status"] == "critico"][:5]
    names = {"critico": "Se agotará", "reordenar": "Reordenar", "merma": "Riesgo de merma", "excedente": "Excedente", "saludable": "Saludable", "sin_demanda": "Sin demanda"}
    per: dict = {}
    for r in buy:
        per[r["branch"]] = per.get(r["branch"], 0) + r["purchase_cost"]
    R.charts = [Chart("bars", "Productos por estado, en todas las sucursales", [(names[k], v) for k, v in n.items() if v], fmt="int"),
                Chart("bars", "Costo de la compra sugerida por sucursal", sorted(per.items(), key=lambda x: -x[1]))]
    ident = [Col("branch", "Sucursal"), Col("sku", "SKU"), Col("product", "Producto")]
    R.sections = [Section("Compra sugerida", [*ident, Col("on_hand", "Existencia", "int"), Col("on_order", "En camino", "int"), Col("suggested_qty", "Pedir", "int", "sum"),
                                              Col("purchase_cost", "Costo", "money", "sum"), Col("revenue_at_risk", "Venta en riesgo", "money", "sum"), Col("status", "Estado", "tag")], buy,
                          "Primero lo que pone más venta en riesgo."),
                  Section("Existencias", [*ident, Col("on_hand", "Existencia", "int"), Col("coverage_days", "Cobertura (días)", "dec"), Col("reorder_point", "Punto de reorden", "int"),
                                          Col("safety_stock", "Reserva de seguridad", "int"), Col("stock_value", "Valor a costo", "money", "sum"), Col("status", "Estado", "tag")],
                          sorted(rs, key=lambda r: (r["branch"], r["product"])))]
    R.notes.append(f"Nivel de servicio de {100 * inv['assumptions']['service_level']:.0f}%. " + inv["assumptions"]["note"])


def r_rentabilidad(db, f, R, perms):
    p = an.profitability(db, f, "product", 30)
    rs, t = p["rows"], p["total"]
    if not rs:
        return
    R.kpis = [("Ventas netas", money(t["net_sales"]), ""), ("Costo de ventas", money(t["cogs"]), f"{show('pct', t['cost_pct'])} de la venta"),
              ("Margen bruto", money(t["gross_margin"]), f"{show('pct', t['gross_margin_pct'])} de la venta"),
              ("Costo de merma", money(t["waste_cost"]), "no incluido en el margen"),
              ("Margen próximos 30 días", money(t["projected_margin"]), f"{show('pct', t['projected_margin_pct'])} del ingreso previsto")]
    ok = [r for r in rs if r["gross_margin_pct"] is not None]
    if ok:
        a, b = max(ok, key=lambda r: r["gross_margin"]), min(ok, key=lambda r: r["gross_margin_pct"])
        R.findings = [("observado", f"{a['name']} es el que más margen deja: {money(a['gross_margin'])}."),
                      ("observado", f"Margen más bajo: {b['name']}, {b['gross_margin_pct']:.1f}% de su venta.")]
        d = max((r for r in ok if r["cost_deviation_pts"] is not None), key=lambda r: r["cost_deviation_pts"], default=None)
        if d and d["cost_deviation_pts"] > 0:
            R.findings.append(("observado", f"{d['name']} cuesta {d['cost_deviation_pts']:.1f} puntos más que el objetivo de su categoría."))
    cat = an.profitability(db, f, "category", 30)["rows"]
    R.charts = [top_bars("Los 10 que más margen dejan", ok, "name", "gross_margin"),
                Chart("bars", "Margen por categoría, % de la venta", [(r["name"], r["gross_margin_pct"]) for r in sorted(cat, key=lambda r: -(r["gross_margin_pct"] or 0)) if r["gross_margin_pct"]], fmt="pct")]
    R.sections = [margin_section(rs)]
    R.notes.append("El margen bruto no es utilidad neta: no incluye renta, nómina, gastos ni impuestos.")


def r_ejecutivo(db, f, R, perms):
    costs, stock = "profitability.view" in perms, "inventory.view" in perms
    d, c, t = an.dashboard(db, f, costs, stock), an.sales_compare(db, f, "year"), an.targets(db, replace(f, product_ids=[], category_ids=[]))
    x = t["total"]
    R.kpis = [("Ventas del periodo", money(c["current"]["net_sales"]), versus(c)),
              ("Ticket promedio", show("money2", c["current"]["avg_ticket"]), versus(c, "avg_ticket"))]
    if x:
        R.kpis.append(("Cierre proyectado del mes", money(x["projected_close"]), f"{show('pct', x['projected_attainment_pct'])} de la meta"))
    if d["forecast"]:
        R.kpis.append(("Próximos 30 días", money(d["next30"]), "pronóstico"))
    prod = an.breakdown(db, f, "product")
    if costs:
        p = an.profitability(db, f, "product", 30)
        R.kpis.append(("Margen bruto", money(p["total"]["gross_margin"]), f"{show('pct', p['total']['gross_margin_pct'])} de la venta"))
        extra = {r["id"]: r for r in p["rows"]}
        prod = [{**r, **{k: extra.get(r["id"], {}).get(k) for k in ("gross_margin", "gross_margin_pct")}} for r in prod]
        R.notes.append("El margen bruto no es utilidad neta: no incluye renta, nómina, gastos ni impuestos.")
    R.findings = [("observado" if s["type"] == "hecho" else "pronostico", s["text"]) for s in d["summary"]]
    R.charts = [outlook(db, f, d["forecast"]) if d["forecast"] else trend(db, f)]
    if t["rows"]:
        R.charts.append(Chart("goals", "Metas del mes por sucursal", t["rows"]))
        R.sections.append(goals_section(t))
    R.sections.append(sales_section(db, f, "branch", "Ventas por sucursal"))
    R.charts.append(top_bars("Los 10 productos de mayor venta", prod, "name", "net_sales"))
    cols = [Col("name", "Producto"), *SALES]
    if costs:
        cols += [Col("gross_margin", "Margen bruto", "money", "sum"), Col("gross_margin_pct", "Margen", "pct", ("gross_margin", "net_sales"))]
    R.sections.append(Section("Productos", cols, prod, top=10))
    if d["alerts"]:
        R.sections.append(Section("Qué atender primero", [Col("priority", "Prioridad", "tag"), Col("reason", "Motivo", "long"), Col("impact_amount", "Impacto estimado", "money")], d["alerts"]))


PAST = ("ventas", "productos", "rentabilidad", "ejecutivo")      # los demás miran hacia adelante y no usan el periodo


def compose(db: Session, f: an.Filters, kind: str, perms: set[str], company: str, synthetic: bool) -> Report:
    today = an.as_of(db)
    R = Report(KINDS[kind], company, f"Periodo del {dmy(f.date_from)} al {dmy(f.date_to)}" if kind in PAST else "Próximos 30 días", synthetic)
    if kind == "inventario":
        R.scope = "Existencias actuales"
    globals()[f"r_{kind}"](db, f, R, perms)
    R.scope += f". Datos al {dmy(today)}."
    picked = [t for ids, t in ((f.branch_ids, "sucursal"), (f.category_ids, "categoría"), (f.product_ids, "producto")) if ids]
    if picked:
        R.scope += f" Filtrado por {', '.join(picked)}."
    if kind in ("ventas", "productos", "ejecutivo"):
        R.notes.append("El año anterior se compara con las mismas fechas recorridas 364 días, para que coincidan los días de la semana.")
    if kind not in ("ventas", "productos"):
        R.notes.append("Los pronósticos son estimaciones de un modelo estadístico, no resultados garantizados.")
    if synthetic:
        R.notes.append("Datos sintéticos: la empresa y sus cifras son ficticias.")
    return R


def to_csv(R: Report) -> bytes:
    b = io.StringIO()
    w = csv.writer(b)
    for i, s in enumerate(R.sections):
        if len(R.sections) > 1:
            w.writerows([[]] * bool(i) + [[s.title]])
        w.writerow([c.label for c in s.cols])
        w.writerows([[safe(label(r[c.key]) if c.fmt == "tag" and r.get(c.key) else r.get(c.key)) for c in s.cols] for r in s.rows])
    return b.getvalue().encode("utf-8-sig")


def build(db: Session, f: an.Filters, kind: str, fmt: str, perms: set[str], company: str, synthetic: bool) -> tuple[bytes, str]:
    from .reports_pdf import to_pdf
    from .reports_xlsx import to_xlsx
    R = compose(db, f, kind, perms, company, synthetic)
    return {"csv": lambda: (to_csv(R), "text/csv"), "pdf": lambda: (to_pdf(R), "application/pdf"),
            "xlsx": lambda: (to_xlsx(R), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}[fmt]()
