# Seguimiento de decisiones y muestras entre cortes

Esta primera entrega de B3 y B8 usa la promesa de término como tarea única de verificación de una medida aprobada. Una partida admite una promesa abierta a la vez. La bitácora registra el identificador, la revisión y el autor de la aprobación. La API comprueba acceso, revisión y cursor dentro de la misma transacción.

## Ensayo reproducible

1. Con una cuenta administradora, crea un ensayo de recuperación en **Mis obras** y carga manualmente `pruebas/cortes-semanales/recuperacion-01.example.csv`.
2. En el Controller de EST abre **Registrar promesa de término**. Escribe responsable, meta del 3 de febrero de 2030 y respaldo. Elige **Reforzar cuadrilla**, registra la recomendación y un costo total de partida de $21.000.000. Compara con la base de $20.000.000 y su fecha, confirma la aprobación y guarda.
3. Carga manualmente los CSV 02, 03 y 04 en orden. La tarea continúa abierta incluso al completarse el avance. Si vence el plazo sin cierre, el seguimiento solicita el acta. La fecha de referencia del ensayo es la del último CSV.
4. En EST verifica la promesa como cumplida el 3 de febrero. Indica si se ejecutó la medida y registra el folio de aceptación. La sección **Muestras entre cortes** muestra un cierre. El costo observado es $20.650.000. Una diferencia respecto del presupuesto no demuestra el efecto causal de la decisión.

También se admiten obras con cortes fechados desde su ficha. Solo administración aprueba intervenciones. Los editores pueden registrar promesas ordinarias y verificar resultados de las obras asignadas. Elegir **Mantener plan** exige conservar fecha y costo de referencia. El control registra la decisión sin cambiar el programa ni ejecutar pagos.

## Datos y límites

- `muestras_obra.resumen(con, oid)` reconstruye las muestras sin duplicar registros. La vista del Controller las expone en `muestras`, después de autorizar el acceso a la obra. Cada muestra se identifica por obra y promesa, y referencia partida, revisión y corte de emisión y cierre.
- Se conservan las cuatro variables del índice al emitir. La etiqueta, la evidencia, la ejecución y el costo final solo se leen al evaluar resultados. Los textos privados de recomendación y respaldo permanecen en SQLite. El proyector GRAIL existente vincula la verificación con la promesa cuando está activo.
- La fecha de verificación debe estar después del corte inicial y hasta el corte de cierre. El alcance debe permanecer estable. Un cumplimiento exige avance completo y aceptación puntual. Un incumplimiento se constata desde el vencimiento. El costo observado solo se incluye si el avance está completo y el saldo de costo es cero.
- La [procedencia de las muestras](E250-16.md) queda registrada al crear cada obra. La demo, los ensayos semanales, las importaciones CChC y las fichas declaradas de prueba quedan separados de la cartera operativa. Las demás fichas requieren comprobar su origen antes de validar resultados en terreno.
- La cobertura entre cortes excluye tareas sin acta, cierres sin cortes fechados y duplicados. El índice histórico preexistente mantiene sus propios criterios de elegibilidad y abstención. La nueva proyección no ajusta umbrales ni habilita un modelo de eficacia.

Desde `mvp/` ejecuta `python3 -m unittest test_muestras_obra test_semanal test_evolucion` para verificar ambos orígenes, controles de acceso, alertas, duplicados, registro de evidencia y estabilidad de las variables.
