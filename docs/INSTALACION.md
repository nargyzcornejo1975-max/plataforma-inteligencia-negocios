# Instalación

## Windows sin Docker

| Requisito | Detalle |
|---|---|
| Sistema | Windows 10 u 11 de 64 bits |
| Python | 3.12 o posterior (probado con 3.13) |
| Node.js | 20.9 o posterior (probado con 26) |
| Memoria | 8 GB; cierre otras aplicaciones al entrenar |
| Disco | Unos 3 GB |
| Ruta | Menos de 90 caracteres, por el límite de Windows |

`scripts\horizonte.ps1 todo` ejecuta estos pasos, que también puede correr por separado:

| Comando | Qué hace |
|---|---|
| `verificar` | Revisa versiones, puertos, espacio y longitud de la ruta |
| `instalar` | Crea `.venv` e instala dependencias de Python, Node y PostgreSQL dentro del proyecto |
| `entorno` | Crea `.env` con secretos aleatorios; no reemplaza uno existente |
| `base` | Crea e inicia PostgreSQL en el puerto 5544, solo accesible desde el equipo |
| `migrar` | Crea las tablas, los permisos y la seguridad por fila |
| `datos` | Genera los datos sintéticos y los carga. Reemplaza **solo** las empresas marcadas como sintéticas |
| `importar` | Vuelve a cargar los CSV ya generados |
| `entrenar`, `predecir` | Entrena los modelos y genera los pronósticos |
| `compilar` | Compila la interfaz |
| `iniciar`, `detener` | Inicia o detiene base, API, tareas y web |
| `api`, `tareas`, `web` | Un solo servicio en la ventana actual |
| `probar`, `navegador` | Pruebas automáticas; las del navegador necesitan la aplicación iniciada |

Los registros quedan en `.runtime\*.log`. Los puertos se cambian en `.env` (`DB_PORT`, `API_PORT`, `WEB_PORT`; ajuste también `CORS_ORIGINS`). Después de cambiar `API_PORT`, ejecute `compilar`.

## Docker

**No probado:** el equipo de desarrollo no tiene Docker. Se validó la sintaxis de los archivos, no la construcción de las imágenes.

```powershell
python scripts/init_env.py
```

```powershell
docker compose up -d --build
```

```powershell
docker compose --profile demo run --rm demo
```

La última orden carga los datos de demostración y entrena los modelos.

## Linux y macOS

`scripts/horizonte.sh` ofrece los mismos comandos, excepto `iniciar` y `detener`. Necesita un PostgreSQL 16 o posterior; puede usar `docker compose up -d db`. Solo se comprobó su sintaxis.

## Usuarios de demostración

| Correo | Perfil |
|---|---|
| superadmin@demo.example | Superadministrador, ambas empresas |
| admin@demo.example | Administrador de la cafetería |
| direccion@demo.example | Director ejecutivo |
| regional@demo.example | Gerente regional: Centro, Norte y Aeropuerto |
| sur@demo.example | Gerente de Sucursal Sur |
| analista@demo.example | Analista de datos |
| inventarios@demo.example | Responsable de inventarios |
| consulta@demo.example | Solo consulta |
| admin@moda.example | Administrador de la empresa de moda |

No se crean si `APP_ENV=production`.

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| El proyecto está en OneDrive | El script copia el código a `horizonte-datos`, en su carpeta de usuario, y trabaja ahí: base, `.env`, datos y modelos quedan fuera de la nube. Edite el código solo en la carpeta original. Para usar otra ubicación, defina `HORIZONTE_HOME` |
| «La ruta del proyecto tiene N caracteres» | Copie el proyecto a una carpeta más corta |
| El puerto ya está en uso | Cambie el puerto en `.env` |
| «No hay conexión con el servicio» | La API no está activa: `iniciar`, o revise `.runtime\api.err.log` |
| Las tareas quedan en espera | El proceso de tareas no está activo: `iniciar` |
| La clave es correcta y no permite entrar | Tras 5 fallos la cuenta se bloquea 15 minutos. El mensaje no lo revela, para no confirmar qué correos existen |
