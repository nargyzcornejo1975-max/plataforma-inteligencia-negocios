# Cambios

## 0.1.0 (2026-12-21)
Primera versión funcional.

### Corregido el 29 de diciembre
- La precisión del pronóstico respondía con error 500 al filtrar por categoría o producto. Ahora no aplica esos filtros, como ya indicaba la página, porque el modelo se evalúa por sucursal.

### Agregado el 24 de diciembre
- Reportes PDF y Excel nuevos: cifras principales, hallazgos, gráficas, tablas con totales y notas. En Excel, gráficas editables, filtros y totales con fórmula. El PDF ejecutivo muestra 10 productos; el Excel, todos.
- Datos: panel «Información guardada» y plantillas de Excel con los códigos de la empresa.
- Corregido: la base de datos quedaba ligada a la ventana de `Abrir Antela.cmd` y se apagaba al cerrarla, por lo que las pantallas salían vacías. Ahora corre por separado.
- Si la base está apagada, la pantalla lo dice e indica cómo encenderla (respuesta 503).
- `Abrir Antela.cmd`: enciende la aplicación si está apagada y abre la página, con doble clic.
- Diseño Grafito en toda la aplicación, nombre y logotipo Antela, y reportes en negro y gris. La barra lateral conserva sus grupos e iconos.
- Centro de mando nuevo: calendario de ventas y pronóstico, mejor día de la semana, ficha por sucursal y productos en barras.
- La meta del mes se muestra con una barra en lugar de una taza.

### Agregado el 23 de diciembre
- Acabado ejecutivo: seis cifras clave y barras de cierre por sucursal en el Centro de mando, una sola taza, superficies planas y esquinas discretas.
- Una tarea interrumpida por un apagado se recupera al iniciar; antes bloqueaba los botones de Modelos hasta 60 minutos.
- PDF con formato por columna, numeración de páginas y títulos que no quedan sueltos.
- Paleta azul elegida por el usuario, portada con taza ilustrada y metas como aro del plato. Sustituye al diseño cálido del día anterior; el tema oscuro vuelve a ser el inicial.
- `detener` ya no falla si la base estaba apagada.

### Agregado el 22 de diciembre
- Nuevo diseño cálido, de cafetería, en todas las pantallas y en los PDF; el tema claro es ahora el inicial y el oscuro sigue disponible.
- Centro de mando rediseñado: titular con la noticia del mes, metas en forma de vasos y festivos señalados en la gráfica.
- Si el proyecto está en OneDrive, la instalación y los datos se guardan fuera de él.

### Incluye
Datos sintéticos de dos empresas, importador, siete algoritmos por tarea con selección cronológica, proyección de metas, inventario, rentabilidad, escenarios, alertas, reportes, 13 pantallas, permisos por perfil y sucursal, tareas programadas, scripts y documentación.

### Corregido durante la verificación
- La composición por hora fallaba: SQLAlchemy interpretaba `:00` como parámetro.
- El centro de mando tardaba 2.2 s: índice nuevo y comparación compatible con RLS; ahora 0.4 s.
- Los intervalos de Sucursal Sur cubrían 54.6%: calibración por sucursal.
- Dos clics rápidos en un filtro perdían el primero.
- La duración del entrenamiento se registraba como 0 segundos.
- Las alertas de agotamiento no mencionaban el pedido abierto.
- La recarga de datos sintéticos tardaba más de 10 minutos.
- El arranque fallaba si PostgreSQL se recuperaba de un cierre abrupto.
- Las fechas de la pantalla Datos aparecían cortadas.
