from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from ..config import get_settings
from ..db import tenant_session
from ..deps import COOKIE, Ctx, RateLimit, find_user, get_ctx, need
from ..services.analytics import as_of
from ..security import DUMMY_HASH, hash_password, make_token, verify_password

router = APIRouter(prefix="/auth", tags=["autenticación"])
users = APIRouter(prefix="/users", tags=["administración"])
login_limit = RateLimit(20, 60)


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


def authenticate(b: Login) -> str:
    u = find_user(email=b.email.strip())
    ok = verify_password(u.password_hash if u else DUMMY_HASH, b.password)
    locked = bool(u and u.locked_until and u.locked_until > datetime.now(timezone.utc))
    good = bool(u and ok and u.is_active and not locked)
    if u and not locked:
        with tenant_session(u.company_id) as db:
            db.execute(text("SELECT auth_register_attempt(:i, :o)"), dict(i=u.id, o=good))
            db.execute(text("INSERT INTO audit_logs (company_id, user_id, action) VALUES (:c,:u,:a)"),
                       dict(c=u.company_id, u=u.id, a="login" if good else "login_fallido"))
            db.commit()
    if not good:        # mismo mensaje siempre: no revela si la cuenta existe o está bloqueada
        raise HTTPException(401, "Correo o contraseña incorrectos, o cuenta bloqueada temporalmente")
    return make_token(u.id, u.token_version)


@router.post("/login", dependencies=[Depends(login_limit)])
def login(b: Login, response: Response):
    """Inicia sesión en el navegador con una cookie HttpOnly."""
    s = get_settings()
    response.set_cookie(COOKIE, authenticate(b), max_age=s.token_minutes * 60, httponly=True, samesite="strict",
                        secure=s.cookie_secure, path="/")
    return {"ok": True}


@router.post("/token", dependencies=[Depends(login_limit)])
def token(b: Login):
    """Token para clientes de API (encabezado Authorization: Bearer)."""
    return {"access_token": authenticate(b), "token_type": "bearer"}


@router.post("/logout")
def logout(ctx: Annotated[Ctx, Depends(get_ctx)], response: Response):
    """Revoca todas las sesiones del usuario."""
    ctx.db.execute(text("SELECT auth_revoke_tokens(:i)"), dict(i=ctx.user_id))
    ctx.db.commit()
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(ctx: Annotated[Ctx, Depends(get_ctx)]):
    c = ctx.db.execute(text("SELECT id, code, name, industry, currency, is_synthetic FROM companies WHERE id=:i"), dict(i=ctx.company_id)).one()
    cs = []
    if "platform.admin" in ctx.permissions:
        cs = [dict(r._mapping) for r in ctx.db.execute(text("SELECT id, name FROM admin_list_companies()"))]
    return {"id": ctx.user_id, "email": ctx.email, "name": ctx.name, "role": ctx.role, "permissions": sorted(ctx.permissions),
            "branch_ids": ctx.branch_ids, "company": dict(c._mapping), "companies": cs, "as_of": as_of(ctx.db)}


class NewUser(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    full_name: str = Field(min_length=2, max_length=150)
    role: str
    password: str = Field(min_length=10, max_length=200)
    branch_ids: list[int] = []


class UserPatch(BaseModel):
    is_active: bool


Admin = Annotated[Ctx, Depends(need("users.manage"))]


@users.get("")
def list_users(ctx: Admin):
    us = ctx.db.execute(text("""SELECT u.id, u.email, u.full_name, r.code AS role, r.name AS role_name, u.is_active, u.last_login_at,
        ARRAY(SELECT b.name::text FROM user_branches ub JOIN branches b ON b.id=ub.branch_id WHERE ub.user_id=u.id ORDER BY 1) AS branches
        FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.id"""))
    rs = ctx.db.execute(text("SELECT code, name, all_branches FROM roles WHERE code<>'superadmin' ORDER BY id"))
    return {"users": [dict(r._mapping) for r in us], "roles": [dict(r._mapping) for r in rs]}


@users.post("", status_code=201)
def create_user(b: NewUser, ctx: Admin):
    role = ctx.db.execute(text("SELECT id, all_branches FROM roles WHERE code=:r AND code<>'superadmin'"), dict(r=b.role)).first()
    if not role:
        raise HTTPException(422, "Perfil no válido")
    if not role.all_branches and not b.branch_ids:
        raise HTTPException(422, "Este perfil requiere al menos una sucursal")
    if find_user(email=b.email):
        raise HTTPException(409, "Ese correo ya está registrado")
    uid = ctx.db.execute(text("""INSERT INTO users (company_id,role_id,email,full_name,password_hash)
        VALUES (:c,:r,lower(:e),:n,:p) RETURNING id"""),
        dict(c=ctx.company_id, r=role.id, e=b.email, n=b.full_name, p=hash_password(b.password))).scalar()
    for i in set() if role.all_branches else set(b.branch_ids):
        if not ctx.db.execute(text("SELECT 1 FROM branches WHERE id=:i"), dict(i=i)).first():
            raise HTTPException(422, "Sucursal no válida")
        ctx.db.execute(text("INSERT INTO user_branches (user_id,branch_id,company_id) VALUES (:u,:b,:c)"), dict(u=uid, b=i, c=ctx.company_id))
    ctx.audit("usuario_creado", user_id=uid, role=b.role)
    ctx.db.commit()
    return {"id": uid}


@users.patch("/{uid}")
def patch_user(uid: int, b: UserPatch, ctx: Admin):
    if uid == ctx.user_id:
        raise HTTPException(422, "No puede desactivar su propia cuenta")
    n = ctx.db.execute(text("UPDATE users SET is_active=:a, token_version=token_version+1, updated_at=now() WHERE id=:i"),
                       dict(a=b.is_active, i=uid)).rowcount
    if not n:
        raise HTTPException(404, "Usuario no encontrado")
    ctx.audit("usuario_actualizado", user_id=uid, is_active=b.is_active)
    ctx.db.commit()
    return {"ok": True}
