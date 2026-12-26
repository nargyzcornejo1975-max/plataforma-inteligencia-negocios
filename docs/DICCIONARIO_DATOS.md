# Diccionario de datos

Generado con `python scripts/gen_docs.py`. No lo edite a mano.

40 tablas. Las que tienen `company_id` están protegidas con seguridad a nivel de fila (RLS).

## Organización y acceso

### companies

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(30) | no |  | Código único legible |
| name | VARCHAR(150) | no |  | Nombre |
| industry | VARCHAR(60) | no |  | Giro |
| currency | VARCHAR(3) | no |  | Moneda ISO 4217 |
| timezone | VARCHAR(60) | no |  | Zona horaria IANA |
| is_synthetic | BOOLEAN | no |  | La empresa contiene datos sintéticos |
| is_active | BOOLEAN | no |  | Vigente |
| id (PK) | BIGINT | no |  | Identificador interno |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### regions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(30) | no |  | Código único legible |
| name | VARCHAR(100) | no |  | Nombre |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### branches

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| region_id | BIGINT | no | regions.id | Referencia a regions |
| code | VARCHAR(30) | no |  | Código único legible |
| name | VARCHAR(120) | no |  | Nombre |
| profile | VARCHAR(200) | sí |  | Tipo de sucursal |
| is_active | BOOLEAN | no |  | Vigente |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### roles

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(40) | no |  | Código único legible |
| name | VARCHAR(80) | no |  | Nombre |
| all_branches | BOOLEAN | no |  | El rol ve todas las sucursales de su empresa |
| id (PK) | BIGINT | no |  | Identificador interno |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### permissions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(60) | no |  | Código único legible |
| description | VARCHAR(200) | no |  | Descripción |
| id (PK) | BIGINT | no |  | Identificador interno |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### role_permissions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| role_id (PK) | BIGINT | no | roles.id | Referencia a roles |
| permission_id (PK) | BIGINT | no | permissions.id | Referencia a permissions |

### users

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| company_id | BIGINT | sí | companies.id | Referencia a companies |
| role_id | BIGINT | no | roles.id | Referencia a roles |
| email | VARCHAR(200) | no |  | Correo de acceso |
| full_name | VARCHAR(150) | no |  | Nombre completo |
| password_hash | VARCHAR(300) | no |  | Contraseña protegida con Argon2id |
| is_active | BOOLEAN | no |  | Vigente |
| token_version | BIGINT | no |  | Al cambiar invalida las sesiones abiertas |
| failed_logins | BIGINT | no |  | Intentos fallidos consecutivos |
| locked_until | DATETIME | sí |  | Bloqueo temporal por intentos fallidos |
| last_login_at | DATETIME | sí |  | Último acceso |
| id (PK) | BIGINT | no |  | Identificador interno |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### user_branches

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| user_id (PK) | BIGINT | no | users.id | Referencia a users |
| branch_id (PK) | BIGINT | no | branches.id | Referencia a branches |
| company_id | BIGINT | no | companies.id | Referencia a companies |

### audit_logs

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| company_id | BIGINT | sí | companies.id | Referencia a companies |
| user_id | BIGINT | sí | users.id | Referencia a users |
| action | VARCHAR(60) | no |  | Operación registrada |
| detail | JSONB | sí |  | Detalle de la operación |
| created_at | DATETIME | no |  | Creación del registro |
| id (PK) | BIGINT | no |  | Identificador interno |

### system_settings

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| key | VARCHAR(60) | no |  | Nombre del parámetro |
| value | JSONB | no |  | Valor |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

## Catálogos

