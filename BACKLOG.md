# Pendientes

Nada de esta lista está implementado, salvo donde se indica.

## Prioridad alta
- Asistente conversacional y `POST /assistant/query`: opcional en el encargo, sin SQL libre y con la plataforma funcionando sin clave.
- Construir y probar Docker y ejecutar GitHub Actions (archivos escritos, nunca ejecutados).
- Respaldo y restauración automatizados y probados.
- Recuperación y cambio de contraseña por el propio usuario.
- Adaptar los intervalos de Sucursal Sur a cambios recientes de volatilidad.

## Prioridad media
- Interfaz para administrar empresas, sucursales, productos, precios y metas (hoy: metas por importación; el resto por carga inicial).
- Editar perfil y sucursales de un usuario desde la pantalla (la API ya lo permite).
- Asignar responsable a una alerta desde la pantalla.
- Reportes programados y envío por correo.
- Importar tickets individuales (hoy: resumen diario, metas e inventario).
- Consulta de la auditoría desde la interfaz.
- Pronóstico para productos nuevos sin historia.
- Prueba de carga y accesibilidad con herramientas especializadas.

## Prioridad baja
- Evaluar XGBoost, SARIMA y Prophet.
- Cuadernos de análisis exploratorio.
- Autenticación de dos factores e inicio de sesión corporativo.
- Límite de solicitudes compartido entre réplicas.
