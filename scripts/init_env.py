"""Crea .env a partir de .env.example con secretos aleatorios. Nunca sobrescribe un .env existente."""
import re
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if env.exists():
    print(".env ya existe; no se modifica.")
else:
    t = (root / ".env.example").read_text(encoding="utf-8")
    for k, n in [("DB_OWNER_PASSWORD", 24), ("DB_APP_PASSWORD", 24), ("JWT_SECRET", 48), ("DEMO_PASSWORD", 12)]:
        t = re.sub(rf"^{k}=$", f"{k}={secrets.token_urlsafe(n)}", t, flags=re.M)
    env.write_text(t, encoding="utf-8")
    print(".env creado con secretos aleatorios.")