### categories

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(40) | no |  | Código único legible |
| name | VARCHAR(100) | no |  | Nombre |
| target_cost_pct | NUMERIC(5, 2) | sí |  | Costo objetivo en porcentaje de la venta |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### suppliers

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(40) | no |  | Código único legible |
| name | VARCHAR(150) | no |  | Nombre |
| lead_time_days | BIGINT | no |  | Días de entrega |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### products

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| category_id | BIGINT | no | categories.id | Referencia a categories |
| supplier_id | BIGINT | sí | suppliers.id | Referencia a suppliers |
| sku | VARCHAR(40) | no |  | Código del producto |
| name | VARCHAR(150) | no |  | Nombre |
| unit | VARCHAR(20) | no |  | Unidad de medida |
| shelf_life_days | BIGINT | sí |  | Vida útil en días |
| is_seasonal | BOOLEAN | no |  | Producto de temporada |
| season_from | SMALLINT | sí |  | MMDD de inicio de temporada |
| season_to | SMALLINT | sí |  | MMDD de fin; puede cruzar el año |
| is_active | BOOLEAN | no |  | Vigente |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### product_prices

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| product_id | BIGINT | no | products.id | Referencia a products |
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| price | NUMERIC(12, 4) | no |  | Precio sin impuestos |
| valid_from | DATE | no |  | Vigente desde |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### product_costs

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| product_id | BIGINT | no | products.id | Referencia a products |
| cost | NUMERIC(12, 4) | no |  | Costo unitario |
| valid_from | DATE | no |  | Vigente desde |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### promotions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| code | VARCHAR(40) | no |  | Código único legible |
| name | VARCHAR(150) | no |  | Nombre |
| discount_pct | NUMERIC(5, 2) | no |  | Descuento en porcentaje |
| starts_on | DATE | no |  | Primer día |
| ends_on | DATE | no |  | Último día |
| budget | NUMERIC(14, 2) | sí |  | Presupuesto |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### promotion_products

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| promotion_id (PK) | BIGINT | no | promotions.id | Referencia a promotions |
| product_id (PK) | BIGINT | no | products.id | Referencia a products |
| company_id | BIGINT | no | companies.id | Referencia a companies |

## Operación

### transactions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| external_ref | VARCHAR(60) | no |  | Identificador en el sistema de origen |
| kind | VARCHAR(10) | no |  | Tipo |
| sold_at | DATETIME | no |  | Hora local de la sucursal |
| net_amount | NUMERIC(14, 2) | no |  | Importe neto sin impuestos |
| created_at | DATETIME | no |  | Creación del registro |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |

### transaction_items

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| transaction_id | BIGINT | no | transactions.id | Referencia a transactions |
| product_id | BIGINT | no | products.id | Referencia a products |
| quantity | NUMERIC(14, 3) | no |  | Cantidad |
| unit_price | NUMERIC(12, 4) | no |  | Precio unitario |
| discount_amount | NUMERIC(14, 2) | no |  | Descuentos otorgados |
| net_amount | NUMERIC(14, 2) | no |  | Importe neto sin impuestos |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |

### daily_sales

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| sale_date | DATE | no |  | Día de venta |
| units_sold | NUMERIC(14, 3) | no |  | Unidades vendidas |
| units_returned | NUMERIC(14, 3) | no |  | Unidades devueltas |
| gross_sales | NUMERIC(14, 2) | no |  | Venta antes de descuentos y devoluciones |
| discount_amount | NUMERIC(14, 2) | no |  | Descuentos otorgados |
| returns_amount | NUMERIC(14, 2) | no |  | Devoluciones |
| net_sales | NUMERIC(14, 2) | no |  | Venta neta sin impuestos |
| cost_of_sales | NUMERIC(14, 2) | sí |  | Costo de lo vendido |
| waste_units | NUMERIC(14, 3) | no |  | Unidades desechadas |
| closing_stock | NUMERIC(14, 3) | sí |  | Existencia al cierre del día |
| is_stockout | BOOLEAN | no |  | Observable: el inventario llegó a cero durante el día |
| source | VARCHAR(20) | no |  | Origen del dato |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### inventory

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| on_hand | NUMERIC(14, 3) | no |  | Existencia |
| counted_on | DATE | no |  | Fecha del conteo |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### inventory_movements

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| moved_on | DATE | no |  | Fecha del movimiento |
| kind | VARCHAR(12) | no |  | Tipo |
| quantity | NUMERIC(14, 3) | no |  | Cantidad |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### purchase_orders

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| supplier_id | BIGINT | no | suppliers.id | Referencia a suppliers |
| quantity | NUMERIC(14, 3) | no |  | Cantidad |
| ordered_on | DATE | no |  | Fecha del pedido |
| expected_on | DATE | no |  | Entrega esperada |
| status | VARCHAR(12) | no |  | Estado |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### sales_targets

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| month | DATE | no |  | Primer día del mes |
| amount | NUMERIC(14, 2) | no |  | Importe de la meta |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### data_imports

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| entity | VARCHAR(30) | no |  | Tipo de contenido importado |
| filename | VARCHAR(255) | no |  | Nombre original del archivo |
| file_sha256 | VARCHAR(64) | no |  | Huella del archivo |
| stored_path | VARCHAR(300) | sí |  | Ubicación temporal del archivo |
| mapping | JSONB | sí |  | Correspondencia de columnas |
| status | VARCHAR(12) | no |  | Estado |
| rows_total | BIGINT | no |  | Filas del archivo |
| rows_valid | BIGINT | no |  | Filas válidas |
| rows_rejected | BIGINT | no |  | Filas rechazadas |
| rows_inserted | BIGINT | no |  | Filas nuevas |
| rows_updated | BIGINT | no |  | Filas actualizadas |
| quality | JSONB | sí |  | Indicadores de calidad del archivo |
| errors | JSONB | sí |  | Errores por fila y campo |
| created_by | BIGINT | sí | users.id | Usuario que lo creó |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

