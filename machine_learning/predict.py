"""Pronósticos oficiales, conciliación jerárquica y proyección de metas. Uso: python -m machine_learning.predict --company CAFE-DEMO"""
import argparse
import hashlib
from datetime import date

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text

from backend.app.config import get_settings
from backend.app.db import owner_engine

from .features import MAX_H, FeatureBuilder, load_panel
from .metrics import interval
from .train import predict


def load_active(conn, cid, task):
    m = conn.execute(text("SELECT id, version, artifact_path, artifact_sha256 FROM model_versions WHERE company_id=:c AND task=:t AND status='active'"),
                     dict(c=cid, t=task)).first()
    if m is None:
        raise LookupError(f"No hay modelo activo para {task}; entrene uno primero")
    raw = get_settings().artifacts_path / m.artifact_path
    # joblib ejecuta código al deserializar: solo se abre si coincide con el hash registrado.
    if hashlib.sha256(raw.read_bytes()).hexdigest() != m.artifact_sha256:
        raise ValueError(f"El artefacto de {task} v{m.version} no coincide con su hash registrado")
    return m, joblib.load(raw)


def forecast(p, art):
    """Matrices [90 días, serie] con (inferior, central, superior)."""
    if list(p.series.itertuples(index=False, name=None)) != list(art["series"].itertuples(index=False, name=None)):
        raise ValueError("Cambió el catálogo de sucursales o productos desde el entrenamiento; reentrene el modelo")
    N, o0 = p.y.shape[1], p.n_obs - 1
    h, s = (a.ravel() for a in np.meshgrid(np.arange(1, MAX_H + 1), np.arange(N), indexing="ij"))
    o = np.full(len(h), o0)
    f = predict(art["algorithm"], art["model"], FeatureBuilder(p), o, o + h, s)
    lo, hi = interval(f, h, art["conformal"], p.task, p.series.branch_id.to_numpy()[s])
    return tuple(x.reshape(MAX_H, N) for x in (lo, f, hi))


def month_distribution(f, paths, a, b):
    """Total simulado por origen histórico: cada muestra aplica a todas las sucursales el error real de un mismo origen,
    lo que conserva la correlación entre días y entre sucursales. a, b: índices de horizonte, ambos inclusive."""
    R = paths[:, :, a:b + 1]
    R = R[~np.isnan(R).any((1, 2))]
    return (R * f[a:b + 1].T[None]).sum(2)      # [muestra, sucursal]


def projections(conn, cid, run_id, p, f, paths):
    n, dates = p.n_obs, p.dates
    asof = dates[n - 1]
    tg = pd.read_sql(text("SELECT branch_id, month, amount::float8 AS amount FROM sales_targets WHERE company_id=:c"), conn, params=dict(c=cid))
    tg = {(r.branch_id, pd.Timestamp(r.month)): r.amount for r in tg.itertuples()}
    rows, bids = [], list(p.series.branch_id)
    first = (asof + pd.Timedelta(days=1)).normalize().replace(day=1)
    for k in range(3):
        m0 = first + pd.DateOffset(months=k)
        m1 = m0 + pd.offsets.MonthEnd(0)
        a, b = max(0, (m0 - asof).days - 1), (m1 - asof).days - 1
        if b >= MAX_H:
            break
        done = (dates[:n] >= m0) & (dates[:n] <= m1)
        act = np.nansum(p.y[done], 0)
        sims = act + month_distribution(f, paths, a, b)
        rem = f[a:b + 1].sum(0)
        groups = [(i, act[j], rem[j], sims[:, j], tg.get((i, m0))) for j, i in enumerate(bids)]
        t_all = [g[4] for g in groups]
        groups.append((None, act.sum(), rem.sum(), sims.sum(1), sum(t_all) if all(t is not None for t in t_all) else None))
        for bid, ac, re, sim, target in groups:
            ns = len(sim)
            prob = float(((sim >= target).sum() + 0.5) / (ns + 1)) if target and ns >= 20 else None
            lo, hi = np.quantile(sim, [0.1, 0.9]) if ns >= 20 else (ac + re, ac + re)
            rows.append(dict(c=cid, r=run_id, b=bid, m=m0.date(), a=round(ac, 2), f=round(re, 2), l=round(min(lo, ac + re), 2),
                             u=round(max(hi, ac + re), 2), t=target, p=prob, n=ns))
    conn.execute(text("""INSERT INTO target_projections (company_id,run_id,branch_id,month,actual_to_date,forecast_remaining,close_lower,close_upper,target,probability,samples)
        VALUES (:c,:r,:b,:m,:a,:f,:l,:u,:t,:p,:n)"""), rows)


