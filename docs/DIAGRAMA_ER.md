# Diagrama entidad-relación

Generado con `python scripts/gen_docs.py`. Las llaves hacia `companies` se omiten para que el diagrama sea legible: casi todas las tablas tienen `company_id`.

## Organización y acceso

```mermaid
erDiagram
  companies {
    string code
    string name
    string industry
    string currency
    string timezone
    boolean is_synthetic
    boolean is_active
    biginteger id PK
  }
  regions {
    string code
    string name
    biginteger id PK
    biginteger company_id FK
  }
  branches {
    biginteger region_id FK
    string code
    string name
    string profile
    boolean is_active
    biginteger id PK
    biginteger company_id FK
  }
  regions ||--o{ branches : region_id
  roles {
    string code
    string name
    boolean all_branches
    biginteger id PK
  }
  permissions {
    string code
    string description
    biginteger id PK
  }
  role_permissions {
    biginteger role_id PK
    biginteger permission_id PK
  }
  roles ||--o{ role_permissions : role_id
  permissions ||--o{ role_permissions : permission_id
  users {
    biginteger company_id FK
    biginteger role_id FK
    string email
    string full_name
    string password_hash
    boolean is_active
    biginteger token_version
    biginteger failed_logins
    datetime locked_until
    datetime last_login_at
    biginteger id PK
  }
  roles ||--o{ users : role_id
  user_branches {
    biginteger user_id PK
    biginteger branch_id PK
    biginteger company_id FK
  }
  branches ||--o{ user_branches : branch_id
  users ||--o{ user_branches : user_id
  audit_logs {
    biginteger company_id FK
    biginteger user_id FK
    string action
    jsonb detail
    biginteger id PK
  }
  users ||--o{ audit_logs : user_id
  system_settings {
    string key
    jsonb value
    biginteger id PK
    biginteger company_id FK
  }
```

## Catálogos

```mermaid
erDiagram
  categories {
    string code
    string name
    numeric target_cost_pct
    biginteger id PK
    biginteger company_id FK
  }
  suppliers {
    string code
    string name
    biginteger lead_time_days
    biginteger id PK
    biginteger company_id FK
  }
  products {
    biginteger category_id FK
    biginteger supplier_id FK
    string sku
    string name
    string unit
    biginteger shelf_life_days
    boolean is_seasonal
    smallinteger season_from
    smallinteger season_to
    boolean is_active
    biginteger id PK
    biginteger company_id FK
  }
  suppliers ||--o{ products : supplier_id
  categories ||--o{ products : category_id
  product_prices {
    biginteger product_id FK
    biginteger branch_id FK
    numeric price
    date valid_from
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ product_prices : branch_id
  products ||--o{ product_prices : product_id
  product_costs {
    biginteger product_id FK
    numeric cost
    date valid_from
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ product_costs : product_id
  promotions {
    string code
    string name
    numeric discount_pct
    date starts_on
    date ends_on
    numeric budget
    biginteger id PK
    biginteger company_id FK
  }
  promotion_products {
    biginteger promotion_id PK
    biginteger product_id PK
    biginteger company_id FK
  }
  promotions ||--o{ promotion_products : promotion_id
  products ||--o{ promotion_products : product_id
```

## Operación

```mermaid
erDiagram
  transactions {
    biginteger branch_id FK
    string external_ref
    string kind
    datetime sold_at
    numeric net_amount
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ transactions : branch_id
  transaction_items {
    biginteger transaction_id FK
    biginteger product_id FK
    numeric quantity
    numeric unit_price
    numeric discount_amount
    numeric net_amount
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ transaction_items : product_id
  transactions ||--o{ transaction_items : transaction_id
  daily_sales {
    biginteger branch_id FK
    biginteger product_id FK
    date sale_date
    numeric units_sold
    numeric units_returned
    numeric gross_sales
    numeric discount_amount
    numeric returns_amount
    numeric net_sales
    numeric cost_of_sales
    numeric waste_units
    numeric closing_stock
    boolean is_stockout
    string source
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ daily_sales : product_id
  branches ||--o{ daily_sales : branch_id
  inventory {
    biginteger branch_id FK
    biginteger product_id FK
    numeric on_hand
    date counted_on
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ inventory : product_id
  branches ||--o{ inventory : branch_id
  inventory_movements {
    biginteger branch_id FK
    biginteger product_id FK
    date moved_on
    string kind
    numeric quantity
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ inventory_movements : product_id
  branches ||--o{ inventory_movements : branch_id
  purchase_orders {
    biginteger branch_id FK
    biginteger product_id FK
    biginteger supplier_id FK
    numeric quantity
    date ordered_on
    date expected_on
    string status
    biginteger id PK
    biginteger company_id FK
  }
  suppliers ||--o{ purchase_orders : supplier_id
  products ||--o{ purchase_orders : product_id
  branches ||--o{ purchase_orders : branch_id
  sales_targets {
    biginteger branch_id FK
    date month
    numeric amount
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ sales_targets : branch_id
  data_imports {
    string entity
    string filename
    string file_sha256
    string stored_path
    jsonb mapping
    string status
    biginteger rows_total
    biginteger rows_valid
    biginteger rows_rejected
    biginteger rows_inserted
    biginteger rows_updated
    jsonb quality
    jsonb errors
    biginteger created_by FK
    biginteger id PK
    biginteger company_id FK
  }
  users ||--o{ data_imports : created_by
```