## Contexto

### calendar_events

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | sí | branches.id | NULL = toda la empresa |
| event_date | DATE | no |  | Fecha del evento |
| kind | VARCHAR(20) | no |  | Tipo |
| name | VARCHAR(150) | no |  | Nombre |
| known_in_advance | BOOLEAN | no |  | Solo estos eventos pueden ser variables predictivas |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### weather_data

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| observed_on | DATE | no |  | Día observado |
| temp_c | NUMERIC(4, 1) | sí |  | Temperatura media |
| rain_mm | NUMERIC(6, 1) | sí |  | Lluvia en milímetros |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### operating_hours

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| weekday | SMALLINT | no |  | 0 = lunes |
| opens_at | TIME | sí |  | Hora de apertura |
| closes_at | TIME | sí |  | Hora de cierre |
| is_closed | BOOLEAN | no |  | Cerrada ese día |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

## Modelos y pronósticos

### training_runs

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| task | VARCHAR(20) | no |  | Modelo: branch_sales o product_demand |
| started_at | DATETIME | no |  | Inicio |
| finished_at | DATETIME | sí |  | Término |
| status | VARCHAR(12) | no |  | Estado |
| data_from | DATE | sí |  | Primer día usado |
| data_to | DATE | sí |  | Último día usado |
| data_hash | VARCHAR(64) | sí |  | Huella de los datos de entrenamiento |
| comparison | JSONB | sí |  | Métricas de todos los algoritmos evaluados |
| notes | TEXT | sí |  | Observaciones |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### model_versions

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| training_run_id | BIGINT | no | training_runs.id | Referencia a training_runs |
| task | VARCHAR(20) | no |  | Modelo: branch_sales o product_demand |
| version | BIGINT | no |  | Versión |
| algorithm | VARCHAR(40) | no |  | Algoritmo usado |
| hyperparameters | JSONB | no |  | Hiperparámetros |
| features | JSONB | no |  | Variables del modelo |
| max_horizon | BIGINT | no |  | Días máximos de anticipación |
| status | VARCHAR(12) | no |  | Estado |
| artifact_path | VARCHAR(300) | no |  | Ruta relativa del modelo guardado |
| artifact_sha256 | VARCHAR(64) | no |  | Huella que se verifica antes de abrir el modelo |
| summary | JSONB | no |  | Resumen de métricas |
| promotion_note | TEXT | sí |  | Motivo de la promoción o del rechazo |
| activated_at | DATETIME | sí |  | Momento de activación |
| last_run_at | DATETIME | sí |  | Último uso |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### model_metrics

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| training_run_id | BIGINT | no | training_runs.id | Referencia a training_runs |
| algorithm | VARCHAR(40) | no |  | Algoritmo usado |
| split | VARCHAR(12) | no |  | Tramo: validation o test |
| dimension | VARCHAR(20) | no |  | Segmento medido: overall, horizon, branch, month, category o product |
| dim_value | VARCHAR(80) | no |  | Valor del segmento |
| n | BIGINT | no |  | Casos medidos |
| mae | DOUBLE | sí |  | Error absoluto medio |
| rmse | DOUBLE | sí |  | Raíz del error cuadrático medio |
| wape | DOUBLE | sí |  | Error absoluto ponderado |
| mape | DOUBLE | sí |  | Error porcentual absoluto medio |
| smape | DOUBLE | sí |  | Error porcentual simétrico |
| bias | DOUBLE | sí |  | Sesgo en porcentaje: positivo si pronosticó de más |
| coverage | DOUBLE | sí |  | Porcentaje de valores reales dentro del intervalo del 80% |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### forecast_runs

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| model_version_id | BIGINT | no | model_versions.id | Referencia a model_versions |
| task | VARCHAR(20) | no |  | Modelo: branch_sales o product_demand |
| kind | VARCHAR(10) | no |  | Tipo |
| origin_date | DATE | no |  | Último día conocido al pronosticar |
| horizon | BIGINT | no |  | Días de anticipación |
| is_current | BOOLEAN | no |  | Pronóstico vigente |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### forecasts

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| run_id | BIGINT | no | forecast_runs.id | Referencia a forecast_runs |
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| origin_date | DATE | no |  | Último día conocido al pronosticar |
| target_date | DATE | no |  | Día pronosticado |
| horizon | SMALLINT | no |  | Días de anticipación |
| lower | NUMERIC(14, 2) | no |  | Límite inferior del 80% |
| predicted | NUMERIC(14, 2) | no |  | Pronóstico central |
| upper | NUMERIC(14, 2) | no |  | Límite superior del 80% |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |

