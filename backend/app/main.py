"""Aplicación FastAPI. Uso: uvicorn backend.app.main:app --port 8100"""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from data_engineering.importer import ImportError_

from .api import analytics, auth, operations
from .config import get_settings
from .db import app_engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("horizonte.api")
s = get_settings()
prod = s.app_env == "production"
app = FastAPI(title="Antela API", version="0.1.0", docs_url=None if prod else "/docs", redoc_url=None,
              openapi_url=None if prod else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()], allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type", "X-Requested-With", "X-Company-Id", "Authorization"])


@app.middleware("http")
async def observe(request: Request, call_next):
    rid, t = uuid.uuid4().hex[:12], time.perf_counter()
    try:
        r = await call_next(request)
    except Exception as e:
        code = getattr(getattr(e, "orig", None), "sqlstate", None)
        # Sin código SQL no hubo conexión; 57P es apagado o arranque del servidor. Lo demás es un error interno.
        if isinstance(e, OperationalError) and (code is None or code.startswith("57P")):
            log.error("base de datos sin conexión id=%s %s %s", rid, request.method, request.url.path)
            r = JSONResponse({"detail": "La base de datos está apagada. Dé doble clic en «Abrir Antela» y vuelva a intentarlo.", "request_id": rid}, 503)
        else:
            log.exception("error no controlado id=%s %s %s", rid, request.method, request.url.path)
            r = JSONResponse({"detail": "Error interno", "request_id": rid}, 500)
    r.headers["X-Request-Id"] = rid
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    log.info("%s %s %s %.0fms id=%s", request.method, request.url.path, r.status_code, 1000 * (time.perf_counter() - t), rid)
    return r


@app.exception_handler(ImportError_)
async def import_error(_: Request, e: ImportError_):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health", tags=["sistema"])
def health():
    with app_engine().connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok"}


for r in (auth.router, auth.users, analytics.router, operations.router):
    app.include_router(r, prefix="/api/v1")
