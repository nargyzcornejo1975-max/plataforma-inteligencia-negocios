# Antela: plataforma de inteligencia de negocios predictiva

Aplicación web para empresas con varias sucursales. Muestra qué se vendió, pronostica qué se venderá, estima si se alcanzará la meta y sugiere qué comprar.

> **Todos los datos son sintéticos.** El piloto usa una cadena ficticia de cafeterías y una segunda empresa ficticia de moda. Las métricas miden qué tan bien se pronostican esos datos, no lo que se obtendría con un negocio real.

**[Probar la demostración](https://nargyzcornejo1975-max.github.io/plataforma-inteligencia-negocios/)**

Abre en el navegador, sin cuenta, y también en el teléfono. Muestra respuestas grabadas del sistema: puedes recorrer los módulos, simular escenarios, atender alertas y descargar reportes. Se usa un filtro a la vez, y los cambios se borran al recargar.

![Centro de mando: ventas del mes, avance de la meta y calendario con días vendidos y pronosticados](docs/capturas/inicio.jpg)

## Qué responde

| Pregunta | Dónde |
|---|---|
| ¿Cómo va el mes y se alcanzará la meta? | Centro de mando y Metas, con probabilidad por sucursal |
| ¿Cuánto se venderá en los próximos 1 a 90 días? | Pronóstico de ventas, con escenario inferior y superior |
| ¿Qué productos se pedirán más? | Demanda por producto y sucursal |
| ¿Qué se va a agotar y cuánto comprar? | Inventario, con punto de reorden y compra sugerida |
| ¿Qué deja más margen? | Rentabilidad |
| ¿Qué pasa si cambia el precio o hay una promoción? | Escenarios |
| ¿Qué requiere atención hoy? | Alertas con su impacto estimado |

Los reportes se descargan en PDF y en Excel con gráficas editables. Hay un ejemplo de cada uno en [docs/ejemplos](docs/ejemplos).

## Pronóstico

![Pronóstico de ventas: serie observada y pronosticada, y total por sucursal](docs/capturas/pronostico.jpg)

Se comparan siete algoritmos por tarea, desde referencias simples hasta Random Forest y LightGBM. La división es cronológica: la validación elige el modelo y los últimos 180 días solo miden el error.

| Resultado en la cadena de cafeterías | Ventas por sucursal | Demanda por producto |
|---|---|---|
| Modelo elegido | Random Forest | LightGBM |
| Error (WAPE) en prueba | 10.5% | 34.3% |
| Mejora sobre repetir la semana anterior | 27.1% | 27.1% |

**Limitación conocida:** en Sucursal Sur el intervalo del 80% solo cubrió 62.4% de los días de prueba, así que sus rangos son demasiado estrechos. La metodología completa está en [docs/MODELOS.md](docs/MODELOS.md).

![Modelos: comparación de algoritmos con sus métricas de error](docs/capturas/modelos.jpg)

## Inventario

![Inventario: productos por agotarse, punto de reorden y compra sugerida](docs/capturas/inventario.jpg)

## Cómo está hecha

- **Interfaz:** Next.js, React y TypeScript.
- **Servidor:** Python con FastAPI, SQLAlchemy y Alembic.
- **Pronóstico:** scikit-learn, LightGBM y statsmodels.
- **Base de datos:** PostgreSQL con seguridad por fila: cada empresa solo ve sus datos.
- **Tareas programadas:** pronósticos, alertas, vigilancia y reentrenamiento, con una cola en PostgreSQL.
- **Pruebas:** 68 de Python y 23 en navegador. El detalle, y lo que no se ha probado, está en [TEST_REPORT.md](TEST_REPORT.md).

## Instalar en Windows

Requiere Python 3.12 o posterior y Node.js 20.9 o posterior. PostgreSQL se instala dentro del proyecto. Conviene una carpeta de ruta corta, por ejemplo `C:\antela`.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\horizonte.ps1 todo
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\horizonte.ps1 iniciar
```

La instalación tarda unos 25 minutos porque genera los datos y entrena los modelos. Después, abre http://localhost:3100 y entra con `admin@demo.example` y la clave `DEMO_PASSWORD`, que se genera al azar en `.env`.

Para regenerar la demostración web, con el sistema instalado: `python frontend/demo/capturar.py`, y después, en `frontend/`, `node demo/revisar.mjs` y `node demo/construir.mjs`.

El proyecto nació como «Horizonte»; los comandos y la base conservan ese nombre. Más opciones en [docs/INSTALACION.md](docs/INSTALACION.md).

## Documentación

[Producto](docs/PRD.md) · [Arquitectura](docs/ARQUITECTURA.md) · [Modelos](docs/MODELOS.md) · [API](docs/API.md) · [Manual de usuario](docs/MANUAL_USUARIO.md) · [Administración](docs/ADMINISTRACION.md) · [Diagrama ER](docs/DIAGRAMA_ER.md) · [Diccionario de datos](docs/DICCIONARIO_DATOS.md) · [Guía técnica](docs/GUIA_TECNICA.md)

## Pendiente

- Probarla con datos reales anonimizados.
- Publicar el sistema completo en un servidor; en línea solo está la demostración con respuestas grabadas.
- Probar Docker y la integración continua, que están escritos pero no se han ejecutado.
