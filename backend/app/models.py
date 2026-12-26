"""Modelo relacional. Importes en NUMERIC; toda tabla de negocio lleva company_id (aislamiento RLS)."""
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import (BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Identity, Index,
                        Numeric, SmallInteger, String, Text, UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

Money = Numeric(14, 2)
UnitMoney = Numeric(12, 4)
Qty = Numeric(14, 3)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB, datetime: DateTime(timezone=True),
                           int: BigInteger}


class Stamp:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class PK:
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)


class CompanyRef:
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))


class Tenant(PK, CompanyRef, Stamp):
    pass


def tenant_ref(col: str, table: str, ondelete: str | None = None):
    """FK compuesta: impide referenciar filas de otra empresa incluso con un error en la aplicación."""
    return ForeignKeyConstraint(["company_id", col], [f"{table}.company_id", f"{table}.id"], ondelete=ondelete)


TRUE, FALSE, ZERO = text("true"), text("false"), text("0")


# ---------------------------------------------------------------- organización y acceso
class Company(PK, Stamp, Base):
    __tablename__ = "companies"
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    industry: Mapped[str] = mapped_column(String(60))
    currency: Mapped[str] = mapped_column(String(3))
    timezone: Mapped[str] = mapped_column(String(60))
    is_synthetic: Mapped[bool] = mapped_column(server_default=FALSE)
    is_active: Mapped[bool] = mapped_column(server_default=TRUE)


class Region(Tenant, Base):
    __tablename__ = "regions"
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(100))
    __table_args__ = (UniqueConstraint("company_id", "code"), UniqueConstraint("company_id", "id"))


class Branch(Tenant, Base):
    __tablename__ = "branches"
    region_id: Mapped[int]
    code: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(120))
    profile: Mapped[str | None] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(server_default=TRUE)
    __table_args__ = (UniqueConstraint("company_id", "code"), UniqueConstraint("company_id", "id"),
                      tenant_ref("region_id", "regions"))


class Role(PK, Stamp, Base):
    __tablename__ = "roles"
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    all_branches: Mapped[bool] = mapped_column(server_default=TRUE)


class Permission(PK, Stamp, Base):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str] = mapped_column(String(200))


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)


class User(PK, Stamp, Base):
    __tablename__ = "users"
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    full_name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(server_default=TRUE)
    token_version: Mapped[int] = mapped_column(server_default=ZERO)
    failed_logins: Mapped[int] = mapped_column(server_default=ZERO)
    locked_until: Mapped[datetime | None]
    last_login_at: Mapped[datetime | None]


class UserBranch(CompanyRef, Base):
    __tablename__ = "user_branches"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    branch_id: Mapped[int] = mapped_column(primary_key=True)
    __table_args__ = (tenant_ref("branch_id", "branches", "CASCADE"),)


# ---------------------------------------------------------------- catálogo
class Category(Tenant, Base):
    __tablename__ = "categories"
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(100))
    target_cost_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    __table_args__ = (UniqueConstraint("company_id", "code"), UniqueConstraint("company_id", "id"))


class Supplier(Tenant, Base):
    __tablename__ = "suppliers"
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(150))
    lead_time_days: Mapped[int]
    __table_args__ = (UniqueConstraint("company_id", "code"), UniqueConstraint("company_id", "id"),
                      CheckConstraint("lead_time_days >= 0", name="ck_suppliers_lead"))


class Product(Tenant, Base):
    __tablename__ = "products"
    category_id: Mapped[int]
    supplier_id: Mapped[int | None]
    sku: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(150))
    unit: Mapped[str] = mapped_column(String(20), server_default="unidad")
    shelf_life_days: Mapped[int | None]
    is_seasonal: Mapped[bool] = mapped_column(server_default=FALSE)
    season_from: Mapped[int | None] = mapped_column(SmallInteger, comment="MMDD de inicio de temporada")
    season_to: Mapped[int | None] = mapped_column(SmallInteger, comment="MMDD de fin; puede cruzar el año")
    is_active: Mapped[bool] = mapped_column(server_default=TRUE)
    __table_args__ = (UniqueConstraint("company_id", "sku"), UniqueConstraint("company_id", "id"),
                      tenant_ref("category_id", "categories"), tenant_ref("supplier_id", "suppliers"))


