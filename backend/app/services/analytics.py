"""Indicadores comerciales. Una sola definición por indicador, usada por la API, los reportes y las alertas.

Ventas = ventas netas (brutas - descuentos - devoluciones), sin impuestos.
Todas las consultas pasan por la sesión con RLS y además filtran por las sucursales autorizadas del usuario.
"""
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from statistics import NormalDist

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    branch_ids: list[int] | None = None      # None = todas las de la empresa
    product_ids: list[int] = field(default_factory=list)
    category_ids: list[int] = field(default_factory=list)

    @property
    def by_product(self) -> bool:
        return bool(self.product_ids or self.category_ids)

    def where(self, a: str = "s", dates: str | None = "sale_date", category: str | None = "category_id") -> tuple[str, dict]:
        """Solo interpola nombres de columna fijos del código; los valores van siempre como parámetros."""
        c, p = ["true"], {}
        if dates and self.date_from:
            c.append(f"{a}.{dates} >= :d0")
            p["d0"] = self.date_from
        if dates and self.date_to:
            c.append(f"{a}.{dates} <= :d1")
            p["d1"] = self.date_to
        if self.branch_ids is not None:
            c.append(f"{a}.branch_id = ANY(:br)")
            p["br"] = self.branch_ids
        if self.product_ids:
            c.append(f"{a}.product_id = ANY(:pr)")
            p["pr"] = self.product_ids
        if self.category_ids:
            c.append(f"{a}.{category} = ANY(:ca)" if category else
                     f"{a}.product_id IN (SELECT id FROM products WHERE category_id = ANY(:ca))")
            p["ca"] = self.category_ids
        return " AND ".join(c), p


def rows(db: Session, sql: str, **p) -> list[dict]:
    return [dict(r._mapping) for r in db.execute(text(sql), p)]


def one(db: Session, sql: str, **p) -> dict:
    return rows(db, sql, **p)[0]


def pct(a, b):
    """Variación porcentual; None cuando no hay base de comparación."""
    return round(100 * (a / b - 1), 2) if a is not None and b else None


def as_of(db: Session) -> date | None:
    """Último día con ventas: la plataforma se sitúa en la fecha de los datos, no en el reloj del servidor."""
    return db.execute(text("SELECT max(sale_date) FROM daily_sales")).scalar()


# ---------------------------------------------------------------- ventas
SUM = """coalesce(sum(s.net_sales),0)::float8 AS net_sales, coalesce(sum(s.gross_sales),0)::float8 AS gross_sales,
 coalesce(sum(s.discount_amount),0)::float8 AS discounts, coalesce(sum(s.returns_amount),0)::float8 AS returns,
 coalesce(sum(s.units_sold - s.units_returned),0)::float8 AS units"""


def sales_summary(db: Session, f: Filters) -> dict:
    w, p = f.where()
    cur = one(db, f"SELECT {SUM} FROM v_sales s WHERE {w}", **p)
    # Los tickets se cuentan distintos: un ticket con dos productos filtrados cuenta una vez.
    if f.by_product:
        tw, tp = replace(f, date_from=None, date_to=None).where("x", None, None)
        tw, extra = tw.replace("x.branch_id", "t.branch_id"), " JOIN transaction_items x ON x.company_id=t.company_id AND x.transaction_id=t.id"
        amount = "sum(x.net_amount)"
    else:
        tw, tp = replace(f, date_from=None, date_to=None).where("t", None)
        extra, amount = "", "sum(t.net_amount)"
    tk = one(db, f"""SELECT count(DISTINCT t.id) AS n, coalesce({amount},0)::float8 AS amt FROM transactions t{extra}
        WHERE t.kind='sale' AND t.sold_at >= CAST(:a AS timestamp) AND t.sold_at < CAST(:b AS timestamp) AND {tw}""", a=f.date_from, b=f.date_to + timedelta(days=1), **tp)
    return {**cur, "transactions": tk["n"], "avg_ticket": tk["amt"] / tk["n"] if tk["n"] else None}


def previous(f: Filters, mode: str) -> Filters:
    n = (f.date_to - f.date_from).days + 1
    shift = 364 if mode == "year" else n      # 364 días conserva el día de la semana
    return replace(f, date_from=f.date_from - timedelta(days=shift), date_to=f.date_to - timedelta(days=shift))


def sales_compare(db: Session, f: Filters, mode: str) -> dict:
    prev, first = previous(f, mode), db.execute(text("SELECT min(sale_date) FROM daily_sales")).scalar()
    cur = sales_summary(db, f)
    old = sales_summary(db, prev) if first and prev.date_from >= first else None     # sin periodo completo no se compara
    return {"current": cur, "previous": old, "previous_from": prev.date_from, "previous_to": prev.date_to,
            "change_pct": {k: pct(cur[k], old[k]) if old else None for k in cur}}


