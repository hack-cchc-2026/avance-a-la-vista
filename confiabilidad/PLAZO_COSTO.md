# Validación temporal de plazo y presupuesto · B4 y B5

Desde `confiabilidad/`, con Python 3.12 y las dependencias de `requirements.txt`, ejecuta los comandos siguientes.

```sh
python -m unittest -v test_plazo_costo
python plazo_costo.py --sintetico
python plazo_costo.py --reales /ruta/privada/cierres
```

El último comando requiere datos independientes aportados y verificados por el equipo de obra. El programa emite un informe agregado JSON por dimensión, sin escribir datos, modelos ni índices personales en el repositorio. La evaluación es experimental y no habilita predicciones en la cartera.

## Resultados reproducibles del simulador

| Resultado | Entrenamiento | Calibración | Prueba | Brier modelo | Brier frecuencia |
|---|---:|---:|---:|---:|---:|
| Aceptación dentro del plazo | 988 | 264 | 360 | 0,1465 | 0,2280 |
| Costo final dentro del presupuesto | 974 | 253 | 360 | 0,2339 | 0,2474 |

Semilla 1701. Menor Brier implica menor error cuadrático de probabilidad. Ambas pruebas cubren el 100 % de las 360 promesas reservadas. El generador excluye 188 casos por fecha. En la simulación el costo se conoce al aceptar y eso excluye otros 25 cierres tardíos del ajuste. El pronóstico humano no está disponible. Las dos dimensiones requieren todavía validación en terreno.

El modelo de costo solo mejora modestamente sobre la frecuencia. En 76 casos del intervalo de 20 a 40 %, predijo 38,2 % de cumplimiento medio y se observó 17,1 %. No usar esta simulación para autorizar gastos.

## Contrato de los archivos privados

Usa dos CSV UTF-8 con comas, fechas ISO y un identificador de promesa único entre obras. Cada fila requiere `origen=real`. Las obras con identificador SYN- o DEMO-01 quedan fuera. El responsable de la fuente debe verificar la procedencia y los respaldos antes de la evaluación.

- **promesas.csv** contiene los campos de emisión del [diccionario](README.md), más `grupo` con valor `entrenamiento`, `calibracion` o `prueba`. Cada obra pertenece a un solo grupo. Los períodos de emisión deben ser consecutivos y sin solapamiento. Las probabilidades opcionales `humano_plazo` y `humano_costo` van de 0 a 1 y requieren `fecha_humano_plazo` o `fecha_humano_costo` a más tardar al emitir. Deja vacíos los pronósticos ausentes.
- **resultados.csv** requiere `promesa_id`. Para plazo usa `aceptacion`, `verificado_plazo` y `evidencia_plazo`. Para presupuesto usa `costo_final_clp`, `verificado_costo` y `evidencia_costo`. Cada verificación indica cuándo se conoció el resultado y cada evidencia referencia el respaldo. Se admite un único cierre por promesa. Si aún no existe, conserva la promesa en el primer CSV. Los pendientes reducen cobertura. Para un incumplimiento constatado sin aceptación, deja `aceptacion` vacía y usa `sin_aceptacion=1` únicamente con respaldo y verificación en la fecha meta o posterior. Una fila sin acta sigue pendiente.

## Lectura del informe

Cada regresión logística se ajusta con condiciones de emisión y se calibra con un segundo grupo de obras. Plazo utiliza capacidad, fracción confirmada de la cuadrilla, pedido, bloqueo e inverso de jornadas. Costo añade presupuesto en unidades de 100.000 CLP por m² y horas por m² según rendimiento previo. El cierre solo define la etiqueta y la disponibilidad. La igualdad con la meta o presupuesto cuenta como cumplimiento. El entrenamiento y la calibración excluyen resultados no conocidos antes de la primera emisión del grupo siguiente.

Se requieren al menos 30, 10 y 10 casos respectivamente, con ambas clases en cada grupo. Son mínimos de desarrollo. El informe detalla exclusiones y la proporción evaluable de la prueba. Las bandas agrupan probabilidades en intervalos de 20 puntos. La comparación humana usa los mismos casos para los tres pronósticos y reporta su cobertura entre los evaluables. El sistema se abstiene si faltan casos o clases, no mejora la frecuencia, los datos son sintéticos o hay menos de diez casos comunes o falta una clase en esa comparación. Superar esos filtros no implica validación operativa. Falta comprobar tamaños, cobertura y calibración por obra y horizonte con cierres reales independientes.

El campo `cobertura_humana` mide los pronósticos humanos oportunos entre los cierres evaluables. `cobertura_pareada_total` mide las comparaciones efectivas sobre todas las promesas reservadas para prueba, incluidas las pendientes. Las tres series de bandas de `comparacion_humana` utilizan el mismo subconjunto de casos. Un resultado descriptivo con pocos datos no autoriza el uso operativo.

El [control de predicciones emitidas en la interfaz](../pruebas/validacion-b4/README.md) evalúa el índice Bernoulli de cada obra por separado. Las cifras del simulador logístico de esta guía corresponden a otro modelo.

## Calibración de costo

El informe de costo incluye la media de las diferencias absolutas entre probabilidad prevista y frecuencia observada por banda, ponderada por número de casos (`error_calibracion`), y la mayor diferencia (`brecha_maxima`). Son proporciones. En el experimento sintético equivalen a 8,93 y 21,09 puntos porcentuales. Una mejora de Brier no basta para recomendar el modelo. En la evaluación privada se agrega una regla experimental de abstención si alguna banda supera 20 puntos de diferencia. Es un criterio de desarrollo que requiere revisión independiente, especialmente con bandas pequeñas.

El [seguimiento de costo en el Controller](../pruebas/validacion-b5/README.md) usa otro modelo y registra su propia historia de predicciones y cierres.
