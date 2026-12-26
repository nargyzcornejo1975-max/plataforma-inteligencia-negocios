# API

Base: `/api/v1`. En desarrollo, la documentación interactiva está en http://localhost:8100/docs; en producción se desactiva.

## Autenticación
- **Navegador**: `POST /auth/login` crea una cookie HttpOnly. Las operaciones que modifican datos exigen el encabezado `X-Requested-With`.
- **Integraciones**: `POST /auth/token` devuelve un token para `Authorization: Bearer`.
- El superadministrador elige empresa con `X-Company-Id`.

Filtros comunes: `date_from`, `date_to`, `branch_ids`, `product_ids`, `category_ids`; los tres últimos se repiten para varios valores.

| Método | Ruta | Descripción | Permiso |
|---|---|---|---|
| GET | `/health` (sin prefijo) | Estado del servicio y la base | público |
| POST | `/auth/login`, `/auth/token` | Inicio de sesión | público |
| POST | `/auth/logout` | Revoca las sesiones del usuario | sesión |
| GET | `/auth/me` | Usuario, permisos y empresa | sesión |
| GET, POST | `/users` | Lista y crea usuarios | `users.manage` |
| PATCH | `/users/{id}` | Cambia perfil, sucursales o estado | `users.manage` |
| GET | `/dashboard` | Centro de mando | `analytics.view` |
| GET | `/branches`, `/products`, `/categories` | Catálogos | `analytics.view` |
| GET | `/sales` | Registros diarios, con página y orden | `analytics.view` |
| GET | `/sales/summary` | Totales y comparación | `analytics.view` |
| GET | `/sales/daily`, `/weekly`, `/monthly` | Series | `analytics.view` |
| GET | `/sales/breakdown`, `/sales/heatmap` | Composición y ritmo | `analytics.view` |
| GET | `/forecasts/sales`, `/forecasts/accuracy` | Pronóstico y acierto pasado | `analytics.view` |
| GET | `/forecasts/demand`, `/forecasts/demand/{id}` | Demanda por producto | `analytics.view` |
| GET | `/forecasts/targets` | Proyección de metas | `analytics.view` |
| GET | `/forecasts/profitability` | Margen real y previsto | `profitability.view` |
| POST | `/forecasts/generate` | Solicita pronósticos (202) | `models.manage` |
| GET | `/inventory`, `/inventory/recommendations` | Existencias y compras | `inventory.view` |
| GET, POST | `/scenarios`, `/scenarios/simulate` | Escenarios; simular exige también `profitability.view` | `scenarios.run` |
| GET, PATCH | `/alerts`, `/alerts/{id}` | Alertas; modificar exige `alerts.manage` | `analytics.view` |
| GET | `/models`, `/models/metrics` | Versiones y métricas | `models.view` |
| GET | `/jobs` | Tareas recientes | `analytics.view` |
| POST | `/models/train` | Solicita entrenamiento (202) | `models.manage` |
| POST | `/models/{id}/activate`, `/deactivate` | Activación o regreso a una versión | `models.manage` |
| POST | `/data/import` | Paso 1: carga y vista previa | `data.import` |
| POST | `/data/import/{id}/validate`, `/confirm` | Pasos 2 y 3 | `data.import` |
| GET | `/data/entities`, `/data/imports`, `/data/quality` | Plantillas, historial y calidad | `data.import` |
| GET | `/data/contents` | Qué información hay guardada: registros y fechas | `data.import` |
| GET | `/data/template/{entity}` | Plantilla de Excel con los códigos de la empresa | `data.import` |
| GET | `/reports` | Tipos e historial | `reports.export` |
| POST | `/reports/generate` | Descarga PDF, XLSX o CSV | `reports.export` |

Errores: 401 sin sesión, 403 sin permiso, 404 inexistente o de otra empresa, 422 datos no válidos, 429 demasiadas solicitudes. Los errores 500 no muestran detalles: incluyen `request_id` para buscarlo en el registro.

`/assistant/query` **no está implementado**; ver [BACKLOG.md](../BACKLOG.md).
