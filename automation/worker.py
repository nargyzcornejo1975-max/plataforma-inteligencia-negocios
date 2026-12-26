"""Proceso de tareas y planificador. Uso: python -m automation.worker [--once]

Horarios por empresa en system_settings['schedule'], en la zona horaria de la empresa.
"""
import argparse
import json
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text

from backend.app.db import owner_engine, tenant_session
from backend.app.services.alerts import refresh_alerts
from backend.app.services.jobs import enqueue

log = logging.getLogger("worker")


def run_job(kind: str, cid: int) -> str:
    if kind == "train":
        from machine_learning.train import train_company
        r = train_company(cid, log.info)
        follow(cid, "forecast")
        return "; ".join(f"{t}: v{x['version']} {x['algorithm']}, WAPE {x['test']['wape']:.1f}%{' (promovido)' if x['promoted'] else ' (candidato)'}" for t, x in r.items())
    if kind == "forecast":
        from machine_learning.predict import generate
        o = generate(cid, log.info)
        follow(cid, "alerts")
        return f"Pronósticos generados con datos hasta {o}"
    if kind == "alerts":
        from machine_learning.predict import monitor
        m = monitor(cid)
        with tenant_session(cid) as db:
            n = refresh_alerts(db, cid, m)
            db.commit()
        return f"{n} alertas vigentes"
    from machine_learning.predict import monitor
    m = monitor(cid)
    with owner_engine().begin() as c:
        c.execute(text("""INSERT INTO system_settings (company_id,key,value) VALUES (:c,'monitoring',CAST(:v AS jsonb))
            ON CONFLICT (company_id,key) DO UPDATE SET value=excluded.value, updated_at=now()"""), dict(c=cid, v=json.dumps({**m, "checked_at": datetime.now().astimezone().isoformat()})))
    return f"{m['matured_points']} pronósticos vencidos evaluados"


def follow(cid, kind):
    with tenant_session(cid) as db:
        enqueue(db, cid, kind)
        db.commit()


def schedule():
    """Encola cada tarea una vez por día local, cuando pasa su hora. También recupera las perdidas si el proceso estuvo detenido."""
    with owner_engine().begin() as c:
        for cid, tz, cfg in c.execute(text("""SELECT c.id, c.timezone, s.value FROM companies c JOIN system_settings s ON s.company_id=c.id AND s.key='schedule' WHERE c.is_active""")).all():
            now = datetime.now(ZoneInfo(tz))
            for kind, key in (("forecast", "forecast"), ("alerts", "alerts"), ("monitor", "monitor"), ("train", "retrain")):
                at = cfg.get(key)
                if not at or now.strftime("%H:%M") < at or (kind == "train" and now.weekday() != cfg.get("retrain_weekday", 6)):
                    continue
                done = cfg.setdefault("last", {})
                if done.get(kind) == str(now.date()):
                    continue
                if kind != "train" and not c.execute(text("SELECT 1 FROM model_versions WHERE company_id=:c AND status='active' LIMIT 1"), dict(c=cid)).first():
                    continue
                c.execute(text("INSERT INTO jobs (company_id, kind) VALUES (:c,:k) ON CONFLICT (company_id, kind) WHERE status IN ('queued','running') DO NOTHING"), dict(c=cid, k=kind))
                done[kind] = str(now.date())
                c.execute(text("UPDATE system_settings SET value=CAST(:v AS jsonb), updated_at=now() WHERE company_id=:c AND key='schedule'"), dict(v=json.dumps(cfg), c=cid))


LOCK = 712_100


def attach():
    """Marca este proceso como activo mientras viva la conexión. Si no hay otro, lo que quedó "running" se interrumpió: vuelve a la cola sin esperar."""
    c = owner_engine().connect().execution_options(isolation_level="AUTOCOMMIT")
    if c.scalar(text("SELECT pg_try_advisory_lock(:k)"), dict(k=LOCK)):
        n = c.execute(text("""UPDATE jobs SET status=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END, run_after=now(),
            message='Interrumpida: el proceso se detuvo' WHERE status='running'""")).rowcount
        c.execute(text("SELECT pg_advisory_lock_shared(:k)"), dict(k=LOCK))
        c.execute(text("SELECT pg_advisory_unlock(:k)"), dict(k=LOCK))
        if n:
            log.info("%s tareas interrumpidas recuperadas", n)
    else:
        c.execute(text("SELECT pg_advisory_lock_shared(:k)"), dict(k=LOCK))
    return c


def step() -> bool:
    with owner_engine().begin() as c:
        # Un proceso caído deja tareas "running": tras 60 minutos vuelven a la cola o fallan si agotaron intentos.
        c.execute(text("""UPDATE jobs SET status=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END, message='Interrumpida: el proceso se detuvo'
            WHERE status='running' AND started_at < now() - interval '60 minutes'"""))
        j = c.execute(text("""UPDATE jobs SET status='running', started_at=now(), attempts=attempts+1, message=NULL WHERE id=(
            SELECT id FROM jobs WHERE status='queued' AND run_after<=now() ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id, company_id, kind, attempts, max_attempts""")).first()
    if not j:
        return False
    log.info("tarea %s %s (empresa %s, intento %s)", j.id, j.kind, j.company_id, j.attempts)
    try:
        st, msg = "done", run_job(j.kind, j.company_id)
    except (LookupError, ValueError) as e:      # error de negocio: reintentar no lo resuelve
        st, msg = "failed", str(e)
    except Exception as e:
        log.exception("fallo en tarea %s", j.id)
        st, msg = ("queued" if j.attempts < j.max_attempts else "failed"), f"Error interno ({type(e).__name__}); consulte el registro del proceso"
    with owner_engine().begin() as c:
        c.execute(text("""UPDATE jobs SET status=:s, message=:m, updated_at=now(), finished_at=CASE WHEN :fin THEN now() END,
            run_after=now() + make_interval(mins => CAST(:w AS int)) WHERE id=:i"""), dict(s=st, m=msg, fin=st != "queued", w=j.attempts * 2 if st == "queued" else 0, i=j.id))
    log.info("tarea %s: %s. %s", j.id, st, msg)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="vacía la cola y termina, sin planificar")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    alive = attach()  # se conserva abierta: es la señal de proceso activo
    if a.once:
        while step():
            pass
    else:
        log.info("proceso de tareas iniciado")
        while True:
            try:
                schedule()
                while step():
                    pass
            except Exception:
                log.exception("ciclo con error; se reintenta")
            time.sleep(5)
