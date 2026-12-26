import hashlib
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import text

from data_engineering import importer

from ..config import ROOT, get_settings
from ..deps import Ctx, RateLimit, filters, need, scoped
from ..models import DataImport, Report
from ..services import analytics as an
from ..services import reports as rp
from ..services.jobs import KINDS, enqueue

router = APIRouter()
UPLOADS = ROOT / "data" / "raw" / "uploads"
View = Annotated[Ctx, Depends(need("analytics.view"))]
Import = Annotated[Ctx, Depends(need("data.import"))]
Models = Annotated[Ctx, Depends(need("models.view"))]
Manage = Annotated[Ctx, Depends(need("models.manage"))]
Export = Annotated[Ctx, Depends(need("reports.export"))]


# ---------------------------------------------------------------- alertas
@router.get("/alerts", tags=["alertas"])
def alerts(ctx: View, f: Annotated[an.Filters, Depends(filters)], status: Literal["active", "all"] = "active"):
    return an.rows(ctx.db, """SELECT a.id, a.kind, a.priority, a.alert_date, a.reason, a.recommendation, a.impact_amount::float8, a.status,
          a.branch_id, b.name AS branch, p.name AS product, u.full_name AS assignee
        FROM alerts a LEFT JOIN branches b ON b.id=a.branch_id LEFT JOIN products p ON p.id=a.product_id LEFT JOIN users u ON u.id=a.assigned_to
        WHERE (:all OR a.status IN ('open','in_progress'))
          AND (CAST(:s AS bigint[]) IS NULL OR a.branch_id IS NULL OR a.branch_id = ANY(CAST(:s AS bigint[])))
        ORDER BY array_position(ARRAY['critical','high','medium','low'], a.priority::text), a.impact_amount DESC NULLS LAST LIMIT 500""",
                   all=status == "all", s=f.branch_ids)


class AlertPatch(BaseModel):
    status: Literal["open", "in_progress", "resolved", "dismissed"]


@router.patch("/alerts/{aid}", tags=["alertas"])
def patch_alert(aid: int, b: AlertPatch, ctx: Annotated[Ctx, Depends(need("alerts.manage"))]):
    a = ctx.db.execute(text("SELECT branch_id FROM alerts WHERE id=:i"), dict(i=aid)).first()
    if not a:
        raise HTTPException(404, "Alerta no encontrada")
    ctx.check_branch(a.branch_id)
    ctx.db.execute(text("UPDATE alerts SET status=:s, assigned_to=:u, updated_at=now() WHERE id=:i"), dict(s=b.status, u=ctx.user_id, i=aid))
    ctx.audit("alerta_actualizada", alert_id=aid, status=b.status)
    ctx.db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- modelos y tareas
@router.get("/models", tags=["modelos"])
def models(ctx: Models):
    setting = lambda k: ctx.db.execute(text("SELECT value FROM system_settings WHERE key=:k"), dict(k=k)).scalar()
    return {"versions": an.rows(ctx.db, """SELECT m.id, m.task, m.version, m.algorithm, m.status, m.hyperparameters, m.features, m.max_horizon,
              m.summary, m.promotion_note, m.activated_at, m.last_run_at, m.created_at, r.id AS run_id, r.data_from, r.data_to, r.data_hash,
              r.comparison, extract(epoch FROM r.finished_at-r.started_at)::float8 AS seconds
              FROM model_versions m JOIN training_runs r ON r.id=m.training_run_id ORDER BY m.task, m.version DESC"""),
            "monitoring": setting("monitoring"), "schedule": setting("schedule")}


@router.get("/models/metrics", tags=["modelos"])
def metrics(ctx: Models, run_id: int, dimension: Literal["overall", "horizon", "branch", "category", "product", "month"] = "overall"):
    return an.rows(ctx.db, """SELECT algorithm, split, dim_value, n, mae, rmse, wape, mape, smape, bias, coverage FROM model_metrics
        WHERE training_run_id=:r AND dimension=:d ORDER BY id""", r=run_id, d=dimension)


@router.post("/models/train", status_code=202, tags=["modelos"])
def train(ctx: Manage):
    jid, new = enqueue(ctx.db, ctx.company_id, "train", ctx.user_id)
    ctx.audit("entrenamiento_solicitado", job_id=jid)
    ctx.db.commit()
    return {"job_id": jid, "created": new}