## Contexto

```mermaid
erDiagram
  calendar_events {
    biginteger branch_id FK
    date event_date
    string kind
    string name
    boolean known_in_advance
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ calendar_events : branch_id
  weather_data {
    biginteger branch_id FK
    date observed_on
    numeric temp_c
    numeric rain_mm
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ weather_data : branch_id
  operating_hours {
    biginteger branch_id FK
    smallinteger weekday
    time opens_at
    time closes_at
    boolean is_closed
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ operating_hours : branch_id
```

## Modelos y pronósticos

```mermaid
erDiagram
  training_runs {
    string task
    datetime started_at
    datetime finished_at
    string status
    date data_from
    date data_to
    string data_hash
    jsonb comparison
    text notes
    biginteger id PK
    biginteger company_id FK
  }
  model_versions {
    biginteger training_run_id FK
    string task
    biginteger version
    string algorithm
    jsonb hyperparameters
    jsonb features
    biginteger max_horizon
    string status
    string artifact_path
    string artifact_sha256
    jsonb summary
    text promotion_note
    datetime activated_at
    datetime last_run_at
    biginteger id PK
    biginteger company_id FK
  }
  training_runs ||--o{ model_versions : training_run_id
  model_metrics {
    biginteger training_run_id FK
    string algorithm
    string split
    string dimension
    string dim_value
    biginteger n
    double mae
    double rmse
    double wape
    double mape
    double smape
    double bias
    double coverage
    biginteger id PK
    biginteger company_id FK
  }
  training_runs ||--o{ model_metrics : training_run_id
  forecast_runs {
    biginteger model_version_id FK
    string task
    string kind
    date origin_date
    biginteger horizon
    boolean is_current
    biginteger id PK
    biginteger company_id FK
  }
  model_versions ||--o{ forecast_runs : model_version_id
  forecasts {
    biginteger run_id FK
    biginteger branch_id FK
    date origin_date
    date target_date
    smallinteger horizon
    numeric lower
    numeric predicted
    numeric upper
    biginteger id PK
    biginteger company_id FK
  }
  forecast_runs ||--o{ forecasts : run_id
  branches ||--o{ forecasts : branch_id
  demand_forecasts {
    biginteger run_id FK
    biginteger branch_id FK
    biginteger product_id FK
    date target_date
    smallinteger horizon
    numeric lower
    numeric predicted
    numeric upper
    numeric revenue
    biginteger id PK
    biginteger company_id FK
  }
  branches ||--o{ demand_forecasts : branch_id
  products ||--o{ demand_forecasts : product_id
  forecast_runs ||--o{ demand_forecasts : run_id
  target_projections {
    biginteger run_id FK
    biginteger branch_id FK
    date month
    numeric actual_to_date
    numeric forecast_remaining
    numeric close_lower
    numeric close_upper
    numeric target
    double probability
    biginteger samples
    biginteger id PK
    biginteger company_id FK
  }
  forecast_runs ||--o{ target_projections : run_id
  branches ||--o{ target_projections : branch_id
```

## Resultados y tareas

```mermaid
erDiagram
  alerts {
    string dedupe_key
    string kind
    string priority
    biginteger branch_id FK
    biginteger product_id FK
    date alert_date
    text reason
    numeric impact_amount
    text recommendation
    biginteger assigned_to FK
    string status
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ alerts : product_id
  branches ||--o{ alerts : branch_id
  users ||--o{ alerts : assigned_to
  jobs {
    string kind
    string status
    biginteger attempts
    biginteger max_attempts
    datetime run_after
    datetime started_at
    datetime finished_at
    text message
    biginteger requested_by FK
    biginteger id PK
    biginteger company_id FK
  }
  users ||--o{ jobs : requested_by
  recommendations {
    biginteger branch_id FK
    biginteger product_id FK
    date as_of
    string kind
    numeric quantity
    jsonb assumptions
    biginteger id PK
    biginteger company_id FK
  }
  products ||--o{ recommendations : product_id
  branches ||--o{ recommendations : branch_id
  reports {
    string kind
    string format
    jsonb parameters
    biginteger created_by FK
    biginteger id PK
    biginteger company_id FK
  }
  users ||--o{ reports : created_by
  scenarios {
    string name
    jsonb inputs
    jsonb results
    biginteger created_by FK
    biginteger id PK
    biginteger company_id FK
  }
  users ||--o{ scenarios : created_by
```

