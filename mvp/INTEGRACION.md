# Integración v0.2 para Francisco y Fernando

## Acuerdo de entrega

Esta entrega incluye un frontend funcional de respaldo y una API de integración independiente. Las rutas `/api/` son nuevas. Eviten mezclar respuestas 0.1 de P165 con el estado 0.2. Usar una instancia y un solo proceso por demo. Cada confirmación produce una versión nueva del ensayo compartido.

## Servir con FastAPI

Con Python 3.10 o superior, en un entorno virtual del proyecto, ejecutar en la carpeta del paquete

```bash
python3 -m pip install -r requisitos-opcionales.txt
python3 -m uvicorn app:app --host 127.0.0.1 --port 8765
```

La interfaz se sirve en `/`. Ambos servidores usan el mismo enrutador de sesión y API. Este documento describe las rutas dinámicas que el adaptador no enumera en OpenAPI. La aplicación de control funciona localmente. El origen de desarrollo autorizado para Vite es `http://localhost:5173` o `http://127.0.0.1:5173`. En modo estándar, el servidor de `iniciar.py` trabaja en el mismo origen y admite un proxy de desarrollo que cambie el origen y Host a los del backend. Para Vite es más simple la opción FastAPI.

## Sesión y cartera

Usa JSON en las solicitudes POST e incluye las cookies de sesión. Si el frontend de desarrollo utiliza otro puerto, configura `credentials: "include"` y conserva el mismo nombre de host.

- `GET /api/gestion` devuelve `inicial` cuando no hay sesión. Para el alta inicial envía nombre, usuario y clave a `POST /api/gestion/registro`. Después usa `POST /api/gestion/entrar` con usuario y clave. Cierra sesión con `POST /api/gestion/salir` y un objeto vacío.
- Con sesión, la cartera incluye `yo`, `obras`, `demo` y, para administradores, `usuarios`. Las cuentas se mantienen en `POST /api/gestion/usuario`. El identificador 0 corresponde a la demo activada.
- `POST /api/gestion/calcular` recibe el objeto `obra`. `POST /api/gestion/obra` recibe además la acción guardar, archivar o restaurar. Al editar se requieren el id y la revisión vigentes. Las versiones obsoletas reciben 409.
- `POST /api/gestion/demo` con un objeto vacío habilita la demo para la instalación por solicitud de un administrador. La aplicación de cierre se abre en `/demo`. Las siguientes rutas corresponden a ese entorno y requieren sesión y acceso. Se devuelve 401 sin sesión y 403 si falta el permiso.

## Un adaptador para la pantalla completa

1. Leer `GET /api/estado`. Conservar el objeto completo. `calculo.partidas` tiene todas las fichas, `calculo.curva` las series y `calculo.escenarios` las tres opciones. `calculo.id` es la opción activa y `calculo.optima` la de menor costo disponible. `estado` contiene dotación, decisión, reloj y verificaciones. `version` identifica el último cambio. Las unidades son CLP enteros, los márgenes son porcentajes y las fechas son ISO. `null` en una serie es un punto sin observación.
2. Para editar, descargar `GET /api/plantilla?partida=P019&formato=xlsx` o cambiar P019 por `todas` y el formato por `csv`. Los ejemplos se sirven en `/ejemplos/` seguido del nombre del archivo.
3. Llamar `POST /api/previsualizar` con la versión y uno a cinco archivos, cada uno con `nombre` y `base64` puro sin prefijo de MIME. Recibir `leidas`, `filas` con cambios por campo, `avisos`, `errores`, `impacto` y, si hay cambios válidos, `token`. Un lote inválido puede devolver HTTP 200 con errores por fila. Habilitar Confirmar únicamente si hay token y ningún error. No persistir la vista previa en la interfaz como si fuera el cierre.
4. `POST /api/aplicar` recibe `version` y `token`. El token dura 15 minutos en memoria de un proceso y se invalida con cualquier escritura. Reemplazar todo el estado visible con la respuesta. Evitar envíos simultáneos. En `historial` están disponibles los últimos 30 eventos.
5. Usar `POST /api/accion` para cada operación de la tabla. La respuesta es el panel completo. `GET /api/tension` evalúa 8,5 h/m² sin mutar el ensayo y devuelve su versión. Las cifras de negocio las calcula Python.