@router.post("/models/{mid}/activate", tags=["modelos"])
def activate(mid: int, ctx: Manage):
    """Activa una versión (también sirve para volver a una anterior) y solicita nuevos pronósticos."""
    m = ctx.db.execute(text("SELECT task FROM model_versions WHERE id=:i"), dict(i=mid)).first()
    if not m:
        raise HTTPException(404, "Modelo no encontrado")
    ctx.db.execute(text("UPDATE model_versions SET status='inactive', updated_at=now() WHERE task=:t AND status='active' AND id<>:i"), dict(t=m.task, i=mid))
    ctx.db.execute(text("UPDATE model_versions SET status='active', activated_at=now(), updated_at=now() WHERE id=:i"), dict(i=mid))
    jid, _ = enqueue(ctx.db, ctx.company_id, "forecast", ctx.user_id)
    ctx.audit("modelo_activado", model_id=mid)
    ctx.db.commit()
    return {"ok": True, "job_id": jid}


@router.post("/models/{mid}/deactivate", tags=["modelos"])
def deactivate(mid: int, ctx: Manage):
    if not ctx.db.execute(text("UPDATE model_versions SET status='inactive', updated_at=now() WHERE id=:i AND status='active'"), dict(i=mid)).rowcount:
        raise HTTPException(404, "No es un modelo activo")
    ctx.audit("modelo_desactivado", model_id=mid)
    ctx.db.commit()
    return {"ok": True}


def active_models(ctx: Ctx) -> bool:
    return ctx.db.execute(text("SELECT count(*) FROM model_versions WHERE status='active'")).scalar() == 2


@router.post("/forecasts/generate", status_code=202, tags=["pronósticos"])
def generate(ctx: Manage):
    if not active_models(ctx):
        raise HTTPException(409, "Se necesitan modelos activos de ventas y de demanda")
    jid, new = enqueue(ctx.db, ctx.company_id, "forecast", ctx.user_id)
    ctx.db.commit()
    return {"job_id": jid, "created": new}


@router.get("/jobs", tags=["modelos"])
def jobs(ctx: View, limit: Annotated[int, Query(ge=1, le=100)] = 20):
    r = an.rows(ctx.db, """SELECT id, kind, status, attempts, message, created_at, started_at, finished_at FROM jobs
        ORDER BY id DESC LIMIT :n""", n=limit)
    return [{**j, "label": KINDS[j["kind"]]} for j in r]


# ---------------------------------------------------------------- importación
def table_of(d: DataImport):
    p = UPLOADS / (d.stored_path or "")
    if not d.stored_path or not p.is_file():
        raise HTTPException(410, "El archivo ya no está disponible; cárguelo de nuevo")
    return importer.read_table(d.filename, p.read_bytes())


def run_validation(ctx: Ctx, d: DataImport, mapping: dict) -> dict:
    r = importer.validate(ctx.db, d.entity, *table_of(d), mapping, date.today())
    for rec in r["records"]:
        ctx.check_branch(rec["branch_id"])
    return r


@router.get("/data/entities", tags=["datos"])
def entities(ctx: Import):
    return {k: {"label": v["label"], "fields": [{"key": f, "label": x[0], "type": x[1], "required": x[2]} for f, x in v["fields"].items()]}
            for k, v in importer.ENTITIES.items()}


@router.post("/data/import", status_code=201, tags=["datos"], dependencies=[Depends(RateLimit(30, 60))])
def upload(ctx: Import, file: Annotated[UploadFile, File()], entity: Annotated[str, Form()] = "daily_sales"):
    """Paso 1: carga y vista previa. No escribe ventas."""
    if entity not in importer.ENTITIES:
        raise HTTPException(422, "Tipo de datos no válido")
    mb = get_settings().max_upload_mb
    data = file.file.read(mb * 1024 * 1024 + 1)
    if len(data) > mb * 1024 * 1024:
        raise HTTPException(413, f"El archivo supera {mb} MB")
    name = (file.filename or "archivo").replace("\\", "/").rsplit("/", 1)[-1][:255]
    head, table = importer.read_table(name, data)
    sha = hashlib.sha256(data).hexdigest()
    dup = ctx.db.execute(text("""SELECT id, created_at FROM data_imports WHERE file_sha256=:s AND entity=:e AND status='completed'
        ORDER BY id DESC LIMIT 1"""), dict(s=sha, e=entity)).first()
    stored = f"{ctx.company_id}/{uuid.uuid4().hex}"       # el nombre del usuario nunca forma parte de la ruta
    (UPLOADS / stored).parent.mkdir(parents=True, exist_ok=True)
    (UPLOADS / stored).write_bytes(data)
    mapping = importer.suggest_mapping(entity, head)
    d = DataImport(company_id=ctx.company_id, entity=entity, filename=name, file_sha256=sha, stored_path=stored, mapping=mapping,
                   status="uploaded", rows_total=len(table), created_by=ctx.user_id)
    ctx.db.add(d)
    ctx.db.commit()
    return {"id": d.id, "columns": head, "mapping": mapping, "rows_total": len(table),
            "preview": [[None if v is None else str(v) for v in r] for r in table[:20]],
            "previous_import": {"id": dup.id, "created_at": dup.created_at} if dup else None}