def sales_series(db: Session, f: Filters, grain: str) -> list[dict]:
    w, p = f.where()
    g = {"day": "s.sale_date", "week": "date_trunc('week', s.sale_date)::date", "month": "date_trunc('month', s.sale_date)::date"}[grain]
    return rows(db, f"SELECT {g} AS period, {SUM} FROM v_sales s WHERE {w} GROUP BY 1 ORDER BY 1", **p)


def breakdown(db: Session, f: Filters, by: str) -> list[dict]:
    w, p = f.where()
    if by == "hour":
        tw, tp = replace(f, date_from=None, date_to=None).where("x", None, None)
        tw = tw.replace("x.branch_id", "t.branch_id")
        return rows(db, f"""SELECT extract(hour FROM t.sold_at)::int AS id, lpad(extract(hour FROM t.sold_at)::text,2,'0')||'\\:00' AS name,
            sum(x.net_amount)::float8 AS net_sales, sum(x.quantity)::float8 AS units, count(DISTINCT t.id) AS transactions
            FROM transactions t JOIN transaction_items x ON x.company_id=t.company_id AND x.transaction_id=t.id
            WHERE t.kind='sale' AND t.sold_at >= CAST(:a AS timestamp) AND t.sold_at < CAST(:b AS timestamp) AND {tw} GROUP BY 1,2 ORDER BY 1""",
                    a=f.date_from, b=f.date_to + timedelta(days=1), **tp)
    col = {"branch": "s.branch_id AS id, s.branch AS name", "category": "s.category_id AS id, s.category AS name",
           "product": "s.product_id AS id, s.product AS name", "region": "s.region_id AS id, r.name AS name",
           "weekday": "extract(isodow FROM s.sale_date)::int AS id, NULL AS name"}[by]
    join = "JOIN regions r ON r.company_id=s.company_id AND r.id=s.region_id" if by == "region" else ""
    out = rows(db, f"SELECT {col}, {SUM} FROM v_sales s {join} WHERE {w} GROUP BY 1,2 ORDER BY net_sales DESC", **p)
    if by == "weekday":
        for r in out:
            r["name"] = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"][r["id"] - 1]
        out.sort(key=lambda r: r["id"])
        return out
    pw, pp = previous(f, "year").where()
    old = {r["id"]: r["net_sales"] for r in rows(db, f"SELECT {col}, {SUM} FROM v_sales s {join} WHERE {pw} GROUP BY 1,2", **pp)}
    total = sum(r["net_sales"] for r in out)
    for r in out:
        r["share_pct"] = 100 * r["net_sales"] / total if total else None
        r["growth_year_pct"] = pct(r["net_sales"], old.get(r["id"]))
    return out


def heatmap(db: Session, f: Filters) -> list[dict]:
    """Venta promedio por hora y día de la semana (promedio por día operado, no suma)."""
    tw, tp = replace(f, date_from=None, date_to=None).where("x", None, None)
    tw = tw.replace("x.branch_id", "t.branch_id")
    return rows(db, f"""WITH h AS (SELECT t.sold_at::date d, extract(hour FROM t.sold_at)::int hr, sum(x.net_amount) amt FROM transactions t
          JOIN transaction_items x ON x.company_id=t.company_id AND x.transaction_id=t.id
          WHERE t.kind='sale' AND t.sold_at >= CAST(:a AS timestamp) AND t.sold_at < CAST(:b AS timestamp) AND {tw} GROUP BY 1,2),
        n AS (SELECT extract(isodow FROM d)::int wd, count(DISTINCT d) n FROM h GROUP BY 1)
        SELECT extract(isodow FROM h.d)::int AS weekday, h.hr AS hour, (sum(h.amt)/max(n.n))::float8 AS net_sales
        FROM h JOIN n ON n.wd = extract(isodow FROM h.d)::int GROUP BY 1,2 ORDER BY 1,2""",
                a=f.date_from, b=f.date_to + timedelta(days=1), **tp)


# ---------------------------------------------------------------- pronósticos
def current_run(db: Session, task: str) -> dict | None:
    r = rows(db, """SELECT r.id, r.origin_date, r.created_at, m.algorithm, m.version, m.summary FROM forecast_runs r
        JOIN model_versions m ON m.company_id=r.company_id AND m.id=r.model_version_id
        WHERE r.task=:t AND r.is_current AND r.kind='official' ORDER BY r.id DESC LIMIT 1""", t=task)
    return r[0] if r else None


