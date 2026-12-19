# Ejecución observable en el chat de la demo

La respuesta nativa del agente ocupa el primer plano. Cada cita como [E1] abre la
acción de ese turno, la ronda, los parámetros enviados y los resultados recibidos.
La vista permite volver al texto con el botón o con Escape. Los datos anidados se
pueden desplegar para revisar fragmentos sin interpretar HTML del proveedor.

La cronología muestra los eventos reales recibidos. Los tiempos son acumulados
desde el inicio. El encabezado muestra el modelo de la última llamada, el total
de llamadas y la duración del turno. El registro inferior identifica el modelo
por llamada y los tokens si están disponibles. El resumen cuenta acciones y
correcciones, e indica las dotaciones evaluadas cuando las comunica el servidor.

La verificación de cifras y referencias depende del servidor. No certifica la
interpretación ni convierte una simulación en un hecho de obra. Las aclaraciones
se identifican por separado. Una interrupción conserva el estado de error y los
pasos recibidos. Las consultas con adjuntos y los turnos antiguos conservan su
formato compatible.

## Prueba reproducible

Desde frontend con las dependencias instaladas, ejecutar `npm run build` y
`npm run pruebas -- chat espacio51`. El ensayo de navegador usa respuestas
sintéticas segmentadas, sin credenciales ni tráfico a proveedores. Comprueba
el cierre nuevo, el rechazo de versiones divergentes, el historial al recargar,
una corrección, la fuente I07 y su consulta a 360 píxeles de ancho.