class MappingIn(BaseModel):
    mapping: dict[str, str | None]


@router.post("/data/import/{iid}/validate", tags=["datos"])
def validate(iid: int, b: MappingIn, ctx: Import):
    """Paso 2: valida con el mapeo indicado y devuelve errores y calidad."""
    d = ctx.db.get(DataImport, iid)
    if d is None:
        raise HTTPException(404, "Importación no encontrada")
    if d.status == "completed":
        raise HTTPException(409, "Esta importación ya se completó")
    r = run_validation(ctx, d, b.mapping)
    d.mapping, d.status, d.rows_valid, d.rows_rejected = b.mapping, "validated", len(r["records"]), r["rejected"]
    d.quality, d.errors = r["quality"], r["errors"]
    ctx.db.commit()
    return {"id": d.id, "rows_total": d.rows_total, "rows_valid": d.rows_valid, "rows_rejected": d.rows_rejected,
            "quality": d.quality, "errors": d.errors[:200]}


@router.post("/data/import/{iid}/confirm", tags=["datos"])
def confirm(iid: int, ctx: Import):
    """Paso 3: guarda los registros válidos y, si hay modelos activos, solicita nuevos pronósticos."""
    d = ctx.db.get(DataImport, iid, with_for_update=True)       # dos confirmaciones simultáneas se ejecutan en serie
    if d is None:
        raise HTTPException(404, "Importación no encontrada")
    if d.status != "validated":
        raise HTTPException(409, "Primero valide la importación" if d.status == "uploaded" else "Esta importación ya se procesó")
    if not d.rows_valid:
        raise HTTPException(422, "No hay registros válidos para importar")
    r = run_validation(ctx, d, d.mapping)
    d.rows_inserted, d.rows_updated = importer.load(ctx.db, ctx.company_id, d.entity, r["records"])
    d.status = "completed"
    job = None
    if active_models(ctx):
        job, _ = enqueue(ctx.db, ctx.company_id, "alerts" if d.entity == "inventory" else "forecast", ctx.user_id)
    ctx.audit("importacion", import_id=d.id, entity=d.entity, inserted=d.rows_inserted, updated=d.rows_updated)
    path, d.stored_path = d.stored_path, None
    ctx.db.commit()
    (UPLOADS / path).unlink(missing_ok=True)
    return {"id": d.id, "rows_inserted": d.rows_inserted, "rows_updated": d.rows_updated, "rows_rejected": d.rows_rejected, "job_id": job}


@router.get("/data/imports", tags=["datos"])
def imports(ctx: Import):
    return an.rows(ctx.db, """SELECT i.id, i.entity, i.filename, i.status, i.rows_total, i.rows_valid, i.rows_rejected, i.rows_inserted, i.rows_updated,
        i.quality, i.errors, i.created_at, u.full_name AS author FROM data_imports i LEFT JOIN users u ON u.id=i.created_by ORDER BY i.id DESC LIMIT 50""")


@router.get("/data/quality", tags=["datos"])
def quality(ctx: Import):
    """Estado de la información almacenada."""
    return an.one(ctx.db, """WITH r AS (SELECT min(sale_date) a, max(sale_date) b, count(*) n, count(DISTINCT sale_date) d FROM daily_sales)
        SELECT r.a AS date_from, r.b AS date_to, r.n AS rows, (r.b-r.a+1-r.d) AS missing_days, (SELECT count(*) FROM transactions) AS transactions,
          (SELECT count(*) FROM daily_sales WHERE cost_of_sales IS NULL) AS rows_without_cost,
          (SELECT (100.0*count(*) FILTER (WHERE temp_c IS NULL OR rain_mm IS NULL)/greatest(count(*),1))::float8 FROM weather_data) AS weather_missing_pct,
          (SELECT count(*) FROM products WHERE is_active) AS products FROM r""")


