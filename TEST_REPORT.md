# Informe de pruebas

Ejecutadas el 21 de diciembre de 2026 en Windows 11 con Python 3.13, Node 26, PostgreSQL 18.7 y 7.8 GB de memoria.

## Ejecutadas
| Prueba | Resultado |
|---|---|
| API, permisos, aislamiento, importación, reportes y modelos (`pytest`) | 68 de 68 |
| Navegador completo, en Microsoft Edge (`playwright`) | 23 de 23 |
| Compilación de la interfaz con revisión de tipos | Correcta |
| Migraciones frente a modelos (`alembic check`) | Sin diferencias (20 de diciembre) |
| Totales cargados frente a los generados | Coinciden al centavo |

`pytest` tarda unos 5 minutos en este equipo, casi todo en preparar la base de prueba.

### Instalación desde cero
En una carpeta corta, con base y puertos propios, usando solo `scripts/horizonte.ps1`:

| Paso | Resultado | Tiempo |
|---|---|---|
| Migrar | Correcto | 17 s |
| Generar y recargar datos | Correcto | 5 min 42 s |
| Entrenar ambas empresas | Correcto | 5 min 45 s |
| Pronosticar | Correcto | 35 s |
| Compilar | Correcto | 2 min 29 s |
| Iniciar, probar en navegador, detener | Correcto | |

Los modelos elegidos y sus métricas fueron iguales a los de la instalación original.

El comando único `todo` también terminó, en 19 minutos, sobre esa misma copia ya instalada. Dos intentos previos no llegaron al final: el primero quedó interrumpido antes de compilar, sin salida que explique la causa; el segundo se detuvo porque PostgreSQL se recuperaba de un cierre abrupto, y eso ya está corregido.

### Instalación en OneDrive (22 de diciembre)
`todo` terminó al primer intento en 25 minutos, con el código en OneDrive y la base, los datos y los programas en `horizonte-datos`. Mismas métricas.

Navegador: el primer intento falló porque la apertura inicial de Edge agotó los 60 segundos, justo después de instalar; el formulario sí llegó a mostrarse. Al repetir la suite completa pasaron 22 de 22. Puede volver a ocurrir en un equipo lento recién encendido.

### Rediseño de cafetería (22 de diciembre)
Tras aplicar el diseño a toda la aplicación: 22 de 22 en navegador y 63 de 63 en Python. Dos comprobaciones de navegador se adaptaron: el título del Centro de mando ahora es una frase variable y el tema inicial es el claro. Se revisaron a la vista las 13 pantallas, el inicio de sesión, el tema oscuro del Centro de mando y su versión para teléfono. No se revisaron a la vista las demás pantallas en oscuro ni el PDF con los colores nuevos.

### Rediseño azul (23 de diciembre)
Con el código final: 22 de 22 en navegador y 63 de 63 en Python. Se revisaron a la vista las 13 pantallas en oscuro, el inicio de sesión, el Centro de mando en claro y en teléfono. No se revisaron a la vista las demás pantallas en claro ni el PDF con los colores nuevos.

### Acabado ejecutivo (23 de diciembre)
Con el código final: 22 de 22 en navegador y 64 de 64 en Python (una nueva: recuperación de tareas interrumpidas). Una ejecución previa dio 21 de 22: la prueba del filtro recargaba antes de guardarse el segundo clic; se hizo exacta su espera. Otra dio 56 de 64 en Python: se había suavizado el aviso «DATOS SINTÉTICOS» de los reportes; se restituyó. Se revisaron a la vista las 13 pantallas en claro y en oscuro, el inicio de sesión, el teléfono (Centro de mando) y el PDF del informe ejecutivo. Los demás PDF no se revisaron a la vista.

24 de diciembre, diseño Grafito y marca Antela: 22 de 22 en navegador y 64 de 64 en Python. Se revisaron a la vista las 13 pantallas en oscuro; en claro, el inicio de sesión, Centro de mando, Metas, Pronóstico y Demanda; el Centro de mando en teléfono y el PDF del informe ejecutivo.

24 de diciembre, reportes y Datos: 23 de 23 en navegador y 68 de 68 en Python (cuatro nuevas: totales de los reportes contra la API y el Excel, costos ocultos sin permiso, información guardada y plantillas, aviso con la base apagada). Los 8 libros se abrieron en Excel sin errores de fórmula. Se revisaron a la vista la pantalla Datos, los PDF ejecutivo, cumplimiento, ventas, pronóstico, demanda e inventario, y la hoja Resumen de ejecutivo, inventario y pronóstico. No se revisaron a la vista los PDF de productos y rentabilidad.

## Qué cubren
- **Seguridad**: acceso sin sesión, bloqueo tras 5 fallos, permisos por perfil, sucursales asignadas.
- **Aislamiento**: una empresa no ve ni modifica datos de otra, ni por la API ni con una consulta directa bajo RLS.
- **Cifras**: los totales coinciden entre pantallas y los filtros suman el total.
- **Importación**: repetir un archivo no duplica; las filas inválidas se informan.
- **Modelos**: las variables no usan el futuro, la demanda potencial no llega a la base, la calibración cubre por sucursal, activación y regreso.
- **Interfaz**: 13 pantallas sin errores de consola, filtros, escenario, Excel, importación, tema claro, teléfono.

## Defectos encontrados
Además de los del [registro de cambios](CHANGELOG.md):
- Recargar datos superaba los 10 minutos por el borrado en cascada; ahora toma menos de 6, generación incluida.
- El arranque abandonaba a los 60 segundos si la base se recuperaba de un cierre abrupto; ahora espera hasta 15 minutos.
- Las fechas de la pantalla Datos aparecían cortadas.

## No ejecutadas
- Docker, `docker-compose` y GitHub Actions: solo se validó la sintaxis.
- `scripts/horizonte.sh` en Linux o macOS: solo sintaxis.
- Carga con muchos usuarios simultáneos.
- Auditoría de accesibilidad y prueba de penetración.
- Navegadores distintos de Edge.
- Respaldo y restauración.
- Contenido celda por celda de los libros de Excel de datos.
- Precisión con datos reales: no hay ninguno.
