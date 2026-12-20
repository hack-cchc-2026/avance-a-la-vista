# AG4 · Recuperar antecedentes por conceptos y entidades

La consulta opcional de texto libre se aplica sobre las observaciones de AG3 que superaron el cruce de fuente, contenido, identificador y cierre. La sesión y el proyecto se resuelven en el servidor. Los archivos originales y los tokens privados quedan fuera del índice.

```python
consulta_grail.buscar(db, ensayo=1, version=2, consulta="p 165 sin holgura", modo="local")
consulta_grail.buscar_obra(sid=sid, obra=1, revision=3, consulta="mano de obra", modo="document")
```

Sin `consulta` se conserva la lectura estructural. La búsqueda por conceptos admite hasta 400 caracteres y devuelve texto verificable con el desplazamiento `inicio` en caracteres desde el principio del contenido de la observación. Conserva identificador, fuente, versión, relaciones y entidades. Las métricas incluyen observaciones examinadas, fragmentos entregados y recorte por presupuesto. La respuesta del índice no es una conclusión del agente.

| Estrategia de OdinIA | Recuperación |
| --- | --- |
| local | Combina BM25, coseno TF-IDF y, cuando está disponible, E5 mediante RRF. |
| document | Restringe la búsqueda a actas y eventos con documento. |
| cascade | Añade a las coincidencias los vecinos de una entidad compartida. Es el valor inicial. |
| global | Agrupa por entidades compartidas y pondera por presencia en las coincidencias. |

El extractor normaliza tildes, códigos y equivalencias del vocabulario de obra. El índice de vectores dispersos utiliza una caché de proceso acotada a 1024 observaciones por servidor. La clave vincula proyecto, identificador, contenido y versiones de extracción y vectorización. Se recalculan las frecuencias de corpus por consulta y se relee la proyección completa para verificarla. El reinicio o `indice_grail.reconstruir()` vacía la caché. La siguiente búsqueda la repuebla desde GRAIL.

Las actas sustituidas se excluyen incluso cuando una rectificación cae fuera del filtro. Las diferencias muestran el antecedente y, si existe, el estado de conciliación junto a su fuente. Las contradicciones pendientes requieren revisión humana.

## Revisión de los vectores locales

La [búsqueda híbrida](AG14.md) admite E5 multilingüe con `ODINIA_E5`. La caché de 2048 pasajes distingue proyecto, texto y revisión del modelo. La sesión y los vectores usan la misma revisión de los pesos y el tokenizador, identificada mediante la ruta, el dispositivo, el inodo, el tamaño y las marcas de tiempo de los archivos. Si se reemplaza cualquiera de los archivos, el siguiente acceso carga el modelo y vuelve a calcular los pasajes que necesita. Si se detecta un cambio durante la consulta, se descarta la puntuación semántica completa y se conservan los demás canales. Esta identificación local por metadatos no certifica la integridad del modelo.

## Verificación y límites

Desde `mvp`, ejecutar `python -m unittest -v test_indice_grail test_consulta_grail test_hibrida_grail`. Con tres actas sintéticas, «mano de obra» recupera la dotación en un fragmento en local y document, y dos fragmentos en cascade y global al incorporar la entrega de la misma partida. También se comprueban la recuperación de una observación histórica en el SDK, los permisos, el reemplazo de actas, la reconstrucción y la ubicación exacta de un fragmento.

El SDK se usa en modo estructural y las cuatro estrategias son de OdinIA. Con E5 configurado, la prueba híbrida verifica una consulta en inglés sobre un fragmento en español sin términos comunes. Quedan pendientes las pruebas de los modos nativos de generación de GRAIL, las comunidades jerárquicas y la medición de cobertura en paráfrasis de obras reales. Esta ruta no envía datos a un proveedor adicional.

## Códigos y trazabilidad de AG4

El extractor `contexto-obra-es-6` reconoce los códigos de partida, material y orden junto con identificadores explícitos como `ENTREGA-12`, `CUADRILLA-12`, `ACTA-12`, `DECISIÓN-12` y `PROMESA-12`. Admite sufijo numérico unido, con guion o con guion bajo y conserva la grafía original en la cita. «Entrega 12 toneladas» sigue siendo texto libre. Los folios de dos dígitos como D04 y E02 se pueden combinar con el código de una línea. Cada párrafo hereda el folio del acta para la búsqueda. El asunto solo se agrega al primero.

La búsqueda de «muestreo» también recupera registros de «muestras». Para acreditar la exclusión de un lote, el verificador exige un párrafo vigente de laboratorio que identifique el lote y declare expresamente que no se recibieron muestras. Un listado de bodega o la falta de resultados de búsqueda son insuficientes.

La traza asigna un alias por turno al localizador completo, por ejemplo `1#F4`. Así se puede comparar la posición de un candidato con la selección entregada a la herramienta aunque otra acta también tenga una línea F4. El alias no incluye el texto ni el identificador original.

### Reproducción con datos sintéticos

Desde `mvp/` ejecutar `python -m unittest -v test_ag4 test_indice_grail test_hibrida_grail test_observabilidad`. Para probar el modelo local, configurar [E5](AG14.md) y ejecutar `python -m unittest -v test_ag4 test_hibrida_grail`.

La prueba de selección consulta «¿Cuánta gente trabajó en terreno?» en dos actas que comparten partida y referencia F4. Hay un despacho relacionado y un cuarto registro de otra partida.

| Modo | Fragmentos entregados a buscar_grail | Total |
| --- | --- | ---: |
| local | 1#F4, 2#F4 | 2 |
| document | 1#F4, 2#F4 | 2 |
| cascade | 1#F4, 2#F4, 3#b0 | 3 |
| global | 1#F4, 2#F4, 3#b0 en la comunidad P165 | 3 |

Con `d-04 OC12` solo se devuelve 1#F4 en los cuatro modos. La prueba de paráfrasis comprueba «almacén» frente a «bodega» y «techo» frente a «cubierta». Con E5 activo también recupera la asistencia al turno nocturno al preguntar «¿Cuántos obreros vinieron anoche?» sin coincidencia léxica. Las consultas muy cortas pueden devolver candidatos adicionales. En esta muestra, «gente» también recuperó «otros» con E5 activo. Conviene precisar la actividad y el alcance y verificar la cita antes de usarla.
