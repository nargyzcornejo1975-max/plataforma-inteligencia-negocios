from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from ..deps import Ctx, filters, need, scoped
from ..models import Scenario
from ..services import analytics as an

router = APIRouter()
View = Annotated[Ctx, Depends(need("analytics.view"))]
Inv = Annotated[Ctx, Depends(need("inventory.view"))]
F = Annotated[an.Filters, Depends(filters)]
Horizon = Annotated[int, Query(ge=1, le=90)]
Page = Annotated[int, Query(ge=1)]
Size = Annotated[int, Query(ge=1, le=500)]


@router.get("/dashboard", tags=["tablero"])
def dashboard(ctx: View, f: F):
    return an.dashboard(ctx.db, f, "profitability.view" in ctx.permissions, "inventory.view" in ctx.permissions)


@router.get("/branches", tags=["catálogos"])
def branches(ctx: View):
    return an.rows(ctx.db, """SELECT b.id, b.code, b.name, b.profile, b.region_id, r.name AS region FROM branches b
        JOIN regions r ON r.company_id=b.company_id AND r.id=b.region_id
        WHERE b.is_active AND (CAST(:s AS bigint[]) IS NULL OR b.id = ANY(CAST(:s AS bigint[]))) ORDER BY b.id""", s=ctx.branch_ids)


@router.get("/products", tags=["catálogos"])
def products(ctx: View, q: str = "", category_id: int | None = None, page: Page = 1, size: Size = 100):
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    data = an.rows(ctx.db, """SELECT p.id, p.sku, p.name, p.category_id, c.name AS category, p.shelf_life_days, p.is_seasonal, count(*) OVER() AS total
        FROM products p JOIN categories c ON c.company_id=p.company_id AND c.id=p.category_id
        WHERE p.is_active AND (p.name ILIKE :q OR p.sku ILIKE :q) AND (CAST(:c AS bigint) IS NULL OR p.category_id=:c)
        ORDER BY p.sku LIMIT :n OFFSET :o""", q=like, c=category_id, n=size, o=(page - 1) * size)
    total = data[0]["total"] if data else 0
    for r in data:
        r.pop("total")
    return {"items": data, "total": total, "page": page, "size": size}


@router.get("/categories", tags=["catálogos"])
def categories(ctx: View):
    return an.rows(ctx.db, "SELECT id, code, name FROM categories ORDER BY id")


SORT = {"sale_date", "branch", "product", "units_sold", "net_sales", "discount_amount"}


@router.get("/sales", tags=["ventas"])
def sales(ctx: View, f: F, page: Page = 1, size: Size = 50, sort: str = "sale_date", desc: bool = True):
    if sort not in SORT:
        raise HTTPException(422, f"Orden no válido; use uno de: {', '.join(sorted(SORT))}")
    w, p = f.where()
    total = ctx.db.execute(text(f"SELECT count(*) FROM v_sales s WHERE {w}"), p).scalar()
    items = an.rows(ctx.db, f"""SELECT s.sale_date, s.branch, s.sku, s.product, s.category, s.units_sold::float8, s.gross_sales::float8,
        s.discount_amount::float8, s.returns_amount::float8, s.net_sales::float8, s.is_stockout FROM v_sales s WHERE {w}
        ORDER BY s.{sort} {'DESC' if desc else 'ASC'}, s.branch_id, s.product_id, s.sale_date LIMIT :n OFFSET :o""",
                    n=size, o=(page - 1) * size, **p)
    return {"items": items, "total": total, "page": page, "size": size}


@router.get("/sales/summary", tags=["ventas"])
def summary(ctx: View, f: F, compare: Literal["previous", "year"] = "year"):
    return an.sales_compare(ctx.db, f, compare)


@router.get("/sales/daily", tags=["ventas"])
def daily(ctx: View, f: F):
    return an.sales_series(ctx.db, f, "day")


@router.get("/sales/weekly", tags=["ventas"])
def weekly(ctx: View, f: F):
    return an.sales_series(ctx.db, f, "week")


@router.get("/sales/monthly", tags=["ventas"])
def monthly(ctx: View, f: F):
    return an.sales_series(ctx.db, f, "month")


@router.get("/sales/breakdown", tags=["ventas"])
def breakdown(ctx: View, f: F, by: Literal["branch", "region", "category", "product", "hour", "weekday"]):
    return an.breakdown(ctx.db, f, by)


@router.get("/sales/heatmap", tags=["ventas"])
def heat(ctx: View, f: F):
    return an.heatmap(ctx.db, f)


