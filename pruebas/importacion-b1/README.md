# B1 · Importar una línea base CChC

1. Inicia sesión como administrador y abre **Mis obras → Importar CChC**.
2. Elige el presupuesto 01 XLSX y la carta Gantt 02 XLSX o XML de MS Project del mismo proyecto. Usa los formatos ficticios del Hack 2026, hasta 2 MB por archivo en la interfaz. Se leen los valores guardados en Excel. Si faltan resultados, recalcula y guarda el libro.
3. Revisa la conciliación y despliega el itemizado y las actividades. **Descartar** vuelve a la cartera sin guardar. **Confirmar importación** vuelve a validar los archivos y crea una obra independiente por confirmación.
4. En la ficha puedes editar la programación y los costos. El panel **Línea base CChC** conserva el detalle de origen aunque guardes cambios. Los binarios no se almacenan.

## Criterios de cálculo

Se verifican cantidad por precio en UF, suma de partidas, gastos generales, utilidades, neto e IVA en UF y CLP. Un descuadre interno bloquea la carga. La diferencia entre programa y presupuesto se muestra para revisión.

El itemizado y la EDT tienen granularidades distintas. No se presupone equivalencia entre códigos. La ficha usa una unidad global por actividad y reparte el costo directo según los pesos en UF de la Gantt, redondeando acumulados en pesos. Los gastos generales van separados. Las actividades sin costo quedan en cero. La distribución es estimada.

Se parte de la línea base sin ejecución. Los porcentajes de avance de los archivos no se toman como costos ni como cortes validados. La vista conserva las dependencias fin-comienzo y sus desfases originales. El motor usa días corridos, un día para cada hito y un desfase por actividad medido desde la última predecesora que termina. Al editar se mantiene ese desfase fijo, sin recalcular feriados o desfases individuales del calendario laboral.

## Comprobación con los archivos ficticios

| Obra | Partidas | Actividades | Directo CLP | Fin | Diferencia XLSX en UF | Diferencia XML en UF |
|---|---:|---:|---:|---|---:|---:|
| [Mirador Los Aromos](b1-2.png) | 71 | 113 | 7.990.359.070 | 26-09-2028 | +11,4934 | +14,4834 |
| [Parque Los Boldos](b1-3.png) | 54 | 34 | 728.309.326 | 03-01-2028 | +0,9579 | +1,0779 |

En Chromium con base temporal, mezclar ambos proyectos produjo un error. Descartar la vista de Mirador mantuvo la cartera vacía. Se confirmó Mirador con XLSX y Parque con XML. Tras guardar cada ficha de nuevo, [ambas obras quedaron en revisión 2](b1-cartera.png).

Desde la raíz del repositorio, la primera prueba usa datos generados. La segunda requiere la carpeta externa con los dos proyectos y valida los montos, recuentos y fechas de todas las actividades.

```sh
(cd mvp && python3 -m unittest -v test_cchc)
python3 pruebas/validar_b1.py /ruta/Hack2026_CChC_Documentacion_Tipo
```
