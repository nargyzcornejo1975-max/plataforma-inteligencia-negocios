# Manual de usuario

**Para abrir Antela**, dé doble clic en `Abrir Antela.cmd`, en la carpeta del proyecto. Hágalo también después de reiniciar la computadora.

**El tono pleno (blanco, o negro en el tema claro) es lo que ya ocurrió; el gris, con línea discontinua, es lo que se espera.** En el calendario del Centro de mando, los cuadros son días vendidos y los óvalos, pronóstico; cuanto más contrasta un día con el fondo, más vende. En la barra «Meta», el extremo derecho es la meta del mes. El riesgo se lee por la marca: triángulo, alto; rombo, medio; círculo, bajo.

Los filtros de sucursal, categoría y producto están en la barra superior y se conservan al cambiar de pantalla y al compartir la dirección. El periodo solo aparece donde aplica. La mayoría de las tablas se ordenan desde el encabezado y se descargan en CSV; varios gráficos tienen «Ver tabla».

| Pantalla | Para qué sirve |
|---|---|
| Centro de mando | Ventas del último día y del mes, cierre proyectado por sucursal, demanda prevista y alertas principales |
| Metas | Cierre por sucursal, intervalo, probabilidad y venta diaria requerida. Incluye los próximos dos meses |
| Alertas | Metas en riesgo, agotamientos, merma, cambios de tendencia y degradación de modelos. Cambie su estado para dar seguimiento |
| Ventas | Evolución, composición y ritmo por hora y día. Pulse una barra para filtrar |
| Pronóstico de ventas | De 1 a 90 días. Elija una sola sucursal para ver el intervalo. Al final compara lo pronosticado con lo ocurrido |
| Demanda | Unidades previstas por producto, tendencia y calendario |
| Inventario | Existencia frente a demanda, punto de reorden y compra sugerida |
| Rentabilidad | Margen bruto, costo frente a su objetivo, merma y margen previsto |
| Escenarios | Efecto hipotético de precio, descuento, costo, horario o inventario |
| Reportes | PDF para compartir o imprimir, Excel para trabajar las cifras y CSV para otros sistemas. Metas, demanda, pronóstico e inventario miran hacia adelante y no usan el periodo |
| Datos | Qué información hay guardada, plantillas para llenar, importación e historial |
| Modelos | Error por algoritmo y segmento, versiones, activación y tareas |
| Usuarios | Alta, baja y perfiles |

## Cómo leer un pronóstico
- **Intervalo del 80%**: se espera que 8 de cada 10 días caigan dentro. La cobertura real se muestra en Modelos.
- **WAPE**: error total entre venta total. 10% significa que, sumando los fallos de cada día, equivalen a la décima parte de la venta.
- **Probabilidad de meta**: se calcula con errores medidos en el pasado. 7% y 12% no son diferencias relevantes: se basa en decenas de trayectorias, que además se superponen.

## Importar datos
1. En **Datos**, elija el contenido y el archivo.
2. Revise la correspondencia de columnas y pulse **Validar**.
3. Revise errores y totales, y pulse **Importar**. Los registros con error se omiten y se listan por fila.

Repetir un archivo actualiza sus registros sin duplicarlos. Si importa ventas, los pronósticos se actualizan solos.

## Escenarios
La elasticidad es un supuesto que usted elige, no algo que el modelo haya medido. Sirve para comparar alternativas, no para predecir el efecto exacto de un precio.
