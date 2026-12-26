# Modelos: metodología y resultados

> Los datos son sintéticos y tienen patrones regulares creados por el generador. Estas cifras demuestran que el proceso funciona; **no predicen la precisión con datos reales**, que suele ser menor.

## Qué se pronostica
| Modelo | Serie | Horizonte |
|---|---|---|
| A. Ventas por sucursal | Venta neta diaria | 1 a 90 días |
| B. Demanda por producto | Unidades por sucursal y producto | 1 a 90 días |
| C. Metas | Ventas reales más A; probabilidad con errores conjuntos | Mes en curso y dos siguientes |
| D. Inventario | Reglas de reorden sobre B y su incertidumbre | Entrega más revisión |
| E. Rentabilidad | A y B con precio y costo vigentes | 1 a 90 días |

C, D y E son cálculos sobre A y B, no modelos entrenados aparte.

## Metodología
1. **Un modelo global por tarea**, que recibe el horizonte como variable. Predice la razón entre la venta y el nivel de los 56 días previos.
2. **Sin fuga de información.** Solo se usan datos hasta el día de origen y hechos conocidos con anticipación: calendario, promociones, horario y precio. El clima se excluye porque no se conoce por adelantado. Una prueba altera el futuro y comprueba que las variables no cambian.
3. **Agotados.** Un día sin existencias no revela la demanda: se excluye del entrenamiento y de la medición de B.
4. **División cronológica**: entrenamiento, 180 días de validación y 180 de prueba. La validación elige el algoritmo; la prueba solo informa el error. Después se reentrena con toda la historia.
5. **Intervalos del 80%** con calibración conformal sobre residuos normalizados, por tramo de horizonte y por sucursal.
6. **Coherencia.** El ingreso por producto se ajusta al pronóstico de su sucursal, al centavo.
7. **Promoción.** Un modelo se activa si supera a Seasonal Naive por 5% o más en prueba y no pierde más de 2 puntos de ventaja frente al activo. Si no, queda como candidato. Se puede volver a una versión anterior.

## Resultados, cafeterías
Prueba: 23 de junio a 19 de diciembre de 2026. WAPE en porcentaje; menor es mejor. En negrita, el elegido por la validación.

| Algoritmo | Sucursal, validación | Sucursal, prueba | Producto, validación | Producto, prueba |
|---|---|---|---|---|
| Naive | 21.49 | 20.03 | 49.17 | 49.15 |
| Seasonal Naive | 15.88 | 14.37 | 47.60 | 47.01 |
| Promedio estacional | 12.70 | 12.05 | 38.85 | 38.40 |
| Holt-Winters | 11.94 | 11.65 | no aplica | no aplica |
| TSB (demanda intermitente) | no aplica | no aplica | 36.92 | 36.70 |
| Ridge | 10.84 | 10.43 | 35.39 | 34.59 |
| Random Forest | **10.62** | **10.47** | 34.98 | 34.78 |
| LightGBM | 10.94 | 10.39 | **34.44** | **34.26** |

| Medida en prueba | Sucursal | Producto |
|---|---|---|
| Mejora sobre Seasonal Naive | 27.1% | 27.1% |
| MAE | $1,608 por día y sucursal | 3.5 unidades |
| RMSE | $2,087 | 5.1 unidades |
| MAPE / sMAPE | 12.0% / 11.6% | 50.5% / 50.9% |
| Sesgo | +1.4% | +2.5% |

En ventas, LightGBM y Ridge quedaron ligeramente mejor en prueba. No se cambió la elección: usar la prueba para elegir invalidaría la medición. Las diferencias entre los tres son mínimas.

El error por producto parece alto porque cada serie vende pocas unidades al día. Es útil para compras semanales, no para un día exacto.

## Resultados, moda
| Tarea | Elegido | WAPE en prueba | Seasonal Naive | Mejora |
|---|---|---|---|---|
| Sucursal | Ridge | 26.0% | 35.6% | 26.8% |
| Producto | Ridge | 52.3% | 73.6% | 28.9% |

El modelo de sucursal pronosticó de menos en prueba (sesgo de −7.5%).

## Cobertura del intervalo del 80%
| Sucursal | WAPE | Calibración común | Calibración por sucursal |
|---|---|---|---|
| Norte | 8.6% | 86.9% | 87.1% |
| Centro | 10.0% | 81.2% | 73.6% |
| Aeropuerto | 10.1% | 82.8% | 85.4% |
| **Sur** | **17.8%** | **54.6%** | **62.4%** |
| Todas | 10.5% | 76.4% | 77.1% |

El promedio ocultaba que en Sur el intervalo fallaba casi la mitad de los días. La calibración por sucursal lo mejora, pero no lo resuelve: Sur fue más volátil en la prueba que en la validación. **Trate los intervalos de Sur como demasiado estrechos.** El modelo vigente se calibra con ambos periodos, por lo que sus intervalos son más amplios que los medidos; su cobertura real se conocerá al vencer los pronósticos.

Para la demanda por producto, la cobertura global medida con calibración común fue 80.4%.

## Limitaciones
- La probabilidad de meta usa decenas de trayectorias que se superponen: es una estimación, no una frecuencia exacta.
- Los eventos no anunciados (cierres, obras, competencia) no se pueden prever.
- Un producto o sucursal nuevos requieren reentrenar.
- La elasticidad de los escenarios es un supuesto del usuario.
- El inventario supone errores diarios independientes y entregas puntuales.
- No se evaluaron SARIMA, Prophet, XGBoost ni redes neuronales: el encargo no exige todos los algoritmos y el equipo tiene poca memoria.

## Vigilancia
Cada día se compara lo pronosticado con las ventas ya recibidas. Si el error real supera claramente al de prueba, se emite una alerta. **Todavía no hay pronósticos vencidos** que evaluar.

## Repetir
```powershell
powershell -ExecutionPolicy Bypass -File scripts\horizonte.ps1 entrenar
```
La semilla fija los datos y el entrenamiento. Los resultados quedan en `training_runs` y `model_metrics`, y en la pantalla Modelos.
