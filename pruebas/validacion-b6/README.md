# B6 · Productividad por especialidad

**Experimental.** Falta evaluar el rendimiento en obras independientes con mediciones de terreno verificadas. Las métricas del simulador de terminaciones y las del Controller corresponden a experimentos distintos.

## Recorrido en Chromium

1. Crea un ensayo **Recuperación de plazo**. Carga [el primer corte](../cortes-semanales/recuperacion-01.example.csv) y abre el Controller de EST.
2. En **Registrar promesa de término** elige una meta al 3 de febrero de 2030. Completa responsable y respaldo. Selecciona Estructuras y registra rendimiento previo de 0,45 y prometido de 0,50 unidades por hora-persona productiva. [Ver emisión](b6-emision.png).
3. Vuelve a Mis obras, abre Ver semanas y carga [el segundo corte](../cortes-semanales/recuperacion-02.example.csv). En EST, confirma las 25 unidades del período (41 acumuladas menos 16 iniciales), 60 horas-persona y el folio ficticio Parte EST 02. Las horas son un supuesto del ejercicio. [Ver medición](b6-medicion.png).
4. Pulsa **Verificar rendimiento**. [El resultado](b6-resultado.png) es 0,4167 un/HH, bajo la meta de 0,5, con error absoluto de 0,0833 un/HH. La meta de plazo permanece abierta. El gemelo de Terreno incorpora el dato. Con GRAIL activo, actualiza tras la sincronización para comprobar [la verificación](b6-grail.png).

## Reglas del Controller

- El compromiso de rendimiento es opcional y requiere un corte fechado. El operador declara la especialidad, la meta y el rendimiento previo con la unidad de la partida. Una HH equivale a una persona trabajando una hora. Se admiten hasta cuatro decimales en horas y rendimientos.
- Los administradores y editores asignados registran una medición para la última promesa de la partida. Conviene medir antes de emitir otra promesa. Una nueva emisión desplaza la anterior como candidata, pero el grupo conserva el recuento de metas sin medición.
- El servidor contrasta la cantidad con el aumento de avance entre la emisión y el corte de medición. El alcance y la unidad deben permanecer compatibles. Se requieren horas positivas y folio. El operador verifica el parte, y el sistema conserva el folio localmente. No se infieren horas a partir de la dotación.
- El cociente producción / HH se compara con la meta antes de redondear. La igualdad cumple. El error absoluto medio usa solo observaciones medidas del grupo. Una hora trabajada sin avance produce rendimiento cero. La falta de medición no equivale a incumplir.
- Cada grupo reúne una obra, una especialidad y una unidad. Se normalizan m2 y m², m3 y m³, m y ml (metros lineales). También se admiten kg, t y un por separado. Los hitos y las partidas globales quedan fuera. En **Especialidades de la obra** se muestran los grupos con metas, incluso sin mediciones.
- El modelo Bernoulli supervisado usa cuatro señales de emisión. Compara el rendimiento previo con la meta y con el 120 % de esa meta, e incorpora existencia de avance y diferencias documentales abiertas. El objetivo es alcanzar la meta en el período medido. La versión, las variables y el pronóstico se fijan al emitir.
- Para emitir se usan solo mediciones anteriores registradas en la bitácora y con corte anterior al actual. Se reserva el último cuarto de las emisiones medidas, con un mínimo de diez. El entrenamiento requiere treinta mediciones conocidas antes de la primera emisión reservada, por orden de evento y fecha de corte. Se exigen ambas clases en cada conjunto y menor Brier que la frecuencia de entrenamiento. Si pasa los controles, se reajusta con las mediciones elegibles. Son mínimos de desarrollo.
- El Brier de prueba temporal evalúa el modelo antes del reajuste. La comparación de pronósticos efectivamente emitidos se calcula aparte al reunir diez mediciones con índice y frecuencia de origen y ambas clases. Un Brier menor indica menor error de probabilidad.

## Reproducción

Desde la raíz, con las dependencias de confiabilidad instaladas, ejecuta

```sh
(cd mvp && python3 -m unittest -v test_productividad)
(cd confiabilidad && python3 -m unittest -v test_productividad_abastecimiento)
(cd confiabilidad && python3 productividad_abastecimiento.py)
```

El [informe de productividad del simulador](productividad-sintetica.json) reproduce el [experimento logístico](../../confiabilidad/PRODUCTIVIDAD_ABASTECIMIENTO.md) con 360 casos reservados de terminaciones en m². El ensayo web solo verifica el flujo de Estructuras en unidades y la abstención con una medición. Ninguna de estas dos pruebas demuestra desempeño en terreno.
