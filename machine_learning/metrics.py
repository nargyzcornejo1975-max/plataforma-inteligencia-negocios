"""Métricas de error y calibración conformal."""
import numpy as np

HORIZON_BUCKETS = [("1", 1, 1), ("2-7", 2, 7), ("8-15", 8, 15), ("16-30", 16, 30), ("31-60", 31, 60), ("61-90", 61, 90)]
CONFORMAL = [(1, 7), (8, 30), (31, 90)]


def evaluate(y, f, lo=None, hi=None) -> dict:
    y, f = np.asarray(y, float), np.asarray(f, float)
    if len(y) == 0:
        return dict(n=0, mae=None, rmse=None, wape=None, mape=None, smape=None, bias=None, coverage=None)
    e, tot, pos = f - y, np.abs(y).sum(), y > 0
    den = np.abs(y) + np.abs(f)
    return dict(
        n=len(y), mae=float(np.abs(e).mean()), rmse=float(np.sqrt((e ** 2).mean())),
        wape=float(100 * np.abs(e).sum() / tot) if tot else None,
        mape=float(100 * (np.abs(e[pos]) / y[pos]).mean()) if pos.any() else None,
        smape=float(100 * (2 * np.abs(e)[den > 0] / den[den > 0]).mean()) if (den > 0).any() else None,
        bias=float(100 * e.sum() / tot) if tot else None,
        coverage=float(100 * ((y >= lo) & (y <= hi)).mean()) if lo is not None else None)


def noise_scale(f, task):
    """Dispersión esperada: proporcional en importes; tipo conteo (raíz) más proporcional en unidades."""
    f = np.asarray(f, float)
    return np.maximum(f, 1e-6) if task == "branch_sales" else np.sqrt(f + 0.25) + 0.1 * f


def fit_conformal(y, f, h, task, level=0.8) -> list[tuple[float, float]]:
    """Cuantiles de residuos normalizados por tramo de horizonte, con corrección de muestra finita."""
    r, out, a = (np.asarray(y) - f) / noise_scale(f, task), [], (1 - level) / 2
    for lo, hi in CONFORMAL:
        x = r[(h >= lo) & (h <= hi)]
        n = len(x)
        if n < 30:
            raise ValueError(f"Residuos insuficientes para calibrar el tramo {lo}-{hi}")
        out.append((float(np.quantile(x, max(a - (1 - a) / n, 0))), float(np.quantile(x, min((1 - a) * (n + 1) / n, 1)))))
    return out


def fit_conformal_by(y, f, h, task, group) -> dict:
    """Una calibración por grupo (sucursal). Con una común, las sucursales estables compensan a las erráticas:
    la cobertura global parece correcta y la de una sucursal concreta no. Sin residuos suficientes se usa la común."""
    out = {None: fit_conformal(y, f, h, task)}
    for g in np.unique(group):
        m = group == g
        if min(np.sum(m & (h >= a) & (h <= b)) for a, b in CONFORMAL) >= 100:
            out[int(g)] = fit_conformal(y[m], f[m], h[m], task)
    return out


def interval(f, h, conf, task, group=None):
    f = np.asarray(f, float)
    if isinstance(conf, dict):          # las versiones anteriores del modelo guardan una sola calibración (lista)
        lo, hi = np.zeros_like(f), np.zeros_like(f)
        for g in np.unique(group):
            m = group == g
            lo[m], hi[m] = interval(f[m], h[m], conf.get(int(g), conf[None]), task)
        return lo, hi
    s = noise_scale(f, task)
    lo, hi = np.zeros_like(f), np.zeros_like(f)
    for (a, b), (ql, qu) in zip(CONFORMAL, conf):
        m = (h >= a) & (h <= b)
        lo[m], hi[m] = f[m] + ql * s[m], f[m] + qu * s[m]
    lo, hi = np.maximum(np.minimum(lo, f), 0), np.maximum(hi, f)
    return np.where(f <= 0, 0, lo), np.where(f <= 0, 0, hi)