class ProductPrice(Tenant, Base):
    __tablename__ = "product_prices"
    product_id: Mapped[int]
    branch_id: Mapped[int]
    price: Mapped[Decimal] = mapped_column(UnitMoney)
    valid_from: Mapped[date]
    __table_args__ = (UniqueConstraint("company_id", "product_id", "branch_id", "valid_from"),
                      tenant_ref("product_id", "products", "CASCADE"), tenant_ref("branch_id", "branches", "CASCADE"),
                      CheckConstraint("price >= 0", name="ck_prices_nonneg"))


class ProductCost(Tenant, Base):
    __tablename__ = "product_costs"
    product_id: Mapped[int]
    cost: Mapped[Decimal] = mapped_column(UnitMoney)
    valid_from: Mapped[date]
    __table_args__ = (UniqueConstraint("company_id", "product_id", "valid_from"),
                      tenant_ref("product_id", "products", "CASCADE"),
                      CheckConstraint("cost >= 0", name="ck_costs_nonneg"))


# ---------------------------------------------------------------- hechos
class Transaction(PK, CompanyRef, Base):
    __tablename__ = "transactions"
    branch_id: Mapped[int]
    external_ref: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(10), server_default="sale")
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), comment="Hora local de la sucursal")
    net_amount: Mapped[Decimal] = mapped_column(Money)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    __table_args__ = (UniqueConstraint("company_id", "external_ref"), UniqueConstraint("company_id", "id"),
                      Index("ix_transactions_branch_time", "company_id", "branch_id", "sold_at"),
                      Index("ix_transactions_time", "company_id", "sold_at"),
                      CheckConstraint("kind IN ('sale','return')", name="ck_transactions_kind"),
                      tenant_ref("branch_id", "branches"))


class TransactionItem(PK, CompanyRef, Base):
    __tablename__ = "transaction_items"
    transaction_id: Mapped[int]
    product_id: Mapped[int]
    quantity: Mapped[Decimal] = mapped_column(Qty)
    unit_price: Mapped[Decimal] = mapped_column(UnitMoney)
    discount_amount: Mapped[Decimal] = mapped_column(Money)
    net_amount: Mapped[Decimal] = mapped_column(Money)
    __table_args__ = (Index("ix_items_transaction", "company_id", "transaction_id"),
                      tenant_ref("transaction_id", "transactions", "CASCADE"), tenant_ref("product_id", "products"))


class DailySale(Tenant, Base):
    __tablename__ = "daily_sales"
    branch_id: Mapped[int]
    product_id: Mapped[int]
    sale_date: Mapped[date]
    units_sold: Mapped[Decimal] = mapped_column(Qty)
    units_returned: Mapped[Decimal] = mapped_column(Qty, server_default=ZERO)
    gross_sales: Mapped[Decimal] = mapped_column(Money)
    discount_amount: Mapped[Decimal] = mapped_column(Money, server_default=ZERO)
    returns_amount: Mapped[Decimal] = mapped_column(Money, server_default=ZERO)
    net_sales: Mapped[Decimal] = mapped_column(Money)
    cost_of_sales: Mapped[Decimal | None] = mapped_column(Money)
    waste_units: Mapped[Decimal] = mapped_column(Qty, server_default=ZERO)
    closing_stock: Mapped[Decimal | None] = mapped_column(Qty)
    is_stockout: Mapped[bool] = mapped_column(server_default=FALSE,
                                              comment="Observable: el inventario llegó a cero durante el día")
    source: Mapped[str] = mapped_column(String(20), server_default="import")
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "product_id", "sale_date"),
                      Index("ix_daily_sales_date", "company_id", "sale_date"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"),
                      CheckConstraint("units_sold >= 0 AND units_returned >= 0 AND gross_sales >= 0 "
                                      "AND discount_amount >= 0 AND returns_amount >= 0 AND waste_units >= 0",
                                      name="ck_daily_nonneg"),
                      CheckConstraint("net_sales = gross_sales - discount_amount - returns_amount",
                                      name="ck_daily_net"))


class Inventory(Tenant, Base):
    __tablename__ = "inventory"
    branch_id: Mapped[int]
    product_id: Mapped[int]
    on_hand: Mapped[Decimal] = mapped_column(Qty)
    counted_on: Mapped[date]
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "product_id"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"),
                      CheckConstraint("on_hand >= 0", name="ck_inventory_nonneg"))


