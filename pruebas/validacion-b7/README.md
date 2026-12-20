# B7 · Disponibilidad de materiales

La pregunta es si la totalidad del material crítico estuvo utilizable en la fecha necesaria. El Controller permite registrar un material por promesa con corte fechado. El índice supervisado sigue deshabilitado en obra.

## Repetir el ensayo en el navegador

1. En Mis obras, crea el ensayo de recuperación de plazo. Aplica el [primer corte](../cortes-semanales/recuperacion-01.example.csv) y abre el Controller en EST.
2. Registra una promesa al 3 de febrero de 2026 con responsable y respaldo. Indica «Placas · 80 unidades», necesarias el 19 de enero, con pedido sin confirmar. La fecha y el estado del pedido quedan fijos al emitir.
3. Aplica el [segundo corte](../cortes-semanales/recuperacion-02.example.csv). En Abastecimiento registra el despacho del 15 y la recepción parcial del 17 de enero con sus respaldos. Bodega mantiene la alerta. La cobertura es 0 de 1.
4. Registra la disponibilidad del 20 de enero, confirma que el total está utilizable e ingresa el respaldo. Se acredita 1 de 1 con un día de atraso. También se admite acreditar directamente el total. Los hitos son únicos, ordenados y posteriores al corte de emisión, hasta el corte activo.
5. Con GRAIL activo, actualiza el Controller hasta verificar el evento. GRAIL vincula los hitos con la promesa. El nombre del material y el texto del respaldo se conservan en la base local. La verificación de memoria acredita la persistencia del evento. La recepción física requiere comprobación en terreno.

![Recepción parcial](b7-1.png)
![Resultado tardío](b7-2.png)
![Memoria verificada](b7-grail.png)

## Evaluación reproducible

Desde la raíz con las dependencias del proyecto instaladas, ejecuta estos comandos.

```sh
(cd mvp && python3 -m unittest test_abastecimiento)
cd confiabilidad
python3 -m unittest test_productividad_abastecimiento
python3 productividad_abastecimiento.py
```

En terminaciones sintéticas se usaron 988 casos de entrenamiento, 264 de calibración y 360 de prueba. Cobertura de resultados 360/360. El Brier fue 0,2036 frente a 0,2292 de la frecuencia de entrenamiento. Un valor menor indica menor error. La brecha absoluta media ponderada por casos en bandas de 20 puntos fue de 4,74 puntos porcentuales.

| Probabilidad estimada | Casos | Media prevista | Cumplimiento observado |
|---|---:|---:|---:|
| 20 % a menos de 40 % | 82 | 33,60 % | 34,15 % |
| 60 % a menos de 80 % | 278 | 67,76 % | 73,74 % |

## Validación de terreno pendiente

Desde `confiabilidad`, ejecuta `python3 productividad_abastecimiento.py --reales /ruta/privada` con dos CSV UTF-8 separados por comas fuera del repositorio. Prepara los archivos manualmente con identificadores anónimos y fechas ISO. Usa una fila por promesa y conserva también los casos pendientes.

- `promesas.csv` requiere `origen,obra_id,promesa_id,grupo,tipo_partida,emision,necesidad,pedido_confirmado`. Usa el corte de emisión y el pedido conocido en ese instante (0 o 1).
- `resultados.csv` requiere `origen,promesa_id,despacho,recepcion_parcial,disponible,verificado_abastecimiento,evidencia_abastecimiento`. Deja vacíos los hitos desconocidos. Indica la primera fecha de verificación documental del total y una referencia al respaldo. Una promesa sin fila de resultado queda pendiente.
- Usa `origen=real` únicamente para registros independientes de terreno. Separa obras completas en `entrenamiento`, `calibracion` y `prueba` en períodos sucesivos. Si el respaldo se conoce al comenzar el siguiente período o después, se excluye del ajuste anterior.
- Por tipo de partida se exigen ambas clases y al menos 30, 10 y 10 resultados respectivamente. La cobertura divide resultados válidos por todas las promesas de prueba. Revisa los descartes, el sesgo por cierres pendientes, el Brier y las bandas antes de decidir una habilitación. El informe nunca activa el modelo.

Faltan registros reales independientes para cerrar [#20](https://github.com/hack-cchc-2026/avance-a-la-vista/issues/20).
