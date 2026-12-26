"""Entrenamiento, comparación temporal y registro. Uso: python -m machine_learning.train --company CAFE-DEMO

Ventanas progresivas: [entrenamiento][validación 180 d][prueba 180 d].
La validación elige algoritmo e hiperparámetros; la prueba solo informa el error. Después se reentrena con toda la historia.
"""
import argparse
import hashlib
import json
import os
import time
import warnings
from datetime import datetime, timezone

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import text

from backend.app.config import get_settings
from backend.app.db import owner_engine

from .features import CATEGORICAL, FEATURES, MAX_H, FeatureBuilder, load_panel
from .metrics import HORIZON_BUCKETS, evaluate, fit_conformal_by, interval

EVAL_DAYS, STEP, WARMUP = 180, 5, 120
SEED = 7
THREADS = max(1, (os.cpu_count() or 2) - 1)
EVAL_H = np.array([1, 2, 3, 4, 5, 6, 7, 10, 14, 15, 21, 28, 30, 45, 60, 75, 90])
LGB_GRID = [dict(num_leaves=15, min_child_samples=60, n_estimators=250, learning_rate=0.04),
            dict(num_leaves=31, min_child_samples=40, n_estimators=300, learning_rate=0.04),
            dict(num_leaves=63, min_child_samples=80, n_estimators=300, learning_rate=0.03)]
REFERENCES = ["naive", "seasonal_naive", "seasonal_average"]
CAT_IDX = [FEATURES.index(c) for c in CATEGORICAL]


def grid(origins, series, horizons, last):
    o, s, h = (a.ravel() for a in np.meshgrid(origins, series, horizons, indexing="ij"))
    m = o + h <= last
    return o[m], o[m] + h[m], s[m]


def training_index(p, last, rng):
    """Muestras cuyo objetivo (no solo su origen) es anterior o igual a `last`."""
    N = p.y.shape[1]
    step, k = (2, 14) if p.task == "branch_sales" else (7, 7)
    org = np.arange(WARMUP, last, step)
    o, s, _ = (a.ravel() for a in np.meshgrid(org, np.arange(N), np.arange(k), indexing="ij"))
    t = o + rng.integers(1, MAX_H + 1, len(o))
    m = t <= last
    o, t, s = o[m], t[m], s[m]
    m = p.valid[t, s]
    return o[m], t[m], s[m]


def make_model(algo, params):
    if algo == "lightgbm":
        return lgb.LGBMRegressor(**params, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=2,
                                 random_state=SEED, n_jobs=THREADS, verbose=-1, deterministic=True, force_row_wise=True)
    if algo == "random_forest":
        return RandomForestRegressor(n_estimators=80, min_samples_leaf=15, max_features=0.5, max_samples=0.5,
                                     n_jobs=THREADS, random_state=SEED)
    num = [i for i in range(len(FEATURES)) if i not in CAT_IDX]
    return make_pipeline(ColumnTransformer([("n", make_pipeline(SimpleImputer(), StandardScaler()), num),
                                            ("c", OneHotEncoder(handle_unknown="ignore"), CAT_IDX)]), Ridge(alpha=10.0))


def fit(algo, params, fb, idx):
    o, t, s = idx
    X, scale, _ = fb.build(o, t, s)
    r, w = np.clip(fb.p.y[t, s] / scale, 0, 8), scale / scale.mean()
    m = make_model(algo, params)
    if algo == "lightgbm":
        m.fit(X, r, sample_weight=w, categorical_feature=CAT_IDX)
    elif algo == "ridge":
        m.fit(X, r, ridge__sample_weight=w)
    else:
        m.fit(X, r, sample_weight=w)
    return m


def predict(algo, model, fb, o, t, s, built=None):
    X, scale, refs = built or fb.build(o, t, s)
    if algo in REFERENCES:
        f = refs[algo]
    elif algo == "tsb":
        f = fb.tsb(o, s)
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            f = model.predict(X) * scale
    return np.where(fb.p.open_[t, s], np.maximum(f, 0), 0.0)   # cierres y fuera de temporada: cero por regla


