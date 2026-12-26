"""Conexiones. `owner_engine` es para migraciones y tareas; la API usa `app_engine` (con RLS)."""
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from .config import get_settings


@lru_cache
def owner_engine():
    return create_engine(get_settings().url(owner=True), pool_size=2, max_overflow=2, pool_pre_ping=True)


@lru_cache
def app_engine():
    return create_engine(get_settings().url(), pool_size=5, max_overflow=5, pool_pre_ping=True)


@contextmanager
def tenant_session(company_id: int | None):
    """Sesión limitada a una empresa. El valor se fija al inicio de CADA transacción (también tras un commit)
    y es local a ella, así que una conexión devuelta al pool no conserva la empresa anterior."""
    with Session(app_engine(), expire_on_commit=False) as db:
        @event.listens_for(db, "after_begin")
        def _set(_session, _tx, conn):
            conn.execute(text("SELECT set_config('app.company_id', :c, true)"), {"c": "" if company_id is None else str(company_id)})
        yield db
