"""Validez del motor predictivo: fuga de datos, métricas, coherencia y persistencia."""
from dataclasses import replace

import numpy as np
import pytest
from sqlalchemy import text

from backend.app.db import owner_engine
from machine_learning.features import FEATURES, MAX_H, FeatureBuilder, load_panel
from machine_learning.metrics import evaluate, fit_conformal, fit_conformal_by, interval
from machine_learning.train import EVAL_DAYS, training_index


@pytest.fixture(scope="module", params=["branch_sales", "product_demand"])
def panel(request, data):
    with owner_engine().connect() as c:
        return load_panel(c, data["MODA-DEMO"]["id"], request.param)


def sample(p, origin, n=400):
    rng = np.random.default_rng(0)
    return np.full(n, origin), origin + rng.integers(1, MAX_H + 1, n), rng.integers(0, p.y.shape[1], n)


def test_features_ignore_everything_after_origin(panel):
    """Alterar ventas, precios y agotados posteriores al origen no debe cambiar ninguna variable ni referencia."""
    o = 700
    idx = sample(panel, o)
    X, scale, refs = FeatureBuilder(panel).build(*idx)
    y, price, valid = panel.y.copy(), panel.price.copy(), panel.valid.copy()
    y[o + 1:] = 1e6
    price[o + 1:] = 999
    valid[o + 1:] = ~valid[o + 1:]
    fb2 = FeatureBuilder(replace(panel, y=y, price=price, valid=valid))
    X2, scale2, refs2 = fb2.build(*idx)
    np.testing.assert_allclose(X, X2, rtol=1e-5)
    np.testing.assert_allclose(scale, scale2, rtol=1e-9)
    for k in refs:
        np.testing.assert_allclose(refs[k], refs2[k], rtol=1e-9)
    np.testing.assert_allclose(FeatureBuilder(panel).tsb(idx[0], idx[2]), fb2.tsb(idx[0], idx[2]))
    assert X.shape[1] == len(FEATURES)


def test_past_changes_do_affect_features(panel):
    """Control de la prueba anterior: si se altera el pasado, las variables sí cambian."""
    idx = sample(panel, 700)
    y = panel.y.copy()
    y[690:701] *= 3
    assert not np.allclose(FeatureBuilder(panel).build(*idx)[1], FeatureBuilder(replace(panel, y=y)).build(*idx)[1])


def test_training_targets_stay_before_cut(panel):
    cut = panel.n_obs - 1 - EVAL_DAYS
    o, t, _ = training_index(panel, cut, np.random.default_rng(0))
    assert t.max() <= cut and (o < t).all() and (t - o).max() <= MAX_H


def test_metrics_known_values():
    m = evaluate([100, 200, 0], [110, 180, 10], np.array([90, 190, 0]), np.array([120, 210, 5]))
    assert m["mae"] == pytest.approx(40 / 3)
    assert m["wape"] == pytest.approx(100 * 40 / 300)
    assert m["bias"] == pytest.approx(0)
    assert m["mape"] == pytest.approx(10)
    assert m["rmse"] == pytest.approx((600 / 3) ** 0.5)
    assert m["coverage"] == pytest.approx(100)
    assert evaluate([0, 0], [1, 1])["wape"] is None


def test_conformal_covers_nominal_level():
    rng = np.random.default_rng(1)
    f, h = rng.uniform(50, 500, 9000), rng.integers(1, 91, 9000)
    y = f * (1 + rng.normal(0, 0.1, 9000))
    conf = fit_conformal(y[:4500], f[:4500], h[:4500], "branch_sales")
    lo, hi = interval(f[4500:], h[4500:], conf, "branch_sales")
    assert 77 < evaluate(y[4500:], f[4500:], lo, hi)["coverage"] < 83
    assert (lo <= f[4500:]).all() and (hi >= f[4500:]).all()


def test_conformal_covers_each_branch():
    """Una sucursal errática no puede quedar oculta tras el promedio de las estables."""
    rng, n = np.random.default_rng(2), 12000
    f, h, g = rng.uniform(50, 500, n), rng.integers(1, 91, n), rng.integers(1, 5, n)
    y, k = f * (1 + rng.normal(0, 1, n) * np.where(g == 4, 0.25, 0.08)), n // 2
    cover = lambda conf, b: evaluate(*(x[k:][g[k:] == b] for x in (y, f, *(np.r_[np.zeros(k), z] for z in interval(f[k:], h[k:], conf, "branch_sales", g[k:])))))["coverage"]
    common = fit_conformal(y[:k], f[:k], h[:k], "branch_sales")
    by = fit_conformal_by(y[:k], f[:k], h[:k], "branch_sales", g[:k])
    assert cover(common, 4) < 65
    for b in (1, 2, 3, 4):
        assert 74 < cover(by, b) < 86


def test_selected_models_beat_seasonal_naive_on_holdout(trained):
    for task, r in trained.items():
        assert r["test"]["wape"] < r["seasonal_naive_test_wape"], task
        assert r["promoted"]


def test_hierarchy_is_coherent_to_the_cent(trained, data):
    with owner_engine().connect() as c:
        bad = c.execute(text("""SELECT count(*) FROM (SELECT f.branch_id, f.target_date, f.predicted p, sum(d.revenue) s FROM forecasts f
            JOIN forecast_runs r ON r.id=f.run_id AND r.is_current JOIN forecast_runs r2 ON r2.is_current AND r2.task='product_demand' AND r2.company_id=r.company_id
            JOIN demand_forecasts d ON d.run_id=r2.id AND d.branch_id=f.branch_id AND d.target_date=f.target_date
            WHERE r.company_id=:c GROUP BY 1,2,3) x WHERE p<>s"""), dict(c=data["MODA-DEMO"]["id"])).scalar()
        n = c.execute(text("SELECT count(*) FROM forecasts f JOIN forecast_runs r ON r.id=f.run_id AND r.is_current")).scalar()
    assert n == 2 * MAX_H and bad == 0


def test_forecasts_are_future_ordered_and_zero_when_closed(trained, data):
    with owner_engine().connect() as c:
        rs = c.execute(text("""SELECT f.*, EXISTS(SELECT 1 FROM calendar_events e WHERE e.branch_id=f.branch_id AND e.event_date=f.target_date AND e.kind='closure') closed
            FROM forecasts f JOIN forecast_runs r ON r.id=f.run_id AND r.is_current AND r.company_id=:c"""), dict(c=data["MODA-DEMO"]["id"])).all()
    assert all(0 <= r.lower <= r.predicted <= r.upper and r.target_date > r.origin_date for r in rs)
    closed = [r for r in rs if r.closed]
    assert closed and all(r.predicted == 0 for r in closed)
    assert all(r.predicted > 0 for r in rs if not r.closed)


def test_tampered_artifact_is_rejected(trained, data):
    from backend.app.config import get_settings
    from machine_learning.predict import load_active
    cid = data["MODA-DEMO"]["id"]
    with owner_engine().connect() as c:
        m, _ = load_active(c, cid, "branch_sales")
        p = get_settings().artifacts_path / m.artifact_path
        good = p.read_bytes()
        try:
            p.write_bytes(good + b"x")
            with pytest.raises(ValueError, match="hash"):
                load_active(c, cid, "branch_sales")
        finally:
            p.write_bytes(good)


def test_potential_demand_never_reaches_the_database(data):
    with owner_engine().connect() as c:
        cols = set(c.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema='public'")).scalars())
    assert not cols & {"potential_demand", "lost_units"}
