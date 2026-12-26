"""Row Level Security, permisos del rol de la API, funciones de autenticación y vistas."""
from alembic import op

from backend.app.config import get_settings

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Lista congelada: las tablas nuevas deben habilitar RLS en su propia migración (hay una prueba que lo exige).
TABLES = """alerts branches calendar_events categories daily_sales data_imports demand_forecasts forecast_runs forecasts
inventory inventory_movements jobs model_metrics model_versions operating_hours product_costs product_prices products
promotion_products promotions purchase_orders recommendations regions reports sales_targets scenarios suppliers
system_settings target_projections training_runs transaction_items transactions user_branches weather_data""".split()
CUR = "(SELECT nullif(current_setting('app.company_id', true), '')::bigint)"


def upgrade():
    app = get_settings().db_app_user
    op.execute(f'GRANT USAGE ON SCHEMA public TO "{app}"')
    op.execute(f'GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO "{app}"')
    for t in TABLES:
        op.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO "{app}"')
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant ON {t} USING (company_id = {CUR}) WITH CHECK (company_id = {CUR})")
    op.execute("ALTER TABLE companies ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant ON companies USING (id = {CUR})")
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant ON users USING (company_id = {CUR}) WITH CHECK (company_id = {CUR})")
    op.execute("ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY read_own ON audit_logs FOR SELECT USING (company_id = {CUR})")
    op.execute(f"CREATE POLICY append ON audit_logs FOR INSERT WITH CHECK (company_id = {CUR} OR company_id IS NULL)")
    op.execute(f'GRANT SELECT, UPDATE ON companies TO "{app}"')
    op.execute(f'GRANT SELECT, INSERT, UPDATE ON users TO "{app}"')
    op.execute(f'GRANT SELECT, INSERT ON audit_logs TO "{app}"')  # solo añadir: la API no puede alterar auditoría
    op.execute(f'GRANT SELECT ON roles, permissions, role_permissions TO "{app}"')

    # Antes de autenticar no hay empresa en la sesión; estas funciones exponen lo mínimo necesario.
    op.execute("""
    CREATE FUNCTION auth_find_user(p_email text, p_id bigint)
    RETURNS TABLE (id bigint, company_id bigint, role_id bigint, email text, full_name text, password_hash text,
                   is_active boolean, token_version bigint, locked_until timestamptz)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT u.id, u.company_id, u.role_id, u.email::text, u.full_name::text, u.password_hash::text,
             u.is_active AND coalesce(c.is_active, true), u.token_version, u.locked_until
      FROM users u LEFT JOIN companies c ON c.id = u.company_id
      WHERE (p_email IS NOT NULL AND u.email = lower(p_email)) OR (p_id IS NOT NULL AND u.id = p_id)
    $$""")
    op.execute("""
    CREATE FUNCTION auth_register_attempt(p_id bigint, p_ok boolean) RETURNS void
    LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
      UPDATE users SET
        failed_logins = CASE WHEN p_ok OR failed_logins >= 4 THEN 0 ELSE failed_logins + 1 END,
        locked_until = CASE WHEN p_ok THEN NULL WHEN failed_logins >= 4 THEN now() + interval '15 minutes'
                            ELSE locked_until END,
        last_login_at = CASE WHEN p_ok THEN now() ELSE last_login_at END
      WHERE id = p_id
    $$""")
    op.execute("""
    CREATE FUNCTION auth_revoke_tokens(p_id bigint) RETURNS void
    LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
      UPDATE users SET token_version = token_version + 1 WHERE id = p_id
    $$""")
    op.execute("""
    CREATE FUNCTION admin_list_companies() RETURNS TABLE (id bigint, code text, name text, industry text)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT id, code::text, name::text, industry::text FROM companies WHERE is_active ORDER BY id
    $$""")
    for f in ("auth_find_user(text, bigint)", "auth_register_attempt(bigint, boolean)", "auth_revoke_tokens(bigint)",
              "admin_list_companies()"):
        op.execute(f"REVOKE ALL ON FUNCTION {f} FROM PUBLIC")
        op.execute(f'GRANT EXECUTE ON FUNCTION {f} TO "{app}"')

    # security_invoker: la vista respeta las políticas RLS de quien consulta.
    op.execute("""
    CREATE VIEW v_sales WITH (security_invoker = true) AS
      SELECT s.company_id, s.sale_date, s.branch_id, b.name AS branch, b.region_id, s.product_id, p.sku,
             p.name AS product, p.category_id, c.name AS category, s.units_sold, s.units_returned, s.gross_sales,
             s.discount_amount, s.returns_amount, s.net_sales, s.cost_of_sales, s.waste_units, s.is_stockout
      FROM daily_sales s
      JOIN branches b ON b.company_id = s.company_id AND b.id = s.branch_id
      JOIN products p ON p.company_id = s.company_id AND p.id = s.product_id
      JOIN categories c ON c.company_id = p.company_id AND c.id = p.category_id""")
    op.execute(f'GRANT SELECT ON v_sales TO "{app}"')


def downgrade():
    op.execute("DROP VIEW v_sales")
    for f in ("auth_find_user(text, bigint)", "auth_register_attempt(bigint, boolean)", "auth_revoke_tokens(bigint)",
              "admin_list_companies()"):
        op.execute(f"DROP FUNCTION {f}")
    for t in [*TABLES, "companies", "users"]:
        op.execute(f"DROP POLICY tenant ON {t}")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY read_own ON audit_logs")
    op.execute("DROP POLICY append ON audit_logs")
    op.execute("ALTER TABLE audit_logs DISABLE ROW LEVEL SECURITY")
