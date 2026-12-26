# Avance

Última actualización: 21 de diciembre de 2026. Versión 0.1.0.

## Estado
El MVP de la sección 24 funciona en el equipo de desarrollo, con datos sintéticos. No está desplegado. Docker y GitHub Actions están escritos, pero no se han ejecutado.

## Por fase
| Fase | Construido | Limitación principal |
|---|---|---|
| 0 a 1 | 40 tablas, 3 migraciones, seguridad por fila, 8 perfiles | Sin pantalla para administrar catálogos |
| 2 | Dos empresas sintéticas de 3 años; importador de ventas, metas e inventario | No importa tickets individuales |
| 3 | Siete algoritmos por tarea, evaluación cronológica, versiones y regreso a una anterior | Intervalos estrechos en Sucursal Sur |
| 4 | 46 operaciones de API | Sin asistente |
| 5 | 13 pantallas, tema oscuro y claro, uso en teléfono | Edición de usuarios parcial |
| 6 | Cola, programación diaria, alertas, vigilancia | Sin correo; aún no hay pronósticos vencidos que evaluar |
| 7 | Pruebas de Python y de navegador | Ver [TEST_REPORT.md](TEST_REPORT.md) |
| 8 | Scripts de Windows probados; Docker y CI escritos | Docker, CI y scripts de Linux sin ejecutar |

## Errores encontrados y resueltos
Están en [CHANGELOG.md](CHANGELOG.md).

## Riesgos
| Riesgo | Mitigación |
|---|---|
| La precisión con datos reales será distinta, probablemente menor | Cargar una muestra real y volver a evaluar |
| Decisiones basadas en intervalos demasiado estrechos | Cobertura por sucursal visible en Modelos |
| Pérdida de datos | Respaldo manual documentado; falta automatizarlo |
| Memoria limitada al entrenar | Entrenar de noche; la cola ejecuta un trabajo a la vez |

## Siguiente paso
Cargar una muestra real anonimizada o construir el asistente. Detalle en [BACKLOG.md](BACKLOG.md).