def generate(cid: int, log=print) -> date:
    with owner_engine().begin() as conn:
        runs = {}
        for task in ("branch_sales", "product_demand"):
            m, art = load_active(conn, cid, task)
            p = load_panel(conn, cid, task)
            conn.execute(text("UPDATE forecast_runs SET is_current=false WHERE company_id=:c AND task=:t AND is_current"), dict(c=cid, t=task))
            rid = conn.execute(text("""INSERT INTO forecast_runs (company_id,model_version_id,task,kind,origin_date,horizon,is_current)
                VALUES (:c,:m,:t,'official',:o,:h,true) RETURNING id"""), dict(c=cid, m=m.id, t=task, o=p.dates[p.n_obs - 1].date(), h=MAX_H)).scalar()
            conn.execute(text("UPDATE model_versions SET last_run_at=now() WHERE id=:i"), dict(i=m.id))
            runs[task] = (rid, p, art, *forecast(p, art))
        rid, p, art, lo, f, hi = runs["branch_sales"]
        f, lo, hi = (np.round(x, 2) for x in (f, lo, hi))
        o, fut = p.dates[p.n_obs - 1].date(), p.dates[p.n_obs:p.n_obs + MAX_H].date
        conn.execute(text("""INSERT INTO forecasts (company_id,run_id,branch_id,origin_date,target_date,horizon,lower,predicted,upper)
            VALUES (:c,:r,:b,:o,:t,:h,:l,:p,:u)"""),
            [dict(c=cid, r=rid, b=int(b), o=o, t=fut[i], h=i + 1, l=float(lo[i, j]), p=float(f[i, j]), u=float(hi[i, j]))
             for i in range(MAX_H) for j, b in enumerate(p.series.branch_id)])
        projections(conn, cid, rid, p, f, art["paths"])

        # Conciliación: el ingreso por producto se escala para que su suma sea el pronóstico de la sucursal (en centavos).
        rid2, q, _, l2, f2, h2 = runs["product_demand"]
        disc = q.cal["discount"][q.n_obs:q.n_obs + MAX_H] / 100
        rev = f2 * q.price[-1][None] * (1 - disc)
        cents = np.zeros(rev.shape, np.int64)
        for j, b in enumerate(p.series.branch_id):
            cols = np.flatnonzero(q.series.branch_id.to_numpy() == b)
            tot = rev[:, cols].sum(1, keepdims=True)
            want = np.round(f[:, j] * 100).astype(np.int64)
            w = np.where(tot > 0, rev[:, cols] / np.where(tot > 0, tot, 1), 1 / len(cols))
            c = np.floor(w * want[:, None]).astype(np.int64)
            c[np.arange(MAX_H), w.argmax(1)] += want - c.sum(1)
            cents[:, cols] = c
        br, pr = q.series.branch_id.to_numpy(), q.series.product_id.to_numpy()
        cur = conn.connection.cursor()
        with cur.copy("COPY demand_forecasts (company_id,run_id,branch_id,product_id,target_date,horizon,lower,predicted,upper,revenue) FROM STDIN") as cp:
            for i in range(MAX_H):
                for j in range(len(br)):
                    cp.write_row((cid, rid2, int(br[j]), int(pr[j]), fut[i], i + 1, round(float(l2[i, j]), 3), round(float(f2[i, j]), 3),
                                  round(float(h2[i, j]), 3), f"{cents[i, j] / 100:.2f}"))
        # Se conservan las corridas oficiales de ventas (seguimiento); de demanda, solo las 7 últimas por volumen.
        conn.execute(text("""DELETE FROM forecast_runs WHERE company_id=:c AND task='product_demand' AND kind='official' AND id NOT IN
            (SELECT id FROM forecast_runs WHERE company_id=:c AND task='product_demand' AND kind='official' ORDER BY id DESC LIMIT 7)"""), dict(c=cid))
        log(f"  pronósticos desde {o}: {MAX_H} días, {len(p.series)} sucursales, {len(q.series)} series de producto")
        return o


def monitor(cid: int) -> dict:
    """Compara pronósticos oficiales ya vencidos con lo real y mide si cambió la distribución de ventas."""
    with owner_engine().connect() as conn:
        r = conn.execute(text("""SELECT count(*) n, 100*sum(abs(f.predicted-s.net))/nullif(sum(s.net),0) wape FROM forecasts f
            JOIN forecast_runs r ON r.id=f.run_id AND r.kind='official' AND r.company_id=:c
            JOIN (SELECT branch_id, sale_date, sum(net_sales) net FROM daily_sales WHERE company_id=:c GROUP BY 1,2) s
              ON s.branch_id=f.branch_id AND s.sale_date=f.target_date"""), dict(c=cid)).first()
        base = conn.execute(text("SELECT (summary->'test'->>'wape')::float FROM model_versions WHERE company_id=:c AND task='branch_sales' AND status='active'"), dict(c=cid)).scalar()
        d = pd.read_sql(text("SELECT branch_id, sale_date, sum(net_sales)::float8 y FROM daily_sales WHERE company_id=:c GROUP BY 1,2 ORDER BY 2"), conn, params=dict(c=cid))
        drift = []
        for b, g in d.groupby("branch_id"):
            y = g.y.to_numpy()
            if len(y) >= 392:
                ref, now = y[-392:-364], y[-28:]        # mismo periodo del año anterior, alineado por día de semana
                drift.append({"branch_id": int(b), "change_pct": round(100 * (now.mean() / ref.mean() - 1), 1), "alert": bool(abs(now.mean() / ref.mean() - 1) > 0.25)})
        wape = float(r.wape) if r.wape is not None else None
        return {"matured_points": r.n, "live_wape": wape, "backtest_wape": base,
                "degraded": bool(wape and base and r.n >= 28 and wape > 1.3 * base), "drift": drift}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", required=True)
    a = ap.parse_args()
    with owner_engine().connect() as c:
        cid = c.execute(text("SELECT id FROM companies WHERE code=:c"), dict(c=a.company)).scalar_one()
    generate(cid)