class InventoryMovement(Tenant, Base):
    __tablename__ = "inventory_movements"
    branch_id: Mapped[int]
    product_id: Mapped[int]
    moved_on: Mapped[date]
    kind: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[Decimal] = mapped_column(Qty)
    __table_args__ = (Index("ix_movements", "company_id", "branch_id", "product_id", "moved_on"),
                      CheckConstraint("kind IN ('receipt','sale','waste','adjustment')", name="ck_movement_kind"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"))


class PurchaseOrder(Tenant, Base):
    __tablename__ = "purchase_orders"
    branch_id: Mapped[int]
    product_id: Mapped[int]
    supplier_id: Mapped[int]
    quantity: Mapped[Decimal] = mapped_column(Qty)
    ordered_on: Mapped[date]
    expected_on: Mapped[date]
    status: Mapped[str] = mapped_column(String(12))
    __table_args__ = (Index("ix_po_open", "company_id", "status", "expected_on"),
                      CheckConstraint("status IN ('open','received','cancelled')", name="ck_po_status"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"),
                      tenant_ref("supplier_id", "suppliers"))


class SalesTarget(Tenant, Base):
    __tablename__ = "sales_targets"
    branch_id: Mapped[int]
    month: Mapped[date] = mapped_column(comment="Primer día del mes")
    amount: Mapped[Decimal] = mapped_column(Money)
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "month"), tenant_ref("branch_id", "branches"),
                      CheckConstraint("amount >= 0 AND extract(day from month) = 1", name="ck_targets"))


class Promotion(Tenant, Base):
    __tablename__ = "promotions"
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(150))
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    budget: Mapped[Decimal | None] = mapped_column(Money)
    __table_args__ = (UniqueConstraint("company_id", "code"), UniqueConstraint("company_id", "id"),
                      CheckConstraint("ends_on >= starts_on AND discount_pct BETWEEN 0 AND 100", name="ck_promotions"))


class PromotionProduct(CompanyRef, Base):
    __tablename__ = "promotion_products"
    promotion_id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(primary_key=True)
    __table_args__ = (tenant_ref("promotion_id", "promotions", "CASCADE"),
                      tenant_ref("product_id", "products", "CASCADE"))


class CalendarEvent(Tenant, Base):
    __tablename__ = "calendar_events"
    branch_id: Mapped[int | None] = mapped_column(comment="NULL = toda la empresa")
    event_date: Mapped[date]
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(150))
    known_in_advance: Mapped[bool] = mapped_column(server_default=TRUE,
                                                   comment="Solo estos eventos pueden ser variables predictivas")
    __table_args__ = (Index("ix_events", "company_id", "event_date"), tenant_ref("branch_id", "branches"))


class Weather(Tenant, Base):
    __tablename__ = "weather_data"
    branch_id: Mapped[int]
    observed_on: Mapped[date]
    temp_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    rain_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "observed_on"), tenant_ref("branch_id", "branches"))


class OperatingHours(Tenant, Base):
    __tablename__ = "operating_hours"
    branch_id: Mapped[int]
    weekday: Mapped[int] = mapped_column(SmallInteger, comment="0 = lunes")
    opens_at: Mapped[time | None]
    closes_at: Mapped[time | None]
    is_closed: Mapped[bool] = mapped_column(server_default=FALSE)
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "weekday"), tenant_ref("branch_id", "branches"),
                      CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekday"))


# ---------------------------------------------------------------- ML
class TrainingRun(Tenant, Base):
    __tablename__ = "training_runs"
    task: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime]
    finished_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(12))
    data_from: Mapped[date | None]
    data_to: Mapped[date | None]
    data_hash: Mapped[str | None] = mapped_column(String(64))
    comparison: Mapped[dict[str, Any] | None]
    notes: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("company_id", "id"),)


class ModelVersion(Tenant, Base):
    __tablename__ = "model_versions"
    training_run_id: Mapped[int]
    task: Mapped[str] = mapped_column(String(20))
    version: Mapped[int]
    algorithm: Mapped[str] = mapped_column(String(40))
    hyperparameters: Mapped[dict[str, Any]]
    features: Mapped[list[Any]]
    max_horizon: Mapped[int]
    status: Mapped[str] = mapped_column(String(12))
    artifact_path: Mapped[str] = mapped_column(String(300))
    artifact_sha256: Mapped[str] = mapped_column(String(64))
    summary: Mapped[dict[str, Any]]
    promotion_note: Mapped[str | None] = mapped_column(Text)
    activated_at: Mapped[datetime | None]
    last_run_at: Mapped[datetime | None]
    __table_args__ = (UniqueConstraint("company_id", "task", "version"), UniqueConstraint("company_id", "id"),
                      Index("uq_one_active_model", "company_id", "task", unique=True,
                            postgresql_where=text("status = 'active'")),
                      CheckConstraint("status IN ('candidate','active','inactive')", name="ck_model_status"),
                      CheckConstraint("task IN ('branch_sales','product_demand')", name="ck_model_task"),
                      tenant_ref("training_run_id", "training_runs", "CASCADE"))


