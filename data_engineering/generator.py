"""Generador reproducible de datos SINTÉTICOS.

Cadena causal: demanda potencial -> inventario disponible -> demanda satisfecha (ventas).
La demanda potencial solo se escribe en `ground_truth/` y nunca se carga en la base: es información
que una empresa real no tendría, y usarla en los modelos sería fuga de datos.
Los importes se calculan en centavos enteros, de modo que tickets y ventas diarias cuadran exactamente.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .profiles import CompanyProfile

START, DAYS, FUTURE = date(2023, 12, 21), 1095, 120  # 3 años: 2023-12-21 a 2026-12-19


def easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    q = h + m - 7 * n + 114
    return date(y, q // 31, q % 31 + 1)


def nth_monday(y: int, m: int, n: int) -> date:
    d = date(y, m, 1)
    return d + timedelta(days=(7 - d.weekday()) % 7 + 7 * (n - 1))


def holidays(y: int) -> list[tuple[date, str, str]]:
    e = easter(y)
    return [(date(y, 1, 1), "holiday", "Año Nuevo"), (nth_monday(y, 2, 1), "holiday", "Día de la Constitución"),
            (nth_monday(y, 3, 3), "holiday", "Natalicio de Benito Juárez"), (e - timedelta(3), "holiday", "Jueves Santo"),
            (e - timedelta(2), "holiday", "Viernes Santo"), (date(y, 5, 1), "holiday", "Día del Trabajo"),
            (date(y, 9, 16), "holiday", "Independencia"), (nth_monday(y, 11, 3), "holiday", "Revolución Mexicana"),
            (date(y, 12, 25), "holiday", "Navidad"), (date(y, 2, 14), "commercial", "San Valentín"),
            (date(y, 5, 10), "commercial", "Día de las Madres"), (date(y, 11, 2), "commercial", "Día de Muertos"),
            (date(y, 12, 24), "commercial", "Nochebuena"), (date(y, 12, 31), "commercial", "Fin de año")]


def in_season(md: np.ndarray, window) -> np.ndarray:
    if window is None:
        return np.ones(len(md), bool)
    a, b = window
    return (md >= a) & (md <= b) if a <= b else (md >= a) | (md <= b)


def generate(cp: CompanyProfile, seed: int, out: Path, start: date = START, days: int = DAYS) -> dict:
    """Escribe los CSV en `out` y devuelve un resumen con totales de control."""
    rng = np.random.default_rng([seed, sum(map(ord, cp.code))])
    out.mkdir(parents=True, exist_ok=True)
    (out / "ground_truth").mkdir(exist_ok=True)
    nb, np_ = len(cp.branches), len(cp.products)
    total = days + FUTURE
    idx = pd.date_range(start, periods=total)
    dow, doy, dom = idx.day_of_week.to_numpy(), idx.day_of_year.to_numpy(), idx.day.to_numpy()
    md = idx.month.to_numpy() * 100 + dom
    yrs = np.arange(total) / 365.25
    cats, prods = cp.categories, cp.products
    write = lambda name, df: df.to_csv(out / f"{name}.csv", index=False)

    # ---- calendario
    ev = []
    pos = {d.date(): i for i, d in enumerate(idx)}
    hol = np.ones((total, nb))
    closed = np.zeros((total, nb), bool)
    for y in range(start.year, idx[-1].year + 1):
        for d, kind, name in holidays(y):
            if d not in pos:
                continue
            ev.append(("", d, kind, name, True))
            for b, br in enumerate(cp.branches):
                hol[pos[d], b] *= br.holiday if kind == "holiday" else 1.18
                if br.closes_holidays and name in ("Año Nuevo", "Navidad"):
                    closed[pos[d], b] = True
                    ev.append((br.code, d, "closure", f"Cierre por {name}", True))
    for b, br in enumerate(cp.branches):
        for t in np.flatnonzero(rng.random(total) < 0.018):           # eventos programados
            hol[t, b] *= rng.uniform(1.2, 1.5)
            ev.append((br.code, idx[t].date(), "local_event", rng.choice(["Festival local", "Concierto", "Feria", "Congreso"]), True))
        for t in np.flatnonzero(rng.random(days) < 0.004):            # incidentes imprevistos (atípicos)
            up = rng.random() < 0.4
            hol[t, b] *= rng.uniform(1.6, 2.0) if up else rng.uniform(0.3, 0.6)
            ev.append((br.code, idx[t].date(), "incident", "Afluencia extraordinaria" if up else "Interrupción de servicio", False))
    next_month = (idx + pd.Timedelta(days=1)).day.to_numpy() == 1
    pay = (dom == 15) | next_month
    pay_mult = 1 + 0.09 * pay + 0.06 * np.roll(pay, 1)
    write("calendar_events", pd.DataFrame(ev, columns=["branch_code", "event_date", "kind", "name", "known_in_advance"]))

    # ---- clima (solo historia; los valores futuros no existen)
    temp, rain = np.zeros((total, nb)), np.zeros((total, nb))
    ar = np.zeros(nb)
    for t in range(total):
        ar = 0.75 * ar + rng.normal(0, 1.4, nb)
        temp[t] = 18 + 5 * np.cos(2 * np.pi * (doy[t] - 135) / 365.25) + ar
        rain[t] = np.where(rng.random(nb) < (0.45 if 150 <= doy[t] <= 285 else 0.07), rng.gamma(1.4, 6, nb), 0)
    w = pd.DataFrame({"branch_code": np.tile([b.code for b in cp.branches], days),
                      "observed_on": np.repeat(idx[:days].date, nb), "temp_c": temp[:days].ravel().round(1),
                      "rain_mm": rain[:days].ravel().round(1)})
    w.loc[rng.random(len(w)) < 0.02, "temp_c"] = np.nan               # faltantes controlados
    w.loc[rng.random(len(w)) < 0.02, "rain_mm"] = np.nan
    write("weather_data", w)

    # ---- precios y costos (centavos): aumentos escalonados por producto
    infl = 1.045
    price, cost, real = (np.zeros((total, np_)) for _ in range(3))
    for p, pr in enumerate(prods):
        t0, lvl = 0, pr.price / infl ** 3
        for t1 in [*np.sort(rng.choice(np.arange(60, days, 30), 3, replace=False)), total]:
            price[t0:t1, p] = max(1, round(lvl)) * 100
            t0, lvl = t1, lvl * infl * rng.uniform(0.985, 1.03)
        c_steps = pr.cost / infl ** 3 * infl ** (np.floor(yrs * 2) / 2)
        cost[:, p] = np.round(c_steps * 100)
        real[:, p] = price[:, p] / 100 / (pr.price / infl ** 3 * infl ** yrs)
    price, cost = price.astype(np.int64), cost.astype(np.int64)
    bcodes, skus = [b.code for b in cp.branches], [p.sku for p in prods]
    chg = lambda a, p: [0, *(np.flatnonzero(np.diff(a[:days, p])) + 1)]
    write("product_prices", pd.DataFrame([(skus[p], b, price[t, p] / 100, idx[t].date()) for p in range(np_)
                                          for t in chg(price, p) for b in bcodes], columns=["sku", "branch_code", "price", "valid_from"]))
    write("product_costs", pd.DataFrame([(skus[p], cost[t, p] / 100, idx[t].date()) for p in range(np_) for t in chg(cost, p)],
                                        columns=["sku", "cost", "valid_from"]))

    # ---- promociones (se planean con antelación, incluidas las futuras)
    disc = np.zeros((total, np_))
    promos, links, t, k = [], [], 20, 1
    while t < total - 10:
        ln, pct = int(rng.integers(5, 15)), int(rng.choice(cp.promo_pct))
        cat = rng.choice(list(cats))
        members = [p for p in range(np_) if prods[p].cat == cat]
        members = list(rng.permutation(members)[:max(1, int(np.ceil(len(members) * 0.6)))])
        code = f"PROMO-{k:03d}"
        promos.append((code, f"{pct}% en {cats[cat]['name']}", pct, idx[t].date(), idx[t + ln - 1].date(),
                       float(rng.integers(3, 15) * 1000)))
        links += [(code, skus[p]) for p in members]
        disc[t:t + ln, members] = pct
        t, k = t + ln + int(rng.integers(6, 24)), k + 1
    write("promotions", pd.DataFrame(promos, columns=["code", "name", "discount_pct", "starts_on", "ends_on", "budget"]))
    write("promotion_products", pd.DataFrame(links, columns=["promotion_code", "sku"]))

    # ---- demanda potencial [día, sucursal, producto]
    lam = np.zeros((days, nb, np_))
    for b, br in enumerate(cp.branches):
        trav = np.exp(-((doy - 200) / 22.0) ** 2) + np.exp(-(((doy - 355 + 182) % 365 - 182) / 13.0) ** 2)
        for y in range(start.year, idx[-1].year + 1):
            trav += np.exp(-(((idx - pd.Timestamp(easter(y))).days.to_numpy() + 3) / 6.0) ** 2)
        ar = np.zeros(total)
        e = rng.normal(0, br.noise, total)
        for t in range(1, total):
            ar[t] = 0.6 * ar[t - 1] + e[t]
        traffic = (np.array(br.dow)[dow] * (1 + br.growth) ** yrs * hol[:, b] * pay_mult * (1 + br.travel * trav)
                   * np.exp(ar) * (1 + br.rain * np.minimum(rain[:, b] / 15, 1.5)))
        if br.shift:
            s = int(br.shift[0] * days)
            traffic[s:] *= 1 - (1 - br.shift[1]) * np.minimum((np.arange(total - s) + 1) / 45, 1)
        traffic[closed[:, b]] = 0
        for p, pr in enumerate(prods):
            c = cats[pr.cat]
            season = 1 + c["amp"] * np.cos(2 * np.pi * (doy - c["phase"]) / 365.25)
            weather = np.exp(c["temp"] * (temp[:, b] - 18) / 10)
            eff = real[:, p] * (1 - disc[:, p] / 100)
            promo_boost = 1 + 0.45 * disc[:, p] / 100
            x = (pr.base * br.scale * br.affinity.get(pr.cat, 1) * traffic * season * weather * (1 + pr.growth) ** yrs
                 * eff ** pr.elasticity * promo_boost * in_season(md, pr.season))
            lam[:, b, p] = x[:days]
    demand = rng.poisson(lam * rng.gamma(14, 1 / 14, lam.shape)).astype(np.int64)

    # ---- simulación de inventario: reposición con pronóstico ingenuo y proveedores con retrasos
    n = nb * np_
    shelf = np.tile([p.shelf or 0 for p in prods], nb)
    per = shelf > 0
    lead = np.tile([cp.suppliers[p.supplier][1] for p in prods], nb)
    review = np.where(per, 1, 3)
    ages = max(int(shelf.max()), 1)
    D = demand.reshape(days, n)
    active = np.stack([in_season(md, p.season) for p in prods], 1)
    stock = np.zeros((n, ages), np.int64)
    typical = np.maximum(lam.reshape(days, n)[:28].mean(0), 0.3)
    stock[:, 0] = np.ceil(typical * np.where(per, 1.5, lead + 5))
    arrivals = np.zeros((total + 30, n), np.int64)
    sales, waste, closing = (np.zeros((days, n), np.int64) for _ in range(3))
    orders = []
    for t in range(days):
        stock[:, 0] += arrivals[t]
        rem = D[t].copy()
        for a in range(ages - 1, -1, -1):
            take = np.minimum(rem, stock[:, a])
            stock[:, a] -= take
            rem -= take
        sales[t] = D[t] - rem
        old = np.where(per[:, None], np.arange(ages)[None] >= shelf[:, None] - 1, False)
        waste[t] = (stock * old).sum(1)
        stock[old] = 0
        off = np.tile(active[t] & ~active[min(t + 1, total - 1)], nb)   # fin de temporada: remanente a merma
        waste[t] += np.where(off, stock.sum(1), 0)
        stock[off] = 0
        closing[t] = stock.sum(1)
        shifted = np.zeros_like(stock)
        shifted[:, 1:] = stock[:, :-1]
        stock = np.where(per[:, None], shifted, stock)
        due = t % review == 0
        if t >= 28:
            lag = sales[[t - 6, t - 13, t - 20, t - 27]].mean(0) if per.any() else 0
            wk = sales[t - 13:t + 1]
            exp = np.where(per, 0.7 * lag + 0.3 * wk.mean(0), wk.mean(0))
            sd = wk.std(0)
        else:
            exp, sd = typical, np.sqrt(typical)
        cover = lead + review
        tgt = np.ceil(exp * np.where(per, np.minimum(cover, 2), cover) + 1.15 * sd * np.sqrt(np.where(per, 1, cover)))
        fut = np.minimum(t + lead, total - 1)
        act = np.tile(active, (1, nb))[fut, np.arange(n)]
        opening = act & ~np.tile(active[t], nb)
        tgt = np.where(opening, np.ceil(np.tile([p.base for p in prods], nb) * np.repeat([b.scale for b in cp.branches], np_) * cover * 1.1), tgt)
        tgt = np.where(act, np.maximum(tgt, 1), 0)
        promo_next = np.tile(disc[min(t + 1, total - 1)] > 0, nb)
        tgt = np.where(promo_next, np.ceil(tgt * 1.25), tgt)
        pipeline = arrivals[t + 1:t + 25].sum(0)
        q = np.where(due, np.maximum(tgt - stock.sum(1) - pipeline, 0), 0).astype(np.int64)
        for i in np.flatnonzero(q):
            late = int(rng.integers(1, 4)) if rng.random() < 0.035 else 0
            arr = t + max(int(lead[i]), 1) + late
            if rng.random() < 0.985:                                    # 1.5 % de pedidos no surtidos
                arrivals[arr, i] += q[i]
                orders.append((i, int(q[i]), t, t + max(int(lead[i]), 1), arr))

    S = sales.reshape(days, nb, np_)
    ret = rng.binomial(S, 0.002)
    pr3, co3 = price[:days, None, :], cost[:days, None, :]
    du = np.round(price * disc / 100).astype(np.int64)[:days, None, :]   # descuento por unidad
    gross, dsc = S * pr3, S * du
    returns = ret * (pr3 - du)
    net = gross - dsc - returns
    so = (closing.reshape(S.shape) == 0) & (active[:days, None, :]) & (S > 0) & ~closed[:days, :, None]
    # Perecederos en su último día quedan en cero por merma, no por demanda.
    so &= waste.reshape(S.shape) == 0

    dates3 = np.repeat(idx[:days].date, n)
    daily = pd.DataFrame({
        "sale_date": dates3, "branch_code": np.tile(np.repeat(bcodes, np_), days), "sku": np.tile(skus, days * nb),
        "units_sold": S.ravel(), "units_returned": ret.ravel(), "gross_sales": gross.ravel() / 100,
        "discount_amount": dsc.ravel() / 100, "returns_amount": returns.ravel() / 100, "net_sales": net.ravel() / 100,
        "cost_of_sales": (S * co3).ravel() / 100, "waste_units": waste.ravel(), "closing_stock": closing.ravel(),
        "is_stockout": so.ravel()})
    write("daily_sales", daily)
    pd.DataFrame({"sale_date": dates3, "branch_code": daily.branch_code, "sku": daily.sku,
                  "potential_demand": demand.ravel(), "lost_units": (demand - S).ravel()}
                 ).to_csv(out / "ground_truth" / "potential_demand.csv", index=False)

    # ---- catálogos e inventario
    write("regions", pd.DataFrame(cp.regions.items(), columns=["code", "name"]))
    write("branches", pd.DataFrame([(b.code, b.name, b.region, b.profile) for b in cp.branches],
                                   columns=["code", "name", "region_code", "profile"]))
    write("categories", pd.DataFrame([(k, v["name"], v["target"]) for k, v in cats.items()],
                                     columns=["code", "name", "target_cost_pct"]))
    write("suppliers", pd.DataFrame([(k, *v) for k, v in cp.suppliers.items()], columns=["code", "name", "lead_time_days"]))
    write("products", pd.DataFrame([(p.sku, p.name, p.cat, p.supplier, p.shelf, p.season is not None,
                                     p.season[0] if p.season else None, p.season[1] if p.season else None) for p in prods],
                                   columns=["sku", "name", "category_code", "supplier_code", "shelf_life_days",
                                            "is_seasonal", "season_from", "season_to"]).astype(
                                                {c: "Int64" for c in ("shelf_life_days", "season_from", "season_to")}))
    write("operating_hours", pd.DataFrame([(b.code, d, f"{min(b.hours):02d}:00", f"{max(b.hours) + 1:02d}:00")
                                           for b in cp.branches for d in range(7)],
                                          columns=["branch_code", "weekday", "opens_at", "closes_at"]))
    last = idx[days - 1].date()
    bc, sk = np.repeat(bcodes, np_), np.tile(skus, nb)
    write("inventory", pd.DataFrame({"branch_code": bc, "sku": sk, "on_hand": closing[-1], "counted_on": last}))
    sup = np.tile([p.supplier for p in prods], nb)
    po = [(bc[i], sk[i], sup[i], q, idx[o].date(), idx[ex].date(), "received" if a < days else "open")
          for i, q, o, ex, a in orders if o >= days - 120]
    write("purchase_orders", pd.DataFrame(po, columns=["branch_code", "sku", "supplier_code", "quantity", "ordered_on", "expected_on", "status"]))
    mv = [(bc[i], sk[i], idx[t].date(), kind, sign * int(a[t, i])) for kind, a, sign in
          (("receipt", arrivals, 1), ("sale", sales, -1), ("waste", waste, -1))
          for t in range(days - 90, days) for i in np.flatnonzero(a[t])]
    write("inventory_movements", pd.DataFrame(mv, columns=["branch_code", "sku", "moved_on", "kind", "quantity"]))

    # ---- metas: mismo mes del año anterior con crecimiento comprometido
    m = daily.assign(month=pd.to_datetime(daily.sale_date).dt.to_period("M")).groupby(["branch_code", "month"]).net_sales.sum()
    rows = []
    first = pd.Period(start, "M") + 1
    for b in cp.branches:
        for per_ in pd.period_range(first, pd.Period(last, "M") + 3, freq="M"):
            ly = m.get((b.code, per_ - 12)) if per_ - 12 >= first else None
            base = ly * (1.045 + b.growth) if ly else m.get((b.code, per_))
            if base:
                rows.append((b.code, per_.start_time.date(), round(base * rng.uniform(0.97, 1.05), -2)))
    write("sales_targets", pd.DataFrame(rows, columns=["branch_code", "month", "amount"]))

    # ---- tickets, un archivo por año para acotar memoria
    n_tx = n_items = 0
    if cp.with_tickets:
        for y in sorted({d.year for d in idx[:days]}):
            sel = np.flatnonzero(idx[:days].year == y)
            tt, bb, pp = np.nonzero(S[sel])
            tt = sel[tt]
            u = S[tt, bb, pp]
            two = rng.binomial(u // 2, 0.3)
            reps = u - two
            row = np.repeat(np.arange(len(u)), reps)
            first_of = np.repeat(np.cumsum(reps) - reps, reps)
            qty = np.where(np.arange(len(row)) - first_of < np.repeat(two, reps), 2, 1)
            key = tt[row] * nb + bb[row]
            order = np.lexsort((rng.random(len(row)), key))
            row, qty, key = row[order], qty[order], key[order]
            new = np.r_[True, key[1:] != key[:-1]] | (rng.random(len(row)) < 1 / 1.9)
            tid = np.cumsum(new) - 1
            tkey = key[new]
            tday, tbr = tkey // nb, tkey % nb
            hour = np.zeros(len(tkey), np.int64)
            for b, br in enumerate(cp.branches):
                h = np.array(list(br.hours))
                pw = np.array(list(br.hours.values()))
                mask = tbr == b
                hour[mask] = rng.choice(h, mask.sum(), p=pw / pw.sum())
            day_col = idx.values.astype("datetime64[s]")
            at = day_col[tday] + (hour * 3600 + rng.integers(0, 3600, len(hour))).astype("timedelta64[s]")
            ip, it = pp[row], tt[row]
            up, ud = price[it, ip], np.round(price[it, ip] * disc[it, ip] / 100).astype(np.int64)
            line = qty * (up - ud)
            ref = [f"{bcodes[b]}-{y}-{i + 1:07d}" for i, b in enumerate(tbr)]
            tx = pd.DataFrame({"external_ref": ref, "branch_code": np.array(bcodes)[tbr], "kind": "sale", "sold_at": at,
                               "net_amount": np.bincount(tid, line).astype(np.int64) / 100})
            it_df = pd.DataFrame({"external_ref": np.array(ref, dtype=object)[tid], "sku": np.array(skus)[ip], "quantity": qty,
                                  "unit_price": up / 100, "discount_amount": qty * ud / 100, "net_amount": line / 100})
            rt, rb, rp = np.nonzero(ret[sel])
            rt = sel[rt]
            rq = ret[rt, rb, rp]
            ru, rd = price[rt, rp], np.round(price[rt, rp] * disc[rt, rp] / 100).astype(np.int64)
            rref = [f"{bcodes[b]}-{y}-R{i + 1:06d}" for i, b in enumerate(rb)]
            rn = -(rq * (ru - rd)) / 100
            tx = pd.concat([tx, pd.DataFrame({"external_ref": rref, "branch_code": np.array(bcodes)[rb], "kind": "return",
                                              "sold_at": day_col[rt] + np.timedelta64(12, "h"), "net_amount": rn})])
            it_df = pd.concat([it_df, pd.DataFrame({"external_ref": rref, "sku": np.array(skus)[rp], "quantity": -rq,
                                                    "unit_price": ru / 100, "discount_amount": -(rq * rd) / 100, "net_amount": rn})])
            write(f"transactions_{y}", tx)
            write(f"transaction_items_{y}", it_df)
            n_tx, n_items = n_tx + len(tx), n_items + len(it_df)

    lost = int((demand - S).sum())
    return {"company": cp.code, "daily_rows": len(daily), "transactions": n_tx, "items": n_items,
            "net_sales": round(float(net.sum()) / 100, 2), "units": int(S.sum()), "lost_units_pct": round(100 * lost / demand.sum(), 2),
            "stockout_rows_pct": round(100 * so.mean(), 2), "waste_pct": round(100 * waste.sum() / S.sum(), 2),
            "gross_margin_pct": round(100 * float((net.sum() - (S * co3).sum()) / net.sum()), 1)}
