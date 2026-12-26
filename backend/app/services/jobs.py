"""Cola de tareas. La API solo encola; automation/worker.py ejecuta en otro proceso."""
from sqlalchemy import text
from sqlalchemy.orm import Session

KINDS = {"train": "Entrenamiento de modelos", "forecast": "Generación de pronósticos", "alerts": "Actualización de alertas", "monitor": "Monitoreo de modelos"}


def enqueue(db: Session, company_id: int, kind: str, user_id: int | None = None) -> tuple[int, bool]:
    """Devuelve (id, creada). El índice único parcial impide dos tareas pendientes del mismo tipo."""
    assert kind in KINDS
    new = db.execute(text("""INSERT INTO jobs (company_id, kind, requested_by) VALUES (:c,:k,:u)
        ON CONFLICT (company_id, kind) WHERE status IN ('queued','running') DO NOTHING RETURNING id"""), dict(c=company_id, k=kind, u=user_id)).scalar()
    if new:
        return new, True
    return db.execute(text("SELECT id FROM jobs WHERE company_id=:c AND kind=:k AND status IN ('queued','running')"), dict(c=company_id, k=kind)).scalar(), False
