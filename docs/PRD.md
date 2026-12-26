# Documento de producto

## Problema
Las cadenas con varias sucursales deciden compras, metas y promociones con reportes que solo describen el pasado y llegan tarde. Antela une ventas, inventario y calendario, pronostica y explica qué hacer.

## Usuarios
| Perfil | Necesidad principal |
|---|---|
| Dirección | Saber si se cerrará el mes en meta y dónde intervenir |
| Gerencia regional y de sucursal | Ver su operación, su meta y sus agotados |
| Inventarios | Qué comprar, cuánto y cuándo |
| Análisis de datos | Cargar datos, entrenar y vigilar modelos |
| Administración | Controlar usuarios y accesos |

## Alcance del MVP (sección 24 del encargo)
| Requisito | Estado |
|---|---|
| PostgreSQL con historial sintético de 3 años | Terminado |
| Importación de Excel y CSV con validación | Terminado |
| Proceso ETL | Terminado |
| Pronóstico real de ventas por sucursal | Terminado |
| Pronóstico real de demanda por producto | Terminado |
| Proyección de metas | Terminado |
| API funcional | Terminado |
| Interfaz web interactiva con filtros | Terminado |
| Métricas de evaluación | Terminado |
| Autenticación básica segura | Terminado |
| Documentación de instalación | Terminado |

También están terminados inventario, rentabilidad, escenarios, alertas, reportes, usuarios y programación diaria. Lo que falta está en [BACKLOG.md](../BACKLOG.md).

## Definiciones
- **Venta neta**: venta bruta menos descuentos y devoluciones, sin impuestos.
- **Margen bruto**: venta neta menos costo de lo vendido. No es utilidad neta: no se conocen gastos operativos ni impuestos.
- **Demanda potencial**: la que habría sin agotados. Solo existe en el generador; nunca entra a la base ni a los modelos.
- **Demanda observada**: unidades vendidas en días sin agotado.
- **Cierre proyectado**: ventas del mes más pronóstico de los días restantes.
- **Probabilidad de meta**: proporción de trayectorias de error medidas en el pasado con las que el cierre alcanza la meta.

## Criterios de éxito
Un modelo solo se activa si supera a Seasonal Naive por 5% o más en datos que no vio. Las cifras coinciden entre pantallas, reportes y base. Ninguna empresa puede leer datos de otra.
