# Decisiones

| # | Decisión | Motivo | Consecuencia |
|---|---|---|---|
| 1 | Monolito modular con API y proceso de tareas | Un equipo pequeño lo opera; separa lo lento de lo interactivo | Dividir en servicios queda para cuando la escala lo pida |
| 2 | Cola en PostgreSQL, sin Redis ni Celery | La escala no lo justifica y hay un servicio menos | Unos pocos trabajos por minuto es su rango natural |
| 3 | Registro de modelos propio, sin MLflow | El equipo tiene 7.8 GB de memoria | Sin interfaz de experimentos; las métricas están en la aplicación |
| 4 | RLS y rol sin privilegios, además del control en la API | Un filtro olvidado no debe mostrar datos de otra empresa | Hay que cuidar índices bajo RLS |
| 5 | Modelos globales con horizonte como variable | Las 120 series de producto comparten patrones; un modelo en lugar de 120 | Un producto nuevo exige reentrenar |
| 6 | No usar clima | No se conoce al pronosticar; usarlo sería fuga | Se guarda para análisis |
| 7 | Excluir días con agotado en demanda | La venta de ese día subestima la demanda | La medición cubre solo días con existencias |
| 8 | La validación elige y la prueba informa | Elegir con la prueba haría optimista el error | Random Forest activo aunque LightGBM quedó 0.08 puntos mejor en prueba |
| 9 | Intervalos calibrados por sucursal | El 76.4% global ocultaba 54.6% en Sur | Sur sube a 62.4%; Centro baja de 81.2% a 73.6% |
| 10 | Probabilidad de meta con trayectorias conjuntas de error | Conserva la relación entre días y sucursales | Precisión limitada por el número de trayectorias |
| 11 | PostgreSQL dentro del proyecto | No hay Docker en el equipo y no se autorizan instalaciones globales | Solo Windows x64 y sin `pg_dump` |
| 12 | Componentes propios en lugar de la herramienta de shadcn | Pocos controles y una sola regla visual | Diferencia con el encargo; se puede incorporar después |
| 13 | Web y API en el mismo origen | La cookie no necesita permisos entre sitios | Cambiar la dirección de la API exige compilar |
| 14 | Dos empresas sintéticas de giros distintos | Demuestra aislamiento y adaptación | Más tiempo de carga |
| 15 | Estilo cálido de cafetería y tema claro inicial, en lugar del oscuro del encargo | Elección del usuario sobre una muestra | Café = vendido y caramelo = pronóstico. En el tema oscuro ambos tonos son más cercanos; siempre llevan etiqueta o leyenda |
| 16 | Paleta azul (#1E466B, #67BAF4, #FAFAFA, #0D0D0D) en lugar de la cálida (reemplaza a la 15) | Referencias enviadas por el usuario | Se siguieron los códigos escritos, no los tonos pintados de la muestra. El café de los granos marca el pronóstico para distinguirlo del azul |
| 17 | Acabado ejecutivo sobre la paleta azul | Petición del usuario | La ilustración queda en el inicio de sesión y en la meta del mes; las comparaciones entre sucursales usan barras, más exactas que los aros |
| 18 | Diseño Grafito (negro, grises y blanco) y marca Antela en lugar de la paleta azul (reemplaza a la 16 y la 17) | Elección del usuario entre cuatro muestras | Sin colores de estado: el riesgo se lee por forma y texto. La barra lateral original se conserva. «Antela» no tiene revisión de marca registrada |
