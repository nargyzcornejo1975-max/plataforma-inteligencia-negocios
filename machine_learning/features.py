"""Panel histórico y variables predictivas.

Regla contra la fuga de datos: toda variable se calcula con observaciones con fecha <= origen, o con información
conocida de antemano sobre la fecha objetivo (calendario, promociones planeadas, temporada). El clima no se usa:
al pronosticar no se dispone del clima futuro, y usar el observado falsearía la evaluación.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sqlalchemy import text

MAX_H = 90
CATEGORICAL = ["branch", "product", "category", "dow", "month"]
FEATURES = ["h", "branch", "product", "category", "dow", "month", "dom", "doy_sin", "doy_cos", "payday", "after_payday",
            "holiday", "commercial", "near_holiday", "local_event", "discount", "level", "r_last", "r_m7", "r_m28", "r_m91",
            "r_std28", "r_dow4", "r_dow8", "r_year", "year_index", "trend", "promo_recent", "price_rel"]


@dataclass
class Panel:
    task: str
    dates: pd.DatetimeIndex          # historia + 90 días futuros
    n_obs: int                       # días con observaciones
    y: np.ndarray                    # [n_obs, serie] valor observado
    valid: np.ndarray                # observación utilizable (abierto, en temporada, sin agotado)
    open_: np.ndarray                # [fechas, serie] se espera operación según el calendario
    cal: dict[str, np.ndarray]       # [fechas, serie] conocidas de antemano
    price: np.ndarray                # [n_obs, serie]
    series: pd.DataFrame             # branch_id, product_id, category_id


def load_panel(conn, company_id: int, task: str) -> Panel:
    q = lambda sql: pd.read_sql(text(sql), conn, params={"c": company_id})
    branches = q("SELECT id, code FROM branches WHERE company_id=:c AND is_active ORDER BY id")
    products = q("SELECT id, category_id, season_from, season_to FROM products WHERE company_id=:c AND is_active ORDER BY id")
    if task == "branch_sales":
        df = q("""SELECT sale_date, branch_id, 0 AS product_id, sum(net_sales)::float8 AS y, false AS so, NULL::float8 AS price
                  FROM daily_sales WHERE company_id=:c GROUP BY 1,2""")
        series = pd.DataFrame({"branch_id": branches.id, "product_id": 0, "category_id": 0})
    else:
        df = q("""SELECT sale_date, branch_id, product_id, units_sold::float8 AS y, is_stockout AS so,
                         (gross_sales / nullif(units_sold, 0))::float8 AS price FROM daily_sales WHERE company_id=:c""")
        series = branches[["id"]].rename(columns={"id": "branch_id"}).merge(
            products.rename(columns={"id": "product_id"})[["product_id", "category_id"]], how="cross")
    if df.empty:
        raise ValueError("La empresa no tiene ventas diarias cargadas")
    d0, d1 = pd.Timestamp(df.sale_date.min()), pd.Timestamp(df.sale_date.max())
    dates = pd.date_range(d0, d1 + pd.Timedelta(days=MAX_H))
    n_obs, N = (d1 - d0).days + 1, len(series)
    key = pd.MultiIndex.from_frame(series[["branch_id", "product_id"]])
    col = key.get_indexer(pd.MultiIndex.from_frame(df[["branch_id", "product_id"]]))
    row = (pd.to_datetime(df.sale_date) - d0).dt.days.to_numpy()
    ok = col >= 0
    y, price = np.full((n_obs, N), np.nan), np.full((n_obs, N), np.nan)
    so = np.zeros((n_obs, N), bool)
    y[row[ok], col[ok]] = df.y[ok]
    so[row[ok], col[ok]] = df.so[ok].astype(bool)
    price[row[ok], col[ok]] = df.price[ok].astype(float)
    price = pd.DataFrame(price).ffill().bfill().fillna(1).to_numpy()

    T = len(dates)
    ev = q("SELECT branch_id, event_date, kind FROM calendar_events WHERE company_id=:c AND known_in_advance")
    ev["t"] = (pd.to_datetime(ev.event_date) - d0).dt.days
    ev = ev[(ev.t >= 0) & (ev.t < T)]
    bcol = series.branch_id.to_numpy()
    flags = {k: np.zeros((T, N), np.float32) for k in ("holiday", "commercial", "local_event", "closure")}
    for r in ev.itertuples():
        if r.kind in flags:
            flags[r.kind][r.t, slice(None) if pd.isna(r.branch_id) else bcol == r.branch_id] = 1
    hol = flags["holiday"].max(1) > 0
    near = np.zeros(T, np.float32)
    for t in np.flatnonzero(hol):
        near[max(0, t - 2):t + 3] = 1
    flags["near_holiday"] = np.repeat(near[:, None], N, 1)

    disc = np.zeros((T, N), np.float32)
    pm = q("""SELECT p.starts_on, p.ends_on, p.discount_pct::float8 AS pct, pp.product_id FROM promotions p
              JOIN promotion_products pp ON pp.company_id=p.company_id AND pp.promotion_id=p.id WHERE p.company_id=:c""")
    share = None
    if task == "branch_sales" and len(pm):    # peso histórico de los productos en promoción, según el catálogo
        share = pd.Series(1 / max(len(products), 1), index=products.id)
    for r in pm.itertuples():
        a, b = (pd.Timestamp(r.starts_on) - d0).days, (pd.Timestamp(r.ends_on) - d0).days + 1
        if b <= 0 or a >= T:
            continue
        if share is not None:
            disc[max(a, 0):b] += r.pct * share.get(r.product_id, 0)
        else:
            m = series.product_id.to_numpy() == r.product_id
            disc[max(a, 0):b, m] = np.maximum(disc[max(a, 0):b, m], r.pct)
    flags["discount"] = disc

    open_ = flags["closure"] == 0
    if task == "product_demand":
        md = dates.month.to_numpy() * 100 + dates.day.to_numpy()
        for p in products.dropna(subset=["season_from"]).itertuples():
            a, b = int(p.season_from), int(p.season_to)
            inside = (md >= a) & (md <= b) if a <= b else (md >= a) | (md <= b)
            open_[np.ix_(~inside, series.product_id.to_numpy() == p.id)] = False
    y = np.where(np.isnan(y) & ~open_[:n_obs], 0.0, y)
    valid = open_[:n_obs] & ~so & ~np.isnan(y)
    return Panel(task, dates, n_obs, y, valid, open_, flags, price, series.reset_index(drop=True))


class FeatureBuilder:
    """Sumas acumuladas sobre observaciones válidas; cada ventana termina en el origen, inclusive."""

    def __init__(self, p: Panel):
        self.p = p
        v = np.where(p.valid, np.nan_to_num(p.y), 0.0)
        z = np.zeros((1, v.shape[1]))
        self.cs = np.vstack([z, v.cumsum(0)])
        self.cs2 = np.vstack([z, (v * v).cumsum(0)])
        self.cn = np.vstack([z, p.valid.cumsum(0)])
        self.cd = np.vstack([z, (p.cal["discount"][:p.n_obs] > 0).cumsum(0)])
        self.cp = np.vstack([z, p.price.cumsum(0)])
        self.dow = p.dates.day_of_week.to_numpy()

    def _win(self, lo, hi, s):
        """Media en los días [lo, hi], ambos inclusive."""
        lo, hi = np.clip(lo, 0, self.p.n_obs), np.clip(hi + 1, 0, self.p.n_obs)
        n = self.cn[hi, s] - self.cn[lo, s]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(n > 0, (self.cs[hi, s] - self.cs[lo, s]) / n, np.nan), n, lo, hi

    def same_dow(self, o, t, s, k):
        last = o - (self.dow[o] - self.dow[t]) % 7
        num = den = 0
        for j in range(k):
            i = last - 7 * j
            ok = (i >= 0) & self.p.valid[np.maximum(i, 0), s]
            num = num + np.where(ok, self.p.y[np.maximum(i, 0), s], 0)
            den = den + ok
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(den > 0, num / den, np.nan)

    def build(self, o, t, s):
        """o, t, s: índices de origen, fecha objetivo y serie. Devuelve (X, escala, referencias)."""
        assert (t > o).all() and (t - o <= MAX_H).all(), "horizonte fuera de rango"
        p, w = self.p, self._win
        m7, m28, m91 = (w(o - k + 1, o, s)[0] for k in (7, 28, 91))
        m56 = w(o - 55, o, s)[0]
        ly_t = w(t - 371, t - 357, s)[0]                       # año anterior, alrededor de la fecha objetivo
        ly_o = w(o - 364 - 27, o - 364, s)[0]
        ever = w(np.zeros_like(o), o, s)[0]
        scale = m56.copy()
        for alt in (ly_t, ever):
            scale = np.where(np.isnan(scale), alt, scale)
        scale = np.maximum(np.nan_to_num(scale, nan=1.0), 0.1)
        _, n, lo, hi = w(o - 27, o, s)
        with np.errstate(invalid="ignore", divide="ignore"):
            var = (self.cs2[hi, s] - self.cs2[lo, s]) / n - m28 ** 2
            yi = np.where(ly_o > 0, ly_t / ly_o, np.nan)
            trend = np.where(m91 > 0, m28 / m91, np.nan)
        std = np.sqrt(np.maximum(var, 0))
        last = np.where(p.valid[o, s], p.y[o, s], np.nan)
        d1, d4, d8 = (self.same_dow(o, t, s, k) for k in (1, 4, 8))
        dt, doy = p.dates, p.dates.day_of_year.to_numpy()
        dom = dt.day.to_numpy()
        eom = np.roll(dom, -1) == 1
        eom[-1] = (dt[-1] + pd.Timedelta(days=1)).day == 1
        pay = (dom == 15) | eom
        pr91 = (self.cp[o + 1, s] - self.cp[np.maximum(o - 90, 0), s]) / np.minimum(o + 1, 91)
        cat = {c: pd.factorize(p.series[c], sort=True)[0] for c in ("branch_id", "product_id", "category_id")}
        c = {k: v[t, s] for k, v in p.cal.items()}
        X = np.column_stack([
            t - o, cat["branch_id"][s], cat["product_id"][s], cat["category_id"][s], self.dow[t], dt.month.to_numpy()[t], dom[t],
            np.sin(2 * np.pi * doy[t] / 365.25), np.cos(2 * np.pi * doy[t] / 365.25), pay[t], np.roll(pay, 1)[t],
            c["holiday"], c["commercial"], c["near_holiday"], c["local_event"], c["discount"], np.log1p(scale),
            last / scale, m7 / scale, m28 / scale, m91 / scale, std / scale, d4 / scale, d8 / scale, ly_t / scale, yi, trend,
            (self.cd[o + 1, s] - self.cd[np.maximum(o - 27, 0), s]) / 28, p.price[o, s] / pr91]).astype(np.float32)
        first = lambda *a: pd.DataFrame(np.column_stack(a)).bfill(axis=1)[0].to_numpy()
        refs = {"naive": first(last, m7, scale), "seasonal_naive": first(d1, d4, d8, scale), "seasonal_average": first(d4, d8, scale)}
        return X, scale, refs

    def tsb(self, o, s, alpha=0.1, beta=0.05):
        """Teunter-Syntetos-Babai, para demanda intermitente: probabilidad x tamaño, actualizados solo con el pasado."""
        if not hasattr(self, "_tsb"):
            N = self.p.y.shape[1]
            prob, size, out = np.full(N, 0.5), np.ones(N), np.zeros((self.p.n_obs, N))
            for i in range(self.p.n_obs):
                v, y = self.p.valid[i], np.nan_to_num(self.p.y[i])
                hit = v & (y > 0)
                prob = np.where(v, prob + beta * ((y > 0) - prob), prob)
                size = np.where(hit, size + alpha * (y - size), size)
                out[i] = prob * size
            self._tsb = out
        return self._tsb[o, s]