## Ejemplo mínimo para Vite

```js
const base = 'http://127.0.0.1:8765/api/'
async function llamar(ruta, datos) {
  const r = await fetch(base + ruta, datos ? {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(datos)
  } : {})
  if (!r.ok) throw new Error(r.status + ' ' + await r.text())
  return r.json()
}
function codificar(file) {
  return new Promise((resolve,reject) => {
    const rd = new FileReader()
    rd.onload = () => resolve({
      nombre: file.name,
      base64: String(rd.result).split(',')[1]
    })
    rd.onerror = reject
    rd.readAsDataURL(file)
  })
}
let panel = await llamar('estado')
async function validar(fileList) {
  const archivos = await Promise.all(Array.from(fileList, codificar))
  return llamar('previsualizar', {version: panel.version, archivos})
}
async function confirmar(preview) {
  if (!preview.token || preview.errores.length) return
  panel = await llamar('aplicar', {version: preview.version, token: preview.token})
  return panel
}
async function operar(accion, extra = {}) {
  panel = await llamar('accion', {version: panel.version, accion, ...extra})
  return panel
}
```

## Acciones

| accion | Campos adicionales |
| --- | --- |
| dotacion | `{"personas":12}`. Valores 6, 8 o 12. |
| validar | `{"clave":"personal","valor":true}`. Las claves son personal, material, fabrica, facultad. |
| aprobar | `{"rol":"jefatura","motivo":"Confirmamos oferta y dotación"}`. Debe haber cuatro condiciones, P165 abierta, oferta vigente y opción de menor costo disponible. |
| rechazar | Rol jefatura y motivo de 5 a 300 caracteres. No asigna tarea. |
| vencer | Sin campos extra. El reinicio restaura la oferta. |
| sin_acta | Solo después de aprobar. |
| reiniciar | `{"confirmar":"NUEVO_ENSAYO"}`. Solicitar confirmación al operador. |

Para un 403 revisar el rol simulado. Para un 409 volver a leer el panel y pedir una nueva acción explícita. Nunca reenviar automáticamente. Los 422 indican datos inválidos. Enviar JSON de tamaño acotado. Si el archivo es grande, comprobar el tamaño antes de convertirlo. El lote de prueba no debe superar 4 MB.

## Prueba de integración

Francisco abre un ensayo temporal, Patricio propone una cifra oculta de P019 y Fernando valida el valor en la API. La pantalla debe mostrar exactamente el mismo resultado antes y después de confirmar. Recargar y verificar la versión aplicada. Intentar confirmar de nuevo la vista anterior debe devolver 409. Tras el reinicio, comprobar $43.926.426 y 4 de septiembre. Si falla la conexión desde la rama de Francisco, usar la interfaz incluida con el mismo motor. No depender del resto del equipo para ejecutar la demostración.

## Promesas de obra

`GET /api/estado` incluye `promesas` del ensayo vigente. Enviar `POST /api/accion` con versión actual. Las dos acciones incrementan la versión, invalidan las vistas previas pendientes y conservan los cálculos del cierre. Un conflicto de versión devuelve 409 y los errores de validación devuelven 422.

```json
{"version":1,"accion":"prometer","partida":"P165","necesidad":"2030-04-16","meta":"2030-04-28","rol":"Administración","responsable":"ADM-01","evidencia":"EVI-01","equipo_plan":8,"equipo_confirmado":8,"presupuesto_clp":6589397,"rendimiento_previo":0.1202,"pedido_confirmado":true,"bloqueo":false}
```

Usar el identificador de la promesa devuelta y la versión vigente para cerrar.

```json
{"version":2,"accion":"verificar_promesa","id":"ID_DEVUELTO","aceptacion":"2030-04-30","acta":"ACTA-01","verificador":"CONTROL-01"}
```

