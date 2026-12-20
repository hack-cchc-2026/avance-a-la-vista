# Comparación de dotaciones en el chat de obra

Ensayo del #48 en Chromium con DeepSeek Flash y datos sintéticos de DEMO-01. Se usó una instancia temporal con la rama de trabajo sobre `f0812edd`, el commit base que aparece en el pie de las capturas. GRAIL estaba inactivo en esa instancia y el chat indicó la falta de memoria verificada.

## Reproducir el caso

En un ensayo nuevo con la demo cargada, abrir **Odin Agent**, seleccionar **Consulta asistida** con Flash configurado y preguntar lo siguiente.

> Si aumento la dotación de 8 a 12 trabajadores, pero tengo restricciones de abastecimiento y un sobrecosto de materiales del 15 %, ¿qué alternativa maximiza mi utilidad sin comprometer la fecha contractual?

![Comparación del plazo y el beneficio en Chromium](comparacion.png)

El motor calcula la fecha y los costos de cada equipo sobre el mismo cierre. DeepSeek propone el orden de las herramientas de consulta, calcula los netos a partir de la extensión evitada y el refuerzo adicional y selecciona la mayor utilidad entre las opciones sin atraso. El servidor exige que coincidan los netos de todas las filas, la selección y las siete fuentes. Si falla la validación, solicita una corrección. Ante otro fallo o indisponibilidad del proveedor, identifica el cálculo local y omite la salida del modelo.

| Personas | Entrega proyectada | Utilidad original | Utilidad con alza |
|---|---|---:|---:|
| 8 | 4 sep 2026 | $43.926.426 | $12.778.961 |
| 12 | 31 ago 2026 | $44.726.426 | $13.578.961 |

El 15 % se aplica una vez a $207.649.768 de materiales pendientes de toda la obra al corte. El recargo redondeado de $31.147.465 es común a ambas filas. Si la consulta especifica P165 se usa la base de esa partida, salvo que indique toda la obra. Con avance o costo por terminar rectificado en el alcance se solicita conciliación antes de aplicar el alza.

El refuerzo ahorra $1.800.000 en extensión y cuesta $1.000.000 adicionales. La proyección de $800.000 a favor está condicionada a confirmar personal y reposición de placa. Falta una fecha de reposición respaldada para garantizar la entrega.

![Detalle de restricciones y herramientas consultadas](detalle.png)

## Caso de control

Tras importar `04_ruta.xlsx`, preguntar «Compara 6, 8 y 12 personas en P165 para plazo, utilidad, suministro y riesgos con P040 crítica». En el ensayo con Flash las tres fechas fueron el 16 de septiembre de 2026. Ninguna cumple el contrato. Respecto de 8 personas, 6 mejoran la utilidad en $920.000 y 12 la reducen en $1.000.000. El simulador solo admite esas tres dotaciones para P165.

Desde `mvp/`, ejecutar `python -m unittest -v test_comparacion` para comprobar los casos de regresión con proveedor simulado y sin gasto de API. Las capturas de la ejecución real corresponden a la primera consulta.