@router.get("/forecasts/sales", tags=["pronósticos"])
def fc_sales(ctx: View, f: F, horizon: Horizon = 30):
    return an.sales_forecast(ctx.db, f, horizon)


@router.get("/forecasts/accuracy", tags=["pronósticos"])
def fc_accuracy(ctx: View, f: F, lead: Annotated[int, Query(ge=1, le=60)] = 7):
    return an.forecast_accuracy(ctx.db, f, lead)


@router.get("/forecasts/demand", tags=["pronósticos"])
def fc_demand(ctx: View, f: F, horizon: Horizon = 30):
    return an.demand(ctx.db, f, horizon)


@router.get("/forecasts/demand/{product_id}", tags=["pronósticos"])
def fc_product(product_id: int, ctx: View, f: F, horizon: Horizon = 30):
    if not ctx.db.execute(text("SELECT 1 FROM products WHERE id=:i"), dict(i=product_id)).first():
        raise HTTPException(404, "Producto no encontrado")
    return an.demand_detail(ctx.db, f, product_id, horizon)


@router.get("/forecasts/targets", tags=["pronósticos"])
def fc_targets(ctx: View, f: F, month: date | None = None):
    return an.targets(ctx.db, f, month)


@router.get("/forecasts/profitability", tags=["pronósticos"])
def fc_profit(ctx: Annotated[Ctx, Depends(need("profitability.view"))], f: F,
              by: Literal["branch", "product", "category"] = "branch", horizon: Horizon = 30):
    return an.profitability(ctx.db, f, by, horizon)


@router.get("/inventory", tags=["inventario"])
def inventory(ctx: Inv, f: F):
    return an.inventory(ctx.db, f)


@router.get("/inventory/recommendations", tags=["inventario"])
def recommendations(ctx: Inv, f: F):
    r = an.inventory(ctx.db, f)
    r["rows"] = sorted((x for x in r["rows"] if x["suggested_qty"] > 0), key=lambda x: -x["revenue_at_risk"])
    return r


class ScenarioIn(BaseModel):
    name: str | None = Field(None, max_length=150, description="Si se indica, el escenario se guarda")
    horizon: int = Field(30, ge=1, le=90)
    price_pct: float = Field(0, ge=-50, le=100)
    discount_pct: float = Field(0, ge=0, le=80)
    growth_pct: float = Field(0, ge=-80, le=200)
    cost_pct: float = Field(0, ge=-50, le=100)
    hours_pct: float = Field(0, ge=-50, le=50)
    supply_pct: float | None = Field(None, ge=0, le=300, description="Inventario disponible como % de la demanda base")
    promo_budget: float = Field(0, ge=0, le=1e9)
    elasticity: float = Field(-1.0, ge=-5, le=0)
    hours_elasticity: float = Field(0.5, ge=0, le=1)
    target: float | None = Field(None, ge=0, le=1e12)
    branch_ids: list[int] | None = None
    product_ids: list[int] | None = None
    category_ids: list[int] | None = None


@router.post("/scenarios/simulate", tags=["escenarios"])
def simulate(b: ScenarioIn, ctx: Annotated[Ctx, Depends(need("scenarios.run", "profitability.view"))]):
    f = scoped(ctx, None, None, b.branch_ids, b.product_ids, b.category_ids)
    r = an.simulate(ctx.db, f, b.model_dump(exclude={"name", "branch_ids", "product_ids", "category_ids"}))
    t = r["total"]
    if t is None:
        raise HTTPException(409, "Aún no hay pronósticos; entrene los modelos primero")
    if b.target:
        t |= {"target": b.target, "attainment_pct": 100 * t["revenue"] / b.target, "base_attainment_pct": 100 * t["base_revenue"] / b.target}
    if b.name:
        ctx.db.add(Scenario(company_id=ctx.company_id, name=b.name, inputs=b.model_dump(), results=t, created_by=ctx.user_id))
        ctx.db.commit()
    return r


@router.get("/scenarios", tags=["escenarios"])
def scenarios(ctx: Annotated[Ctx, Depends(need("scenarios.run"))]):
    # Con alcance limitado solo se ven los propios: los ajenos pueden incluir otras sucursales.
    return an.rows(ctx.db, """SELECT id, name, inputs, results, created_at FROM scenarios WHERE :all OR created_by=:u
        ORDER BY id DESC LIMIT 50""", all=ctx.branch_ids is None, u=ctx.user_id)
