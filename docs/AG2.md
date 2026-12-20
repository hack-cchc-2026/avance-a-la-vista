# Investigación del Controller desde el chat de la demo

El chat de la demo envía la pregunta y el identificador del hilo a
`/api/chat/eventos`. El servidor identifica al usuario por sesión, comprueba el
acceso a la demo y reconstruye el contexto privado del mismo ensayo y versión.
Ignora las preguntas previas suministradas por el navegador.

El modelo elige entre consultar el cierre, recuperar evidencia estructurada de
GRAIL, consultar a los cuatro gemelos y simular P165. Cada resultado vuelve como
mensaje de herramienta asociado a su llamada. Las referencias [E1], [E2] se
reinician en cada turno. En **Ver ejecución y fuentes** se puede contrastar
la respuesta con los resultados. El agente puede pedir una aclaración.

El ciclo admite cinco rondas y doce acciones. Una solicitud de simulación sin
supuestos auditados consume una acción aunque se rechace antes de ejecutar el motor.
El servidor vuelve a verificar acceso, versión y tiempo al terminar la planificación,
incluso si el modelo solo pide una aclaración. Reserva hasta dos rondas adicionales
para corregir la respuesta sin ejecutar más herramientas. Comprueba el presupuesto de 115
segundos entre operaciones y limita cada solicitud al proveedor a 25 segundos.
Una operación local en curso puede superar el presupuesto. Se rechazan acciones
idénticas en el mismo turno, parámetros fuera del catálogo, cambios de cierre y
citas inexistentes. El verificador contrasta las fechas ISO y la presencia de
cifras en el conjunto de resultados citados. Una cifra presente puede estar mal
interpretada. Revisar su sentido antes de tomar decisiones.

La memoria privada guarda hasta 20 turnos por hilo y 200 por cuenta en un
archivo SQLite separado, con permisos restringidos y sin cifrado propio.
Al eliminar el hilo se borran del servidor sus versiones registradas en este
navegador. Los adjuntos autorizados se consultan mediante leer_adjunto y quedan fuera de esta memoria. La cartera conserva su flujo independiente.

## Comprobación

Desde mvp, ejecutar `python -m unittest -q test_harness`. Para una prueba con
proveedor, habilitar GRAIL y un perfil que admita herramientas. Usar la demo
sintética en el cierre inicial y enviar en el mismo hilo las dos preguntas.

1. ¿Qué partidas eran críticas según GRAIL? Compara 8 y 12 personas en P165 con un alza de materiales de 15 % en toda la obra.
2. ¿Y si en vez de doce consigo diez manteniendo lo demás?

También probar «y si aumento solo a 10». Si se omiten porcentaje o alcance,
la simulación los hereda del último escenario inequívoco del hilo. Si hay
varios, se necesitan ambos parámetros. Pedir «ahora sin alza» debe llevar
el porcentaje a cero.

Comprobar en la traza que se simulan diez personas con el mismo porcentaje.
En este cierre se proyectan dos días de atraso y falta una cotización para
determinar la utilidad. Cambiar el cierre debe impedir reutilizar ese contexto.
Si se interrumpe el proveedor durante el ciclo, el turno debe mostrar un error.

## Cobertura de comparaciones

Cuando se ofrece el simulador de dotación, el proveedor recibe una consulta
adicional con la pregunta y el historial autorizado. Declara qué cantidades se
deben evaluar antes de elegir herramientas. El servidor valida la lista y exige
resultados del simulador, citas y cantidades en la síntesis. Si faltan, pide una
corrección dentro del presupuesto del turno. Una comparación incompleta agotada
se descarta. Una aclaración puede terminar el turno sin presentar conclusiones.

El control depende de la extracción inicial del modelo. Una lista que ya omita
una alternativa puede dejarla fuera de la verificación. La prueba de regresión
usa un proveedor simulado que declara ocho y doce, omite doce en la ejecución y
después omite su cita. También prueba que un fallo persistente no se guarda.