def sales_forecast(db: Session, f: Filters, horizon: int) -> dict:
    """Con filtro de producto o categoría se usa el ingreso conciliado del modelo de demanda, sin intervalo."""
    run = current_run(db, "product_demand" if f.by_product else "branch_sales")
    if not run:
        return {"run": None, "rows": [], "totals": None}
    if f.by_product:
        w, p = f.where("d", None, None)
        data = rows(db, f"""SELECT d.target_date AS date, d.horizon, d.branch_id, b.name AS branch, sum(d.revenue)::float8 AS predicted,
            NULL::float8 AS lower, NULL::float8 AS upper FROM demand_forecasts d JOIN branches b ON b.company_id=d.company_id AND b.id=d.branch_id
            WHERE d.run_id=:r AND d.horizon<=:h AND {w} GROUP BY 1,2,3,4 ORDER BY 1,3""", r=run["id"], h=horizon, **p)
    else:
        w, p = f.where("d", None)
        data = rows(db, f"""SELECT d.target_date AS date, d.horizon, d.branch_id, b.name AS branch, d.predicted::float8, d.lower::float8,
            d.upper::float8 FROM forecasts d JOIN branches b ON b.company_id=d.company_id AND b.id=d.branch_id
            WHERE d.run_id=:r AND d.horizon<=:h AND {w} ORDER BY 1,3""", r=run["id"], h=horizon, **p)
    by = {}
    for r in data:
        by.setdefault((r["branch_id"], r["branch"]), 0)
        by[r["branch_id"], r["branch"]] += r["predicted"]
    return {"run": run, "rows": data, "totals": {"predicted": sum(by.values()),
            "by_branch": [{"branch_id": k[0], "branch": k[1], "predicted": v} for k, v in by.items()]}}


def forecast_accuracy(db: Session, f: Filters, lead: int) -> dict:
    """Backtest: qué se habría pronosticado con `lead` días o más de anticipación frente a lo ocurrido.
    El modelo pronostica por sucursal, así que los filtros de producto y categoría no se aplican."""
    w, p = replace(f, product_ids=[], category_ids=[]).where("d", None)
    data = rows(db, f"""WITH r AS (SELECT r.id FROM forecast_runs r JOIN model_versions m ON m.company_id=r.company_id AND m.id=r.model_version_id
            WHERE r.kind='backtest' AND r.task='branch_sales' AND m.status='active' ORDER BY r.id DESC LIMIT 1),
        c AS (SELECT DISTINCT ON (d.branch_id, d.target_date) d.* FROM forecasts d, r WHERE d.run_id=r.id AND d.horizon>=:l AND {w}
              ORDER BY d.branch_id, d.target_date, d.horizon)
        SELECT c.target_date AS date, c.branch_id, c.horizon, c.predicted::float8, c.lower::float8, c.upper::float8, sum(s.net_sales)::float8 AS actual
        FROM c JOIN daily_sales s ON s.company_id=c.company_id AND s.branch_id=c.branch_id AND s.sale_date=c.target_date
        GROUP BY 1,2,3,4,5,6 ORDER BY 1,2""", l=lead, **p)
    tot = sum(r["actual"] for r in data)
    err = sum(abs(r["actual"] - r["predicted"]) for r in data)
    return {"rows": data, "wape": 100 * err / tot if tot else None, "bias": 100 * sum(r["predicted"] - r["actual"] for r in data) / tot if tot else None,
            "coverage": 100 * sum(r["lower"] <= r["actual"] <= r["upper"] for r in data) / len(data) if data else None}


