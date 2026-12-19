# OdinIA · Índice sintético de plazo y datos para cuatro dimensiones

Cada fila representa una promesa de terminar un alcance fijo de terminaciones en m². Las 60 obras SYN son ficticias y tienen 30 promesas cada una. Los compromisos se simulan como frentes independientes, sin competir por recursos. Las fechas usan días corridos con jornadas de ocho horas. El ejercicio no representa una programación contractual completa ni reproduce DEMO-01.

Este experimento usa datos sintéticos. El [Controller multiobra](../mvp/README.md#investigación-y-confiabilidad-por-obra) entrena un modelo independiente con los cierres de cada obra.

**Solo se entrena el modelo supervisado de plazo.** Los otros tres indicadores de resultado son etiquetas para estudios futuros. El índice de plazo es 100 veces la probabilidad estimada de aceptación a más tardar en la fecha comprometida.

## Reproducir o consultar

Desde la carpeta de código `confiabilidad/`, con Python 3.12 y uv, usa un destino nuevo fuera del clon.

```bash
uv run --python 3.12 --with-requirements requirements.txt python -m unittest -v
uv run --python 3.12 --with-requirements requirements.txt python experimento.py ../../datos_sinteticos_v2 --semilla 1701
uv run --python 3.12 --with-requirements requirements.txt python consultar.py ../../datos_sinteticos_v2 SYN-049-01
```

Para evaluar ejemplos reservados usa obras SYN-049 a SYN-060. La consulta lee únicamente las promesas y los coeficientes del modelo. Los CSV usan UTF-8, comas y fechas ISO. No subas los archivos generados a Git.

## Diccionario de datos

### promesas.csv · información disponible al emitir

| Campo | Significado |
| --- | --- |
| promesa_id, obra_id | Clave única de compromiso y obra ficticia. No son predictores. |
| emision, necesidad, meta | Registro, día en que se necesita el material y fecha límite de aceptación. |
| cantidad_m2 | Superficie prometida. |
| equipo_plan, equipo_confirmado | Personas previstas y confirmadas. |
| rendimiento_previo, rendimiento_meta | Productividad histórica simulada y comprometida en m² por hora-persona. |
| pedido_confirmado, bloqueo | Confirmación del pedido y presencia de una restricción al emitir, 1 sí y 0 no. |
| presupuesto_clp | Tope del alcance en pesos chilenos sin IVA. |

### resultados.csv · solo para etiquetar y evaluar

Unir por `promesa_id` en relación uno a uno. Cada etiqueta vale 1 si cumple, 0 si incumple. La igualdad cuenta como cumplimiento.

| Etiqueta | Regla y campos de cierre |
| --- | --- |
| plazo | `aceptacion <= meta`. Incluye espera, producción y revisión. |
| costo | `costo_final_clp <= presupuesto_clp`. Incluye mano de obra, materiales y gasto diario. |
| productividad | `rendimiento_real >= rendimiento_meta`. El rendimiento es la cantidad dividida por `hh_productivas`, redondeada a cuatro decimales. |
| abastecimiento | `disponible <= necesidad`. Se exige la totalidad del material utilizable. |

El taller simula cada resultado a partir del mismo trabajo. Una demora de suministro puede atrasar la aceptación y aumentar el costo. El presupuesto supone 6.500 CLP por hora-persona, 11.000 CLP por m² de material y 75.000 CLP por jornada. El simulador introduce variaciones de costo, productividad por obra, demoras, bloqueos y revisiones. Todos los parámetros son supuestos de desarrollo.

`grupo_plazo` asigna entrenamiento, calibración, prueba o exclusión. Las primeras 36 obras entrenan una regresión logística, las 12 siguientes ajustan su escala mediante otra regresión logística y las últimas 12 evalúan. La entrada incluye capacidad confirmada respecto al alcance, fracción de equipo confirmada, pedido confirmado, bloqueo e inverso de jornadas disponibles. El ajuste se combina con los pesos originales en `modelo_plazo.json`.

Solo se incluyen metas vencidas antes de comenzar el siguiente grupo. En este simulador se conoce el incumplimiento al vencer la meta. En terreno se requiere evidencia fechada. El costo y el rendimiento final podrían conocerse después, por lo que cada modelo futuro necesitará su propio corte de disponibilidad.

### Salidas y validación

`indices_prueba.csv` contiene identificador, índice estimado y resultado observado de las 360 promesas reservadas. `resumen.json` contiene semilla, conteos, error de Brier y calibración por intervalos de 20 puntos, con límite inferior incluido. El último incluye 100.

Con la semilla 1701 hubo 988 registros de entrenamiento, 264 de calibración, 360 de prueba y 188 excluidos únicamente del ajuste por fecha. El error de Brier fue 0,1465 frente a 0,2280 al predecir la frecuencia histórica para todos los casos. Un error menor indica mejor predicción en este conjunto. El tramo inferior tuvo una media prevista de 11,2 y cumplimiento de 4,46 % en 112 casos. Hay sobreestimación y el desempeño no se puede extrapolar a obras reales.

La versión 2 reemplaza el generador inicial. No comparar los errores entre versiones como si fueran la misma población. Para uso operativo se requieren históricos reales de promesas y actas, seguimiento verificable, validación por obra y horizonte, comparación con reglas y revisión de calibración.
