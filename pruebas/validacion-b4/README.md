# B4 · Seguimiento experimental de plazo

**Pendiente de validación en terreno.** Aún no hay cierres reales independientes con pronósticos humanos fechados. Las pruebas de funcionamiento, las simulaciones y el historial de una obra no acreditan desempeño en otras obras.

## Recorrido en Chromium

1. En Mis obras crea el ensayo **Recuperación de plazo** y carga [el primer corte](../cortes-semanales/recuperacion-01.example.csv).
2. Abre el Controller de EST y registra una promesa para el 3 de febrero de 2030. Escribe responsable, respaldo y [75 % de probabilidad de cumplimiento](b4-emision.png). Se admite de 0 a 100 entero. Un campo vacío indica ausencia de estimación.
3. Carga en orden los cortes 02 a 04 del [mismo escenario](../cortes-semanales/). En EST verifica la promesa como cumplida el 3 de febrero y registra el folio del acta.
4. En [Validación de plazo](b4-validacion.png) aparece un pronóstico humano sobre un cierre con respaldo. Al emitir aún no había historial ni modelo habilitado. La comparación permanece vacía. El porcentaje humano se guarda en el evento local con autor y hora UTC, fuera del resumen de GRAIL. No se admite incorporarlo al cierre.

## Qué se compara

El panel cubre toda la obra y usa como denominador los cierres con respaldo entre cortes. La sección Muestras entre cortes identifica pendientes y exclusiones. Cada fuente se mide según su disponibilidad al emitir. Solo se calcula el error sobre los mismos compromisos con índice de la versión vigente, frecuencia histórica y estimación humana. Se requieren al menos diez casos comunes y resultados tanto cumplidos como incumplidos. El índice puede abstenerse incluso con 40 cierres si faltan clases, separación temporal o mejora frente a la referencia.

El Brier es el promedio del cuadrado de la diferencia entre probabilidad y resultado (1 si se cumplió, 0 si no). Menor es mejor. Cada banda de 20 puntos muestra cuántos casos hubo, su probabilidad media y la frecuencia observada. El último intervalo incluye el 100 %. Las estimaciones originales no se recalculan tras conocer el cierre.

Los ensayos y las importaciones ficticias CChC se identifican como simulación. La procedencia de una ficha manual queda sin certificar. Los registros no se mezclan entre obras. El responsable de los datos debe verificar el origen, la oportunidad de los pronósticos y la independencia de los cierres antes de cualquier validación externa.

## Reproducción

Desde la raíz del repositorio, con las dependencias de confiabilidad instaladas, ejecuta

```sh
(cd mvp && python3 -m unittest -v test_validacion_plazo)
(cd confiabilidad && python3 -m unittest -v test_plazo_costo)
(cd confiabilidad && python3 plazo_costo.py --sintetico)
```

El [informe sintético](plazo-sintetico.json) corresponde al experimento logístico separado del índice Bernoulli del Controller. Se reservaron 360 promesas, con Brier de 0,1465 frente a 0,2280 de la frecuencia. No se generaron pronósticos humanos. Para la evaluación independiente usa el [contrato privado de CSV](../../confiabilidad/PLAZO_COSTO.md) y conserva los archivos fuera de Git.
