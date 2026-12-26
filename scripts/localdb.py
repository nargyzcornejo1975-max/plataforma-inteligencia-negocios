"""PostgreSQL local al proyecto (sin Docker): init | start | stop | status.

Busca los binarios en PG_BIN o en infrastructure/postgres-local/node_modules. Datos en PG_DATA o .runtime/pgdata.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.config import get_settings  # noqa: E402

BIN = Path(os.environ.get("PG_BIN") or ROOT / "infrastructure/postgres-local/node_modules/@embedded-postgres/windows-x64/native/bin")
DATA = Path(os.environ.get("PG_DATA") or ROOT / ".runtime/pgdata")
s = get_settings()
WAIT = 900       # tras un cierre abrupto, la recuperación automática puede tardar varios minutos


def run(exe, *args, check=True):
    # Sin tuberías: el servidor heredaría la salida y la llamada no terminaría nunca.
    r = subprocess.run([str(BIN / exe), *map(str, args)], stdin=subprocess.DEVNULL)
    if check and r.returncode:
        sys.exit(r.returncode)
    return r.returncode


def init():
    if (DATA / "PG_VERSION").exists():
        print("El clúster ya existe; no se modifica.")
        return
    DATA.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        pw = Path(t) / "pw"
        pw.write_text(s.db_owner_password)
        run("initdb.exe", "-D", DATA, "-U", s.db_owner_user, "-A", "scram-sha-256", f"--pwfile={pw}",
            "-E", "UTF8", "--locale=C")
    with open(DATA / "postgresql.conf", "a") as f:
        f.write(f"\nport = {s.db_port}\nlisten_addresses = '127.0.0.1'\nshared_buffers = 128MB\n"
                "work_mem = 16MB\nmaintenance_work_mem = 64MB\nmax_connections = 40\nmax_wal_size = 1GB\n"
                "max_parallel_workers_per_gather = 1\n")


def bootstrap():
    """Crea base y rol restringido. Idempotente; también sirve contra Docker o un servidor existente."""
    import psycopg
    from psycopg import sql
    kw = dict(host=s.db_host, port=s.db_port, user=s.db_owner_user, password=s.db_owner_password, autocommit=True)
    end = time.time() + WAIT
    while True:
        try:
            conn = psycopg.connect(dbname="postgres", **kw)
            break
        except psycopg.OperationalError as e:      # solo se espera si el servidor está arrancando o recuperándose
            if time.time() > end or not any(t in str(e) for t in ("starting up", "not yet accepting", "recovery")):
                raise
            time.sleep(3)
    with conn as c:
        if not c.execute("SELECT 1 FROM pg_database WHERE datname=%s", (s.db_name,)).fetchone():
            c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(s.db_name)))
        verb = "ALTER" if c.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (s.db_app_user,)).fetchone() else "CREATE"
        c.execute(sql.SQL(verb + " ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}").format(
            sql.Identifier(s.db_app_user), sql.Literal(s.db_app_password)))
    print("Base y rol de aplicación listos.")


cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
if cmd == "init":
    init()
elif cmd == "start":
    if run("pg_ctl.exe", "-D", DATA, "status", check=False):
        # Consola propia y oculta: si compartiera la ventana de quien lo inicia, cerrarla apagaría la base.
        log = DATA.parent / "postgres.log"
        code = subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "-l", str(log), "-w", "-t", str(WAIT), "start"],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
        if code:
            sys.exit(f"La base de datos no inició. Revise {log}")
        print("servidor iniciado")
    bootstrap()
elif cmd == "bootstrap":
    bootstrap()
elif cmd == "stop" and not (DATA / "postmaster.pid").exists():
    print("La base ya estaba detenida.")
elif cmd == "stop":
    run("pg_ctl.exe", "-D", DATA, "-m", "fast", "stop")
else:
    sys.exit(run("pg_ctl.exe", "-D", DATA, "status", check=False))
