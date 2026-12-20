# AG3 · Consulta de evidencias en GRAIL

El agente recibe un resultado estructurado y decide si necesita buscar otros antecedentes. El servidor fija la base, el ensayo y la versión de la demo o la sesión, obra y revisión de la cartera. Esos valores nunca se toman de argumentos del modelo.

- `consulta_grail.buscar(db, ensayo=1, version=32, entidad="P165")` lee el proyecto del ensayo vigente.
- `consulta_grail.buscar_obra(sid=sid, obra=1, revision=3, entidad="A")` valida la sesión y los permisos antes y después de leer. Para un código de partida se resuelve el nombre de entidad bajo la obra autorizada.
- Ambas funciones aceptan filtros opcionales de entidad exacta, categoría exacta e identificador de observación. El límite predeterminado es 8, con un máximo de 20 y presupuesto conjunto de 21.000 caracteres serializados para las evidencias. El campo `siguiente` indica dónde continuar con los mismos filtros cuando se agota la página. Cada texto se limita a 2.000 caracteres y se adjuntan hasta 12 relaciones de la unidad.

El campo `estado` distingue `verificada`, `sin_resultados`, `parcial`, `pendiente`, `desactualizada`, `inconsistente` y `no_disponible`. En estado `parcial`, hay proyecciones pendientes y las evidencias verificadas solo sirven como antecedentes históricos. La identidad lógica es la categoría, junto con la fuente, la versión y el identificador actual de GRAIL. Si dos eventos confirmados del alcance autorizado comparten un identificador en SQLite, la consulta devuelve `inconsistente` sin evidencias, incluso al solicitar una sola categoría u observación. Una reindexación puede cambiar ese identificador. No se comparten nombres de archivo, credenciales ni fragmentos privados almacenados fuera de la proyección.

## Alcance

Con graphgrail 0.1.7, `MemoryProject.recall` filtra entidades y documentos en conjuntos separados. La función cruza las observaciones con las unidades vinculadas a la entidad en `final_text_units.parquet`. Recupera el contenido de `final_docs.parquet` y contrasta categoría, ID, fuente y texto con el registro del proyector en SQLite. El límite se aplica después del cruce para localizar eventos antiguos. Es una búsqueda estructural sin llamadas al modelo. AG4 cubre la indexación semántica. Esta lectura del índice completo prioriza la integridad en el MVP y requiere medir costo en proyectos grandes.

## Verificación

Desde `mvp/`, con los requisitos de GRAIL instalados, ejecutar `python -m unittest -v test_consulta_grail`. El ensayo aislado recupera un antecedente de la versión 1 desde la versión 32, cambia de ensayo, consulta dos obras con el mismo código de partida, contrasta accesos y comprueba fallos del SDK y cambios mientras se lee.