class ModelMetric(Tenant, Base):
    __tablename__ = "model_metrics"
    training_run_id: Mapped[int]
    algorithm: Mapped[str] = mapped_column(String(40))
    split: Mapped[str] = mapped_column(String(12))
    dimension: Mapped[str] = mapped_column(String(20))
    dim_value: Mapped[str] = mapped_column(String(80))
    n: Mapped[int]
    mae: Mapped[float | None]
    rmse: Mapped[float | None]
    wape: Mapped[float | None]
    mape: Mapped[float | None]
    smape: Mapped[float | None]
    bias: Mapped[float | None]
    coverage: Mapped[float | None]
    __table_args__ = (Index("ix_metrics_run", "company_id", "training_run_id"),
                      tenant_ref("training_run_id", "training_runs", "CASCADE"))


class ForecastRun(Tenant, Base):
    __tablename__ = "forecast_runs"
    model_version_id: Mapped[int]
    task: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(10))
    origin_date: Mapped[date]
    horizon: Mapped[int]
    is_current: Mapped[bool] = mapped_column(server_default=FALSE)
    __table_args__ = (UniqueConstraint("company_id", "id"),
                      Index("ix_forecast_runs_current", "company_id", "task", "kind", "is_current"),
                      CheckConstraint("kind IN ('official','backtest')", name="ck_run_kind"),
                      tenant_ref("model_version_id", "model_versions", "CASCADE"))


class Forecast(PK, CompanyRef, Base):
    """Ventas netas por sucursal. Los totales de empresa se obtienen sumando sucursales."""
    __tablename__ = "forecasts"
    run_id: Mapped[int]
    branch_id: Mapped[int]
    origin_date: Mapped[date]
    target_date: Mapped[date]
    horizon: Mapped[int] = mapped_column(SmallInteger)
    lower: Mapped[Decimal] = mapped_column(Money)
    predicted: Mapped[Decimal] = mapped_column(Money)
    upper: Mapped[Decimal] = mapped_column(Money)
    __table_args__ = (UniqueConstraint("run_id", "branch_id", "origin_date", "target_date"),
                      Index("ix_forecasts_target", "company_id", "branch_id", "target_date"),
                      tenant_ref("run_id", "forecast_runs", "CASCADE"), tenant_ref("branch_id", "branches"))


class DemandForecast(PK, CompanyRef, Base):
    __tablename__ = "demand_forecasts"
    run_id: Mapped[int]
    branch_id: Mapped[int]
    product_id: Mapped[int]
    target_date: Mapped[date]
    horizon: Mapped[int] = mapped_column(SmallInteger)
    lower: Mapped[Decimal] = mapped_column(Qty)
    predicted: Mapped[Decimal] = mapped_column(Qty)
    upper: Mapped[Decimal] = mapped_column(Qty)
    revenue: Mapped[Decimal] = mapped_column(Money, comment="Conciliado: suma igual al pronóstico de la sucursal")
    __table_args__ = (UniqueConstraint("run_id", "branch_id", "product_id", "target_date"),
                      Index("ix_demand_target", "company_id", "product_id", "target_date"),
                      tenant_ref("run_id", "forecast_runs", "CASCADE"), tenant_ref("branch_id", "branches"),
                      tenant_ref("product_id", "products"))


class TargetProjection(Tenant, Base):
    __tablename__ = "target_projections"
    run_id: Mapped[int]
    branch_id: Mapped[int | None] = mapped_column(comment="NULL = empresa completa")
    month: Mapped[date]
    actual_to_date: Mapped[Decimal] = mapped_column(Money)
    forecast_remaining: Mapped[Decimal] = mapped_column(Money)
    close_lower: Mapped[Decimal] = mapped_column(Money)
    close_upper: Mapped[Decimal] = mapped_column(Money)
    target: Mapped[Decimal | None] = mapped_column(Money)
    probability: Mapped[float | None] = mapped_column(comment="Distribución empírica de errores del backtest")
    samples: Mapped[int]
    __table_args__ = (tenant_ref("run_id", "forecast_runs", "CASCADE"), tenant_ref("branch_id", "branches"))