def demand(db: Session, f: Filters, horizon: int) -> dict:
    run, today = current_run(db, "product_demand"), as_of(db)
    if not run:
        return {"run": None, "rows": []}
    w, p = f.where("d", None, None)
    sw, sp = replace(f, date_from=None, date_to=None).where("s", None, None)
    data = rows(db, f"""
      WITH fc AS (SELECT d.product_id, sum(d.predicted)::float8 units, sum(d.revenue)::float8 revenue,
                    sum(d.predicted) FILTER (WHERE d.horizon<=28)::float8/28 AS next28
                  FROM demand_forecasts d WHERE d.run_id=:r AND d.horizon<=greatest(:h,28) AND {w} GROUP BY 1),
        fh AS (SELECT d.product_id, sum(d.predicted)::float8 units, sum(d.revenue)::float8 revenue FROM demand_forecasts d
               WHERE d.run_id=:r AND d.horizon<=:h AND {w} GROUP BY 1),
        hs AS (SELECT s.product_id, sum(s.units_sold) FILTER (WHERE s.sale_date>:t-28)::float8/28 AS last28,
                 sum(s.units_sold) FILTER (WHERE s.sale_date>:t-392 AND s.sale_date<=:t-364)::float8/28 AS year_ago,
                 (count(*) FILTER (WHERE s.units_sold=0 AND NOT s.is_stockout AND s.sale_date>:t-91))::float8
                   / nullif(count(*) FILTER (WHERE s.sale_date>:t-91),0) AS zero_share,
                 count(*) FILTER (WHERE s.is_stockout AND s.sale_date>:t-28) AS stockout_days
               FROM daily_sales s WHERE s.sale_date>:t-392 AND {sw} GROUP BY 1),
        lost AS (SELECT s.product_id, sum(greatest(b.avg_units - s.units_sold,0))::float8 AS lost_units FROM daily_sales s
               JOIN (SELECT branch_id, product_id, extract(isodow FROM sale_date) wd, avg(units_sold) avg_units FROM daily_sales
                     WHERE sale_date>:t-91 AND NOT is_stockout GROUP BY 1,2,3) b
                 ON b.branch_id=s.branch_id AND b.product_id=s.product_id AND b.wd=extract(isodow FROM s.sale_date)
               WHERE s.is_stockout AND s.sale_date>:t-28 AND {sw} GROUP BY 1)
      SELECT p.id, p.sku, p.name, c.name AS category, p.is_seasonal, fh.units, fh.revenue, fc.next28, hs.last28, hs.year_ago, hs.zero_share,
             hs.stockout_days, coalesce(lost.lost_units,0) AS lost_units
      FROM fh JOIN fc USING (product_id) JOIN products p ON p.id=fh.product_id JOIN categories c ON c.company_id=p.company_id AND c.id=p.category_id
      LEFT JOIN hs ON hs.product_id=p.id LEFT JOIN lost ON lost.product_id=p.id ORDER BY fh.units DESC""", r=run["id"], h=horizon, t=today, **{**p, **sp})
    total, acc = sum(r["units"] for r in data), 0.0
    for r in data:
        acc += r["units"]
        r["abc"] = "A" if acc - r["units"] < 0.7 * total else "B" if acc - r["units"] < 0.9 * total else "C"
        r["trend_pct"] = pct(r["next28"], r["last28"])
        r["growth_year_pct"] = pct(r["last28"], r["year_ago"])
        t = r["growth_year_pct"]
        r["pattern"] = ("temporada" if r["is_seasonal"] else "intermitente" if (r["zero_share"] or 0) > 0.4 else
                        "creciente" if t is not None and t > 8 else "decreciente" if t is not None and t < -8 else "estable")
    return {"run": run, "rows": data}


def demand_detail(db: Session, f: Filters, product_id: int, horizon: int) -> dict:
    run, today = current_run(db, "product_demand"), as_of(db)
    f = replace(f, product_ids=[product_id], category_ids=[], date_from=None, date_to=None)
    w, p = f.where("s", None)
    hist = rows(db, f"""SELECT s.sale_date AS date, sum(s.units_sold)::float8 AS actual, bool_or(s.is_stockout) AS stockout FROM daily_sales s
        WHERE s.sale_date>:t-:n AND {w} GROUP BY 1 ORDER BY 1""", t=today, n=max(56, horizon), **p)
    fw, fp = f.where("d", None)
    # Los límites de cada sucursal no se suman (serían demasiado anchos): el intervalo solo se muestra con una sucursal.
    single = f.branch_ids is not None and len(f.branch_ids) == 1
    fc = rows(db, f"""SELECT d.target_date AS date, sum(d.predicted)::float8 AS predicted, CASE WHEN :one THEN sum(d.lower)::float8 END AS lower,
        CASE WHEN :one THEN sum(d.upper)::float8 END AS upper FROM demand_forecasts d WHERE d.run_id=:r AND d.horizon<=:h AND {fw} GROUP BY 1 ORDER BY 1""",
              r=run["id"], h=horizon, one=single, **fp) if run else []
    return {"history": hist, "forecast": fc}


# ---------------------------------------------------------------- metas
def required_daily(target: float | None, actual: float, days_left: int) -> float | None:
    """Monto pendiente / días operativos restantes. None si no hay meta o no quedan días; 0 si ya se cumplió."""
    if not target:
        return None
    if actual >= target:
        return 0.0
    return (target - actual) / days_left if days_left > 0 else None


def risk_level(prob: float | None) -> str:
    return "sin_datos" if prob is None else "alto" if prob < 0.35 else "medio" if prob < 0.65 else "bajo"


