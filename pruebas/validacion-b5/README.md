# B5 · Confiabilidad de costo por obra

La pregunta es si el costo final de la partida quedará dentro del presupuesto que tenía al emitir la promesa. La igualdad cuenta como cumplimiento. Cambiar el precio después de emitir no cambia la referencia. La fecha de aceptación y la verificación financiera son independientes.

## Recorrido en Chromium

1. En Mis obras crea un ensayo de recuperación. Carga [el primer corte](../cortes-semanales/recuperacion-01.example.csv) y abre el Controller de EST. Registra una promesa al 3 de febrero de 2030 con responsable y respaldo. Comprueba [el presupuesto de emisión de $20.000.000](b5-inicio.png).
2. Carga en orden los cortes 02 a 04 de [recuperación](../cortes-semanales/). Registra el resultado de plazo como cumplido el 3 de febrero con su acta.
3. En **Confiabilidad de costo**, ingresa 20650000 y el folio de liquidación del ensayo. Pulsa [Verificar costo final](b5-verificacion.png). Comprueba [el sobrecosto de $650.000](b5-cierre.png). Con GRAIL activo, pulsa Actualizar tras sincronizar y revisa [el enlace con la promesa](b5-grail.png).
4. La confirmación es humana. Se contrasta el importe con la ficha y se guarda el folio localmente. La aplicación no autentica el documento contable. GRAIL recibe la relación y los importes, sin el folio.

## Criterios de evaluación

- Se requiere una promesa con corte fechado y presupuesto positivo (cantidad por precio unitario). Se conserva la última promesa de la partida como referencia para el cierre financiero. Una promesa nueva desplaza a la anterior como candidata. El historial conserva las estimaciones previas.
- El cierre requiere un corte posterior, igual cantidad y unidad, avance completo, saldo cero y un costo real que coincida con la ficha y no disminuya respecto del registrado al emitir. Solo administradores o editores asignados pueden verificarlo. El costo observado en un acta de plazo por sí solo no alimenta el modelo.
- El modelo experimental Bernoulli por obra usa cinco señales binarias al emitir. Considera si la proyección supera el presupuesto, si el gasto supera el avance valorizado, si se alcanzó la mitad del avance, si la meta adelanta el programa y si existen discrepancias documentales abiertas. Se usa la proyección aprobada cuando la promesa incluye una medida. La etiqueta proviene del costo final verificado.
- Solo se usan verificaciones registradas antes de la emisión y con corte anterior. Se reserva el último cuarto por orden de emisión, con un mínimo de diez casos. El ajuste previo a la prueba requiere al menos treinta cierres disponibles antes del primer caso reservado. Ambos grupos necesitan cumplimientos e incumplimientos.
- El índice se abstiene cuando ya se excedió el presupuesto, faltan datos, el Brier no mejora la frecuencia de entrenamiento o una banda de calibración difiere en más de 20 puntos. Ese umbral experimental puede ser sensible a bandas pequeñas. Si pasa los controles, se reajusta con todo el historial elegible y se fija la predicción al emitir. La comparación posterior del Brier emitido usa al menos diez cierres con ambas predicciones y ambas clases.
- Ninguna ficha manual acredita procedencia independiente. Los ensayos y proyectos ficticios CChC se muestran como simulaciones. Falta contrastar con costos finales de obras independientes.

## Pruebas

Desde la raíz, con las dependencias de confiabilidad instaladas, ejecuta

```sh
(cd mvp && python3 -m unittest -v test_indice_costo)
(cd confiabilidad && python3 -m unittest -v test_plazo_costo)
(cd confiabilidad && python3 plazo_costo.py --sintetico)
```

El [informe sintético](costo-sintetico.json) corresponde al [experimento logístico separado](../../confiabilidad/PLAZO_COSTO.md). Sus 360 casos de prueba no entrenan el índice del Controller.
