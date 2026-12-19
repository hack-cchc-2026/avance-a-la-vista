# Chat de la demo con herramientas nativas

En la aplicación de la raíz, **Hoy** y **Chat IA** comparten el agente.
El envío requiere sesión, acceso a la demo, hilo, versión y consentimiento.
Al recargar, cambiar de cierre o perder el proveedor se revoca la autorización.
El navegador envía la pregunta actual. El servidor recupera el historial
permitido por usuario, obra, ensayo, versión e hilo.

El endpoint de eventos rechaza peticiones sin hilo o consentimiento.
El endpoint anterior del Controller rechaza el modo chat en la aplicación
autenticada. Una caída del proveedor o un resultado sin verificación termina
el turno con un error. Las respuestas históricas siguen siendo legibles.

Para revisar un acta o una vista previa de planilla, el agente puede solicitar
páginas de diez fragmentos. Debe citar el adjunto y al menos una fuente de
obra. El servidor exige autorización adicional para enviar texto de actas,
verifica el vencimiento y contrasta discrepancias disponibles en la memoria.
El contenido de la consulta con adjunto queda fuera del historial conversacional
del servidor. El navegador conserva la traza y los fragmentos consultados.
Aplicar cambios y aprobar decisiones siguen siendo acciones humanas separadas.

## Pruebas

- En mvp ejecutar `python -m unittest -q test_harness` para comprobar omisiones,
  correcciones de citas, supuestos, evidencia aleatoria, contradicciones, ausencia
  de autorización, cambio de versión, indisponibilidad y aislamiento del hilo.
- En frontend ejecutar `npm test`. Las pruebas usan una base temporal y simulan
  al proveedor. Para repetir con un modelo real habilitar un perfil que admita
  herramientas y usar exclusivamente datos sintéticos.
- Probar la pregunta de dotación indicada en AG2, abrir una fuente y continuar
  desde el otro acceso al chat. Interrumpir el proveedor debe mostrar un error
  y conservar el cierre.

## Alcance pendiente del issue 60

La pantalla del Controller de obras propias, el informe ejecutivo, las
investigaciones proactivas y el cliente histórico de mvp todavía tienen
recorridos independientes. El endpoint nativo de AG6 admite un turno por obra.
Antes de retirar los flujos anteriores hay que conectar esas pantallas y conservar
la trazabilidad, el historial y el aislamiento entre obras.
