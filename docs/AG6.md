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