### demand_forecasts

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| run_id | BIGINT | no | forecast_runs.id | Referencia a forecast_runs |
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| target_date | DATE | no |  | Día pronosticado |
| horizon | SMALLINT | no |  | Días de anticipación |
| lower | NUMERIC(14, 3) | no |  | Límite inferior del 80% |
| predicted | NUMERIC(14, 3) | no |  | Pronóstico central |
| upper | NUMERIC(14, 3) | no |  | Límite superior del 80% |
| revenue | NUMERIC(14, 2) | no |  | Conciliado: suma igual al pronóstico de la sucursal |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |

### target_projections

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| run_id | BIGINT | no | forecast_runs.id | Referencia a forecast_runs |
| branch_id | BIGINT | sí | branches.id | NULL = empresa completa |
| month | DATE | no |  | Primer día del mes |
| actual_to_date | NUMERIC(14, 2) | no |  | Ventas reales acumuladas del mes |
| forecast_remaining | NUMERIC(14, 2) | no |  | Ventas previstas de los días restantes |
| close_lower | NUMERIC(14, 2) | no |  | Límite inferior del cierre (80%) |
| close_upper | NUMERIC(14, 2) | no |  | Límite superior del cierre (80%) |
| target | NUMERIC(14, 2) | sí |  | Meta |
| probability | DOUBLE | sí |  | Distribución empírica de errores del backtest |
| samples | BIGINT | no |  | Trayectorias usadas en la probabilidad |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

## Resultados y tareas

### alerts

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| dedupe_key | VARCHAR(120) | no |  | Llave que evita alertas repetidas |
| kind | VARCHAR(30) | no |  | Tipo |
| priority | VARCHAR(10) | no |  | Prioridad |
| branch_id | BIGINT | sí | branches.id | Referencia a branches |
| product_id | BIGINT | sí | products.id | Referencia a products |
| alert_date | DATE | no |  | Fecha de los datos que originan la alerta |
| reason | TEXT | no |  | Motivo |
| impact_amount | NUMERIC(14, 2) | sí |  | Impacto económico estimado |
| recommendation | TEXT | no |  | Acción sugerida |
| assigned_to | BIGINT | sí | users.id | Usuario responsable |
| status | VARCHAR(12) | no |  | Estado |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### jobs

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| kind | VARCHAR(30) | no |  | Tipo |
| status | VARCHAR(10) | no |  | Estado |
| attempts | BIGINT | no |  | Intentos realizados |
| max_attempts | BIGINT | no |  | Intentos permitidos |
| run_after | DATETIME | no |  | No ejecutar antes de |
| started_at | DATETIME | sí |  | Inicio |
| finished_at | DATETIME | sí |  | Término |
| message | TEXT | sí |  | Resultado o error |
| requested_by | BIGINT | sí | users.id | Referencia a users |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### recommendations

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| branch_id | BIGINT | no | branches.id | Referencia a branches |
| product_id | BIGINT | no | products.id | Referencia a products |
| as_of | DATE | no |  | Último día con ventas al calcular |
| kind | VARCHAR(20) | no |  | Tipo |
| quantity | NUMERIC(14, 3) | sí |  | Cantidad |
| assumptions | JSONB | no |  | Supuestos del cálculo |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### reports

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| kind | VARCHAR(30) | no |  | Tipo |
| format | VARCHAR(5) | no |  | Formato |
| parameters | JSONB | no |  | Parámetros |
| created_by | BIGINT | sí | users.id | Usuario que lo creó |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

### scenarios

| Columna | Tipo | Nulo | Referencia | Descripción |
|---|---|---|---|---|
| name | VARCHAR(150) | no |  | Nombre |
| inputs | JSONB | no |  | Variables simuladas |
| results | JSONB | no |  | Resultados |
| created_by | BIGINT | sí | users.id | Usuario que lo creó |
| id (PK) | BIGINT | no |  | Identificador interno |
| company_id | BIGINT | no | companies.id | Referencia a companies |
| created_at | DATETIME | no |  | Creación del registro |
| updated_at | DATETIME | no |  | Última modificación |

