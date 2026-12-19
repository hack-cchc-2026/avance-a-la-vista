# Confiabilidad de productividad y abastecimiento

Primer experimento reproducible para B6 (#19) y B7 (#20). Usa exclusivamente las promesas y los cierres ficticios de `datos.simular`. El informe registra `operativo=false`. La aplicación no carga estos modelos ni muestra sus probabilidades en obras reales.

Desde `confiabilidad/`, con las dependencias de `requirements.txt` instaladas, ejecutar

```sh
python -m unittest -v test_productividad_abastecimiento
python productividad_abastecimiento.py
```

El segundo comando imprime un informe JSON. No genera archivos de datos. La función `evaluar(filas)` acepta las ternas de promesa, resultado y grupo del simulador. Rechaza IDs repetidos, cierres sin correspondencia, obras ajenas a la serie SYN, cruces de obras o períodos entre grupos.

## Resultados de referencia

Semilla 1701. Las últimas 12 obras aportan las 360 observaciones reservadas. Un Brier menor indica menos error al predecir cumplimiento.

| Dimensión | Entrenamiento | Calibración | Prueba | Brier del modelo | Brier de la frecuencia histórica | Cumplimiento observado |
|---|---:|---:|---:|---:|---:|---:|
| Productividad | 974 | 253 | 360 | 0,2281 | 0,2475 | 44,17 % |
| Abastecimiento | 988 | 264 | 360 | 0,2036 | 0,2292 | 64,72 % |

Los dos modelos usan regresión logística y calibración logística separada. Para cada dimensión se descartan los 188 registros excluidos por el generador y se exige conocer el resultado antes de la primera emisión del grupo siguiente. Esta segunda comprobación excluye otros 25 cierres de productividad. La referencia es la proporción de éxitos del entrenamiento.

## Qué se evalúa

- **Productividad.** Se usa el logaritmo de la razón entre rendimiento histórico y meta al emitir. Al cierre se contrasta la cantidad en m² dividida por horas productivas con el rendimiento informado, redondeado a cuatro decimales. Se cumple si iguala o supera la meta. El error absoluto medio entre meta y rendimiento observado fue de 0,0381 m² por hora-persona. La fecha de aceptación representa el momento en que se conoce la medición.
- **Abastecimiento.** Se usan la confirmación del pedido y los días desde la emisión hasta la necesidad. El campo `disponible` representa la primera fecha con la totalidad utilizable. Se cumple si llega a tiempo, incluido el día de necesidad. Las fechas opcionales `despacho` y `recepcion_parcial` documentan avances logísticos. Si solo existen esos hitos, el resultado queda pendiente y se excluye de las métricas. El generador original aporta únicamente la fecha de disponibilidad total. Los casos parciales se prueban por separado.

## Límites

Se separan modelos y métricas por `tipo_partida`. El contrato sintético original asume terminaciones en m² al omitir tipo y unidad. Es la única especialidad evaluada. Se descartan mediciones ausentes, unidades incompatibles y horas inconsistentes. Se informa el número de muestras por grupo, el total reservado y los motivos de exclusión.

El experimento exige 30 muestras de entrenamiento, 10 de calibración, 10 de prueba y ambas clases en cada grupo por dimensión y tipo. Estos umbrales sirven para el ensayo. Si el modelo no mejora la frecuencia histórica, el informe conserva el resultado y marca abstención. Faltan mediciones independientes de terreno, fechas verificadas de registro, validación por especialidad y evaluación de calibración antes de habilitarlo en una obra.
