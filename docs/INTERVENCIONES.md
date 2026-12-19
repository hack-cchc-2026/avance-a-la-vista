# Intervenciones verificadas por partida · B9

El Controller de obra presenta la sección **Intervenciones de la partida** al existir cierres entre cortes de esa partida. El historial es descriptivo. Las diferencias observadas pueden deberse también a cambios de suministro, rendimiento u otras decisiones. No prueban cuánto se habría gastado o demorado sin intervenir.

## Verificación reproducible

Desde `mvp` ejecuta `python -m unittest test_efectividad`. Para reproducir el caso en pantalla sigue el [flujo de aprobación y cierre](DECISIONES_Y_MUESTRAS.md) con una previsión aprobada de $20.600.000 en EST. Selecciona la medida de refuerzo y confirma su ejecución al verificar el acta del 3 de febrero.

| Dato de la partida | Término | Costo en CLP |
|---|---|---:|
| Plan al emitir | 7 de febrero | 20.000.000 |
| Medida aprobada | 3 de febrero | 20.600.000 |
| Cierre aceptado | 3 de febrero | 20.650.000 |
| Diferencia frente al plan | −4 días | +650.000 |
| Diferencia frente a la previsión | 0 días | +50.000 |

Los importes son costos totales de partida. El programa de la obra incluye además la recepción. Una verificación de incumplimiento no acredita la fecha de término. Sin cierre de costos no se estima el desvío monetario.

## Límites

Se agrupa por obra, origen, código de partida, cantidad total, unidad y alternativa. Una medida sin ejecución confirmada se excluye. Las promesas pendientes se ven en **Muestras entre cortes**. Solo se publican porcentajes y medianas a partir de cinco observaciones por indicador, un mínimo descriptivo elegido para este ensayo. Pueden existir varias promesas sobre la misma partida y un solo cierre de costo. No se extrapolan resultados a otras partidas, no se clasifican alternativas por eficacia y no se autorizan cambios desde el historial. Para estimar efectos se requerirían controles comparables y validación independiente.
