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

## Obras, cartera e investigación

El botón **Consultar al Controller** de Análisis y Controller abre Chat IA.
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

## Límites pendientes

Los módulos históricos de clasificación y comparación permanecen en la API
interna de compatibilidad y sus pruebas. El servidor autenticado bloquea
las preguntas por esa ruta. Falta retirar el código antiguo y sus dependencias
sin perder las comprobaciones de negocio. Una cita válida acredita el origen
de una cifra, pero no garantiza que la interpretación del modelo sea correcta.
