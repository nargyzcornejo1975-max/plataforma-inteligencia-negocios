"""Genera y carga los datos sintéticos. Uso: python -m data_engineering.load [--reset] [--skip-generate] [--skip-tickets]"""
import argparse
import io
import time
from pathlib import Path

import pandas as pd

from backend.app.access import seed_access
from backend.app.config import ROOT, get_settings
from backend.app.db import owner_engine

from .generator import generate
from .profiles import PROFILES

SYN = ROOT / "data" / "synthetic"


def copy_df(cur, table: str, df: pd.DataFrame):
    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N")
    with cur.copy(f"COPY {table} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv, NULL '\\N')") as cp:
        cp.write(buf.getvalue())


def load_company(cur, profile, folder: Path, tickets: bool = True):
    read = lambda n: pd.read_csv(folder / f"{n}.csv")
    cid = cur.execute("""INSERT INTO companies (code, name, industry, currency, timezone, is_synthetic)
                         VALUES (%s,%s,%s,'MXN','America/Mexico_City',true) RETURNING id""",
                      (profile.code, profile.name, profile.industry)).fetchone()[0]
    maps: dict[str, dict] = {}

    def put(table, df, refs=(), key=None):
        """refs: (columna con código, tabla de origen, columna id). Un código desconocido aborta la carga."""
        for col, src, target in refs:
            ids = df[col].map(maps[src])
            if (ids.isna() & df[col].notna()).any():
                raise ValueError(f"{table}: códigos sin correspondencia en {col}")
            df = df.drop(columns=col).assign(**{target: ids.astype("Int64")})
        copy_df(cur, table, df.assign(company_id=cid))
        if key:
            maps[table] = dict(cur.execute(f"SELECT {key}, id FROM {table} WHERE company_id=%s", (cid,)).fetchall())

    br, pr = ("branch_code", "branches", "branch_id"), ("sku", "products", "product_id")
    put("regions", read("regions"), key="code")
    put("branches", read("branches"), [("region_code", "regions", "region_id")], "code")
    put("categories", read("categories"), key="code")
    put("suppliers", read("suppliers"), key="code")
    prods = read("products").astype({c: "Int64" for c in ("shelf_life_days", "season_from", "season_to")})
    put("products", prods, [("category_code", "categories", "category_id"), ("supplier_code", "suppliers", "supplier_id")], "sku")
    put("product_prices", read("product_prices"), [pr, br])
    put("product_costs", read("product_costs"), [pr])
    put("promotions", read("promotions"), key="code")
    put("promotion_products", read("promotion_products"), [("promotion_code", "promotions", "promotion_id"), pr])
    for t in ("calendar_events", "weather_data", "operating_hours", "sales_targets"):
        put(t, read(t), [br])
    put("daily_sales", read("daily_sales").assign(source="synthetic"), [br, pr])
    put("inventory", read("inventory"), [br, pr])
    put("inventory_movements", read("inventory_movements"), [br, pr])
    put("purchase_orders", read("purchase_orders"), [br, pr, ("supplier_code", "suppliers", "supplier_id")])
    if tickets:
        for f in sorted(folder.glob("transactions_*.csv")):
            y = f.stem.rsplit("_", 1)[1]
            tx, items = read(f"transactions_{y}"), read(f"transaction_items_{y}")
            base = cur.execute("SELECT coalesce(max(id),0) FROM transactions").fetchone()[0]
            tx.insert(0, "id", range(base + 1, base + 1 + len(tx)))
            items["transaction_id"] = items.external_ref.map(pd.Series(tx.id.values, index=tx.external_ref))
            put("transactions", tx, [br])
            put("transaction_items", items.drop(columns="external_ref"), [pr])
            cur.execute("SELECT setval(pg_get_serial_sequence('transactions','id'), (SELECT max(id) FROM transactions))")
    cur.execute("""INSERT INTO system_settings (company_id, key, value) VALUES
        (%s,'inventory','{"service_level": 0.95, "excess_days": 45}'),
        (%s,'schedule','{"forecast": "02:00", "alerts": "03:00", "monitor": "03:30", "retrain_weekday": 6, "retrain": "04:00"}')""",
                (cid, cid))
    return cid


def check_totals(cur, cid: int, tickets: bool):
    """Totales de control: los tickets deben cuadrar al centavo con las ventas diarias."""
    d = cur.execute("SELECT count(*), sum(net_sales), sum(units_sold-units_returned) FROM daily_sales WHERE company_id=%s", (cid,)).fetchone()
    if tickets:
        t = cur.execute("SELECT sum(net_amount), sum(quantity) FROM transaction_items WHERE company_id=%s", (cid,)).fetchone()
        h = cur.execute("SELECT sum(net_amount) FROM transactions WHERE company_id=%s", (cid,)).fetchone()
        if not (d[1] == t[0] == h[0] and d[2] == t[1]):
            raise ValueError(f"Totales no cuadran: diario={d} partidas={t} tickets={h}")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="borra y recarga SOLO empresas marcadas como sintéticas")
    ap.add_argument("--skip-generate", action="store_true")
    ap.add_argument("--skip-tickets", action="store_true")
    a = ap.parse_args()
    raw = owner_engine().raw_connection()
    try:
        cur = raw.cursor()
        for code, prof in PROFILES.items():
            row = cur.execute("SELECT id, is_synthetic FROM companies WHERE code=%s", (code,)).fetchone()
            if row and not a.reset:
                print(f"{code}: ya cargada; use --reset para regenerarla.")
                continue
            if row:
                if not row[1]:
                    raise SystemExit(f"{code} no está marcada como sintética; no se borra.")
                # Las tablas grandes primero: en cascada, cada producto recorrería todos los renglones de ticket.
                for t in ("transaction_items", "transactions", "demand_forecasts", "forecasts", "daily_sales"):
                    cur.execute(f"DELETE FROM {t} WHERE company_id=%s", (row[0],))
                cur.execute("DELETE FROM companies WHERE id=%s", (row[0],))
            t = time.time()
            if not a.skip_generate:
                print(generate(prof, get_settings().synthetic_seed, SYN / code))
            cid = load_company(cur, prof, SYN / code, not a.skip_tickets)
            n, net, _ = check_totals(cur, cid, not a.skip_tickets)
            print(f"{code}: {n} filas diarias, ventas netas {net:,.2f}; totales cuadrados ({time.time() - t:.0f} s)")
        seed_access(cur)
        raw.commit()
        raw.driver_connection.autocommit = True
        cur.execute("ANALYZE")
    finally:
        raw.close()


if __name__ == "__main__":
    main()
