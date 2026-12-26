# Arquitectura

```mermaid
flowchart LR
  U[Navegador] -->|mismo origen| W[Next.js :3100]
  W -->|/api| A[FastAPI :8100]
  A -->|rol sin privilegios, RLS| D[(PostgreSQL 18)]
  A -->|encola| D
  T[Proceso de tareas] -->|toma trabajos| D
  T --> M[Entrenamiento y pronóstico]
  M -->|modelos con huella| F[(Archivos de modelos)]
```

Monolito modular con dos procesos: la API responde consultas y el proceso de tareas entrena, pronostica, evalúa y emite alertas. Un entrenamiento no bloquea la API.

## Seguridad y aislamiento
1. **Base de datos.** La API usa el rol `horizonte_app`, sin privilegios. Todas las tablas con `company_id` tienen seguridad por fila (RLS). La empresa se fija al inicio de cada transacción; si falta, no se ve ninguna fila.
2. **Llaves compuestas** `(company_id, id)`: una fila no puede apuntar a otra empresa.
3. **Usuarios y auditoría.** El inicio de sesión, que ocurre antes de conocer la empresa, usa funciones `SECURITY DEFINER` acotadas. En `audit_logs` la API puede agregar, no modificar ni borrar.
4. **API.** Permisos por perfil y sucursales asignadas en cada consulta.
5. **Sesión.** Contraseñas con Argon2id; cookie HttpOnly y SameSite; encabezado propio contra CSRF; bloqueo tras 5 fallos; cerrar sesión revoca las sesiones abiertas.
6. **Archivos.** Límite de 20 MB, nombres generados por el servidor, celdas protegidas contra fórmulas en las exportaciones.
7. **Modelos.** La huella SHA-256 se comprueba antes de abrir el archivo.

## Tareas
La cola vive en PostgreSQL (`FOR UPDATE SKIP LOCKED`). Un índice único parcial evita duplicar trabajos pendientes. Importar ventas solicita pronósticos y estos actualizan las alertas. Programación diaria: pronóstico 02:00, alertas 03:00, revisión 03:30; reentrenamiento el domingo a las 04:00. Se guarda en `system_settings`.

## Fecha de los datos
La plataforma se sitúa en el último día con ventas, no en el reloj del servidor. «Mañana» es el día siguiente a ese.

## Rendimiento
Medido en un equipo con 4 núcleos y 7.8 GB de memoria, con 131,400 registros diarios y 1.0 millón de renglones de ticket: centro de mando 0.4 s, mapa de horas 0.4 s con datos en memoria (la primera consulta en frío llegó a tardar 16 s mientras se entrenaba un modelo). Los totales por ticket usan un índice por empresa y fecha; los límites se comparan como `timestamp`, porque comparar con `date` no es *leakproof* e impide usar el índice bajo RLS.

## Escalar
| Señal | Siguiente paso |
|---|---|
| Más de unas 20 empresas o 50 millones de renglones de ticket | Dividir `transaction_items` por fecha y crear resúmenes por hora |
| Entrenamientos que no terminan en la noche | Más procesos de tareas: la cola ya lo permite, uno por servidor |
| Varias réplicas de la API | Pasar el límite de solicitudes, hoy en memoria, a Redis o al proxy |
| Modelos en varios servidores | Guardar los archivos en almacenamiento de objetos |

No se ha hecho una prueba de carga; los umbrales de la tabla son estimaciones.
