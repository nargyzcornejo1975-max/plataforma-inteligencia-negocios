# Antela: guía técnica

SaaS multiempresa de inteligencia predictiva.. Nombre visible: Antela; comandos, carpetas y base conservan «horizonte».

## Comandos
`scripts/horizonte.ps1 <comando>` (Windows) o `scripts/horizonte.sh` (Linux, macOS). Pruebas: `python -m pytest backend/tests` (recrea `horizonte_test`; no ejecute dos a la vez) y, con la aplicación iniciada, `npm run test:e2e` en `frontend/`.
Tras cambiar modelos SQL: migración nueva, `alembic check`, `python -m alembic upgrade head --sql > database/schema/schema.sql`, `python scripts/gen_docs.py`.

## Reglas
- Toda tabla con `company_id` requiere RLS y llaves compuestas en su propia migración; una prueba lo exige.
- La demanda potencial solo existe en `data/synthetic/*/ground_truth`. Nunca a la base ni a los modelos.
- Variables de modelo: solo datos hasta el origen o conocidos por adelantado.
- La validación elige; la prueba solo mide. No activar un modelo que no cumpla el criterio.
- «Hoy» es el último día con ventas (`as_of`), no el reloj.
- Comparar `sold_at` con `timestamp`, no con `date`: si no, RLS impide usar el índice.
- Interfaz Grafito (elegida por el usuario): solo negro, grises y blanco; tono pleno = observado, gris y línea discontinua = pronosticado; riesgo y prioridad por la forma de la marca (`Tag`). La barra lateral conserva sus grupos, orden e iconos; colores solo por variables de `globals.css`. Sin datos fijos ni botones sin acción.
- Margen bruto no es utilidad neta. No publicar precisión sin evidencia.
- Secretos solo en `.env`. No desplegar, instalar globalmente ni contratar servicios sin autorización.
- `scripts/*.ps1` en ASCII: PowerShell 5.1 lee mal los acentos sin BOM.

## Mapa
`backend/app/services/analytics.py` concentra las cifras; pantallas, alertas y reportes lo reutilizan. `machine_learning/features.py` arma variables, `train.py` evalúa y promueve, `predict.py` pronostica y vigila. `automation/worker.py` ejecuta la cola. `data_engineering/profiles.py` define los giros.

Estado: [PROGRESS.md](../PROGRESS.md). Pendientes: [BACKLOG.md](../BACKLOG.md). Motivos: [DECISIONS.md](../DECISIONS.md).
