#!/usr/bin/env bash
# Horizonte en Linux o macOS. Requiere Python 3.12+, Node 20.9+ y un PostgreSQL accesible (el de Docker Compose sirve: docker compose up -d db).
# Uso: scripts/horizonte.sh verificar|instalar|entorno|base|migrar|datos|importar|entrenar|predecir|compilar|api|tareas|web|probar|todo
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
val() { local v; v=$(grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true); echo "${v:-$2}"; }
API_PORT=$(val API_PORT 8100); WEB_PORT=$(val WEB_PORT 3100)
export PYTHONUTF8=1 NEXT_TELEMETRY_DISABLED=1 API_URL="http://127.0.0.1:$API_PORT"
each() { for c in CAFE-DEMO MODA-DEMO; do $PY -m "machine_learning.$1" --company "$c"; done; }
case "${1:-ayuda}" in
  verificar) python3 -c 'import sys; assert sys.version_info >= (3, 12), "Se requiere Python 3.12+"'; node -e 'const [a,b]=process.versions.node.split(".").map(Number); if (a<20||(a===20&&b<9)) throw "Se requiere Node 20.9+"'; echo "Requisitos correctos";;
  instalar) [ -x "$PY" ] || python3 -m venv .venv; $PY -m pip install -q -r <(grep -v '^colorama' requirements.lock); (cd frontend && PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci --no-audit --no-fund);;
  entorno) $PY scripts/init_env.py;;
  base) $PY scripts/localdb.py bootstrap;;
  migrar) $PY -m alembic upgrade head;;
  datos) $PY -m data_engineering.load --reset;;
  importar) $PY -m data_engineering.load --reset --skip-generate;;
  entrenar) each train;;
  predecir) each predict;;
  compilar) (cd frontend && npm run build);;
  api) exec $PY -m uvicorn backend.app.main:app --host 127.0.0.1 --port "$API_PORT";;
  tareas) exec $PY -m automation.worker;;
  web) cd frontend && exec npx next start -p "$WEB_PORT" -H 127.0.0.1;;
  probar) $PY -m pytest backend/tests; (cd frontend && npm run typecheck);;
  todo) for s in verificar instalar entorno base migrar datos; do "$0" "$s"; done; each train; each predict; "$0" compilar;;
  *) sed -n 2,3p "$0";;
esac
