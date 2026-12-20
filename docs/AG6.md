# Herramientas del Controller por obra

En la demo, `simular_dotacion` recalcula la ruta CPM y las partidas críticas
con la dotación propuesta. La oferta, su disponibilidad y el ahorro por
extensión son datos independientes. Para diez personas falta una cotización
y el beneficio neto y la utilidad se devuelven como nulos. El índice de plazo
I07 corresponde a la promesa abierta al emitirla y se etiqueta como sintético.

Para una obra propia se puede consultar `POST /api/gestion/chat/eventos`
con sesión de editor asignado o administrador y JSON como el siguiente.

```json
{"id":1,"revision":1,"pregunta":"¿Qué cambia si la partida B dura cuatro días?","consentimiento":true}
```

La respuesta NDJSON incluye eventos de AG2. El servidor comprueba sesión,
permisos, revisión y último evento antes de emitir resultados. Se puede pedir
el cierre sin elegir partida. En programas con partidas se ofrecen los cuatro
gemelos, consulta de pronósticos y simulación con duración total y costo
pendiente opcional. El agente obtiene los códigos desde el cierre y puede
consultar antecedentes en GRAIL. Las simulaciones no cambian el programa.

El índice recupera el modelo, su versión y métricas disponibles al emitir
la promesa para plazo, productividad y costo. El abastecimiento solo tiene
hitos. Sin estimación disponible se devuelve un índice nulo. La marca de
origen sintético de la cartera sigue la clasificación de ensayos del sistema.
Una obra cargada manualmente no acredita validación de campo.

Este endpoint es de un turno, sin historia conversacional ni conexión a la
pantalla anterior de cartera. Para reproducir las pruebas desde mvp ejecutar
`python -m unittest -q test_ag6 test_harness test_agentes_obra`.

## Errores del Controller y progreso de la consulta

El formulario de obra usa `POST /api/gestion/agentes`. Si una pasarela devuelve
HTML, el panel conserva la pregunta y muestra un aviso. Antes de repetir la
operación conviene comprobar si ya quedó registrada. No hay reintento automático.
Una excepción inesperada durante la operación devuelve HTTP 500 con un error
JSON. En el registro de gestión quedan la clase de excepción y las ubicaciones
de código, sin el mensaje original, el cuerpo de la consulta ni las credenciales.

Para investigar un 502, cotejar los registros del proxy y del servicio en la
misma zona horaria. Buscar la traza de gestión, reinicios y conexiones cerradas
antes de las cabeceras. Un 502 aislado no permite atribuir la causa.

### Evaluación de eventos en vivo

Enviar la pregunta también a `/api/gestion/chat/eventos` duplicaría la consulta
al proveedor y perdería el contexto del hilo en esa segunda petición.
Para mostrar progreso, el propio flujo de `agentes_obra.consultar` podría
publicar eventos de fase de `harness.investigar` en una única petición NDJSON
opcional. Debe conservar el historial, el permiso por turno y la validación del
cursor antes de guardar. El evento final se enviaría solo tras confirmar el
registro. Una vez enviadas las cabeceras, los fallos tendrían que comunicarse
como eventos del flujo. El formulario actual conserva la respuesta JSON única.

Para reproducir los casos de error en una copia local, ejecutar desde la raíz
`(cd mvp && python -m unittest test_gestion)` y
`(cd frontend && npm run build && npm run pruebas -- agentes18)`.
