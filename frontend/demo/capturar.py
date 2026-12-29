"""Guarda en `frontend/demo/datos` las respuestas de la API que usa la demostración web.

Uso, desde la raíz del proyecto: python frontend/demo/capturar.py
Conviene correrlo contra una copia de la base: iniciar sesión y generar reportes dejan registro en la auditoría.
"""
import json
import random
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parents[1]))
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import get_settings  # noqa: E402
from backend.app.main import app  # noqa: E402

DATOS, PARTES = AQUI / "datos", 256
cliente = TestClient(app, headers={"X-Requested-With": "horizonte"}, raise_server_exceptions=False)
partes: list[dict] = [{} for _ in range(PARTES)]
hechas = 0


def pares(q: dict) -> list[tuple[str, str]]:
    return [(k, str(v)) for k, vs in q.items() for v in (vs if isinstance(vs, list) else [vs]) if v not in (None, "")]


def clave(ruta: str, **q) -> str:
    """Misma forma que en `servidor.ts`: parámetros en orden, sin los vacíos."""
    p = sorted(pares(q))
    return ruta + ("?" + "&".join(f"{k}={v}" for k, v in p) if p else "")


def redondo(v):
    """Los decimales sobrantes triplican el tamaño y no se muestran."""
    if isinstance(v, float):
        return int(v) if v.is_integer() else float(f"{v:.9g}")
    if isinstance(v, dict):
        return {k: redondo(x) for k, x in v.items()}
    return [redondo(x) for x in v] if isinstance(v, list) else v


def pedir(ruta: str, cuerpo=None, **q):
    global hechas
    p = pares(q)
    url = "/api/v1" + quote(ruta) + ("?" + urlencode(p) if p else "")
    r = cliente.get(url) if cuerpo is None else cliente.post(url, json=cuerpo)
    hechas += 1
    if hechas % 500 == 0:
        print(hechas, ruta, flush=True)
    if r.status_code != 200:
        raise SystemExit(f"{r.status_code} {ruta} {q}: {r.text[:300]}")
    return r


def poner(k: str, dato):
    h = 2166136261
    for b in k.encode():
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    partes[h % PARTES][k] = redondo(dato)


def guardar(ruta: str, **q):
    d = pedir(ruta, **q).json()
    poner(clave(ruta, **q), d)
    return d


def escribir(nombre: str, dato):
    f = DATOS / nombre
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(dato if isinstance(dato, bytes) else json.dumps(dato, ensure_ascii=False, separators=(",", ":")).encode())


shutil.rmtree(DATOS, ignore_errors=True)
pedir("/auth/login", cuerpo={"email": "admin@demo.example", "password": get_settings().demo_password})
yo = guardar("/auth/me")
hoy = date.fromisoformat(yo["as_of"])
antes = lambda n: (hoy - timedelta(days=n)).isoformat()
sucursales, categorias = guardar("/branches"), guardar("/categories")
productos = guardar("/products", size=500)["items"]
for r in ("/users", "/jobs", "/scenarios", "/reports", "/data/entities", "/data/quality", "/data/imports", "/data/contents"):
    guardar(r)
for v in guardar("/models")["versions"]:
    for d in ("overall", "horizon", "branch", "category", "product", "month"):
        guardar("/models/metrics", run_id=v["run_id"], dimension=d)

# Un filtro a la vez: ninguno, cada sucursal, cada categoría y cada producto.
filtros = [{}] + [{"branch_ids": [b["id"]]} for b in sucursales] + [{"category_ids": [c["id"]]} for c in categorias] + [{"product_ids": [p["id"]]} for p in productos]
periodos = [{"date_from": d, "date_to": hoy.isoformat()} for d in (antes(6), antes(29), antes(89), antes(364), hoy.replace(day=1).isoformat())]
meses = guardar("/forecasts/targets")["months"]
bases = {}
for f in filtros:
    for r in ("/dashboard", "/inventory", "/forecasts/targets"):
        guardar(r, **f)
    for m in meses:
        guardar("/forecasts/targets", month=m, **f)
    for s in ("active", "all"):
        guardar("/alerts", status=s, **f)
    for h in (1, 7, 15, 30, 60, 90):
        guardar("/forecasts/sales", horizon=h, **f)
    for n in (41, 59, 89):
        guardar("/sales/daily", date_from=antes(n), date_to=hoy.isoformat(), **f)
    if not f or "branch_ids" in f:   # la precisión se mide por sucursal
        for a in (1, 7, 30):
            guardar("/forecasts/accuracy", lead=a, date_from=antes(89), date_to=hoy.isoformat(), **f)
    for h in (1, 7, 30, 90):
        guardar("/forecasts/demand", horizon=h, **f)
    for h in (7, 30, 90):
        poner(clave("/scenarios/simulate", horizon=h, **f), pedir("/scenarios/simulate", cuerpo={"horizon": h, **f}).json())
    for p in periodos:
        for c in ("year", "previous"):
            guardar("/sales/summary", compare=c, **p, **f)
        for g in ("daily", "weekly", "monthly"):
            guardar(f"/sales/{g}", **p, **f)
        for by in ("branch", "region", "category", "product", "hour", "weekday"):
            guardar("/sales/breakdown", by=by, **p, **f)
        guardar("/sales/heatmap", **p, **f)
        for by in ("branch", "category", "product"):
            guardar("/forecasts/profitability", by=by, horizon=30, **p, **f)
