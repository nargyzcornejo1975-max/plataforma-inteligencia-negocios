"""Autenticación, permisos y alcance por sucursal. Se valida siempre en el servidor."""
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import tenant_session
from .models import AuditLog
from .security import read_token
from .services.analytics import Filters, as_of

COOKIE = "hz_session"


@dataclass
class Ctx:
    db: Session
    user_id: int
    email: str
    name: str
    role: str
    company_id: int
    permissions: set[str]
    branch_ids: list[int] | None    # None = todas

    def audit(self, action: str, **detail):
        self.db.add(AuditLog(company_id=self.company_id, user_id=self.user_id, action=action, detail=detail or None))

    def check_branch(self, bid: int | None):
        if bid is not None and self.branch_ids is not None and bid not in self.branch_ids:
            raise HTTPException(403, "Sin acceso a esa sucursal")


def find_user(email=None, uid=None):
    with tenant_session(None) as db:
        return db.execute(text("SELECT * FROM auth_find_user(:e, :i)"), dict(e=email, i=uid)).first()


def get_ctx(request: Request):
    token, header = None, request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        token = header[7:]
    elif request.cookies.get(COOKIE):
        token = request.cookies[COOKIE]
        # Un formulario de otro sitio no puede añadir encabezados propios: bloquea CSRF junto con SameSite.
        if request.method not in ("GET", "HEAD") and request.headers.get("x-requested-with") != "horizonte":
            raise HTTPException(403, "Falta el encabezado X-Requested-With")
    claims = read_token(token) if token else None
    u = find_user(uid=claims[0]) if claims else None
    if not u or not u.is_active or u.token_version != claims[1]:
        raise HTTPException(401, "Sesión no válida o vencida")
    with tenant_session(u.company_id) as db:
        role = db.execute(text("SELECT code, all_branches FROM roles WHERE id=:r"), dict(r=u.role_id)).one()
        perms = set(db.execute(text("""SELECT p.code FROM role_permissions rp JOIN permissions p ON p.id=rp.permission_id
                                       WHERE rp.role_id=:r"""), dict(r=u.role_id)).scalars())
        cid = u.company_id
        if cid is None and "platform.admin" in perms:
            allowed = [c.id for c in db.execute(text("SELECT * FROM admin_list_companies()"))]
            asked = request.headers.get("x-company-id")
            cid = int(asked) if asked and asked.isdigit() else (allowed[0] if allowed else None)
            if cid not in allowed:
                raise HTTPException(404, "Empresa no encontrada")
        if cid is None:
            raise HTTPException(403, "El usuario no tiene una empresa asignada")
    with tenant_session(cid) as db:
        branches = None if role.all_branches else list(db.execute(text("SELECT branch_id FROM user_branches WHERE user_id=:u"), dict(u=u.id)).scalars())
        yield Ctx(db, u.id, u.email, u.full_name, role.code, cid, perms, branches)


def need(*perms: str):
    def dep(ctx: Annotated[Ctx, Depends(get_ctx)]) -> Ctx:
        if not set(perms) <= ctx.permissions:
            raise HTTPException(403, "Su perfil no tiene permiso para esta operación")
        return ctx
    return dep


def filters(ctx: Annotated[Ctx, Depends(get_ctx)], date_from: date | None = None, date_to: date | None = None,
            branch_ids: Annotated[list[int] | None, Query()] = None, product_ids: Annotated[list[int] | None, Query()] = None,
            category_ids: Annotated[list[int] | None, Query()] = None) -> Filters:
    return scoped(ctx, date_from, date_to, branch_ids, product_ids, category_ids)


def scoped(ctx: Ctx, date_from=None, date_to=None, branch_ids=None, product_ids=None, category_ids=None) -> Filters:
    if branch_ids and ctx.branch_ids is not None and not set(branch_ids) <= set(ctx.branch_ids):
        raise HTTPException(403, "Sin acceso a una de las sucursales solicitadas")
    end = date_to or as_of(ctx.db) or date.today()
    start = date_from or end - timedelta(days=29)
    if start > end:
        raise HTTPException(422, "La fecha inicial es posterior a la final")
    return Filters(start, end, branch_ids or ctx.branch_ids, product_ids or [], category_ids or [])


class RateLimit:
    """Ventana deslizante en memoria (un proceso). Con varias réplicas debe pasar a un almacén compartido."""

    def __init__(self, n: int, seconds: int):
        self.n, self.s, self.hits = n, seconds, defaultdict(deque)

    def __call__(self, request: Request):
        now, k = time.monotonic(), request.client.host if request.client else "?"
        q = self.hits[k]
        while q and now - q[0] > self.s:
            q.popleft()
        if len(q) >= self.n:
            raise HTTPException(429, "Demasiadas solicitudes; intente más tarde", headers={"Retry-After": str(self.s)})
        q.append(now)
