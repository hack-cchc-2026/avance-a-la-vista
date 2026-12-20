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