for x in productos:
    for h in (28, 30, 90):
        for f in filtros[:1 + len(sucursales)]:
            guardar(f"/forecasts/demand/{x['id']}", horizon=h, **f)

# El detalle de ventas va completo: el navegador lo filtra, ordena y pagina.
de_sucursal, de_sku = {b["name"]: b["id"] for b in sucursales}, {p["sku"]: p["id"] for p in productos}
for dias in (90, 365):
    filas, n = [], 1
    while True:
        r = pedir("/sales", page=n, size=500, date_from=antes(dias - 1), date_to=hoy.isoformat()).json()
        filas += r["items"]
        if n * 500 >= r["total"]:
            break
        n += 1
    escribir(f"ventas-{dias}.json", {
        "hasta": hoy.isoformat(), "dia": [(hoy - date.fromisoformat(x["sale_date"])).days for x in filas], "sucursal": [de_sucursal[x["branch"]] for x in filas], "producto": [de_sku[x["sku"]] for x in filas],
        "unidades": redondo([x["units_sold"] for x in filas]), "descuento": redondo([x["discount_amount"] for x in filas]), "neto": redondo([x["net_sales"] for x in filas]),
        "agotado": [i for i, x in enumerate(filas) if x["is_stockout"]]})

for e in pedir("/data/entities").json():
    escribir(f"archivos/plantilla_{e}.xlsx", pedir(f"/data/template/{e}").content)
for k in pedir("/reports").json()["kinds"]:
    for x in ("pdf", "xlsx", "csv"):
        escribir(f"archivos/{k['key']}.{x}", pedir("/reports/generate", cuerpo={"kind": k["key"], "format": x, "date_from": antes(89), "date_to": hoy.isoformat()}).content)
for n, d in enumerate(partes):
    escribir(f"r/{n}.json", d)

# Consultas al azar con su respuesta real. `revisar.mjs` exige que la demostración conteste lo mismo.
azar, casos = random.Random(7), []
for _ in range(60):
    f = azar.choice(filtros[:1 + len(sucursales) + len(categorias)] + azar.sample(filtros, 5))
    q = {"page": azar.choice([1, 2, 30]), "size": 20, "sort": azar.choice(["sale_date", "branch", "product", "units_sold", "discount_amount", "net_sales"]), "desc": azar.choice(["true", "false"]), **azar.choice(periodos), **f}
    casos.append(["GET", clave("/sales", **q), None, pedir("/sales", **q).json()])
for _ in range(60):
    v = lambda a, b: azar.choice([0, azar.randint(a, b)])
    b = {"horizon": azar.choice([7, 30, 90]), "price_pct": v(-30, 50), "discount_pct": v(0, 50), "growth_pct": v(-30, 50), "cost_pct": v(-30, 50), "hours_pct": v(-50, 50), "elasticity": round(azar.uniform(-3, 0), 1),
         "promo_budget": v(0, 50000), "supply_pct": azar.choice([None, 0, 60, 120]), "target": azar.choice([None, 0, 900000]), "name": None, **{"branch_ids": [], "category_ids": [], "product_ids": []}, **azar.choice(filtros)}
    casos.append(["POST", "/scenarios/simulate", b, pedir("/scenarios/simulate", cuerpo=b).json()])
(AQUI / "casos.json").write_text(json.dumps(casos, ensure_ascii=False), encoding="utf-8")
print(f"Listo: {hechas} respuestas, {len(casos)} casos de comprobación")
