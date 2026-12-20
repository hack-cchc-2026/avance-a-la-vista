# Chat de la demo con herramientas nativas

En la aplicación de la raíz, **Hoy** y **Odin Agent** comparten el agente.
El envío requiere sesión, acceso a la demo, hilo y versión. Al enviar una pregunta, la interfaz confirma la llamada al modelo configurado por el administrador. No hay una casilla adicional para el chat. El texto de las actas requiere permiso separado.
El permiso para compartir texto se restablece al cambiar de cierre o perder el proveedor.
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

## Obras, cartera e investigación

Desde Análisis, abre **Odin Agent** en la navegación. Desde Controller, pulsa **Preguntar a Odin Agent**.
La API autenticada reserva `/api/controller` para informes de investigación.
El cliente histórico y la terminal envían un identificador de hilo a la misma
ruta de eventos. Los turnos antiguos solo se muestran como historial.

En una obra propia, el agente dispone de los gemelos, GRAIL, las alertas
de la partida, el índice y la simulación de programa. El servidor recupera
hasta cuatro turnos del mismo usuario, obra, partida, revisión, cursor y perfil.
Se exponen la herramienta y su resultado junto a cada referencia.

La cartera se filtra sin IA. Para preguntas libres, el agente consulta fichas
de hasta 16 obras con nombres temporales. La primera cita indica la prioridad.
Los informes de corte conservan el análisis anterior ante errores. La vigilancia
requiere renovar el consentimiento en **Seguimiento autónomo** porque ahora
admite hasta cinco llamadas en un ciclo diario por obra. La revocación
interrumpe el ciclo y las comprobaciones de indicadores siguen disponibles.

## Reproducción con datos sintéticos

1. En una base de prueba crea dos obras con una partida A, de tres días,
   que precede a C de tres días. Inicia el 10 de enero de 2030.
2. Registra dos actas del mismo día con «A. Terreno confirma 8 personas.»
   y «A. Terreno confirma 12 personas.».
3. Pregunta «En las actas de A, ¿cuánta gente fue y qué no cuadra?» y
   luego «¿Y si esa partida toma 7 días, en qué fecha entregamos? Simula el cambio.».
   Inspecciona las fuentes y comprueba que la obra original no cambió.
4. Cambia de obra y verifica que el historial no se comparte. Interrumpe
   el proveedor y comprueba que el fallo no registra una respuesta.
5. Para repetir las pruebas sin proveedor ejecuta `python -m unittest -q`
   en mvp y `npm test` en frontend.

En la ejecución con gpt-6.3-astra a través de CLIProxyAPI se consultaron
`memoria_partida` y `buscar_grail` para el primer turno. El modelo identificó
la discrepancia. En el segundo usó `simular_programa`, `buscar_grail` y `cierre`.
La entrega pasó del 15 al 19 de enero solo en la simulación. En la prueba de
cartera consultó las tres obras y priorizó el desvío de 500 CLP. En P165 leyó
ritmo, dotación y ruta y priorizó la simulación de dotación.

## Retiro de los flujos anteriores

Las preguntas de la demo pasan por el mismo agente desde web y terminal.
Se retiraron la clasificación de temas por expresiones regulares, los planes
en JSON libre y el generador de respuestas de sustitución. La ruta interna
del Controller solo admite informes. El navegador exige resultados nativos
en los turnos nuevos y conserva la lectura de historiales anteriores.

Al iniciar el turno, el modelo llama a `delimitar_escenarios` con las
dotaciones solicitadas. El servidor controla que las alternativas tengan
simulación y cita o que el agente pida una aclaración. Sin cotización,
el motor proyecta plazo y extensión sin inventar costo ni utilidad.
La verificación de cifras cubre también el signo en importes como −$5.400.000.
[AG12](AG12.md) vincula las cifras y estados reconocidos a hechos individuales
y muestra sus campos de origen al abrir la cita.

## Prueba de continuidad con proveedor real

En **Odin Agent**, con la demo sintética en su versión inicial, enviar cada
consulta y conservar el mismo hilo. Ensayo con gpt-6.3-astra vía CLIProxyAPI.

1. «¿Qué escenario me deja más margen entre ocho y doce trabajadores en P165
   con un alza del 15 % de materiales en toda la obra? Contrasta plazo,
   suministro y utilidad.»
2. «y si aumento solo a 10»

| Personas | Entrega proyectada | Atraso en días | Utilidad en CLP |
| --- | --- | --- | --- |
| 8 | 2030-09-04 | 4 | 12.778.961 |
| 12 | 2030-08-31 | 0 | 13.578.961 |
| 10 | 2030-09-02 | 2 | Sin cotización del refuerzo |

En ambas respuestas el agente mantuvo el sobrecosto de materiales de
31.147.465 CLP. Para diez personas identificó 900.000 CLP de extensión
evitada frente a ocho. Ese ahorro no determina la utilidad final.
Revisar las fuentes S05 y B03 y la cronología. El orden de herramientas
y la redacción pueden variar entre ejecuciones.

Para repetir sin red, ejecutar `python pruebas/ci.py mvp` desde la raíz y
`npm test` desde frontend. Las pruebas simulan al proveedor y cubren
rechazo de respuestas sin evidencia, revocación, cambios de versión,
aislamiento entre usuarios y obras, citas y vencimiento de adjuntos.
