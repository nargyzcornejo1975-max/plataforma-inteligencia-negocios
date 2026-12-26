"""Alertas por reglas sobre cifras calculadas. Cada una tiene llave de deduplicación; las que dejan de cumplirse se cierran."""
import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from .analytics import Filters, as_of, demand, inventory, rows, targets


def refresh_alerts(db: Session, company_id: int, monitoring: dict | None = None) -> int:
    today = as_of(db)
    if today is None:
        return 0
    f, out = Filters(), []

    def add(key, kind, prio, reason, rec, branch=None, product=None, impact=None):
        out.append(dict(c=company_id, k=key, kind=kind, p=prio, b=branch, pr=product, d=today, r=reason, i=impact, rec=rec))

    g = targets(db, f)
    for r in g["rows"]:
        if r["probability"] is not None and r["probability"] < 0.35 and r["gap"] is not None and r["gap"] < 0:
            req = r["required_daily"]
            add(f"goal:{r['branch_id']}:{g['month']}", "meta", "critical" if r["probability"] < 0.1 else "high",
                f"{r['branch']}: cierre proyectado de {r['projected_attainment_pct']:.1f}% de la meta; probabilidad estimada de alcanzarla {100 * r['probability']:.0f}%.",
                (f"Se requieren ${req:,.0f} diarios frente a ${r['forecast_daily']:,.0f} pronosticados. " if req and r["forecast_daily"] else "") +
                "Revise promociones, surtido y horarios de mayor tráfico.", r["branch_id"], impact=round(-r["gap"], 2))
    inv = inventory(db, f)
    for r in inv["rows"]:
        k = f"{r['branch_id']}:{r['product_id']}"
        if r["status"] == "critico" and r["shortfall_units"] >= 1:
            pedido = f" y {r['on_order']:.0f} en pedido" if r["on_order"] else ""
            add(f"stock:{k}", "agotamiento", "high" if r["shortfall_units"] >= 0.5 * r["demand_lead"] else "medium",
                f"{r['product']} en {r['branch']}: {r['on_hand']:.0f} en existencia{pedido} frente a {r['demand_lead']:.0f} unidades de demanda prevista antes de la próxima entrega ({r['lead_time_days']} d).",
                f"Pedir {r['suggested_qty']:.0f} unidades (nivel de servicio {100 * inv['assumptions']['service_level']:.0f}%).", r["branch_id"], r["product_id"], round(r["revenue_at_risk"], 2))
        elif r["status"] == "merma" and r["waste_risk_units"] >= 3:
            add(f"waste:{k}", "merma", "medium", f"{r['product']} en {r['branch']}: {r['waste_risk_units']:.0f} unidades superan la demanda prevista en su vida útil ({r['shelf_life_days']} d).",
                "Reducir el próximo pedido o trasladar existencias a otra sucursal.", r["branch_id"], r["product_id"], round(r["waste_risk_units"] * (r["cost"] or 0), 2))
    for r in demand(db, f, 30)["rows"]:
        if r["pattern"] == "decreciente" and r["growth_year_pct"] < -20 and r["last28"] >= 1:
            add(f"decline:{r['id']}", "tendencia", "medium", f"{r['name']}: la demanda de los últimos 28 días está {abs(r['growth_year_pct']):.0f}% por debajo del mismo periodo del año anterior.",
                "Evaluar precio, exhibición o permanencia en catálogo.", product=r["id"])
    for r in rows(db, """WITH d AS (SELECT branch_id, sale_date, sum(net_sales)::float8 y FROM daily_sales WHERE sale_date > :t - 35 GROUP BY 1,2)
          SELECT d.branch_id, b.name, avg(y) FILTER (WHERE sale_date > :t - 7) AS w, avg(y) FILTER (WHERE sale_date <= :t - 7) AS m
          FROM d JOIN branches b ON b.id=d.branch_id GROUP BY 1,2""", t=today):
        if r["w"] and r["m"] and r["w"] < 0.8 * r["m"]:
            add(f"drop:{r['branch_id']}:{today.isocalendar().year}-{today.isocalendar().week}", "anomalia", "high", f"{r['name']}: venta media de los últimos 7 días {100 * (1 - r['w'] / r['m']):.0f}% menor que la de las 4 semanas previas.",
                "Verificar incidencias operativas, agotados y captura de datos.", r["branch_id"], impact=round(7 * (r["m"] - r["w"]), 2))
    if monitoring and monitoring.get("degraded"):
        add("model:branch_sales", "modelo", "high", f"El error real del pronóstico (WAPE {monitoring['live_wape']:.1f}%) supera en más de 30% al del backtest ({monitoring['backtest_wape']:.1f}%).",
            "Revisar cambios en los datos y reentrenar.")
    for a in out:       # una alerta descartada por una persona no se reabre
        db.execute(text("""INSERT INTO alerts (company_id,dedupe_key,kind,priority,branch_id,product_id,alert_date,reason,impact_amount,recommendation)
            VALUES (:c,:k,:kind,:p,:b,:pr,:d,:r,:i,:rec) ON CONFLICT (company_id,dedupe_key) DO UPDATE SET priority=excluded.priority, alert_date=excluded.alert_date,
              reason=excluded.reason, impact_amount=excluded.impact_amount, recommendation=excluded.recommendation, updated_at=now(),
              status=CASE WHEN alerts.status='resolved' THEN 'open' ELSE alerts.status END"""), a)
    db.execute(text("UPDATE alerts SET status='resolved', updated_at=now() WHERE status IN ('open','in_progress') AND NOT dedupe_key = ANY(:k)"), dict(k=[a["k"] for a in out]))
    for r in inv["rows"]:
        if r["suggested_qty"] > 0:
            db.execute(text("""INSERT INTO recommendations (company_id,branch_id,product_id,as_of,kind,quantity,assumptions) VALUES (:c,:b,:p,:d,'compra',:q,CAST(:a AS jsonb))
                ON CONFLICT (company_id,branch_id,product_id,as_of,kind) DO UPDATE SET quantity=excluded.quantity, assumptions=excluded.assumptions"""),
                       dict(c=company_id, b=r["branch_id"], p=r["product_id"], d=today, q=r["suggested_qty"], a=json.dumps(inv["assumptions"])))
    return len(out)