@router.get("/data/contents", tags=["datos"])
def contents(ctx: Import):
    """Qué información hay guardada de la empresa y qué fechas cubre."""
    return an.rows(ctx.db, """
        SELECT 'Ventas diarias' AS name, 'Venta de cada producto, por sucursal y día' AS detail, count(*) AS rows, min(sale_date) AS date_from, max(sale_date) AS date_to FROM daily_sales
        UNION ALL SELECT 'Transacciones', 'Tickets con fecha y hora', count(*), min(sold_at)::date, max(sold_at)::date FROM transactions
        UNION ALL SELECT 'Metas mensuales', 'Meta de venta por sucursal', count(*), min(month), max(month) FROM sales_targets
        UNION ALL SELECT 'Inventario actual', 'Existencia de cada producto por sucursal', count(*), min(counted_on), max(counted_on) FROM inventory
        UNION ALL SELECT 'Pedidos a proveedores', 'Compras registradas', count(*), min(ordered_on), max(expected_on) FROM purchase_orders
        UNION ALL SELECT 'Sucursales', 'Catálogo', count(*), NULL, NULL FROM branches WHERE is_active
        UNION ALL SELECT 'Productos', 'Catálogo', count(*), NULL, NULL FROM products WHERE is_active
        UNION ALL SELECT 'Precios', 'Cambios de precio por producto y sucursal', count(*), min(valid_from), max(valid_from) FROM product_prices
        UNION ALL SELECT 'Costos', 'Cambios de costo por producto', count(*), min(valid_from), max(valid_from) FROM product_costs
        UNION ALL SELECT 'Promociones', 'Campañas con descuento', count(*), min(starts_on), max(ends_on) FROM promotions
        UNION ALL SELECT 'Calendario', 'Festivos, cierres y eventos', count(*), min(event_date), max(event_date) FROM calendar_events
        UNION ALL SELECT 'Clima', 'Temperatura y lluvia por sucursal', count(*), min(observed_on), max(observed_on) FROM weather_data""")


@router.get("/data/template/{entity}", tags=["datos"])
def template(entity: str, ctx: Import):
    """Plantilla de Excel con los encabezados que reconoce la importación y los códigos vigentes de la empresa."""
    if entity not in importer.ENTITIES:
        raise HTTPException(404, "Tipo de datos no válido")
    branches = an.rows(ctx.db, """SELECT code, name FROM branches WHERE is_active AND (CAST(:s AS bigint[]) IS NULL OR id = ANY(CAST(:s AS bigint[]))) ORDER BY id""", s=ctx.branch_ids)
    products = an.rows(ctx.db, "SELECT sku, name FROM products WHERE is_active ORDER BY sku")
    return Response(importer.template(entity, branches, products), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="plantilla_{entity}.xlsx"'})


# ---------------------------------------------------------------- reportes
class ReportIn(BaseModel):
    kind: str
    format: Literal["xlsx", "csv", "pdf"] = "xlsx"
    date_from: date | None = None
    date_to: date | None = None
    branch_ids: list[int] | None = None
    product_ids: list[int] | None = None
    category_ids: list[int] | None = None


def can_report(ctx: Ctx, kind: str) -> bool:
    return rp.PERMS.get(kind) is None or rp.PERMS[kind] in ctx.permissions


@router.get("/reports", tags=["reportes"])
def report_list(ctx: Export):
    return {"kinds": [{"key": k, "label": v} for k, v in rp.KINDS.items() if can_report(ctx, k)],
            "history": an.rows(ctx.db, """SELECT r.id, r.kind, r.format, r.parameters, r.created_at, u.full_name AS author FROM reports r
                LEFT JOIN users u ON u.id=r.created_by ORDER BY r.id DESC LIMIT 30""")}


@router.post("/reports/generate", tags=["reportes"])
def report(b: ReportIn, ctx: Export):
    if b.kind not in rp.KINDS:
        raise HTTPException(422, "Tipo de reporte no válido")
    if not can_report(ctx, b.kind):
        raise HTTPException(403, "Su perfil no puede generar este reporte")
    if an.as_of(ctx.db) is None:
        raise HTTPException(409, "Aún no hay ventas cargadas para armar un reporte. Impórtelas en Datos.")
    f = scoped(ctx, b.date_from, b.date_to, b.branch_ids, b.product_ids, b.category_ids)
    c = ctx.db.execute(text("SELECT name, is_synthetic FROM companies WHERE id=:i"), dict(i=ctx.company_id)).one()
    data, mime = rp.build(ctx.db, f, b.kind, b.format, ctx.permissions, c.name, c.is_synthetic)
    ctx.db.add(Report(company_id=ctx.company_id, kind=b.kind, format=b.format, created_by=ctx.user_id,
                      parameters=b.model_dump(mode="json", exclude={"kind", "format"})))
    ctx.audit("reporte", kind=b.kind, format=b.format)
    ctx.db.commit()
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="{b.kind}_{f.date_from}_{f.date_to}.{b.format}"'})