# ---------------------------------------------------------------- operación
class Alert(Tenant, Base):
    __tablename__ = "alerts"
    dedupe_key: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30))
    priority: Mapped[str] = mapped_column(String(10))
    branch_id: Mapped[int | None]
    product_id: Mapped[int | None]
    alert_date: Mapped[date]
    reason: Mapped[str] = mapped_column(Text)
    impact_amount: Mapped[Decimal | None] = mapped_column(Money)
    recommendation: Mapped[str] = mapped_column(Text)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(12), server_default="open")
    __table_args__ = (UniqueConstraint("company_id", "dedupe_key"),
                      Index("ix_alerts_open", "company_id", "status", "priority"),
                      CheckConstraint("status IN ('open','in_progress','resolved','dismissed')", name="ck_alert_status"),
                      CheckConstraint("priority IN ('critical','high','medium','low')", name="ck_alert_priority"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"))


class Recommendation(Tenant, Base):
    __tablename__ = "recommendations"
    branch_id: Mapped[int]
    product_id: Mapped[int]
    as_of: Mapped[date]
    kind: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[Decimal | None] = mapped_column(Qty)
    assumptions: Mapped[dict[str, Any]]
    __table_args__ = (UniqueConstraint("company_id", "branch_id", "product_id", "as_of", "kind"),
                      tenant_ref("branch_id", "branches"), tenant_ref("product_id", "products"))


class Scenario(Tenant, Base):
    __tablename__ = "scenarios"
    name: Mapped[str] = mapped_column(String(150))
    inputs: Mapped[dict[str, Any]]
    results: Mapped[dict[str, Any]]
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Report(Tenant, Base):
    __tablename__ = "reports"
    kind: Mapped[str] = mapped_column(String(30))
    format: Mapped[str] = mapped_column(String(5))
    parameters: Mapped[dict[str, Any]]
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class DataImport(Tenant, Base):
    __tablename__ = "data_imports"
    entity: Mapped[str] = mapped_column(String(30))
    filename: Mapped[str] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64))
    stored_path: Mapped[str | None] = mapped_column(String(300))
    mapping: Mapped[dict[str, Any] | None]
    status: Mapped[str] = mapped_column(String(12))
    rows_total: Mapped[int] = mapped_column(server_default=ZERO)
    rows_valid: Mapped[int] = mapped_column(server_default=ZERO)
    rows_rejected: Mapped[int] = mapped_column(server_default=ZERO)
    rows_inserted: Mapped[int] = mapped_column(server_default=ZERO)
    rows_updated: Mapped[int] = mapped_column(server_default=ZERO)
    quality: Mapped[dict[str, Any] | None]
    errors: Mapped[list[Any] | None]
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    __table_args__ = (CheckConstraint("status IN ('uploaded','validated','completed','failed')",
                                      name="ck_import_status"),)


class Job(Tenant, Base):
    """Cola de tareas sobre PostgreSQL (FOR UPDATE SKIP LOCKED); el índice parcial evita duplicados."""
    __tablename__ = "jobs"
    kind: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(10), server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default=ZERO)
    max_attempts: Mapped[int] = mapped_column(server_default=text("3"))
    run_after: Mapped[datetime] = mapped_column(server_default=func.now())
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    message: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    __table_args__ = (Index("uq_job_pending", "company_id", "kind", unique=True,
                            postgresql_where=text("status IN ('queued','running')")),
                      CheckConstraint("status IN ('queued','running','done','failed')", name="ck_job_status"))


class AuditLog(PK, Base):
    __tablename__ = "audit_logs"
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[dict[str, Any] | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class SystemSetting(Tenant, Base):
    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(60))
    value: Mapped[dict[str, Any]]
    __table_args__ = (UniqueConstraint("company_id", "key"),)


# Tablas aisladas con RLS. users y audit_logs tienen políticas propias en la migración.
RLS_TABLES = sorted(t.name for t in Base.metadata.sorted_tables
                    if "company_id" in t.c and t.name not in ("users", "audit_logs"))
