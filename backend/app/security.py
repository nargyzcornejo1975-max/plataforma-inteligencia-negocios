"""Hash de contraseñas (Argon2id) y tokens JWT."""
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .config import get_settings

_ph = PasswordHasher()
# Hash de referencia: iguala el tiempo de respuesta cuando el correo no existe.
DUMMY_HASH = _ph.hash("sin-uso")


def hash_password(p: str) -> str:
    return _ph.hash(p)


def verify_password(h: str, p: str) -> bool:
    try:
        return _ph.verify(h, p)
    except (VerificationError, InvalidHashError):
        return False


def make_token(user_id: int, version: int) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "ver": version, "iat": now, "exp": now + timedelta(minutes=s.token_minutes)},
                      s.jwt_secret, algorithm="HS256")


def read_token(token: str) -> tuple[int, int] | None:
    try:
        d = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return int(d["sub"]), int(d["ver"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