`GET /api/promesas/ejemplos` devuelve ejemplos simulados de compromisos en m² verificados en este ensayo. Cada registro incluye `promesa_id`, `entradas` y `resultado` con aceptación y etiqueta binaria de plazo. La predicción se realiza únicamente con la fotografía al emitir.

## Controller de solo lectura

`GET /api/proveedores` devuelve los perfiles configurados sin credenciales.
`POST /api/controller` se reserva para informes con `modo: "investigar"`.
Las preguntas libres usan el chat autenticado. Si cambia la versión durante
una operación, actualiza el cierre antes de volver a consultar.

## Gemelos de obra

`GET /api/gemelos?partida=P165&rol=bodega` devuelve la versión, ensayo, partida, estado de memoria y fichas filtradas en el servidor. Sin rol devuelve las cuatro vistas. La partida predeterminada es P165. Las parejas válidas de rol y condición son `direccion/facultad`, `administracion/fabrica`, `terreno/personal` y `bodega/material`.

Para registrar una respuesta simulada utiliza `POST /api/accion` con la versión vigente:

```json
{"version":1,"accion":"responder_gemelo","gemelo":"bodega","partida":"P165","clave":"material","respuesta":"no","referencia":"Vale de reposición pendiente"}
```

Se admiten `si`, `no` y `desconocido`. Cada respuesta incrementa la versión y se encola para GRAIL. Un cruce de funciones devuelve 403, una versión obsoleta o un refuerzo cerrado devuelve 409 y una respuesta inválida devuelve 422. El rol declarado representa una simulación, sin control de identidad.

## Investigación proactiva

Lee `investigacion` en el panel completo. Presenta `fase`, `alertas`, `recomendacion` y `tareas`. Usa la `partida` del caso y el `rol` y la `clave` de cada tarea. Envía una respuesta por vez a `POST /api/accion` con la versión vigente y reconstruye la vista desde la respuesta. Las versiones de estos ejemplos son ilustrativas.

```json
{"version":1,"accion":"investigar","gemelo":"terreno","partida":"P165","clave":"capacidad","respuesta":"si","referencia":"Cuadrilla 02 disponible"}
```

Para `capacidad` y `ruta`, admite `si`, `no` o `desconocido`. Explicita en la interfaz que confirmar capacidad también cambia la simulación a la dotación propuesta. Para los cuatro respaldos ordinarios utiliza `responder_gemelo`. Tras aprobar, la tarea `acta` recibe el avance acumulado en m² enteros entre el cierre y el total de P165.

```json
{"version":6,"accion":"investigar","gemelo":"administracion","partida":"P165","clave":"acta","avance":268,"referencia":"ACTA-18"}
```

Si recibes HTTP 409, vuelve a leer el panel antes de responder. Una tarea de investigación inexistente o de otra partida o rol devuelve HTTP 422. Los roles se simulan y carecen de autenticación.

## Ciclo autónomo

Para obtener los indicadores del motor, envía la versión y el modo
`investigar` a `POST /api/controller`. Para investigar con el modelo activo
se requiere consentimiento para ese ciclo.

```json
{"version":1,"modo":"investigar","proveedor":"deepseek","consentimiento":true}
```

La respuesta incluye simulación, gemelos, contrastes y tareas. En el informe
asistido, `analisis.evidencias` vincula cada referencia con el escenario
consultado. Si el proveedor falla no se emite una conclusión asistida.

## Chat

La web y la terminal usan `POST /api/chat/eventos` con sesión válida.
Genera un UUID por conversación. El servidor reconstruye el historial
permitido y descarta las preguntas previas recibidas del cliente.

```json
{"version":1,"modo":"chat","pregunta":"¿Y si solo tengo 6?","hilo":"339518ec-b456-4264-a917-53f77426729a","consentimiento":true}
```

## Eventos del chat

Cada línea UTF-8 contiene un objeto. Los fragmentos de red pueden cortar una línea o agrupar varias. Los eventos incluyen `tipo` y el tiempo transcurrido `ms` desde el inicio del agente, excepto los errores.

