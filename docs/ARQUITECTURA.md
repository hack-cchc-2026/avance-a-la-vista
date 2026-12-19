# OdinIA · Arquitectura de conocimiento y control de obra

El MVP 0.2 sincroniza eventos confirmados con GRAIL mediante el [proyector local](../mvp/README.md#memoria-de-obra-con-grail). El controller de lectura ya admite selección de temas mediante proveedores compatibles con OpenAI. El servidor genera los textos a partir de fuentes verificadas. Los cuatro gemelos operan en modo simulado. El aislamiento de usuarios y la autenticación quedan pendientes.

## Decisión

Mantener una aplicación Python modular y un proceso de proyección de memoria. El motor conserva la autoridad sobre los cálculos. SQLite registra cada cambio confirmado. GRAIL centraliza los antecedentes compartidos por el controller y los cuatro gemelos. El usuario autoriza las decisiones en la aplicación.

```mermaid
flowchart TD
    Web[Panel de OdinIA] --> API[API de obra]
    API --> Motor[Motor de costos y ruta crítica]
    API --> SQL[(SQLite · eventos y cola)]
    SQL --> Escritor[Proyector por obra]
    Escritor --> G[(GRAIL · memoria y documentos)]
    API --> Contexto[Contexto autorizado por rol y versión]
    G --> Contexto
    Motor --> Contexto
    Contexto --> Agente[Controller y gemelos]
    Agente --> Modelo[Proveedor compatible con OpenAI /v1]
    Modelo --> Control[Validación de referencias y versión]
    Control --> Web
```

## Qué guardar y cómo consultarlo

| Información | Registro de referencia | Uso en GRAIL |
| --- | --- | --- |
| Avance aceptado, costos, cantidades y red | Base identificada del ensayo y rectificaciones de SQLite | Referencia al evento y explicación del cambio |
| Fecha, holgura, utilidad y escenarios | Resultado del motor para una versión y supuestos concretos | Antecedente fechado, siempre recalculado para el cierre vigente |
| Promesa, restricción, evidencia, decisión y control posterior | Evento con identificación del actor y documento con acceso controlado | Observaciones conectadas por entidades, fecha y procedencia |
| Contratos y procedimientos | Archivo autorizado con revisión y vigencia | Índice documental separado del proyecto de eventos |

En esta propuesta, una promesa conserva autor, fecha de captura, fecha comprometida, condiciones y alcance. Cada rectificación apunta al antecedente que sustituye. Registrar el resultado posterior como un hecho nuevo permite comparar la promesa original con lo observado.

### Contrato de contexto

- El servidor determina los permisos y la obra desde la sesión. Genera identificadores estables para la base, el ensayo y el evento. La versión entera de SQLite por sí sola puede repetirse al restaurar otra base.
- Usar un directorio de memoria por obra y ámbito de acceso. Separar material restringido antes de indexar. Los gemelos consumen vistas del mismo registro, con campos filtrados por rol.
- Formar categorías con identificadores internos normalizados. El patrón experimental es `obra/ensayo/corte/version/zona/partida`. Rechazar comodines y segmentos arbitrarios. Verificar la categoría completa y las referencias autorizadas después de recuperar candidatos, antes de limitar resultados.
- Consultar el histórico por separado. Para hechos persistentes, reconstruir la vigencia a la versión solicitada a partir de altas, sustituciones y revocaciones. Un respaldo de ayer puede seguir vigente. Una oferta vencida solo puede citarse como antecedente.
- Resolver el identificador de cada observación contra un evento autorizado. Componer el contexto con los campos permitidos del evento. Evitar enviar al modelo el texto global de búsqueda o las descripciones fusionadas de entidades, que pueden incluir otros contextos.

### Recorrido de una corrección

1. El MVP mantiene la previsualización en memoria durante 15 minutos. No publicar borradores en GRAIL. Mantener un solo proceso web mientras los tokens residan en `PREV`.
2. Al confirmar, `mvp/servicio.py` verifica versión y token dentro de `BEGIN IMMEDIATE`. Ampliar `anotar` para insertar el evento y su trabajo pendiente en la misma transacción. Un lote rechazado no produce memoria.
3. Un escritor por proyecto toma eventos confirmados en orden. Usar clave única por base, obra, ensayo, versión y objeto. Registrar el slug estable y el ID devuelto por GRAIL. Ante una interrupción entre escritura y acuse, comprobar la observación y sus vínculos antes de reintentar. Reconstruir una proyección incompleta desde los eventos en un directorio nuevo.
4. Publicar la última versión completa solo cuando todos sus objetos estén verificados. Si falta una versión, el panel sigue calculando y muestra «Memoria pendiente». Suspender recomendaciones que dependan de antecedentes incompletos.
5. El servidor consulta los datos vigentes, crea un paquete de referencias y verifica de nuevo la versión antes de mostrar una respuesta. Si cambió, descartar la respuesta anterior. La aprobación humana sigue la ruta de decisiones con versión y motivo.
6. Un reinicio abre otro ensayo. Conservar la bitácora previa y excluirla del contexto activo. Diferenciar la hora real de registro del corte simulado de 2030.

## Gemelos y decisiones

| Vista | Pregunta que resuelve | Evidencia que solicita |
| --- | --- | --- |
| Dirección de obra | ¿El refuerzo cambia H05 y la utilidad? | Ruta controlante, atribuciones y alternativas calculadas |
| Administración | ¿Se puede contratar a ese precio? | Oferta, vigencia y costos pendientes |
| Terreno | ¿Se puede ejecutar en el turno? | Cuadrilla, rendimiento y restricciones |
| Bodega | ¿Está disponible el material utilizable? | Saldo, reserva, cuarentena y recepción |

Ejemplo de aceptación con datos sintéticos. Tras confirmar el archivo 04 del MVP, P040 controla el plazo y las tres alternativas de P165 terminan el 16 de septiembre. La memoria conserva la recomendación previa con su versión. El controller debe preguntar por la restricción de P040 y evitar atribuir al refuerzo de P165 una recuperación de plazo.

## Proveedores y operación

Separar la generación de respuestas de los embeddings. Configurar URL base compatible con OpenAI `/v1`, nombre del modelo y referencia al secreto por proveedor en el servidor. Probar las capacidades de cada endpoint antes de habilitar herramientas o salida estructurada. Un cambio de modelo de embeddings requiere un índice compatible o una reconstrucción.

El modelo propone una acción y referencias a hechos autorizados. El servidor resuelve las cifras y fechas desde el motor, comprueba su significado, vigencia y escenario, y renderiza la explicación. Prohibir escrituras directas desde el modelo. Si el proveedor falla, mantener la vista local con cálculos y reglas del MVP. El envío de documentos a un proveedor requiere una política de datos definida.

Para el VPS Ubuntu, incorporar identidad, permisos efectivos, HTTPS y copias restaurables antes de exponer la API. Conservar la base inicial, eventos, documentos, versiones del motor y configuración de índices. Ensayar la restauración local y la reconstrucción de GRAIL. WhatsApp queda fuera del recorrido inicial.

## Evidencia de la revisión técnica

Revisión de [GRAIL v0.1.7](https://github.com/CAMARA-CHILENA-INTELIGENCIA-ARTIFICIAL/GRAIL/tree/283943f6b73801bf85a7dfd6eb88f8da5446a3ef) con Python 3.12. El paquete se distribuye como `graphgrail` y se importa como `grail`.

- `grail/memory/project.py` ofrece `MemoryProject.add_observation` con entidades y relaciones explícitas. Persiste Markdown y tablas Parquet. El modo estructural `recall` funciona sin embeddings ni modelo y omite el texto libre de la consulta.
- `grail/query/recall_filter.py` acepta cualquier intersección de etiquetas y admite descendientes y patrones en categorías. Estos filtros sirven para localizar candidatos. La aplicación debe verificar sus permisos y alcance exacto.
- `grail/config.py` distingue endpoints, LLM y embeddings. La prueba no utiliza servicios de generación, búsqueda semántica ni indexación documental.

### Reproducir la prueba

Desde la raíz de OdinIA, con un clon de GRAIL en la revisión indicada y su archivo de bloqueo, ejecutar en un entorno dedicado con uv.

```bash
export GRAIL_SRC=/ruta/al/clon/GRAIL
UV_PROJECT_ENVIRONMENT="$PWD/.venv/grail" uv sync --project "$GRAIL_SRC" --frozen --no-dev --python 3.12
.venv/grail/bin/python pruebas/grail_aislamiento.py
```

La prueba crea siete observaciones ficticias en un proyecto temporal y vuelve a abrirlo. Las etiquetas devuelven siete candidatos. La categoría base incluye dos, porque hay un descendiente histórico. La igualdad exacta devuelve una observación por caso y ninguna para la versión ausente. Esto verifica el filtrado de observaciones en el ejemplo. Quedan por probar permisos reales, contenido de las relaciones, fallos de escritura y concurrencia.

### Orden propuesto de implementación

1. **Eventos y proyección.** Añadir identidad de ensayo y cola transaccional. Verificar reinicio, duplicados, caída entre escritura y acuse y rechazo íntegro del archivo 99.
2. **Lectura por rol.** Resolver evidencia y vigencia. Probar P040, P123, dos obras con la misma partida, divergencia de versión y exclusión de costos para bodega.
3. **Explicación y despliegue.** Evaluar dos proveedores con el mismo contrato. Rechazar cifras sin fuente y respuestas obsoletas. Repetir el ensayo sin conexión antes de habilitar el VPS.

## Índice de confiabilidad mediante aprendizaje supervisado

**OdinIA entrenará un modelo supervisado con promesas y resultados verificados.** El primer objetivo es la aceptación del alcance prometido dentro del plazo. El índice será 100 veces la probabilidad estimada de cumplimiento. Una promesa vencida sin seguimiento verificable queda sin etiqueta. El cumplimiento presupuestario y el atraso en días se evaluarán por separado.

1. Congelar la promesa antes de mostrar el pronóstico, con obra, ensayo, alcance, versión, fecha de emisión, plazo, recursos y fuentes. Conservar revisiones como eventos nuevos de la misma familia.
2. El motor aporta capacidad frente al ritmo exigido. GRAIL recupera restricciones, compromisos y evidencia vigentes a la emisión. Guardar la fotografía de entradas en el registro transaccional. Evitar que información posterior entre al entrenamiento como antecedente.
3. Vincular el acta de aceptación al alcance original. Registrar cambios de alcance, cancelaciones, intervenciones y observaciones incompletas. Separar los casos no comparables. La predicción refleja las prácticas de intervención observadas y no estima por sí sola el efecto de reforzar una cuadrilla.
4. Entrenar fuera del servidor web, calibrar con otras obras y evaluar en obras posteriores reservadas. Versionar modelo, datos, variables, horizonte y métricas. El modelo devuelve índice, versión y vigencia. El LLM explica el resultado. Las reglas de disponibilidad y autorización mantienen su efecto incluso con un índice alto.
5. Emplear datos sintéticos para el desarrollo. Antes de publicar probabilidades reales, contrastar con tasas históricas, reglas de capacidad y pronóstico humano en datos reales independientes. Revisar calibración, cobertura y errores por horizonte y tipo de obra. Si faltan antecedentes o validación, mostrar «Índice no disponible» junto a las condiciones verificables.
