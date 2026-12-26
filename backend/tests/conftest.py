"""Base de datos de prueba propia (<DB_NAME>_test), recreada en cada sesión. Nunca usa la base de desarrollo."""
import os
import shutil
import tempfile
from pathlib import Path

import pytest

TMP = Path(tempfile.mkdtemp(prefix="hz-test-"))
os.environ["DB_NAME"] = "horizonte_test"
os.environ["ARTIFACTS_DIR"] = str(TMP / "artifacts")
os.environ["APP_ENV"] = "test"

import psycopg  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.config import ROOT, get_settings  # noqa: E402

S = get_settings()
assert S.db_name == "horizonte_test"


@pytest.fixture(scope="session")
def data():
    """MODA: 3 años (permite entrenar). CAFE: 200 días con tickets; es la segunda empresa para probar aislamiento."""
    from backend.app.access import seed_access
    from backend.app.db import app_engine, owner_engine
    from data_engineering.generator import generate
    from data_engineering.load import check_totals, load_company
    from data_engineering.profiles import CAFE, MODA
    kw = dict(host=S.db_host, port=S.db_port, user=S.db_owner_user, password=S.db_owner_password, autocommit=True)
    with psycopg.connect(dbname="postgres", **kw) as c:
        c.execute("DROP DATABASE IF EXISTS horizonte_test WITH (FORCE)")
        c.execute("CREATE DATABASE horizonte_test")
    command.upgrade(Config(ROOT / "alembic.ini"), "head")
    out = {}
    raw = owner_engine().raw_connection()
    cur = raw.cursor()
    for prof, days in ((MODA, 1095), (CAFE, 200)):
        folder = TMP / prof.code
        out[prof.code] = {"summary": generate(prof, 11, folder, days=days), "folder": folder}
        out[prof.code]["id"] = load_company(cur, prof, folder)
        check_totals(cur, out[prof.code]["id"], True)
    seed_access(cur)
    raw.commit()
    raw.close()
    yield out
    app_engine().dispose()
    owner_engine().dispose()
    shutil.rmtree(TMP, ignore_errors=True)


@pytest.fixture(scope="session")
def trained(data):
    from machine_learning.predict import generate
    from machine_learning.train import train_company
    cid = data["MODA-DEMO"]["id"]
    res = train_company(cid, lambda *_: None)
    generate(cid, lambda *_: None)
    return res


@pytest.fixture(scope="session")
def login(data):
    from backend.app.main import app
    cache = {}

    def _login(email):
        if email not in cache:
            c = TestClient(app)
            r = c.post("/api/v1/auth/token", json={"email": email, "password": S.demo_password})
            assert r.status_code == 200, r.text
            c.headers["Authorization"] = "Bearer " + r.json()["access_token"]
            cache[email] = c
        return cache[email]
    return _login
