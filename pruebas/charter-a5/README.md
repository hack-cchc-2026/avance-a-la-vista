# A5 · Aceptación de DEMO-01

11 de 11 casos conformes en el alcance de simulación del Charter v2.0, página 21. Corrida `20261219T204203Z`, código [33ef8583](https://github.com/hack-cchc-2026/avance-a-la-vista/commit/33ef8583cc681d84b9bb0707f6f2bc72da19b90b). Verificación automatizada por Codex en Chromium, con el servidor nativo y SQLite temporal. Esta ejecución no acredita una revisión humana ni el panel React del PR #26.

El [registro de ejecución](resultados.json) identifica versión, ensayo, verificador y captura de cada caso. Las capturas muestran la interfaz después de los pasos. Las aserciones del [recorrido](../aceptacion_charter.py) comprueban las respuestas HTTP, los datos y la persistencia que no son visibles en una captura.

| Caso y captura | Ensayo y versión | Resultado observado |
|---|---|---|
| [01 · Conciliación](01.png) | 1 · v1 | 4 cierres de 200 partidas. CV −$30.836.084. Copia incompleta bloqueada al activar (422) y al conciliar (DATOS_INCOMPLETOS). |
| [02 · Informe del dueño](02.png) | 1 · v2 | A2 · venta $1.717.103.572, presupuesto $1.642.444.742, costo $1.672.377.146, utilidad $44.726.426, margen 2,60 %, índice 59,9. |
| [03 · Ruta crítica](03.png) | 1 · v3 | P165 en la cadena de recepción, 8 días de atraso. P160 aporta 0 días y tiene 110 días de holgura. |
| [04 · Comparación](04.png) | 1 · v4 | 6, 8 y 12 personas proyectan 8, 4 y 0 días de atraso. Diferencia A2 frente a A1 de +$800.000. |
| [05 · Evidencia](05.png) | 1 · v9 | Promesa y cuatro respuestas. Falta comprobante de Bodega. Aprobación bloqueada en pantalla y API (409). |
| [06 · Cambio de dotación](06.png) | 1 · v16 | 12 → 8 excluye A2. ID 1-v10-A2 rechazado con 409. Al volver a 12 se emite 1-v12-A2. |
| [07 · Autorización](07.png) | 1 · v17 | Aprobación bloqueada por cuenta lectora y rol simulado de consulta (403), versión antigua (409) y vencimiento simulado del 16/04 a las 06:45 (409). |
| [08 · Reenvío](08.png) | 2 · v25 | Rechazo sin tarea. Reenvío idéntico recupera ADM-01-2-v24-A2 sin nueva versión. Motivo distinto con el mismo ID da 409. |
| [09 · Persistencia](09.png) | 3 · v26 | Proceso reiniciado con la misma base. Recibo conservado. Ensayo 3 sin decisión y tarea del ensayo 2 en el historial. |
| [10 · Seguimiento](10.png) | 3 · v33 | ADM-01, meta 270 m². Al 18/04 a las 15:01 simuladas, alerta por falta de acta y ahorro pendiente de conciliación. |
| [11 · Explicación](11.png) | 3 · v33 | Fuentes de fecha, dotación y costo visibles. Se distinguen cálculo, simulación y trabajo de integración trazable en Git. |

## Discrepancias y correcciones

- En `65f27c72`, la solicitud idéntica de aprobación devolvía 409 por cambio de versión. La operación evitaba duplicar la tarea, pero el usuario no recuperaba el recibo. El identificador A2 se reutilizaba al volver a 12 personas. En `c6981be` se añadió una referencia de propuesta por ensayo, versión y alternativa, junto con un recibo en la misma transacción que la decisión. Los casos 06, 08 y 09 verifican esas correcciones.
- La pantalla de resumen tenía el presupuesto en otra vista y faltaba identificar el documento de Bodega. Ahora el resumen reúne los importes y sus fuentes y se muestra qué comprobante falta. Se conservaron el motor, los CSV y los valores de referencia.
- El índice 59,9 expresa utilidad conservada respecto de la inicial, con base 100. El margen calculado de 2,6048 % se muestra con dos decimales. El beneficio de $800.000 es una comparación de proyecciones. La ausencia de acta deja pendiente la conciliación del ahorro real.
- Jefatura y el avance del reloj son simulaciones. La cuenta lectora real también queda bloqueada. El caso 07 prueba la autorización de gasto al vencer la oferta. El rechazo administrativo posterior está permitido para dejar constancia sin asignar tarea. La ejecución usó datos sintéticos, sin llamadas a proveedores externos.
- El equipo integró la comparación, el control de propuestas, las tareas y el seguimiento en la aplicación. Las fuentes del ejercicio se encuentran en [demo](../../mvp/demo/). Para atribuciones y fechas consultar el [historial de desarrollo](../../HISTORIAL.md) y los commits del repositorio.

## Reproducción

Desde la raíz de un clon Git, con Python 3.12, Playwright y Chromium instalados, ejecutar en un directorio de salida nuevo. Para reproducir la versión de esta tabla usar un clon en el commit indicado arriba. El ejecutor exporta HEAD y descarta la copia temporal al finalizar. No usa el servidor ni los datos de la presentación.

```sh
python3 -m playwright install chromium
python3 pruebas/aceptacion_charter.py .local/segunda-corrida --verificador "Nombre del verificador"
```

Si ya hay un Chromium disponible se puede definir `CHROME` con la ruta al ejecutable. El primer arranque comprueba una copia deliberadamente incompleta y restaura la copia antes de cargar la demo. El segundo proceso reutiliza únicamente la base temporal de la prueba. Un error detiene el recorrido con código de salida distinto de cero. Solo se registran los casos completados.
