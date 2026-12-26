"""Genera docs/DICCIONARIO_DATOS.md y docs/DIAGRAMA_ER.md a partir de los modelos: no se editan a mano."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import models as m  # noqa: E402

GROUPS = {
    "Organización y acceso": ["companies", "regions", "branches", "roles", "permissions", "role_permissions", "users", "user_branches", "audit_logs", "system_settings"],
    "Catálogos": ["categories", "suppliers", "products", "product_prices", "product_costs", "promotions", "promotion_products"],
    "Operación": ["transactions", "transaction_items", "daily_sales", "inventory", "inventory_movements", "purchase_orders", "sales_targets", "data_imports"],
    "Contexto": ["calendar_events", "weather_data", "operating_hours"],
    "Modelos y pronósticos": ["training_runs", "model_versions", "model_metrics", "forecast_runs", "forecasts", "demand_forecasts", "target_projections"],
}
DESC = dict(x.split("=", 1) for x in """\
action=Operación registrada|activated_at=Momento de activación|actual_to_date=Ventas reales acumuladas del mes|alert_date=Fecha de los datos que originan la alerta|
algorithm=Algoritmo usado|all_branches=El rol ve todas las sucursales de su empresa|amount=Importe de la meta|artifact_path=Ruta relativa del modelo guardado|
artifact_sha256=Huella que se verifica antes de abrir el modelo|as_of=Último día con ventas al calcular|assigned_to=Usuario responsable|assumptions=Supuestos del cálculo|
attempts=Intentos realizados|bias=Sesgo en porcentaje: positivo si pronosticó de más|budget=Presupuesto|close_lower=Límite inferior del cierre (80%)|
close_upper=Límite superior del cierre (80%)|closes_at=Hora de cierre|closing_stock=Existencia al cierre del día|code=Código único legible|
comparison=Métricas de todos los algoritmos evaluados|cost=Costo unitario|cost_of_sales=Costo de lo vendido|counted_on=Fecha del conteo|
coverage=Porcentaje de valores reales dentro del intervalo del 80%|created_at=Creación del registro|created_by=Usuario que lo creó|currency=Moneda ISO 4217|
data_from=Primer día usado|data_hash=Huella de los datos de entrenamiento|data_to=Último día usado|dedupe_key=Llave que evita alertas repetidas|
description=Descripción|detail=Detalle de la operación|dim_value=Valor del segmento|dimension=Segmento medido: overall, horizon, branch, month, category o product|
discount_amount=Descuentos otorgados|discount_pct=Descuento en porcentaje|ends_on=Último día|entity=Tipo de contenido importado|
errors=Errores por fila y campo|event_date=Fecha del evento|expected_on=Entrega esperada|external_ref=Identificador en el sistema de origen|
failed_logins=Intentos fallidos consecutivos|features=Variables del modelo|file_sha256=Huella del archivo|filename=Nombre original del archivo|
finished_at=Término|forecast_remaining=Ventas previstas de los días restantes|format=Formato|gross_sales=Venta antes de descuentos y devoluciones|
horizon=Días de anticipación|hyperparameters=Hiperparámetros|id=Identificador interno|impact_amount=Impacto económico estimado|
industry=Giro|inputs=Variables simuladas|is_active=Vigente|is_closed=Cerrada ese día|
is_current=Pronóstico vigente|is_seasonal=Producto de temporada|is_synthetic=La empresa contiene datos sintéticos|key=Nombre del parámetro|
kind=Tipo|last_run_at=Último uso|lead_time_days=Días de entrega|locked_until=Bloqueo temporal por intentos fallidos|
lower=Límite inferior del 80%|upper=Límite superior del 80%|mae=Error absoluto medio|mape=Error porcentual absoluto medio|
mapping=Correspondencia de columnas|month=Primer día del mes|moved_on=Fecha del movimiento|n=Casos medidos|
name=Nombre|net_amount=Importe neto sin impuestos|net_sales=Venta neta sin impuestos|on_hand=Existencia|
opens_at=Hora de apertura|ordered_on=Fecha del pedido|origin_date=Último día conocido al pronosticar|parameters=Parámetros|
password_hash=Contraseña protegida con Argon2id|predicted=Pronóstico central|price=Precio sin impuestos|priority=Prioridad|
promotion_note=Motivo de la promoción o del rechazo|quality=Indicadores de calidad del archivo|quantity=Cantidad|rain_mm=Lluvia en milímetros|
temp_c=Temperatura media|reason=Motivo|recommendation=Acción sugerida|results=Resultados|
returns_amount=Devoluciones|rmse=Raíz del error cuadrático medio|rows_inserted=Filas nuevas|rows_updated=Filas actualizadas|
rows_rejected=Filas rechazadas|rows_total=Filas del archivo|rows_valid=Filas válidas|run_after=No ejecutar antes de|
sale_date=Día de venta|samples=Trayectorias usadas en la probabilidad|shelf_life_days=Vida útil en días|sku=Código del producto|
smape=Error porcentual simétrico|source=Origen del dato|split=Tramo: validation o test|started_at=Inicio|
starts_on=Primer día|status=Estado|stored_path=Ubicación temporal del archivo|summary=Resumen de métricas|
target=Meta|target_cost_pct=Costo objetivo en porcentaje de la venta|target_date=Día pronosticado|task=Modelo: branch_sales o product_demand|
timezone=Zona horaria IANA|token_version=Al cambiar invalida las sesiones abiertas|unit=Unidad de medida|unit_price=Precio unitario|
units_returned=Unidades devueltas|units_sold=Unidades vendidas|updated_at=Última modificación|valid_from=Vigente desde|
value=Valor|version=Versión|wape=Error absoluto ponderado|waste_units=Unidades desechadas|
email=Correo de acceso|full_name=Nombre completo|last_login_at=Último acceso|max_attempts=Intentos permitidos|
max_horizon=Días máximos de anticipación|message=Resultado o error|notes=Observaciones|observed_on=Día observado|
profile=Tipo de sucursal""".replace("\n", "").split("|"))
T = m.Base.metadata.tables
known = {t for g in GROUPS.values() for t in g}
GROUPS["Resultados y tareas"] = sorted(set(T) - known)
short = lambda t: " ".join(str(t).split())

dd = ["# Diccionario de datos", "", "Generado con `python scripts/gen_docs.py`. No lo edite a mano.", "",
      f"{len(T)} tablas. Las que tienen `company_id` están protegidas con seguridad a nivel de fila (RLS).", ""]
er = ["# Diagrama entidad-relación", "", "Generado con `python scripts/gen_docs.py`. Las llaves hacia `companies` se omiten para que el diagrama sea legible: casi todas las tablas tienen `company_id`.", ""]
for g, names in GROUPS.items():
    names = [n for n in names if n in T]
    dd += [f"## {g}", ""]
    er += [f"## {g}", "", "```mermaid", "erDiagram"]
    for n in names:
        t = T[n]
        dd += [f"### {n}", ""] + ([t.comment, ""] if t.comment else []) + ["| Columna | Tipo | Nulo | Referencia | Descripción |", "|---|---|---|---|---|"]
        refs: dict[str, str] = {}
        for fk in t.foreign_key_constraints:
            for col, el in zip(fk.columns, fk.elements):
                if col.name != "company_id" or len(fk.columns) == 1:
                    refs.setdefault(col.name, f"{el.column.table.name}.{el.column.name}")
        for c in t.columns:
            dd.append(f"| {c.name}{' (PK)' if c.primary_key else ''} | {short(c.type)} | {'sí' if c.nullable else 'no'} | {refs.get(c.name, '')} | {c.comment or DESC.get(c.name) or (f'Referencia a {refs[c.name].split(chr(46))[0]}' if c.name in refs else '')} |")
        dd.append("")
        er.append(f"  {n} {{")
        er += [f"    {type(c.type).__name__.lower()} {c.name}{' PK' if c.primary_key else ' FK' if c.name in refs else ''}" for c in t.columns if c.name not in ("created_at", "updated_at")]
        er.append("  }")
        er += [f"  {r.split('.')[0]} ||--o{{ {n} : {col}" for col, r in refs.items() if col != "company_id"]
    er += ["```", ""]
for name, lines in (("DICCIONARIO_DATOS", dd), ("DIAGRAMA_ER", er)):
    (ROOT / "docs" / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print(len(T), "tablas documentadas;", "sin agrupar:", GROUPS["Resultados y tareas"])