def targets(db: Session, f: Filters, month: date | None = None) -> dict:
    run, today = current_run(db, "branch_sales"), as_of(db)
    if not run:
        return {"run": None, "month": None, "rows": [], "total": None, "daily": []}
    months = [r["month"] for r in rows(db, "SELECT DISTINCT month FROM target_projections WHERE run_id=:r ORDER BY 1", r=run["id"])]
    m = month if month in months else months[0]
    end = (m.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    data = rows(db, """SELECT t.branch_id, b.name AS branch, t.actual_to_date::float8 AS actual, t.forecast_remaining::float8 AS forecast_remaining,
        t.close_lower::float8, t.close_upper::float8, t.target::float8, t.probability, t.samples FROM target_projections t
        LEFT JOIN branches b ON b.company_id=t.company_id AND b.id=t.branch_id WHERE t.run_id=:r AND t.month=:m ORDER BY b.id NULLS LAST""", r=run["id"], m=m)
    start = max(m, today + timedelta(days=1))
    cal = (end - start).days + 1 if end >= start else 0
    closed = {r["branch_id"]: r["n"] for r in rows(db, """SELECT branch_id, count(DISTINCT event_date) n FROM calendar_events WHERE kind='closure'
        AND branch_id IS NOT NULL AND event_date BETWEEN :a AND :b GROUP BY 1""", a=start, b=end)}

    def enrich(r, days):
        r["projected_close"] = r["actual"] + r["forecast_remaining"]
        t = r["target"]
        r["attainment_pct"] = 100 * r["actual"] / t if t else None
        r["projected_attainment_pct"] = 100 * r["projected_close"] / t if t else None
        r["gap"] = r["projected_close"] - t if t else None
        r["days_left"], r["required_daily"] = days, required_daily(t, r["actual"], days)
        r["forecast_daily"] = r["forecast_remaining"] / days if days else None
        r["risk"] = risk_level(r["probability"])
        return r

    keep = [enrich(r, cal - closed.get(r["branch_id"], 0)) for r in data if r["branch_id"] is not None
            and (f.branch_ids is None or r["branch_id"] in f.branch_ids)]
    if f.branch_ids is None:
        total = enrich(next(r for r in data if r["branch_id"] is None), cal)
    else:       # la probabilidad conjunta solo existe para la empresa completa: no se inventa para subconjuntos
        s = lambda k: sum(r[k] or 0 for r in keep)
        total = enrich({"branch_id": None, "branch": None, "actual": s("actual"), "forecast_remaining": s("forecast_remaining"),
                        "close_lower": None, "close_upper": None, "target": s("target") or None, "probability": keep[0]["probability"] if len(keep) == 1 else None,
                        "samples": keep[0]["samples"] if keep else 0}, cal)
    fb = replace(f, date_from=m, date_to=min(end, today), product_ids=[], category_ids=[])
    w, p = fb.where()
    daily = [dict(r, kind="real") for r in rows(db, f"SELECT s.sale_date AS date, sum(s.net_sales)::float8 AS value FROM daily_sales s WHERE {w} GROUP BY 1 ORDER BY 1", **p)] if m <= today else []
    fw, fp = replace(fb, date_from=start, date_to=end).where("d", "target_date")
    daily += [dict(r, kind="forecast") for r in rows(db, f"SELECT d.target_date AS date, sum(d.predicted)::float8 AS value FROM forecasts d WHERE d.run_id=:r AND {fw} GROUP BY 1 ORDER BY 1", r=run["id"], **fp)]
    return {"run": run, "month": m, "months": months, "rows": keep, "total": total, "daily": daily}


# ---------------------------------------------------------------- inventario
def inventory(db: Session, f: Filters) -> dict:
    """Política de revisión periódica: objetivo = demanda en (entrega + revisión) + stock de seguridad."""
    run = current_run(db, "product_demand")
    cfg = db.execute(text("SELECT value FROM system_settings WHERE key='inventory'")).scalar() or {}
    level, excess = float(cfg.get("service_level", 0.95)), int(cfg.get("excess_days", 45))
    z = NormalDist().inv_cdf(level)
    assumptions = {"service_level": level, "excess_days": excess, "z": round(z, 3), "review_days_perishable": 1, "review_days_other": 7,
                   "note": "Incertidumbre tomada del intervalo del 80% del modelo; se suponen errores diarios independientes y entregas a tiempo."}
    if not run:
        return {"run": None, "rows": [], "assumptions": assumptions}
    w, p = f.where("i", None, None)
    base = rows(db, f"""SELECT i.branch_id, b.name AS branch, i.product_id, pr.sku, pr.name AS product, c.name AS category, i.on_hand::float8, i.counted_on,
          pr.shelf_life_days, coalesce(su.lead_time_days,7) AS lead_time_days,
          (SELECT pp.price FROM product_prices pp WHERE pp.product_id=i.product_id AND pp.branch_id=i.branch_id AND pp.valid_from<=i.counted_on ORDER BY pp.valid_from DESC LIMIT 1)::float8 AS price,
          (SELECT pc.cost FROM product_costs pc WHERE pc.product_id=i.product_id AND pc.valid_from<=i.counted_on ORDER BY pc.valid_from DESC LIMIT 1)::float8 AS cost
        FROM inventory i JOIN branches b ON b.company_id=i.company_id AND b.id=i.branch_id JOIN products pr ON pr.company_id=i.company_id AND pr.id=i.product_id
        JOIN categories c ON c.company_id=pr.company_id AND c.id=pr.category_id LEFT JOIN suppliers su ON su.company_id=pr.company_id AND su.id=pr.supplier_id
        WHERE {w} ORDER BY b.id, pr.sku""", **p)
    fw, fp = f.where("d", None, None)
    fc: dict = {}
    for r in db.execute(text(f"SELECT d.branch_id, d.product_id, d.predicted::float8, d.lower::float8, d.upper::float8 FROM demand_forecasts d WHERE d.run_id=:r AND {fw} ORDER BY d.horizon"), dict(r=run["id"], **fp)):
        fc.setdefault((r[0], r[1]), []).append((r[2], (r[4] - r[3]) / (2 * 1.2816)))
    po: dict = {}
    for r in db.execute(text("SELECT branch_id, product_id, quantity::float8, expected_on FROM purchase_orders WHERE status='open'")):
        po.setdefault((r[0], r[1]), []).append((r[2], r[3]))
    for r in base:
        d = fc.get((r["branch_id"], r["product_id"]), [])
        L, shelf = max(r["lead_time_days"], 1), r["shelf_life_days"]
        R = 1 if shelf else 7
        dem = lambda n: sum(x[0] for x in d[:n])
        sd = lambda n: sum(x[1] ** 2 for x in d[:n]) ** 0.5
        orders = po.get((r["branch_id"], r["product_id"]), [])
        r["on_order"] = sum(q for q, _ in orders)
        incoming = sum(q for q, e in orders if (e - r["counted_on"]).days <= L)
        r["demand_lead"], r["demand_7d"], r["demand_30d"] = dem(L), dem(7), dem(30)
        r["safety_stock"] = z * sd(L + R)
        r["reorder_point"] = dem(L) + z * sd(L)
        need = dem(L + R) + r["safety_stock"]
        if shelf:       # no comprar más de lo vendible dentro de la vida útil
            need = min(need, dem(L + shelf))
        pos = r["on_hand"] + r["on_order"]
        r["suggested_qty"] = float(max(0, -(-(need - pos) // 1))) if pos < r["reorder_point"] or shelf else 0.0
        left, days = r["on_hand"], 0.0
        for x, _ in d:
            if x > 0 and left < x:
                days += left / x
                left = 0
                break
            left, days = left - x, days + 1
        r["coverage_days"], r["coverage_capped"] = round(days, 1), left > 0
        avail, need_l = r["on_hand"] + incoming, dem(L)
        active = r["demand_30d"] >= 0.5
        r["waste_risk_units"] = max(0.0, r["on_hand"] - dem(shelf)) if shelf else 0.0
        r["shortfall_units"] = max(0.0, need_l - avail)
        r["status"] = ("sin_demanda" if not active else "critico" if avail < need_l else "reordenar" if pos < r["reorder_point"] else
                       "merma" if r["waste_risk_units"] >= 1 else "excedente" if not shelf and days > excess else "saludable")
        r["purchase_cost"] = r["suggested_qty"] * (r["cost"] or 0)
        r["revenue_at_risk"] = r["shortfall_units"] * (r["price"] or 0)
        r["stock_value"] = r["on_hand"] * (r["cost"] or 0)
    return {"run": run, "rows": base, "assumptions": assumptions}


# ---------------------------------------------------------------- rentabilidad
def profitability(db: Session, f: Filters, by: str, horizon: int) -> dict:
    """Margen bruto = ventas netas - costo de ventas. No hay gastos operativos ni impuestos: no se calcula utilidad neta."""
    w, p = f.where()
    key = {"branch": ("branch_id", "branch"), "product": ("product_id", "product"), "category": ("category_id", "category")}[by]
    hist = rows(db, f"""SELECT s.{key[0]} AS id, s.{key[1]} AS name, sum(s.net_sales)::float8 AS net_sales, sum(s.cost_of_sales)::float8 AS cogs,
          sum(s.discount_amount)::float8 AS discounts, sum(s.waste_units*co.cost)::float8 AS waste_cost,
          (sum(s.net_sales*c.target_cost_pct)/nullif(sum(s.net_sales),0))::float8 AS target_cost_pct
        FROM v_sales s JOIN categories c ON c.company_id=s.company_id AND c.id=s.category_id
        LEFT JOIN LATERAL (SELECT cost FROM product_costs pc WHERE pc.product_id=s.product_id AND pc.valid_from<=s.sale_date ORDER BY valid_from DESC LIMIT 1) co ON true
        WHERE {w} GROUP BY 1,2 ORDER BY net_sales DESC""", **p)
    run, proj = current_run(db, "product_demand"), {}
    if run:
        fw, fp = f.where("d", None, None)
        pk = {"branch": "d.branch_id", "product": "d.product_id", "category": "p.category_id"}[by]
        proj = {r["id"]: r for r in rows(db, f"""SELECT {pk} AS id, sum(d.revenue)::float8 AS revenue, sum(d.predicted*co.cost)::float8 AS cogs FROM demand_forecasts d
            JOIN products p ON p.company_id=d.company_id AND p.id=d.product_id
            LEFT JOIN LATERAL (SELECT cost FROM product_costs pc WHERE pc.product_id=d.product_id AND pc.valid_from<=:o ORDER BY valid_from DESC LIMIT 1) co ON true
            WHERE d.run_id=:r AND d.horizon<=:h AND {fw} GROUP BY 1""", r=run["id"], h=horizon, o=run["origin_date"], **fp)}
    for r in hist:
        n = r["net_sales"]
        r["gross_margin"] = n - r["cogs"] if r["cogs"] is not None else None
        r["gross_margin_pct"] = 100 * r["gross_margin"] / n if n and r["cogs"] is not None else None
        r["cost_pct"] = 100 * r["cogs"] / n if n and r["cogs"] is not None else None
        r["cost_deviation_pts"] = r["cost_pct"] - r["target_cost_pct"] if r["cost_pct"] is not None and r["target_cost_pct"] is not None else None
        q = proj.get(r["id"])
        r["projected_revenue"] = q["revenue"] if q else None
        r["projected_cogs"] = q["cogs"] if q else None
        r["projected_margin"] = q["revenue"] - q["cogs"] if q and q["cogs"] is not None else None
    s = lambda k: sum(r[k] or 0 for r in hist)
    n, t = s("net_sales"), {k: s(k) for k in ("net_sales", "cogs", "discounts", "waste_cost", "gross_margin", "projected_revenue", "projected_cogs", "projected_margin")}
    t["gross_margin_pct"] = 100 * t["gross_margin"] / n if n else None
    t["projected_margin_pct"] = 100 * t["projected_margin"] / t["projected_revenue"] if t["projected_revenue"] else None
    t["cost_pct"] = 100 * t["cogs"] / n if n else None
    t["target_cost_pct"] = sum(r["net_sales"] * (r["target_cost_pct"] or 0) for r in hist) / n if n else None
    return {"run": run, "rows": hist, "total": t}


# ---------------------------------------------------------------- escenarios
def simulate(db: Session, f: Filters, x: dict) -> dict:
    """Escenario hipotético sobre el pronóstico oficial, con supuestos explícitos; no es una estimación causal."""
    run = current_run(db, "product_demand")
    if not run:
        return {"run": None, "rows": [], "total": None}
    w, p = f.where("d", None, None)
    base = rows(db, f"""SELECT d.branch_id AS id, b.name, sum(d.revenue)::float8 AS revenue, sum(d.predicted)::float8 AS units, sum(d.predicted*co.cost)::float8 AS cogs
        FROM demand_forecasts d JOIN branches b ON b.company_id=d.company_id AND b.id=d.branch_id
        LEFT JOIN LATERAL (SELECT cost FROM product_costs pc WHERE pc.product_id=d.product_id AND pc.valid_from<=:o ORDER BY valid_from DESC LIMIT 1) co ON true
        WHERE d.run_id=:r AND d.horizon<=:h AND {w} GROUP BY 1,2 ORDER BY 1""", r=run["id"], h=x["horizon"], o=run["origin_date"], **p)
    price = (1 + x["price_pct"] / 100) * (1 - x["discount_pct"] / 100)
    vol = price ** x["elasticity"] * (1 + x["growth_pct"] / 100) * (1 + x["hours_pct"] / 100) ** x["hours_elasticity"]
    out = []
    for r in base:
        want = r["units"] * vol
        cap = r["units"] * x["supply_pct"] / 100 if x["supply_pct"] is not None else want
        sold = min(want, cap)
        k = sold / r["units"] if r["units"] else 0
        rev, cogs = r["revenue"] * k * price, (r["cogs"] or 0) * k * (1 + x["cost_pct"] / 100)
        out.append({"id": r["id"], "name": r["name"], "base_revenue": r["revenue"], "base_units": r["units"], "base_margin": r["revenue"] - (r["cogs"] or 0),
                    "demand_units": want, "units": sold, "lost_units": want - sold, "revenue": rev, "margin": rev - cogs})
    t = {k: sum(r[k] for r in out) for k in ("base_revenue", "base_units", "base_margin", "demand_units", "units", "lost_units", "revenue", "margin")}
    t["promo_budget"] = x["promo_budget"]
    t["margin_after_promo"] = t["margin"] - x["promo_budget"]
    return {"run": run, "rows": out, "total": t, "assumptions": {**x, "note": "Escenario hipotético. La elasticidad y el efecto del horario son supuestos editables, no efectos causales medidos."}}


# ---------------------------------------------------------------- tablero
def dashboard(db: Session, f: Filters, with_costs: bool, with_inventory: bool) -> dict:
    today = as_of(db)
    if today is None:
        return {"as_of": None}
    fb = replace(f, date_from=today, date_to=today)
    day = sales_compare(db, fb, "year")
    mtd = sales_compare(db, replace(f, date_from=today.replace(day=1), date_to=today), "year")
    d30 = replace(f, date_from=today - timedelta(days=89), date_to=today)
    goals = targets(db, replace(f, product_ids=[], category_ids=[]))
    fc = sales_forecast(db, f, 30)
    dem = demand(db, f, 7)["rows"]
    out = {"as_of": today, "day": day, "month": mtd, "goals": {k: goals[k] for k in ("month", "rows", "total")}, "history": sales_series(db, d30, "day"),
           "forecast": fc["rows"], "forecast_run": fc["run"], "tomorrow": sum(r["predicted"] for r in fc["rows"] if r["horizon"] == 1),
           "next7": sum(r["predicted"] for r in fc["rows"] if r["horizon"] <= 7), "next30": sum(r["predicted"] for r in fc["rows"]),
           "top_products": dem[:6], "margin": None, "inventory": None}
    w, p = replace(f, product_ids=[], category_ids=[]).where("a", None)
    out["alerts"] = rows(db, f"""SELECT a.id, a.kind, a.priority, a.reason, a.impact_amount::float8 FROM alerts a WHERE a.status IN ('open','in_progress')
        AND (a.branch_id IS NULL OR {w}) ORDER BY array_position(ARRAY['critical','high','medium','low'], a.priority::text), a.impact_amount DESC NULLS LAST LIMIT 5""", **p)
    # Festivos previstos: explican las caídas del pronóstico.
    out["events"] = rows(db, """SELECT event_date AS date, name FROM calendar_events WHERE kind='holiday' AND known_in_advance AND branch_id IS NULL
        AND event_date > :t AND event_date <= :u ORDER BY event_date""", t=today, u=today + timedelta(days=30))
    out["alert_counts"] = {r["priority"]: r["n"] for r in rows(db, f"SELECT a.priority, count(*) n FROM alerts a WHERE a.status IN ('open','in_progress') AND (a.branch_id IS NULL OR {w}) GROUP BY 1", **p)}
    if with_costs:
        out["margin"] = profitability(db, replace(f, date_from=today.replace(day=1), date_to=today), "branch", 30)["total"]
    if with_inventory:
        inv = inventory(db, f)["rows"]
        out["inventory"] = {s: sum(r["status"] == s for r in inv) for s in ("critico", "reordenar", "merma", "excedente")}
    out["summary"] = narrative(out)
    return out


def narrative(d: dict) -> list[dict]:
    """Resumen ejecutivo por reglas a partir de las cifras calculadas; distingue hecho de pronóstico."""
    m, out = lambda v: f"${v:,.0f}", []
    c, g = d["month"], d["goals"]["total"]
    ch = c["change_pct"]["net_sales"]
    out.append({"type": "hecho", "text": f"Ventas acumuladas del mes: {m(c['current']['net_sales'])}" +
                (f", {'+' if ch >= 0 else ''}{ch:.1f}% frente al mismo periodo del año anterior." if ch is not None else ".")})
    if g and g["target"]:
        gap = g["gap"]
        out.append({"type": "pronostico", "text": f"Cierre proyectado de {m(g['projected_close'])}, {g['projected_attainment_pct']:.1f}% de la meta "
                    f"({'excedente' if gap >= 0 else 'déficit'} de {m(abs(gap))})."})
        bad = [r["branch"] for r in d["goals"]["rows"] if r["risk"] == "alto"]
        if bad:
            out.append({"type": "pronostico", "text": f"Con riesgo alto de no alcanzar su meta: {', '.join(bad)}."})
    if d["top_products"]:
        t = d["top_products"][0]
        out.append({"type": "pronostico", "text": f"Mayor demanda esperada en 7 días: {t['name']} ({t['units']:,.0f} unidades)."})
    if d["inventory"] and d["inventory"]["critico"]:
        out.append({"type": "pronostico", "text": f"{d['inventory']['critico']} combinaciones de producto y sucursal podrían agotarse antes de la próxima entrega."})
    return out