- `cierre` identifica versión y ensayo.
- `consulta` y `proveedor` delimitan cada solicitud al proveedor. El segundo informa los tokens si están disponibles.
- `cobertura` identifica las dotaciones solicitadas antes de verificar las simulaciones.
- `plan` enumera las herramientas seleccionadas. Cada `herramienta` incluye código, partida y datos.
- `verificacion` inicia el control y `correccion` informa un reintento.
- `resultado` incluye `nativo: true`, el texto y los pasos de ejecución. Las respuestas sin evidencia solo se admiten como aclaración. El navegador registra el fin en la cronología y guarda el resultado por separado.
- `error` cierra el flujo con `codigo` y `error`. Tras abrir la transmisión HTTP 200, comprueba el evento terminal. Ante código 409 actualiza el cierre. Una desconexión sin resultado implica una consulta incompleta.

## Adjuntos del chat

1. Para una planilla usa `POST /api/previsualizar` y conserva el token solo en memoria. Si hay errores o ninguna diferencia no hay token. Para un acta usa `POST /api/chat/documentos` con `version` y `archivo` que contiene `nombre` y `base64` sin prefijo. Se devuelven `tipo`, `fragmentos`, `version` y `token`. Muestra los fragmentos antes de solicitar el envío externo.
2. Incluye el token en el campo `documento` de `POST /api/chat/eventos`. Para actas también se exige `compartir_texto: true` por consulta. El evento `documento` identifica la clase y la cantidad de referencias. La respuesta incluye `citas` con identificador, origen y texto resueltos localmente. El identificador F se refiere al fragmento de la vista previa. En lotes las planillas se numeran por orden de aparición de archivos con cambios.
3. Aplica una propuesta de planilla únicamente tras confirmación explícita mediante `POST /api/aplicar` con la versión original y el token. Los tokens de texto no admiten esta operación. Ante 409 actualiza el cierre y solicita un adjunto nuevo. No almacenes ni exportes tokens.

## Archivo del ensayo

- `POST /api/chat/documentos` acepta también `corte` ISO, por defecto la fecha de la obra. La respuesta incluye `propuesta.hechos` y `propuesta.contrastes`. Si cambia el corte vuelve a preparar el documento.
- Tras confirmación humana, envía a `POST /api/accion` los campos `accion="archivar"`, `version`, `token` y `corte`. Solo se admite el token de un acta vigente del mismo corte. Se rechazan textos duplicados en la misma fecha y ensayo. Usa el panel devuelto para refrescar la versión.
- `GET /api/archivo` devuelve `version`, `ensayo`, `campos` y `documentos` con texto local, hechos, contrastes y estado de verificación. No reenvíes esta respuesta al proveedor. En un contraste, `anterior` y `ref_anterior` identifican la fuente precedente y `ref` la del documento actual.
- El chat puede emitir el evento `contraste` al cotejar un adjunto con la memoria verificada. La salida final puede contener `discrepancias`. Las referencias usan versión y fragmento, por ejemplo `v2 F1`. Los eventos de archivo invalidan las vistas previas como cualquier escritura del ensayo.

## Extracción semántica opcional

- Envía `POST /api/chat/extraer` con `version`, `token` de acta y `compartir_texto: true` tras obtener autorización para la operación. Flash recibe el corte y los fragmentos. Puede recibir una segunda solicitud de priorización con datos estructurados de las diferencias y los gemelos.
- La respuesta contiene un nuevo `token` de vista previa, `version`, `llamadas`, `descartados` y `propuesta`. Muestra las citas originales por `ref`. Si falla la extracción, conserva la vista local. Ante 409 vuelve a adjuntar. La consulta no escribe en el cierre.
- Al archivar usa el nuevo token y agrega `seleccion` con índices desde cero sobre la lista filtrada de hechos con `metodo="deepseek-flash"`. Omite el campo para descartar todas las sugerencias. El servidor valida los índices y reconstruye los hechos desde la vista temporal.
- Cuando hay contrastes, `investigaciones` agrupa la evidencia de gemelos por partida y campo. La prioridad es opcional. Al guardar se recalculan los contrastes e informes con los hechos seleccionados. Los documentos anteriores siguen siendo legibles sin este campo.

