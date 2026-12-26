# Administración, despliegue y mantenimiento

## Usuarios y perfiles
| Perfil | Ve | Puede además |
|---|---|---|
| Superadministrador | Todas las empresas | Todo |
| Administrador de empresa | Su empresa | Todo dentro de ella |
| Director ejecutivo | Su empresa | Alertas, escenarios y reportes |
| Gerente regional | Sucursales asignadas | Alertas, escenarios y reportes |
| Gerente de sucursal | Sucursales asignadas | Alertas y reportes; sin rentabilidad |
| Analista de datos | Su empresa | Importar y administrar modelos |
| Responsable de inventarios | Su empresa | Alertas y reportes; sin rentabilidad |
| Consulta | Su empresa | Nada más |

Desactivar una cuenta invalida sus sesiones. No existe todavía recuperación de contraseña por correo.

## Antes de producción
- [ ] `APP_ENV=production` (oculta la documentación de la API y no crea usuarios de demostración)
- [ ] HTTPS en un proxy y `COOKIE_SECURE=true`
- [ ] `CORS_ORIGINS` con el dominio real
- [ ] Secretos nuevos, fuera del repositorio
- [ ] Retirar las empresas sintéticas y sus usuarios
- [ ] Respaldo diario y una restauración probada
- [ ] Límite de solicitudes también en el proxy (el de la API vive en memoria y por proceso)
- [ ] Construir y probar las imágenes de Docker, algo que no se ha hecho

Este proyecto no se ha desplegado en ningún servidor.

## Respaldo
Los binarios locales de PostgreSQL no incluyen `pg_dump`. Opciones:
- Con Docker: `docker compose exec db pg_dump -U horizonte_owner -Fc horizonte`, guardando la salida fuera del contenedor.
- Sin Docker: instale las herramientas de cliente de PostgreSQL 18, o detenga la plataforma y copie `.runtime\pgdata` completa.

Guarde también `.env` y la carpeta de modelos: la base solo contiene su ubicación y su huella.

## Mantenimiento
| Cuándo | Qué |
|---|---|
| A diario | Revisar tareas fallidas en Modelos |
| Cada semana | Comparar el error real con el de prueba |
| Cada mes | Revisar cobertura por sucursal; actualizar dependencias en una rama y correr las pruebas |
| Al cambiar catálogos | Reentrenar |

## Actualizar
Detenga, respalde, reemplace el código y ejecute `instalar`, `migrar`, `compilar` e `iniciar`. Las migraciones se pueden revertir con `python -m alembic downgrade -1`.

## Diagnóstico
Cada respuesta lleva `X-Request-Id`, que aparece en el registro de la API. Los cambios relevantes quedan en `audit_logs`; el rol de la API puede agregar registros, pero no modificarlos ni borrarlos.

`database/queries/operacion.sql` contiene consultas de revisión.
