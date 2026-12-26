"""Roles, permisos y usuarios de demostración."""
from .config import get_settings
from .security import hash_password

PERMISSIONS = {
    "analytics.view": "Ver ventas, pronósticos, metas y alertas",
    "profitability.view": "Ver costos y rentabilidad",
    "inventory.view": "Ver inventario y recomendaciones",
    "alerts.manage": "Dar seguimiento a alertas",
    "data.import": "Importar información",
    "models.view": "Ver modelos y métricas",
    "models.manage": "Entrenar, activar y revertir modelos",
    "scenarios.run": "Simular escenarios",
    "reports.export": "Generar y exportar reportes",
    "users.manage": "Administrar usuarios",
    "platform.admin": "Cambiar de empresa",
}
ALL = [p for p in PERMISSIONS if p != "platform.admin"]
# código: (nombre, ve todas las sucursales, permisos)
ROLES = {
    "superadmin": ("Superadministrador", True, [*ALL, "platform.admin"]),
    "company_admin": ("Administrador de empresa", True, ALL),
    "executive": ("Director ejecutivo", True, ["analytics.view", "profitability.view", "inventory.view", "alerts.manage",
                                              "models.view", "scenarios.run", "reports.export"]),
    "regional_manager": ("Gerente regional", False, ["analytics.view", "profitability.view", "inventory.view",
                                                     "alerts.manage", "scenarios.run", "reports.export"]),
    "branch_manager": ("Gerente de sucursal", False, ["analytics.view", "inventory.view", "alerts.manage", "reports.export"]),
    "data_analyst": ("Analista de datos", True, ["analytics.view", "profitability.view", "inventory.view", "data.import",
                                                 "models.view", "models.manage", "scenarios.run", "reports.export"]),
    "inventory_manager": ("Responsable de inventarios", True, ["analytics.view", "inventory.view", "alerts.manage", "reports.export"]),
    "viewer": ("Usuario de consulta", True, ["analytics.view"]),
}
# correo, nombre, rol, empresa, sucursales
DEMO_USERS = [
    ("superadmin@demo.example", "Superadministrador Demo", "superadmin", None, []),
    ("admin@demo.example", "Administración Demo", "company_admin", "CAFE-DEMO", []),
    ("direccion@demo.example", "Dirección Demo", "executive", "CAFE-DEMO", []),
    ("regional@demo.example", "Gerencia Regional Demo", "regional_manager", "CAFE-DEMO", ["CENTRO", "NORTE", "AEROP"]),
    ("sur@demo.example", "Gerencia Sur Demo", "branch_manager", "CAFE-DEMO", ["SUR"]),
    ("analista@demo.example", "Analista Demo", "data_analyst", "CAFE-DEMO", []),
    ("inventarios@demo.example", "Inventarios Demo", "inventory_manager", "CAFE-DEMO", []),
    ("consulta@demo.example", "Consulta Demo", "viewer", "CAFE-DEMO", []),
    ("admin@moda.example", "Administración Moda Demo", "company_admin", "MODA-DEMO", []),
]


def seed_access(cur):
    """Idempotente. Los usuarios de demostración solo se crean fuera de producción y con DEMO_PASSWORD definida."""
    s = get_settings()
    for code, desc in PERMISSIONS.items():
        cur.execute("INSERT INTO permissions (code, description) VALUES (%s,%s) ON CONFLICT (code) DO UPDATE SET description=excluded.description", (code, desc))
    for code, (name, allb, perms) in ROLES.items():
        rid = cur.execute("""INSERT INTO roles (code, name, all_branches) VALUES (%s,%s,%s)
            ON CONFLICT (code) DO UPDATE SET name=excluded.name, all_branches=excluded.all_branches RETURNING id""", (code, name, allb)).fetchone()[0]
        cur.execute("DELETE FROM role_permissions WHERE role_id=%s", (rid,))
        cur.execute("INSERT INTO role_permissions SELECT %s, id FROM permissions WHERE code = ANY(%s)", (rid, perms))
    if s.app_env == "production" or not s.demo_password:
        return
    pw = hash_password(s.demo_password)
    for email, name, role, company, branches in DEMO_USERS:
        cid = None
        if company:
            row = cur.execute("SELECT id FROM companies WHERE code=%s", (company,)).fetchone()
            if not row:
                continue
            cid = row[0]
        uid = cur.execute("""INSERT INTO users (company_id, role_id, email, full_name, password_hash)
            SELECT %s, id, %s, %s, %s FROM roles WHERE code=%s
            ON CONFLICT (email) DO UPDATE SET password_hash=excluded.password_hash, company_id=excluded.company_id RETURNING id""",
                          (cid, email, name, pw, role)).fetchone()[0]
        for b in branches:
            cur.execute("""INSERT INTO user_branches (user_id, branch_id, company_id)
                SELECT %s, id, company_id FROM branches WHERE company_id=%s AND code=%s ON CONFLICT DO NOTHING""", (uid, cid, b))