## Agentes de la cartera

Usa `POST /api/gestion/agentes` con la sesión de la cartera. La vista inicial requiere `{"accion":"ver","id":1,"revision":1,"partida":"P001"}`. Sustituye el id, la revisión y el código por los de la obra elegida. La respuesta reúne los gemelos, alertas, registros, promesa abierta, historial de chat del usuario, proveedores y un `cursor`. La cantidad de pendientes corresponde a los eventos de programa y de esa partida.

Para las demás operaciones conserva los campos de contexto y añade el último `cursor` recibido. Cada operación devuelve la vista actualizada. Ante 409 actualiza la cartera y vuelve a consultar el frente antes de confirmar otra acción.

| Acción | Datos adicionales |
|---|---|
| `extraer` | `corte` ISO, `archivo` con nombre y base64 y `consentimiento: true`. Devuelve propuestas con cita y token temporal |
| `acta` | Mismo corte y archivo. Opcionalmente `token` y `seleccion` con índices únicos desde cero |
| `seguimiento` | Administrador. `flash` booleano. Para activar, `consentimiento: true` y `ciclo_agente: true` para hasta cinco llamadas diarias |
| `cerrar` | Identificador de `caso` abierto y `evidencia` de revisión |
| `promesa` | `meta` ISO, `responsable` y `evidencia` |
| `resultado` | id de `promesa`, `fecha` ISO, `estado` cumplida o incumplida y `evidencia` |
| `chat` | `pregunta`, `proveedor` configurado y `consentimiento: true` por consulta a un modelo |

La cuenta, los permisos y el proyecto de memoria se resuelven en el servidor. El id 0 pertenece al entorno de demostración y usa sus propias rutas.

Las propuestas caducan a los 15 minutos. El servidor comprueba usuario, revisiones, obra, partida, cursor, fecha, nombre y fragmentos antes de aceptar la selección. La vista incluye `indice` con la tasa histórica, validación y pronóstico de emisión cuando corresponde, y `seguimiento` con configuración y casos. Las investigaciones en segundo plano tienen su propio historial y no avanzan el cursor de los datos de entrada.

### Controller ejecutivo

`POST /api/gestion/ejecutivo` admite `{}` para la consulta general o `{"foco":"administracion"}` para el filtro de costos. Las preguntas requieren `{"pregunta":"¿Qué obras tienen sobrecostos?","flash":true,"consentimiento":true}`. Solo editores y administradores pueden habilitar `"flash":true` junto con `"consentimiento":true`. El servidor calcula el alcance desde la sesión. Devuelve el foco, la prioridad por id de obra, el número de obras con pendientes, las llamadas y una ficha por obra con su hallazgo principal, partida, fuentes y siguiente acción. Si la cartera cambia durante la consulta externa responde 409 y se debe repetir la consulta.

La respuesta incluye `historial` privado y `diarios` por fecha. Con un filtro o pregunta explícitos se registra un turno. Para retomar la obra priorizada envía `{"pregunta":"¿Y sus plazos?","continuar":12,"flash":true,"consentimiento":true}`, donde 12 es el id de un turno visible de la cuenta. Un turno ajeno, caducado o sin obra identificada devuelve 409. El cuerpo exclusivo `{"borrar":true}` elimina el historial de la sesión actual para esa cuenta en todos sus dispositivos. Los cortes de obra se mantienen.

### Evolución por fecha declarada

En `POST /api/gestion/obra`, la acción `guardar` admite `corte` opcional en formato AAAA-MM-DD junto a `obra`. Solo las obras con partidas ajenas a los ensayos permiten registrar fechas manualmente. La revisión y su fecha se confirman juntas. Los ensayos reciben fechas del CSV.

`POST /api/gestion/evolucion` recibe `id` y `revision` vigente. Devuelve `cortes` ordenados por fecha, con indicadores, referencias de memoria por revisión y `cambio` desde el segundo corte. Las diferencias de margen y avance se expresan en puntos porcentuales y la entrega en días corridos. Los datos no calculables se devuelven como `null`. Se exige sesión, obra activa y permiso de consulta. Una revisión desactualizada devuelve 409.

