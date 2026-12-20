# AG1 · Conversación con herramientas nativas

`gateway.turno(nombre, mensajes, herramientas, registro=registro, timeout=25)` realiza una solicitud por turno al perfil activo de Chat Completions. Envía la lista de mensajes de texto y las funciones del servidor, sin forzar un esquema de respuesta JSON. Una lista vacía de herramientas permite solicitar la síntesis final. La API previa `gateway.solicitar` se mantiene para los flujos pendientes de migración.

El resultado es el mensaje de rol `assistant`. El harness conserva sus llamadas en orden, valida los permisos y parámetros de cada función, y responde con mensajes de rol `tool` y su `tool_call_id`. Cada llamada requiere un ID único en el historial y exactamente una respuesta antes del próximo turno. Se puede volver a consultar una función con otra llamada. El gateway descarta campos adicionales del asistente, como razonamiento interno.

Los límites por turno son 256 mensajes, 128 funciones, 32 llamadas devueltas, 16 KiB de argumentos por llamada, 512 KiB para el cuerpo enviado y 64 KiB para el recibido. El tiempo de espera de la conexión se acota al menor entre el del perfil y el solicitado. El presupuesto del ciclo completo, la ejecución y la autorización de cada herramienta corresponden a AG2.

Ante un protocolo incompleto, una función no ofrecida, una respuesta truncada o un error de transporte, el método lanza `NoDisponible`. El registro opcional guarda solo identificador, modelo, total de tokens y, ante fallos, la fase. Un fallo de configuración o solicitud puede ocurrir antes de contactar con el proveedor.

## Pruebas sin red

Desde `mvp/` ejecutar `python -m unittest -q test_gateway_ag1 test_chat test_comparacion test_controller test_perfil_ia`. El simulador de transporte cubre mensajes previos, varias llamadas, respuesta de la herramienta, síntesis libre, fallos y privacidad del registro.

## Validación del cierre de un turno

El gateway acepta una sola opción y rechaza claves JSON repetidas. Cuando el proveedor informa `finish_reason`, debe ser `tool_calls` para llamadas y `stop` para texto final. Un valor nulo indica un turno incompleto. Se mantiene la compatibilidad con proveedores que omiten el campo y entregan un mensaje completo. El registro descarta recuentos de tokens fuera del intervalo de 0 a 2³¹ − 1.
