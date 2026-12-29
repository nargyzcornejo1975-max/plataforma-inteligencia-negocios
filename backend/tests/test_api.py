"""API, seguridad, aislamiento entre empresas, indicadores, importación y tareas."""
import io
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import text

from backend.app.config import get_settings
from backend.app.db import owner_engine, tenant_session
from backend.app.services.analytics import required_daily
from backend.app.services.reports import safe

V, H = "/api/v1", {"X-Requested-With": "horizonte"}
ADMIN, SUR, VIEWER, MODA, SUPER = "admin@demo.example", "sur@demo.example", "consulta@demo.example", "admin@moda.example", "superadmin@demo.example"


def ok(r, code=200):
    assert r.status_code == code, r.text
    return r.json()


# ---------------------------------------------------------------- autenticación
def test_requires_login_and_generic_error(data):
    from backend.app.main import app
    c = TestClient(app)
    assert c.get(f"{V}/dashboard").status_code == 401
    a = c.post(f"{V}/auth/login", json={"email": "nadie@demo.example", "password": "x"})
    b = c.post(f"{V}/auth/login", json={"email": ADMIN, "password": "x"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()
    assert c.get(f"{V}/dashboard", headers={"Authorization": "Bearer a.b.c"}).status_code == 401


def test_cookie_session_csrf_and_logout_revokes(data):
    from backend.app.main import app
    c = TestClient(app)
    r = c.post(f"{V}/auth/login", json={"email": "direccion@demo.example", "password": get_settings().demo_password})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert c.get(f"{V}/auth/me").status_code == 200
    assert c.post(f"{V}/auth/logout").status_code == 403          # sin encabezado propio: posible CSRF
    token = c.cookies["hz_session"]
    assert c.post(f"{V}/auth/logout", headers=H).status_code == 200
    assert TestClient(app).get(f"{V}/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_lockout_after_five_failures(data):
    from backend.app.main import app
    c, who = TestClient(app), "inventarios@demo.example"
    for _ in range(5):
        assert c.post(f"{V}/auth/token", json={"email": who, "password": "mala"}).status_code == 401
    assert c.post(f"{V}/auth/token", json={"email": who, "password": get_settings().demo_password}).status_code == 401


def test_passwords_are_hashed(data):
    with owner_engine().connect() as c:
        assert all(h.startswith("$argon2id$") for h in c.execute(text("SELECT password_hash FROM users")).scalars())


# ---------------------------------------------------------------- aislamiento
def test_every_tenant_table_has_rls(data):
    with owner_engine().connect() as c:
        bad = c.execute(text("""SELECT c.relname FROM pg_class c JOIN pg_attribute a ON a.attrelid=c.oid AND a.attname='company_id' AND NOT a.attisdropped
            WHERE c.relkind='r' AND c.relnamespace='public'::regnamespace AND NOT c.relrowsecurity""")).scalars().all()
        su = c.execute(text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=:r"), dict(r=get_settings().db_app_user)).scalar()
    assert bad == [] and su is False


def test_rls_blocks_reads_and_writes_across_companies(data):
    cafe, moda = data["CAFE-DEMO"]["id"], data["MODA-DEMO"]["id"]
    with tenant_session(moda) as db:
        assert db.execute(text("SELECT count(*) FROM daily_sales WHERE company_id=:c"), dict(c=cafe)).scalar() == 0
        assert db.execute(text("SELECT count(*) FROM v_sales WHERE company_id=:c"), dict(c=cafe)).scalar() == 0
        assert db.execute(text("UPDATE products SET name='x' WHERE company_id=:c"), dict(c=cafe)).rowcount == 0
        db.commit()         # tras un commit la sesión sigue limitada a su empresa
        assert db.execute(text("SELECT count(DISTINCT company_id) FROM branches")).scalar() == 1
        with pytest.raises(Exception, match="row-level security"):
            db.execute(text("INSERT INTO categories (company_id, code, name) VALUES (:c,'X','X')"), dict(c=cafe))
    with tenant_session(None) as db:
        assert db.execute(text("SELECT count(*) FROM daily_sales")).scalar() == 0


def test_api_isolation_between_companies(login):
    a, m = login(ADMIN), login(MODA)
    ab, mb = ({b["id"] for b in ok(c.get(f"{V}/branches"))} for c in (a, m))
    assert ab and mb and not ab & mb
    pid = ok(a.get(f"{V}/products"))["items"][0]["id"]
    assert m.get(f"{V}/forecasts/demand/{pid}").status_code == 404
    assert ok(m.get(f"{V}/sales", params={"branch_ids": list(ab)}))["total"] == 0
    other = ok(a.get(f"{V}/auth/me"))["company"]["id"]
    assert ok(m.get(f"{V}/auth/me", headers={"X-Company-Id": str(other)}))["company"]["code"] == "MODA-DEMO"   # solo el superadministrador cambia de empresa


def test_superadmin_can_switch(login, data):
    s = login(SUPER)
    for code in ("CAFE-DEMO", "MODA-DEMO"):
        assert ok(s.get(f"{V}/auth/me", headers={"X-Company-Id": str(data[code]["id"])}))["company"]["code"] == code
    assert s.get(f"{V}/auth/me", headers={"X-Company-Id": "99999"}).status_code == 404


def test_branch_scope(login):
    all_b = ok(login(ADMIN).get(f"{V}/branches"))
    c = login(SUR)
    mine = ok(c.get(f"{V}/branches"))
    assert [b["code"] for b in mine] == ["SUR"]
    other = next(b["id"] for b in all_b if b["code"] == "CENTRO")
    assert c.get(f"{V}/sales/daily", params={"branch_ids": [other]}).status_code == 403
    assert {r["branch"] for r in ok(c.get(f"{V}/sales"))["items"]} == {"Sucursal Sur"}
    assert [r["name"] for r in ok(c.get(f"{V}/sales/breakdown", params={"by": "branch"}))] == ["Sucursal Sur"]
    assert ok(c.get(f"{V}/dashboard"))["margin"] is None


@pytest.mark.parametrize("who,method,path,code", [
    (VIEWER, "get", "/dashboard", 200), (VIEWER, "get", "/forecasts/profitability", 403), (VIEWER, "get", "/inventory", 403), (VIEWER, "get", "/models", 403),
    (VIEWER, "post", "/models/train", 403), (VIEWER, "get", "/users", 403), (VIEWER, "get", "/reports", 403), (SUR, "get", "/forecasts/profitability", 403),
    (SUR, "get", "/data/imports", 403), (SUR, "get", "/users", 403), (ADMIN, "get", "/users", 200), ("analista@demo.example", "get", "/users", 403)])
def test_permission_matrix(login, who, method, path, code):
    assert getattr(login(who), method)(V + path).status_code == code


# ---------------------------------------------------------------- indicadores
def test_totals_agree_everywhere(login, data):
    c, cid = login(ADMIN), data["CAFE-DEMO"]["id"]
    end = date.fromisoformat(ok(c.get(f"{V}/auth/me"))["as_of"])
    p = {"date_from": str(end - timedelta(days=59)), "date_to": str(end)}
    s = ok(c.get(f"{V}/sales/summary", params=p))["current"]
    with owner_engine().connect() as k:
        q = dict(c=cid, a=p["date_from"], b=p["date_to"])
        raw = float(k.execute(text("SELECT sum(net_sales) FROM daily_sales WHERE company_id=:c AND sale_date BETWEEN :a AND :b"), q).scalar())
        tk = k.execute(text("SELECT count(*), sum(net_amount) FROM transactions WHERE company_id=:c AND kind='sale' AND sold_at::date BETWEEN :a AND :b"), q).one()
    assert s["net_sales"] == pytest.approx(raw)
    assert s["net_sales"] == pytest.approx(s["gross_sales"] - s["discounts"] - s["returns"])
    assert s["transactions"] == tk[0] and s["avg_ticket"] == pytest.approx(float(tk[1]) / tk[0])
    for by in ("branch", "region", "category", "product", "weekday"):
        assert sum(r["net_sales"] for r in ok(c.get(f"{V}/sales/breakdown", params={**p, "by": by}))) == pytest.approx(raw), by
    assert sum(r["net_sales"] for r in ok(c.get(f"{V}/sales/breakdown", params={**p, "by": "hour"}))) == pytest.approx(float(tk[1]))
    for g in ("daily", "weekly", "monthly"):
        assert sum(r["net_sales"] for r in ok(c.get(f"{V}/sales/{g}", params=p))) == pytest.approx(raw)


def test_filters_partition_the_total(login):
    c = login(ADMIN)
    total = ok(c.get(f"{V}/sales/summary"))["current"]
    cats = ok(c.get(f"{V}/categories"))
    parts = [ok(c.get(f"{V}/sales/summary", params={"category_ids": [x["id"]]}))["current"] for x in cats]
    assert sum(x["net_sales"] for x in parts) == pytest.approx(total["net_sales"])
    assert sum(x["transactions"] for x in parts) >= total["transactions"]      # un ticket puede incluir varias categorías


def test_pagination_sort_and_bad_input(login):
    c = login(ADMIN)
    a, b = (ok(c.get(f"{V}/sales", params={"size": 20, "page": p, "sort": "net_sales"})) for p in (1, 2))
    assert a["items"][-1]["net_sales"] >= b["items"][0]["net_sales"] and len(a["items"]) == 20
    assert c.get(f"{V}/sales", params={"sort": "id; DROP TABLE users"}).status_code == 422
    assert c.get(f"{V}/sales", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}).status_code == 422
    assert ok(c.get(f"{V}/products", params={"q": "' OR 1=1 --"}))["total"] == 0
    assert ok(c.get(f"{V}/products", params={"q": "%"}))["total"] == 0


def test_required_daily_edge_cases():
    assert required_daily(1000, 400, 6) == 100
    assert required_daily(0, 400, 6) is None and required_daily(None, 1, 6) is None
    assert required_daily(1000, 400, 0) is None
    assert required_daily(1000, 1200, 0) == 0


def test_without_models_views_answer_empty(login):
    c = login(ADMIN)            # la empresa CAFE de prueba no tiene modelos
    assert ok(c.get(f"{V}/forecasts/sales"))["run"] is None
    assert ok(c.get(f"{V}/dashboard"))["next30"] == 0
    assert c.post(f"{V}/scenarios/simulate", json={}).status_code == 409


# ---------------------------------------------------------------- pronósticos en la API
def test_targets_follow_formulas(trained, login):
    t = ok(login(MODA).get(f"{V}/forecasts/targets"))
    for r in [*t["rows"], t["total"]]:
        assert r["projected_close"] == pytest.approx(r["actual"] + r["forecast_remaining"])
        assert r["projected_attainment_pct"] == pytest.approx(100 * r["projected_close"] / r["target"])
        assert r["gap"] == pytest.approx(r["projected_close"] - r["target"])
        assert 0 < r["probability"] < 1 and r["samples"] >= 20
        assert r["close_lower"] <= r["projected_close"] <= r["close_upper"]
        assert r["required_daily"] == pytest.approx(max(0, r["target"] - r["actual"]) / r["days_left"])
    for k in ("actual", "forecast_remaining", "target"):
        assert sum(r[k] for r in t["rows"]) == pytest.approx(t["total"][k], abs=0.05)


def test_forecast_totals_match_between_models(trained, login):
    c = login(MODA)
    a = ok(c.get(f"{V}/forecasts/sales", params={"horizon": 30}))["totals"]["predicted"]
    ids = [x["id"] for x in ok(c.get(f"{V}/categories"))]
    assert ok(c.get(f"{V}/forecasts/sales", params={"horizon": 30, "category_ids": ids}))["totals"]["predicted"] == pytest.approx(a, abs=0.05)
    assert sum(r["revenue"] for r in ok(c.get(f"{V}/forecasts/demand", params={"horizon": 30}))["rows"]) == pytest.approx(a, abs=0.05)
    acc = ok(c.get(f"{V}/forecasts/accuracy", params={"lead": 7}))
    assert acc["rows"] and all(r["horizon"] >= 7 for r in acc["rows"])
    # La precisión se mide por sucursal: los filtros de categoría y producto no se aplican
    pid = ok(c.get(f"{V}/forecasts/demand", params={"horizon": 30}))["rows"][0]["id"]
    for extra in ({"category_ids": ids[:1]}, {"product_ids": [pid]}):
        assert ok(c.get(f"{V}/forecasts/accuracy", params={"lead": 7, **extra})) == acc


def test_scenario_neutral_and_supply_cap(trained, login):
    c = login(MODA)
    n = ok(c.post(f"{V}/scenarios/simulate", json={}))["total"]
    assert n["revenue"] == pytest.approx(n["base_revenue"]) and n["margin"] == pytest.approx(n["base_margin"])
    x = ok(c.post(f"{V}/scenarios/simulate", json={"price_pct": 10, "elasticity": -1.5, "supply_pct": 50, "promo_budget": 100}))["total"]
    assert x["units"] == pytest.approx(0.5 * x["base_units"]) and x["revenue"] == pytest.approx(0.55 * x["base_revenue"])
    assert x["margin_after_promo"] == pytest.approx(x["margin"] - 100)
    assert c.post(f"{V}/scenarios/simulate", json={"price_pct": 9999}).status_code == 422


def test_inventory_policy(trained, login):
    r = ok(login(MODA).get(f"{V}/inventory"))
    assert r["rows"]
    for x in r["rows"]:
        assert x["reorder_point"] >= x["demand_lead"] and x["suggested_qty"] >= 0 and float(x["suggested_qty"]).is_integer()
        if x["status"] == "critico":
            assert x["shortfall_units"] > 0


def test_model_activation_rollback_and_job_queue(trained, login, data):
    from automation.worker import step
    c, cid = login(MODA), data["MODA-DEMO"]["id"]
    vs = ok(c.get(f"{V}/models"))["versions"]
    assert {v["task"] for v in vs if v["status"] == "active"} == {"branch_sales", "product_demand"}
    r1, r2 = (ok(c.post(f"{V}/forecasts/generate"), 202) for _ in range(2))
    assert r1["created"] and not r2["created"] and r1["job_id"] == r2["job_id"]        # sin tareas duplicadas
    while step():
        pass
    done = {j["kind"]: j for j in ok(c.get(f"{V}/jobs"))}
    assert done["forecast"]["status"] == "done" and done["alerts"]["status"] == "done", done
    with owner_engine().connect() as k:
        assert k.execute(text("SELECT count(*) FROM forecast_runs WHERE company_id=:c AND is_current"), dict(c=cid)).scalar() == 2
    mid = next(v["id"] for v in vs if v["task"] == "branch_sales")
    ok(c.post(f"{V}/models/{mid}/deactivate"))
    assert c.post(f"{V}/forecasts/generate").status_code == 409
    ok(c.post(f"{V}/models/{mid}/activate"))
    assert sum(v["status"] == "active" for v in ok(c.get(f"{V}/models"))["versions"]) == 2
    assert login(ADMIN).post(f"{V}/models/{mid}/activate").status_code == 404          # modelo de otra empresa
    for a in ok(c.get(f"{V}/alerts")):
        assert a["reason"] and a["recommendation"]


# ---------------------------------------------------------------- importación
def upload(c, name, content, entity="daily_sales"):
    return c.post(f"{V}/data/import", files={"file": (name, content)}, data={"entity": entity})


def run_import(c, name, content, entity="daily_sales"):
    u = ok(upload(c, name, content, entity), 201)
    v = ok(c.post(f"{V}/data/import/{u['id']}/validate", json={"mapping": u["mapping"]}))
    return u, v


CSV = """Fecha;Sucursal;SKU;Unidades;Venta bruta;Descuento
2026-07-20;CENTRO;HOT-01;10;"1,000.50";100.25
2026-07-20;CENTRO;HOT-01;10;"1,000.50";100.25
21/07/2026;CENTRO;HOT-02;5;300;
2026-07-20;NOEXISTE;HOT-01;1;10;0
2026-07-20;CENTRO;HOT-03;-4;10;0
2026-07-20;CENTRO;HOT-04;;10;0
2099-01-01;CENTRO;HOT-04;1;10;0
2026-07-20;CENTRO;HOT-05;1;10;50
"""


def test_import_validates_and_is_idempotent(login, data):
    c, cid = login(ADMIN), data["CAFE-DEMO"]["id"]
    u, v = run_import(c, "ventas.csv", CSV.encode())
    assert u["mapping"]["sale_date"] == "Fecha" and u["mapping"]["gross_sales"] == "Venta bruta"
    assert v["rows_total"] == 8 and v["rows_valid"] == 2 and v["rows_rejected"] == 5 and v["quality"]["exact_duplicates"] == 1
    assert {e["row"] for e in v["errors"]} == {5, 6, 7, 8, 9}

    def state():
        with owner_engine().connect() as k:
            return k.execute(text("SELECT count(*), sum(net_sales) FROM daily_sales WHERE company_id=:c"), dict(c=cid)).one()
    before = state()
    r = ok(c.post(f"{V}/data/import/{u['id']}/confirm"))
    assert (r["rows_inserted"], r["rows_updated"]) == (2, 0)
    after = state()
    assert after[0] == before[0] + 2 and float(after[1] - before[1]) == pytest.approx(1000.50 - 100.25 + 300)
    assert c.post(f"{V}/data/import/{u['id']}/confirm").status_code == 409
    u2, _ = run_import(c, "ventas.csv", CSV.encode())
    assert u2["previous_import"]["id"] == u["id"]
    r2 = ok(c.post(f"{V}/data/import/{u2['id']}/confirm"))
    assert (r2["rows_inserted"], r2["rows_updated"]) == (0, 2) and state() == after


def test_import_excel_targets(login):
    wb = Workbook()
    wb.active.append(["Mes", "Sucursal", "Meta"])
    wb.active.append([date(2027, 6, 15), "SUR", 123456.78])
    b = io.BytesIO()
    wb.save(b)
    c = login(ADMIN)
    u, v = run_import(c, "metas.xlsx", b.getvalue(), "sales_targets")
    assert v["rows_valid"] == 1
    ok(c.post(f"{V}/data/import/{u['id']}/confirm"))
    with owner_engine().connect() as k:
        assert str(k.execute(text("SELECT amount FROM sales_targets WHERE month='2027-06-01'")).scalar()) == "123456.78"


@pytest.mark.parametrize("name,content", [("x.exe", b"MZ"), ("x.xlsx", b"no es zip"), ("x.csv", b""), ("x.csv", b"solo,encabezado\n"), ("x.csv", b"a,a\n1,2\n")])
def test_import_rejects_bad_files(login, name, content):
    assert upload(login(ADMIN), name, content).status_code == 422


def test_import_path_traversal_and_other_company(login):
    u = ok(upload(login(ADMIN), "../../../evil.csv", CSV.encode()), 201)
    assert login(MODA).post(f"{V}/data/import/{u['id']}/validate", json={"mapping": u["mapping"]}).status_code == 404
    assert ok(login(ADMIN).get(f"{V}/data/imports"))[0]["filename"] == "evil.csv"


# ---------------------------------------------------------------- reportes y usuarios
@pytest.mark.parametrize("kind", ["ejecutivo", "ventas", "productos", "pronostico", "demanda", "cumplimiento", "inventario", "rentabilidad"])
def test_reports_in_three_formats(trained, login, kind):
    c = login(MODA)
    for fmt, magic in (("xlsx", b"PK"), ("csv", b"\xef\xbb\xbf"), ("pdf", b"%PDF")):
        r = c.post(f"{V}/reports/generate", json={"kind": kind, "format": fmt})
        assert r.status_code == 200 and r.content.startswith(magic) and len(r.content) > 100, (kind, fmt, r.text[:200])
        if fmt == "xlsx":
            assert "SINTÉTICOS" in load_workbook(io.BytesIO(r.content))["Resumen"]["A2"].value


def test_reports_agree_with_the_api_and_excel_totals_have_values(trained, login):
    c = login(MODA)
    want = ok(c.get(f"{V}/sales/summary"))["current"]
    r = c.post(f"{V}/reports/generate", json={"kind": "ejecutivo", "format": "xlsx"})
    formulas, shown = load_workbook(io.BytesIO(r.content)), load_workbook(io.BytesIO(r.content), data_only=True)
    assert len(formulas["Resumen"]._charts) == 3
    ws = shown["Productos"]
    head = {x.value: x.column for x in ws[6]}
    body = [row for row in ws.iter_rows(min_row=7) if row[0].value and row[0].value != "Total de lo visible"]
    last = 7 + len(body)
    net = head["Ventas netas"]
    assert formulas["Productos"].cell(last, net).value.startswith("=SUBTOTAL(109,")
    assert ws.cell(last, net).value == pytest.approx(want["net_sales"], abs=.01) == pytest.approx(sum(x[net - 1].value for x in body), abs=.5)
    assert sum(x[head["Participación"] - 1].value for x in body) == pytest.approx(1, abs=.001)       # fracción, no puntos


def test_reports_hide_costs_without_permission(trained, login):
    from backend.app.db import tenant_session
    from backend.app.services import reports as rp
    cid = ok(login(MODA).get(f"{V}/auth/me"))["company"]["id"]
    with tenant_session(cid) as db:
        today = rp.an.as_of(db)
        R = rp.compose(db, rp.an.Filters(today.replace(day=1), today), "ejecutivo", set(), "X", True)
    assert not [k for k in R.kpis if "argen" in k[0]] and not [c for s in R.sections for c in s.cols if "argen" in c.label]


def test_data_contents_and_templates_can_be_imported(login):
    c = login(ADMIN)
    assert {x["name"]: x["rows"] for x in ok(c.get(f"{V}/data/contents"))}["Ventas diarias"] == ok(c.get(f"{V}/data/quality"))["rows"]
    for ent in ok(c.get(f"{V}/data/entities")):
        wb = load_workbook(io.BytesIO(c.get(f"{V}/data/template/{ent}").content))
        code, sku = wb["LEEME"]["A8"].value, wb["LEEME"]["D8"].value
        fill = {"date": "2026-01-01", "qty": 3, "money": 10}
        from data_engineering.importer import ENTITIES
        wb["Datos"].append([code if k == "branch_code" else sku if k == "sku" else fill[x[1]] for k, x in ENTITIES[ent]["fields"].items()])
        b = io.BytesIO()
        wb.save(b)
        u = ok(upload(c, "p.xlsx", b.getvalue(), ent), 201)
        assert None not in u["mapping"].values() and u["rows_total"] == 1, u
        v = ok(c.post(f"{V}/data/import/{u['id']}/validate", json={"mapping": u["mapping"]}))
        assert v["rows_valid"] == 1, v
    assert c.get(f"{V}/data/template/otra").status_code == 404
    assert login(VIEWER).get(f"{V}/data/contents").status_code == 403


def test_message_when_database_is_down(monkeypatch):
    from fastapi.testclient import TestClient
    from psycopg import OperationalError as Down
    from sqlalchemy.exc import OperationalError
    from backend.app import main

    def boom():
        raise OperationalError("SELECT 1", {}, Down("connection refused"))
    monkeypatch.setattr(main, "app_engine", boom)
    r = TestClient(main.app).get("/health")
    assert r.status_code == 503 and "Abrir Antela" in r.json()["detail"]


def test_spreadsheet_formula_injection_is_neutralized():
    assert safe("=HYPERLINK(1)") == "'=HYPERLINK(1)" and safe("Café") == "Café" and safe(-5.123) == -5.12


def test_user_admin(login):
    c = login(ADMIN)
    b = {"email": "nueva@demo.example", "full_name": "Persona Nueva", "role": "branch_manager", "password": "una-clave-larga"}
    assert c.post(f"{V}/users", json=b).status_code == 422                          # falta sucursal
    assert c.post(f"{V}/users", json={**b, "role": "superadmin"}).status_code == 422
    foreign = ok(login(MODA).get(f"{V}/branches"))[0]["id"]
    assert c.post(f"{V}/users", json={**b, "branch_ids": [foreign]}).status_code == 422
    uid = ok(c.post(f"{V}/users", json={**b, "branch_ids": [ok(c.get(f"{V}/branches"))[0]["id"]]}), 201)["id"]
    assert c.post(f"{V}/users", json={**b, "branch_ids": [1]}).status_code == 409
    assert login(MODA).patch(f"{V}/users/{uid}", json={"is_active": False}).status_code == 404
    ok(c.patch(f"{V}/users/{uid}", json={"is_active": False}))


def test_interrupted_job_recovers_on_restart(data):
    """Una tarea cortada por un apagado vuelve a la cola al reiniciar, salvo que otro proceso siga activo."""
    from sqlalchemy import text

    from automation.worker import attach
    from backend.app.db import owner_engine
    cid = data["CAFE-DEMO"]["id"]
    with owner_engine().begin() as c:
        c.execute(text("DELETE FROM jobs WHERE company_id=:c AND status IN ('queued','running')"), dict(c=cid))
        jid = c.scalar(text("INSERT INTO jobs (company_id, kind, status, started_at, attempts) VALUES (:c,'monitor','running',now(),1) RETURNING id"), dict(c=cid))

    def status():
        with owner_engine().connect() as c:
            return c.scalar(text("SELECT status FROM jobs WHERE id=:i"), dict(i=jid))
    first = attach()
    try:
        assert status() == "queued"
        with owner_engine().begin() as c:
            c.execute(text("UPDATE jobs SET status='running' WHERE id=:i"), dict(i=jid))
        second = attach()
        second.invalidate(), second.close()
        assert status() == "running"
    finally:
        first.invalidate(), first.close()
        with owner_engine().begin() as c:
            c.execute(text("DELETE FROM jobs WHERE id=:i"), dict(i=jid))