def holt_winters(fb, o, t, s):
    """Parámetros estimados una vez por serie en el primer origen; en los siguientes solo se actualiza el estado."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    p, out = fb.p, np.zeros(len(o))
    for si in np.unique(s):
        fixed = None
        for oi in np.unique(o[s == si]):
            m = (o == oi) & (s == si)
            a = max(0, oi - 363)
            y = pd.Series(np.where(p.valid[a:oi + 1, si], p.y[a:oi + 1, si], np.nan))
            y = y.fillna(y.shift(7)).fillna(y.mean())
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                es = ExponentialSmoothing(y.to_numpy(), trend="add", damped_trend=True, seasonal="mul", seasonal_periods=7,
                                          initialization_method="heuristic")
                if fixed is None:
                    q = es.fit().params
                    fixed = {k: q[k] for k in ("smoothing_level", "smoothing_trend", "smoothing_seasonal", "damping_trend")}
                fc = es.fit(**fixed, optimized=False).forecast(MAX_H)
            out[m] = fc[t[m] - oi - 1]
    return np.where(p.open_[t, s], np.maximum(out, 0), 0.0)


def detail_rows(p, o, t, s, y, f, lo, hi, names):
    yield "overall", "total", evaluate(y, f, lo, hi)
    h = t - o
    dims = {"branch": p.series.branch_id.to_numpy()[s], "month": p.dates.strftime("%Y-%m").to_numpy()[t]}
    if p.task == "product_demand":
        dims |= {"category": p.series.category_id.to_numpy()[s], "product": p.series.product_id.to_numpy()[s]}
    for label, a, b in HORIZON_BUCKETS:
        m = (h >= a) & (h <= b)
        yield "horizon", label, evaluate(y[m], f[m], lo[m], hi[m])
    for d, v in dims.items():
        for x in pd.unique(v):
            m = v == x
            yield d, names.get((d, x), str(x)), evaluate(y[m], f[m], lo[m], hi[m])


def train_task(conn, cid: int, task: str, log=print) -> dict:
    t0, started = time.time(), datetime.now(timezone.utc)
    p = load_panel(conn, cid, task)
    if p.n_obs < WARMUP + 2 * EVAL_DAYS + 180:
        raise ValueError(f"Se requieren al menos {WARMUP + 2 * EVAL_DAYS + 180} días de historia; hay {p.n_obs}")
    fb, last, rng = FeatureBuilder(p), p.n_obs - 1, np.random.default_rng(SEED)
    test0, val0 = last - EVAL_DAYS + 1, last - 2 * EVAL_DAYS + 1     # primer día de prueba y de validación
    N, H = p.y.shape[1], np.arange(1, MAX_H + 1) if task == "branch_sales" else EVAL_H

    def evalset(first, end):
        o, t, s = grid(np.arange(first - 1, end, STEP), np.arange(N), H, end)
        # En demanda, un día con agotado no revela la demanda: se excluye de la medición.
        m = p.valid[t, s] if task == "product_demand" else ~np.isnan(p.y[t, s])
        o, t, s = o[m], t[m], s[m]
        return o, t, s, fb.build(o, t, s)

    folds = {"validation": (evalset(val0, test0 - 1), val0 - 1), "test": (evalset(test0, last), test0 - 1)}
    algos = [(a, {}) for a in REFERENCES] + ([("holt_winters", {})] if task == "branch_sales" else [("tsb", {})])
    algos += [("ridge", {"alpha": 10.0}), ("random_forest", {"n_estimators": 80, "min_samples_leaf": 15})]
    preds, scores = {}, {}

    def run(algo, params, split):
        (o, t, s, built), cut = folds[split]
        model = None if algo in (*REFERENCES, "tsb", "holt_winters") else fit(algo, params, fb, training_index(p, cut, np.random.default_rng(SEED)))
        f = holt_winters(fb, o, t, s) if algo == "holt_winters" else predict(algo, model, fb, o, t, s, built)
        preds[algo, split] = f
        scores.setdefault(algo, {})[split] = evaluate(p.y[t, s], f)
        return scores[algo][split]["wape"]

    best = min(((run("lightgbm", g, "validation"), i) for i, g in enumerate(LGB_GRID)))
    lgb_params = LGB_GRID[best[1]]
    algos.append(("lightgbm", lgb_params))
    params = dict(algos)
    for a, g in algos:
        w = [run(a, g, sp) for sp in ("validation", "test")]
        log(f"  {task:15s} {a:17s} WAPE val {w[0]:6.2f}  prueba {w[1]:6.2f}  ({time.time() - t0:.0f} s)")
    # Holt-Winters queda como referencia: no admite calendario ni promociones y se ajusta por serie en cada origen.
    chosen = min((a for a in params if a != "holt_winters"), key=lambda a: scores[a]["validation"]["wape"])

    (ov, tv, sv, _), _ = folds["validation"]
    (ot, tt, st, _), _ = folds["test"]
    fv, ft = preds[chosen, "validation"], preds[chosen, "test"]
    yv, yt = p.y[tv, sv], p.y[tt, st]
    on_v, on_t = fv > 0, ft > 0
    br = p.series.branch_id.to_numpy()
    conf_v = fit_conformal_by(yv[on_v], fv[on_v], (tv - ov)[on_v], task, br[sv][on_v])         # calibrado solo con validación
    lo, hi = interval(ft, tt - ot, conf_v, task, br[st])
    conf = fit_conformal_by(np.r_[yv[on_v], yt[on_t]], np.r_[fv[on_v], ft[on_t]], np.r_[(tv - ov)[on_v], (tt - ot)[on_t]], task,
                            np.r_[br[sv][on_v], br[st][on_t]])

    paths = None
    if task == "branch_sales":      # razón real/pronóstico por origen, sucursal y horizonte: distribución conjunta del error
        paths = []
        for (oo, tt_, ss, ff) in ((ov, tv, sv, fv), (ot, tt, st, ft)):
            uo = np.unique(oo)
            R = np.full((len(uo), N, MAX_H), np.nan)
            R[np.searchsorted(uo, oo), ss, tt_ - oo - 1] = np.where(ff > 0, p.y[tt_, ss] / np.maximum(ff, 1e-9), 1.0)
            paths.append(R)
        paths = np.concatenate(paths)

    final = None if chosen in (*REFERENCES, "tsb") else fit(chosen, params[chosen], fb, training_index(p, last, np.random.default_rng(SEED)))
    sn, ch = scores["seasonal_naive"]["test"]["wape"], scores[chosen]["test"]["wape"]
    summary = {"validation": scores[chosen]["validation"], "test": evaluate(yt, ft, lo, hi), "seasonal_naive_test_wape": sn,
               "skill_vs_seasonal_naive": 1 - ch / sn, "interval_level": 0.8,
               "test_from": str(p.dates[test0].date()), "test_to": str(p.dates[last].date())}

    ver = conn.execute(text("SELECT coalesce(max(version),0)+1 FROM model_versions WHERE company_id=:c AND task=:t"), dict(c=cid, t=task)).scalar()
    rel = f"{cid}/{task}_v{ver}.joblib"
    path = get_settings().artifacts_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(algorithm=chosen, model=final, features=FEATURES, conformal=conf, paths=paths, task=task,
                     series=p.series, trained_to=str(p.dates[last].date())), path, compress=3)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    dhash = hashlib.sha256(np.nan_to_num(p.y).tobytes()).hexdigest()

    js = json.dumps
    run_id = conn.execute(text("""INSERT INTO training_runs (company_id,task,started_at,finished_at,status,data_from,data_to,data_hash,comparison)
        VALUES (:c,:t,:s,clock_timestamp(),'done',:a,:b,:h,:cmp) RETURNING id"""),
        dict(c=cid, t=task, s=started, a=p.dates[0].date(), b=p.dates[last].date(), h=dhash, cmp=js(scores))).scalar()

    # Criterio de promoción: superar a Seasonal Naive por 5 % y no perder más de 2 puntos de ventaja frente al activo.
    act = conn.execute(text("SELECT id, version, summary FROM model_versions WHERE company_id=:c AND task=:t AND status='active'"), dict(c=cid, t=task)).first()
    skill = summary["skill_vs_seasonal_naive"]
    passes = skill >= 0.05 and (act is None or skill >= act.summary["skill_vs_seasonal_naive"] - 0.02)
    note = (f"Mejora de {100 * skill:.1f}% frente a Seasonal Naive en prueba" +
            (f"; el activo v{act.version} registró {100 * act.summary['skill_vs_seasonal_naive']:.1f}%" if act else "") +
            (". Promovido." if passes else ". No cumple el criterio: queda como candidato."))
    if passes and act:
        conn.execute(text("UPDATE model_versions SET status='inactive', updated_at=now() WHERE id=:i"), dict(i=act.id))
    mid = conn.execute(text("""INSERT INTO model_versions (company_id,training_run_id,task,version,algorithm,hyperparameters,features,max_horizon,
        status,artifact_path,artifact_sha256,summary,promotion_note,activated_at)
        VALUES (:c,:r,:t,:v,:a,:hp,:f,:mh,:st,:p,:sha,:sm,:n,:at) RETURNING id"""),
        dict(c=cid, r=run_id, t=task, v=ver, a=chosen, hp=js(params[chosen]), f=js(FEATURES), mh=MAX_H,
             st="active" if passes else "candidate", p=rel, sha=sha, sm=js(summary), n=note, at=datetime.now(timezone.utc) if passes else None)).scalar()

    names = {("branch", i): n for i, n in conn.execute(text("SELECT id,name FROM branches WHERE company_id=:c"), dict(c=cid))}
    names |= {("category", i): n for i, n in conn.execute(text("SELECT id,name FROM categories WHERE company_id=:c"), dict(c=cid))}
    names |= {("product", i): n for i, n in conn.execute(text("SELECT id,name FROM products WHERE company_id=:c"), dict(c=cid))}
    rows = [dict(algorithm=a, split=sp, dimension="overall", dim_value="total", **scores[a][sp]) for a in params for sp in ("validation", "test") if a != chosen or sp != "test"]
    for a in params:
        f = preds[a, "test"]
        if a in (chosen, "seasonal_naive"):
            l2, h2 = (lo, hi) if a == chosen else (np.full_like(f, np.nan),) * 2
            for d, v, m in detail_rows(p, ot, tt, st, yt, f, l2, h2, names):
                if a != chosen:
                    m["coverage"] = None
                    if d == "overall":
                        continue
                rows.append(dict(algorithm=a, split="test", dimension=d, dim_value=v, **m))
        else:
            for label, a_, b_ in HORIZON_BUCKETS:
                m = (tt - ot >= a_) & (tt - ot <= b_)
                rows.append(dict(algorithm=a, split="test", dimension="horizon", dim_value=label, **evaluate(yt[m], f[m])))
    conn.execute(text("""INSERT INTO model_metrics (company_id,training_run_id,algorithm,split,dimension,dim_value,n,mae,rmse,wape,mape,smape,bias,coverage)
        VALUES (:c,:r,:algorithm,:split,:dimension,:dim_value,:n,:mae,:rmse,:wape,:mape,:smape,:bias,:coverage)"""),
        [dict(c=cid, r=run_id, **r) for r in rows])

    if task == "branch_sales":      # se guarda para comparar pronóstico y resultado real en la interfaz
        fr = conn.execute(text("""INSERT INTO forecast_runs (company_id,model_version_id,task,kind,origin_date,horizon,is_current)
            VALUES (:c,:m,:t,'backtest',:o,:h,false) RETURNING id"""), dict(c=cid, m=mid, t=task, o=p.dates[last].date(), h=MAX_H)).scalar()
        bid, ds = p.series.branch_id.to_numpy(), p.dates.date
        conn.execute(text("""INSERT INTO forecasts (company_id,run_id,branch_id,origin_date,target_date,horizon,lower,predicted,upper)
            VALUES (:c,:r,:b,:o,:t,:h,:l,:p,:u)"""),
            [dict(c=cid, r=fr, b=int(bid[s]), o=ds[o], t=ds[t], h=int(t - o), l=round(float(a), 2), p=round(float(f), 2), u=round(float(b), 2))
             for o, t, s, f, a, b in zip(ot, tt, st, ft, lo, hi)])
    log(f"  {task}: v{ver} {chosen}. {note} Cobertura del intervalo 80%: {summary['test']['coverage']:.1f}%")
    return {"model_id": mid, "version": ver, "algorithm": chosen, "promoted": passes, **summary}


def train_company(cid: int, log=print, tasks=("branch_sales", "product_demand")):
    out = {}
    for task in tasks:
        with owner_engine().begin() as conn:
            out[task] = train_task(conn, cid, task, log)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--company", required=True)
    ap.add_argument("--task", choices=["branch_sales", "product_demand"])
    a = ap.parse_args()
    with owner_engine().connect() as c:
        cid = c.execute(text("SELECT id FROM companies WHERE code=:c"), dict(c=a.company)).scalar_one()
    train_company(cid, tasks=(a.task,) if a.task else ("branch_sales", "product_demand"))
