-- Consultas de revisión. Ejecutar como propietario: el rol de la API solo ve la empresa de su sesión.

-- Tareas fallidas o detenidas
SELECT c.code, j.kind, j.status, j.attempts, j.message, j.created_at
FROM jobs j JOIN companies c ON c.id = j.company_id
WHERE j.status IN ('failed', 'running') ORDER BY j.created_at DESC LIMIT 50;

-- Modelos activos y su error en prueba
SELECT c.code, m.task, m.version, m.algorithm, round((m.summary->'test'->>'wape')::numeric, 2) AS wape,
       round((m.summary->'test'->>'coverage')::numeric, 1) AS cobertura, m.activated_at
FROM model_versions m JOIN companies c ON c.id = m.company_id WHERE m.status = 'active' ORDER BY 1, 2;

-- Totales diarios y por ticket deben coincidir (sin filas = correcto)
WITH d AS (SELECT company_id, sum(net_sales) AS total FROM daily_sales WHERE source = 'synthetic' GROUP BY 1),
     t AS (SELECT company_id, sum(net_amount) AS total FROM transactions GROUP BY 1)
SELECT d.company_id, d.total AS diario, t.total AS tickets FROM d JOIN t USING (company_id) WHERE d.total <> t.total;

-- Últimas operaciones registradas
SELECT created_at, user_id, action, detail FROM audit_logs ORDER BY id DESC LIMIT 50;