### Diagnóstico entre cortes

Cada elemento de `cortes` de `/api/gestion/evolucion` y de la consulta semanal incluye `analisis`. La tarjeta de `/api/gestion/ejecutivo` incluye el último análisis en `tendencia`, o `null` si aún no hay cortes. La consulta ejecutiva aplica los permisos y el alcance de la sesión.

El análisis contiene `id`, `fecha`, `revision`, `alertas` y `faltantes`. Cuando hay un corte anterior también indica `desde` y `revision_anterior`. Cada alerta conserva tipo, estado, motivo, valores anterior y actual, inicio, base y número de cambios consecutivos. El margen se expresa en porcentaje, el atraso en días, la meta en fecha ISO y la ruta como lista de códigos. La clave única de SQLite es el par de obra y revisión final. Los casos del seguimiento por partida mantienen su propia identidad.

### Investigación entre cortes (A3)

Con sesión activa, enviar a `POST /api/gestion/investigar` la obra, su revisión vigente y el identificador del análisis que devuelve `/api/gestion/evolucion`. Ejemplo para una alerta existente

```json
{"id":1,"revision":5,"analisis":4,"tipo":"margen","accion":"ver"}
```

- `tipo` admite margen, plazo, ruta y contrato. El análisis debe pertenecer a la obra y contener esa alerta.
- `ver` recupera la última investigación. `local` vuelve a consultar GRAIL. `flash` requiere permiso de edición y `"consentimiento":true` en esa solicitud.
- La respuesta incluye plan, pasos por corte, citas, hechos, hipótesis, incertidumbres, modo y llamadas. Una cita con `grail: null` carece de confirmación externa al registro local. Una revisión desactualizada devuelve 409.
- Para reproducir la validación desde mvp ejecuta `python -m unittest -v test_causas_corte`. La prueba de lectura real requiere GRAIL. Las pruebas del proveedor usan respuestas simuladas y no requieren claves.

### Intervención ejecutiva (A4)

En `POST /api/gestion/ejecutivo`, cada obra incluye `impacto` entre cortes o null si falta historia. La comparación usa las revisiones de `tendencia`. El caso vigente expone los límites en `principal.alternativa`.

`POST /api/gestion/simular` consulta sin persistir. Usar los identificadores de la tarjeta vigente, incluido `caso` cuando esté disponible. Ejemplo ilustrativo

```json
{"id":1,"revision":3,"partida":"ELE","fuente":11,"caso":5,"reducir":7,"pendiente":8019000}
```

Se requiere sesión y acceso a la obra. Los lectores pueden simular. El saldo se expresa en CLP enteros y la reducción en días completos. Se conserva al menos un día de trabajo pendiente y se excluyen días transcurridos hasta el último corte. La respuesta separa la utilidad proyectada (`proyeccion`) de la diferencia (`utilidad`). Un valor negativo de `dias` adelanta la entrega. `nuevas` identifica partidas que pierden la holgura. Ante un 409 actualizar el informe. Para reproducir las pruebas ejecutar `python -m unittest -v test_intervencion` desde mvp.

### Decisiones de DEMO-01 y reintentos

El panel nativo envía a `POST /api/accion` la `version` y el `propuesta_id` actuales, una clave `id_decision` única por decisión, `accion` (aprobar o rechazar), `motivo` y el rol simulado `jefatura`. Leer la propuesta del servidor después de cada cambio. Para reintentar, conservar exactamente los datos originales, incluida la versión.

El servidor devuelve el panel vigente, `repetida` y el `recibo` original con `tarea_id` solo al aprobar. Un reenvío idéntico recupera el recibo incluso tras reiniciar, sin reabrir el ensayo. Reutilizar la clave con cambios o enviar una propuesta anterior devuelve 409. Los clientes anteriores que omiten ambos identificadores mantienen la comprobación de versión y no reciben el recibo de reintento. Ver [aceptación A5](../pruebas/charter-a5/README.md).
