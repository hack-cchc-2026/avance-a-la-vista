# OdinIA · MVP 0.2

La cartera local administra obras y usuarios. DEMO-01 es un entorno sintético separado que permite probar el cierre, los gemelos y el Controller con fecha de corte 15 de abril de 2030.
[Simular cuatro semanas con tres escenarios y CSV de prueba](../pruebas/cortes-semanales/README.md)


## Abrir en el notebook del equipo

1. Usa Python 3.10 o posterior con SQLite y un navegador moderno. En `mvp/` ejecuta `python3 iniciar.py` en Linux o macOS. En Windows usa `py -3 iniciar.py` o abre `iniciar.bat`.
2. Abre http://127.0.0.1:8765/ si el navegador no se abre. Mantén la terminal abierta. Si el puerto está ocupado usa `python3 iniciar.py --puerto 8766`.
3. Crea la primera cuenta administradora con una contraseña de 12 a 128 caracteres. No hay una contraseña predeterminada. Mantén el acceso limitado a tu equipo, especialmente durante el primer inicio.
4. En **Mis obras** usa **Nueva obra** para ingresar tu proyecto o pulsa **Cargar datos demo**. El botón activa el escenario sintético de 200 partidas. La aplicación verifica las 22 tablas y los siete ejemplos incluidos en `demo/`. El inicio de la cartera no abre el motor ni crea ensayos. Si ya habías trabajado con DEMO-01, la activación conserva tu base de ensayos y tu ficha. Después puedes usar **Abrir demo**.
5. Para salir de la cuenta usa **Mis obras → Salir**. Para apagar el servidor pulsa Ctrl+C. Esta versión está pensada para pruebas locales. No la expongas a internet ni uses información confidencial.

[Crear copias locales cifradas y restaurar la cartera y GRAIL](../docs/RESPALDO_LOCAL.md)

## Administración de obras y usuarios

- **Administrador** puede crear y editar obras, archivarlas o restaurarlas, activar la demo y gestionar usuarios. La primera cuenta se registra una sola vez. Una cuenta administradora conserva su propio acceso al editarse.
- **Editor** puede editar el cierre o la ficha de las obras asignadas. Si recibe acceso a la demo también puede usar el chat y acciones que consumen créditos del proveedor configurado.
- **Lector** consulta únicamente las obras asignadas. El servidor rechaza las escrituras y las consultas externas de este perfil.
- En **Usuarios** selecciona las obras para cada cuenta, ajusta su rol, restablece la contraseña o desactiva su acceso. Los cambios de cuenta cierran sus sesiones. Cada usuario puede cambiar su contraseña en **Mi cuenta**. La sesión dura ocho horas como máximo.
- La cartera y las cuentas se guardan en `ensayos.sqlite3.gestion.sqlite3`, junto a la base de la demo. Si defines `OBRA_DB`, el servidor añade `.gestion.sqlite3` a esa ruta para gestionar la cartera. Mantén ambas bases, las credenciales y la memoria de GRAIL fuera de Git.

## Crear y programar una obra

En **Nueva obra** registra la ficha, las fechas, la venta neta y los gastos generales. Puedes guardar la ficha vacía de partidas y completar el presupuesto más adelante. Agrega hasta 1.000 partidas con código único, actividad, unidad, cantidad, precio, avance, costos y duración. Usa cantidades enteras e importes netos en CLP.

Conecta actividades indicando los códigos de sus predecesoras separados por comas. La programación usa días corridos y relaciones fin-inicio sin desfase. Las partidas sin predecesoras se programan desde el inicio. Las partidas críticas tienen holgura cero frente al fin calculado. El avance valorizado usa el precio unitario de cada partida como ponderador. El costo proyectado suma costos reales, pendientes y gastos generales. El programa usa la duración total ingresada, sin estimar el rendimiento futuro.

**Calcular impacto** muestra una vista previa. **Guardar obra** crea una revisión con autor y fecha. El servidor rechaza modificaciones sobre revisiones antiguas. Archivar conserva la información y bloquea la edición hasta que un administrador restaure la obra.

## Controller ejecutivo de cartera

Abre **Controller ejecutivo** para comparar las obras activas asignadas a tu cuenta. La demo y las obras archivadas quedan excluidas. La consulta inicial es local y de solo lectura. Prueba «¿Qué obras requieren intervención hoy?» y luego «¿Qué obras presentan sobrecostos?». **Actualizar cartera** vuelve a ejecutar la consulta general.

El Controller recalcula las alertas por partida con los gemelos y la memoria local. Omite los casos revisados mientras la evidencia siga igual. Selecciona una intervención por obra, dando prioridad a promesas vencidas sin verificar, riesgos de Dirección sin holgura, sobrecostos y otras alertas, en ese orden. Entre obras del mismo nivel ordena por atraso y después por desvío de costo. El desvío es el costo proyectado menos el presupuesto. Las obras sin programa quedan identificadas. Una obra sin alertas pendientes puede seguir teniendo riesgos ya revisados.

Abre **Evidencia** para ver las fichas utilizadas y el estado de la última entrada en GRAIL. **Investigar** abre el Controller en la partida correspondiente. El informe se calcula al consultar, incluso si el ciclo automático aún no ha creado un caso.

La pregunta selecciona un foco entre intervenciones generales, plazo, costos, suministros y terreno. El modo local usa palabras clave. Editores y administradores pueden autorizar Flash por consulta si está configurado. Primero recibe la pregunta para elegir el foco. Si hay candidatos, recibe la pregunta y hasta 16 hallazgos con atraso y desvío para escoger la primera intervención. Evita escribir datos sensibles en la pregunta. **Ejecución** muestra las llamadas. Si falla el proveedor, se recupera la prioridad local. Las consultas no modifican el programa ni los resultados de las obras.

### Evolución por fecha de corte

En **Controller ejecutivo → Evolución por fecha de corte**, selecciona una obra activa. La tabla ordena sus cortes por la fecha declarada y muestra la revisión, avance valorizado, costo proyectado, utilidad, margen sobre la venta neta, entrega y partidas sin holgura. La primera fila sirve de referencia. Las demás comparan con la fila anterior. Un cambio positivo en días indica una entrega más tarde. El avance y el margen varían en puntos porcentuales. Si la venta es cero, el margen queda sin base. **Fuentes por revisión** muestra la entrada de programa, las actas semanales asociadas y su estado de verificación en GRAIL.

- En obras propias, al guardar la ficha con partidas, indica **Fecha de corte** para incluir esa revisión. La fecha no puede ser anterior al inicio y debe ser posterior al último corte de esa obra. Deja el campo vacío para guardar una edición sin crear un corte.
- En los [tres ensayos sintéticos](../pruebas/cortes-semanales/README.md), cada CSV aporta su fecha. El análisis compara los frentes previos a recepción. Las cuatro semanas se conservan aunque se carguen el mismo día. Los ensayos existentes se reconstruyen desde las revisiones guardadas. También puedes ver la tabla en **Ver semanas**.

Los informes diarios siguen agrupando por día de ejecución del servidor. La evolución usa las fechas de obra y permanece disponible independientemente de la ventana de 30 días.

### Cambios entre cortes

Cada corte confirmado genera automáticamente un análisis local. En **Controller ejecutivo** despliega **Último corte** en la tarjeta de una obra. En **Evolución por fecha de corte** o **Ver semanas**, revisa el historial de **Cambios entre cortes**. Cada comparación muestra ambas fechas, revisiones, valores y el motivo. Las fuentes se pueden contrastar en la misma vista. Un análisis anterior se identifica por su fecha y versión aunque la ficha tenga cambios posteriores.

- El primer corte sirve de referencia. Desde el segundo, el Controller compara el margen publicado con dos decimales, el atraso en días y el conjunto de partidas críticas. Los cambios consecutivos en el mismo sentido muestran el valor inicial de la serie. Una pausa o una inversión del sentido corta la secuencia.
- Una caída del margen se muestra en puntos porcentuales. Si la venta neta cambia, la comparación lo indica. Si falta una base positiva, el margen queda sin conclusión.
- Con la misma fecha contractual, el descenso del atraso indica recuperación parcial y llegar a cero indica plazo recuperado. El aumento del atraso indica deterioro. Una modificación de la meta se registra por separado.
- El cambio de ruta identifica los frentes que entran o salen del conjunto sin holgura. En los ensayos se excluye el hito común de recepción.

Los análisis tienen una identidad por obra y revisión. Se reconstruyen al actualizar instalaciones con cortes anteriores. Consultar, reintentar o reiniciar conserva los análisis y evita crear casos repetidos. Este cálculo no envía datos a proveedores ni interviene en la prioridad de los casos de partida.

### Intervención recomendada al dueño

En **Controller ejecutivo** revisa la variación de utilidad proyectada y entrega de cada obra entre los dos últimos cortes. La utilidad cambia por la diferencia entre venta y costo. La entrega se compara en días calendario incluso si cambió la meta contractual. **Último corte → Ver investigación** abre las fuentes históricas. **Evidencia** muestra los gemelos del caso vigente y **Investigar** abre la partida. El cambio total de la obra puede involucrar otras partidas.

En **Intervención recomendada → Comparar alternativas** contrasta mantener el plan vigente con una simulación. Indica los días a recortar y el costo pendiente total de la partida, incluido cualquier refuerzo. El motor recalcula las dependencias, las holguras y la utilidad manteniendo fijos la venta, los gastos generales y el costo real. La simulación no acredita ahorros, autoriza gastos ni modifica el programa. La jefatura debe validar los supuestos y decidir antes de ejecutar. Si el frente terminó, corresponde revisar los comprobantes.

Para reproducir el ejemplo, crea un ensayo **Cambio de ruta crítica** y carga los CSV ruta-01 y ruta-02 de `pruebas/cortes-semanales/`. En ELE simula 7 días menos y un saldo de 8.019.000 CLP. Estructuras queda sin holgura. La entrega se adelantaría 5 días al 7 de febrero de 2030 y la utilidad bajaría de 6.050.000 a 5.750.000 CLP.

### Investigación de alertas con gemelos y GRAIL

Pulsa **Ver investigación** en una alerta. Al confirmar el corte, el Controller guarda un informe local con las dos versiones de la obra, la partida investigada, el plan de consulta y las fuentes. Para margen identifica la mayor variación absoluta de costo y desglosa el cambio de utilidad. Para ruta revisa una partida que entra o sale del camino crítico. Para plazo y contrato prioriza cambios de duración en frentes críticos. Las coincidencias entre fechas, dotación, costos e insumos orientan preguntas que aún requieren verificación.

**Contrastar con GRAIL** consulta las observaciones del proyecto por categoría e identificador. Las fichas de Dirección, Terreno, Administración y Bodega se reconstruyen con el programa y las actas locales de esas revisiones. Si falta un acta o GRAIL aún está indexando, el informe declara la limitación. El lector puede consultar sin modificar el informe compartido.

Un editor o administrador puede autorizar **Investigar con Flash** para esa alerta. DeepSeek recibe la alerta, indicios, fechas y fichas de los gemelos seleccionados. Primero propone gemelos y luego prioriza una pregunta entre las respaldadas por indicios. El Controller agrega los roles mínimos, calcula las cifras y registra modelo, llamadas y consumo informado. Si falla el proveedor se conserva el análisis local. Abrir un informe guardado no consume tokens.


### Memoria ejecutiva e informes diarios

**Historial privado** conserva las últimas 20 preguntas explícitas de cada cuenta y un resumen de la respuesta. Abrir o actualizar la cartera no agrega preguntas. **Continuar en esta obra** toma la obra destacada en una respuesta anterior y vuelve a calcular sus indicadores para la nueva pregunta. Por ejemplo, consulta «¿Qué obras tienen sobrecostos?», elige continuar en la obra priorizada y pregunta «¿Y sus plazos?». **Preguntar por toda la cartera** amplía el alcance de la próxima consulta. Flash solo recibe la pregunta actual y, si corresponde, los indicadores de esta consulta. No se envía el historial.

Los turnos se ocultan cuando alguna obra de su consulta deja de estar activa o asignada. **Borrar mi historial** elimina todos los turnos de la cuenta, incluso los ocultos. Las conversaciones privadas se guardan en SQLite, separadas de los registros compartidos de GRAIL.

**Informes diarios** muestra los últimos 30 días calendario. Con el servidor encendido, el ciclo automático registra un corte por obra activa y día del servidor. Actualiza el corte vigente si cambian los datos o se revisa un caso. Muestra alertas, atraso, desvío de costo, intervención principal y variaciones frente al último corte disponible de cada obra. Los días sin ejecución quedan sin registro. Los informes son locales, sin llamadas adicionales a Flash. Se comparten con quienes tienen acceso actual a la obra. Pulsa **Actualizar cartera** para ver el último ciclo.

## Controller multiobra

Guarda una obra con al menos una partida. En **Mis obras** abre su **Controller** y selecciona el frente. Puedes repetir un código en distintas obras. Cada vista muestra la revisión guardada y separa la memoria de cada proyecto. Al cambiar el código o la unidad de una partida con antecedentes el servidor rechaza el cambio para conservar las referencias.

- Dirección calcula holguras y compara la programación con el contrato y las promesas. Terreno muestra avance, saldo y predecesoras. Administración contrasta el presupuesto con los costos. Bodega informa el último respaldo de suministro disponible. Las alertas se recalculan al consultar o registrar evidencia.
- En **Registrar documento** selecciona la fecha y un TXT, PDF con texto o DOCX de hasta 2 MB y 12.000 caracteres. Los PDF requieren `pdftotext`. Se guarda el texto local de todo el documento en la partida seleccionada. La extracción local compara una declaración explícita por línea que comience con el código de esa partida. Por ejemplo, archiva «P001. Terreno confirma 8 personas.» y después «P001. Terreno confirma 12 personas.» para la misma fecha. Las diferencias enlazan ambos documentos y fragmentos. El motor conserva los valores de la obra hasta que una persona los edita.
- **Registrar promesa de término** vincula responsable, respaldo, saldo y meta. Hay una promesa abierta por partida. Para registrarla como cumplida se requiere avance completo y aceptación dentro del plazo. Las verificaciones quedan en el historial.
- Los editores y administradores pueden preguntar al Controller y registrar evidencia. Las cuentas lectoras y las obras archivadas tienen acceso de consulta. La interfaz muestra los 20 últimos turnos por usuario, obra y partida. Las actas y promesas se comparten entre quienes tienen acceso a la obra.
- Con **Reglas locales** la consulta permanece en el equipo. Si autorizas un proveedor configurado, la primera solicitud envía tu pregunta para seleccionar fuentes. La segunda envía la pregunta, indicadores y alertas de esas fuentes para priorizar la evidencia. Revisa la información antes de compartirla. Los originales, nombres de archivo y conversaciones anteriores quedan en la base local. El servidor agrega las fuentes necesarias para contrastar riesgos y compone la respuesta con datos calculados. **Ejecución** muestra el plan, los complementos y las llamadas.

### Investigación y confiabilidad por obra

En **Registrar documento**, autoriza **Extraer con Flash** para enviar al proveedor los fragmentos que mencionan el código seleccionado y pasan el filtro de otras partidas conocidas. Revisa antes los datos sensibles que pueda contener el texto. Compara cada propuesta con su cita y marca las que aceptas. **Archivar y contrastar** conserva la lectura local y añade las propuestas seleccionadas. Si falla Flash puedes continuar con la lectura local. La extracción por sí sola no registra un acta.

Con el servidor encendido, el Controller revisa las obras activas cada 15 segundos y vuelve a investigar al cambiar los datos o el día del servidor. Contrasta al menos dos fichas por caso y señala las promesas vencidas sin verificación. Pulsa **Actualizar** para ver los hallazgos. Registra el respaldo de la revisión para cerrar un caso. Los cambios en las señales o en las fichas pueden abrir otro caso. El Controller nunca certifica el resultado de una promesa ni modifica la programación.

La investigación comienza en modo local. Un administrador puede autorizar por obra una solicitud automática diaria a Flash para priorizar hasta 16 alertas calculadas. Se envían los roles y los hallazgos, que pueden incluir fechas, cantidades e importes. Los archivos y responsables quedan fuera de esta solicitud. Si falla, se conserva la investigación local. Las consultas de chat y extracciones manuales se autorizan aparte.

Cada obra reúne los resultados verificados de sus partidas. La tasa histórica mide la proporción cumplida a tiempo. El **índice experimental de plazo** de 0 a 100 se fija al emitir una promesa. Un clasificador supervisado de Bayes ingenuo de Bernoulli usa cuatro señales de ese momento, si la meta adelanta el fin programado, si hay holgura cero, si existe avance y si hubo discrepancias documentales.

Se requieren al menos 40 cierres con esas variables. Se reserva para prueba el último cuarto por orden de emisión, con un mínimo de 10. El entrenamiento exige 30 resultados conocidos antes de la primera emisión de prueba. Ambos conjuntos deben incluir cumplimientos e incumplimientos. Solo si el error de Brier mejora la frecuencia de entrenamiento se reajusta el modelo con todos los cierres elegibles y se puntúan nuevas promesas. Cada obra usa exclusivamente su historial. Falta validar la calibración en terreno. Las otras dimensiones siguen en estudio.

### Memoria de cada proyecto

Ejecuta `python3 iniciar.py --grail` con las dependencias de GRAIL instaladas. Para una instancia FastAPI local, inicia aparte `python3 grail_obras.py` con la misma configuración de base de datos una vez abierto el servidor. Usa un solo escritor. El proyector guarda un proyecto GRAIL independiente por obra y verifica cada escritura mediante lectura. **Actualizar** muestra el estado de sincronización. Sin el proyector, los registros permanecen pendientes en SQLite y la consulta local sigue disponible. El alta inicial de obras anteriores incorpora su última revisión. La base y los ensayos de DEMO-01 conservan su ruta propia.

## Verificar la instalación

Desde `mvp/` ejecuta `python3 -m unittest -v`. Las pruebas usan el conjunto versionado y bases temporales. En la demo, un ensayo nuevo con ocho personas debe mostrar entrega el 4 de septiembre de 2030 y $43.926.426 de utilidad.

## Ensayo técnico en tres minutos

- **0–30 s.** Abrir Resumen. Mostrar el corte, el 4 de septiembre y el costo de extensión. En Decisión comparar 8 con 12. Volver a 8. El beneficio de 12 depende del cuello de botella.
- **30–80 s.** Importar en conjunto los archivos 01, 02 y 03 que puedes descargar en **Importar**. Leer el cambio previo, confirmar y revisar la bitácora. El avance gana $397.836 de valor presupuestado. El costo directo final sube $1.200.000. Tres días adicionales de obra suman $1.350.000. La utilidad queda en $41.376.426 y la fecha en 7 de septiembre.
- **80–120 s.** Pulsar Nuevo ensayo. Importar 04, confirmar y abrir Decisión. P040 determina la fecha. Las tres dotaciones de P165 entregan el 16 de septiembre. El refuerzo de 8 cuesta $920.000 más que mantener 6 y ya no recupera días. Preguntar qué frente se debe destrabar.
- **120–180 s.** Nuevo ensayo. Invitar al jurado a elegir una partida en ejecución. Descargar su plantilla, editar el costo pendiente y subirla, o ingresar el nuevo valor en su ficha. Predecir el efecto antes de calcular. Si suman $500.000 solo al costo pendiente, la utilidad baja $500.000 y el plazo se mantiene. Probar 99 si interesa el control de errores.

Para una decisión alternativa, en un ensayo limpio cargar 06. P123 pasa de 27 a 23 días y el costo pendiente aumenta $600.000. El modelo evita $1.800.000 de extensión y recupera $1.200.000 netos. Con 8 personas la utilidad prevista es $45.126.426. Es un supuesto de oferta para la demo, sujeto a validación.

## Casos de prueba desde un ensayo limpio con 8 personas

| Archivo | Cambio sintético | Entrega de 2030 | Utilidad CLP |
| --- | --- | --- | --- |
| Sin carga | A1 inicial | 04 sep | 43.926.426 |
| 01_avance.csv | P160, 60 a 72 m² con traspaso de $400.000 de costo pendiente a real | 04 sep | 43.926.426 |
| 02_costo.xlsx | P138, pendiente sube $1.200.000 | 04 sep | 42.726.426 |
| 03_plazo.csv | P123, 27 a 30 días | 07 sep | 42.576.426 |
| 04_ruta.xlsx | P040, restricción extrema a 151 días | 16 sep | 38.526.426 |
| 05_cierre.xlsx | Equivalente a 01 + 02 + 03 juntos | 07 sep | 41.376.426 |
| 06_recuperar.xlsx | P123, 23 días y $600.000 extra | 31 ago | 45.126.426 |
| 99_errores.csv | Cuatro errores y una fila válida. Ninguna fila se aplica | 04 sep | 43.926.426 |

## Contrato del archivo

El catálogo y la línea base se cargan desde `datos/`. Los archivos de **Importar** corrigen el mismo corte. Una partida por fila y una única aparición en todo el lote. Cada valor escrito sustituye al vigente. Dejar en blanco conserva el dato anterior. Repetir un mismo lote sobre el mismo estado no vuelve a sumar importes. No mezclar 05 con 01, 02 o 03.

| Columna | Significado y regla |
| --- | --- |
| partida_id | Obligatorio. Un código del catálogo P001 a P200. |
| corte | Opcional. 2030-04-15. Usar ISO como texto o fecha de Excel. |
| unidad | Opcional. Debe coincidir con el maestro. Ejemplos `m2` o `un`. |
| avance | Cantidad acumulada validada en la unidad de la partida, entre el cierre anterior y el total. Al terminar, escribir 0 en etc_clp y anular una duración manual con 0. |
| ac_clp | Costo real directo acumulado a la fecha. Como mínimo, el del cierre anterior. |
| etc_clp | Costo directo estimado para terminar. Mayor que cero mientras quede obra. |
| dias_restantes | Duración restante total en días corridos, de 1 a 730. El 0 recupera el cálculo automático. Para P165 se usa exclusivamente la dotación. |
| respaldo | Referencia breve a la evidencia o supuesto, máximo 160 caracteres. No se adjuntan documentos ni se certifica su autenticidad. |

Indicar al menos una medida. Usar enteros sin símbolos de moneda, signos, porcentajes ni separadores de miles. CSV UTF-8 con coma o punto y coma. XLSX sencillo de una hoja con encabezados y valores, sin celdas combinadas, macros, vínculos externos ni fórmulas. Las fórmulas se deben pegar como valores. Hasta cinco archivos, 2 MB por archivo, 4 MB en total y 200 filas de datos por lote. Se rechazan columnas desconocidas. Un error bloquea el lote completo.

Las ediciones en pantalla crean una fila CSV en memoria que sigue la misma validación. Confirmar la carga cambia el ensayo. Aprobar o rechazar una medida es otra operación y cierra la decisión de ese ensayo.

## Criterios y límites del cálculo

- El valor planificado y el ganado multiplican cantidades por precio unitario directo. La curva S tiene nueve fechas de plan y cuatro cortes con mediciones. Se rectifica solo el último. El costo actual proviene del cierre directo. Una mayor medición por sí sola no reduce la estimación pendiente.
- Costo final proyectado = costo directo acumulado + pendiente + gastos generales base + refuerzo + extensión. Utilidad proyectada = venta neta fija menos costo final. La extensión cuesta $450.000 por día posterior al 31 de agosto. La diferencia monetaria de avance no mide días.
- Red de 203 actividades y 319 vínculos fin-inicio, calendario corrido, sin nivelación entre frentes. La programación respeta el inicio mínimo. La duración pendiente automática mantiene el rendimiento de diseño, salvo P160 y P165, que usan recursos. Las hipótesis e importes están en `datos/soporte/`.
- Cada carga recalcula toda la red y las opciones de 6, 8 y 12 personas en P165. La cifra superior corresponde a la opción seleccionada. La recomendación minimiza costo entre las opciones que caben en esa dotación. Una restricción de otro frente puede cambiar la recomendación. La prueba de rendimiento a 8,5 h/m² se calcula aparte.
- El controller usa reglas explicables y preguntas de control. Las confirmaciones son simuladas. La etiqueta de respaldo expresa cobertura de evidencias y plazo. No es una probabilidad de cumplimiento ni un modelo entrenado. Las horas históricas y el inventario de placa son referencias del corte original. Se pide conciliación si cambia el avance de P165.
- La carga actualiza el ensayo, sin alterar los 22 CSV de base. No es un importador de ERP, de cronogramas arbitrarios, de otras obras ni de nuevos cortes. No incluye conexiones reales a WhatsApp, BIM, MCP ni Odoo. La conexión de IA es opcional. Los permisos demostrativos no autentican identidades.

## Revisión de jefatura

Con un ensayo limpio ir a Decisión, elegir 12 y revisar la hipótesis de 270 m² frente a 268,62 m² al ritmo observado. Validar las cuatro condiciones de prueba y seleccionar Jefatura. Escribir un motivo y aprobar. Comprobar ADM-01, recargar y avanzar sin acta. La alerta aparece sin realizar pagos ni enviar mensajes. Repetir en ensayos separados para probar vencimiento o rechazo. Cambiar dotación o cargar un lote nuevo invalida confirmaciones. **Nuevo ensayo** restaura el caso base y conserva la bitácora. El historial persiste en `ensayos.sqlite3`. Para una demo sin registros previos usar otra copia recién extraída.

## Pruebas y código

Ejecutar `python3 -m unittest -v` en esta carpeta. Las pruebas crean una base temporal independiente. `base.py` lee y concilia los datos, `motor.py` recalcula costos, avance y red, `formatos.py` lee y escribe CSV y Excel, `ingesta.py` valida, `servicio.py` guarda y controla las versiones. La interfaz está en `web/`. Para conectar React ver `INTEGRACION.md`. Las tipografías DM Sans y DM Mono se distribuyen con sus licencias en `web/`.

## Memoria de obra con GRAIL

La modalidad local original sigue funcionando con Python y SQLite. Para ver la memoria en **Bitácora**, usa Python 3.12 con los datos del MVP instalados y ejecuta desde `mvp/` en Linux:

```bash
python3.12 -m venv ../.venv
../.venv/bin/python -m pip install -r requisitos-grail.txt
../.venv/bin/python iniciar.py --grail
```

Si ya tienes un entorno con `graphgrail==0.1.7`, basta con el último comando. El primer arranque puede tardar al cargar dependencias y descargar el vocabulario de tiktoken. El modo estructural no llama a un modelo ni requiere claves. Ctrl+C detiene ambos procesos.

Con FastAPI, ejecuta `python proyector.py` en un proceso aparte con el mismo `OBRA_DB` y el mismo entorno. Para procesar solo la cola existente, usa `python proyector.py --una-vez`. Ejecuta un solo escritor por base. El proyector reserva un bloqueo SQLite en un archivo separado, sin bloquear el uso del panel.

### Verificar la integración

1. Abre Bitácora. Espera «Verificada» y comprueba la versión del cierre. Mientras haya eventos pendientes, el cálculo y la bitácora de SQLite siguen disponibles.
2. Previsualiza 01 + 02 + 03. Solo la confirmación genera una observación. Comprueba $41.376.426 y entrega el 7 de septiembre en la nueva versión.
3. Inicia otro ensayo y confirma el archivo 04. La sección de GRAIL mostrará solo antecedentes del ensayo actual, con P040 crítica. La bitácora general conserva los ensayos anteriores.
4. Ejecuta `python -m unittest -v`. La prueba de integración real se omite si el SDK no está instalado.

### Registro y recuperación

La tabla `memoria` se llena en la misma transacción que `eventos`. En la primera apertura se incorporan eventos previos con el motor y los CSV locales actuales. Mantén la misma línea base para conservar el significado de los históricos. No se indexan borradores, archivos, motivos libres ni tokens. Una decisión de rechazo confirmada sí queda registrada.

El escritor conserva un proyecto por ensayo bajo `.grail/<nombre de base>/` junto a SQLite. Guarda una observación por versión y vincula las partidas críticas y rectificadas. Solo confirma en SQLite el ID devuelto por GRAIL después de recuperarlo por categoría exacta. Ante una escritura interrumpida se crea otro proyecto y se reproduce el ensayo. La carpeta anterior queda aislada para diagnóstico. No editar ni sincronizar esas carpetas mientras el escritor esté activo.

`GET /api/memoria` entrega versión, ensayo, pendientes y hasta 30 antecedentes verificados del ensayo activo. La vista lee la última verificación registrada en SQLite. No consulta en vivo el estado del proceso ni certifica la integridad actual de los archivos. Si hay pendientes, oculta los antecedentes hasta ponerse al día. El endpoint es de demostración local, sin autenticación por rol. No exponer a internet.

## Promesas de obra y aprendizaje supervisado

Entra directamente en [Promesas](http://127.0.0.1:8765/demo#promesas) para capturar el compromiso sin mostrar primero el resumen. La navegación es libre. El registro corresponde al **saldo completo de una partida abierta** del ensayo al corte simulado del 15 de abril. No equivale a la recepción contractual H05.

1. Selecciona partida, responsable, rol y fechas. El inicio es también la fecha de necesidad de materiales. Indica personal previsto y confirmado, productividad previa en unidades por hora-persona, presupuesto, pedido, restricciones y referencia de evidencia. Para P165 se sugiere el avance aceptado dividido por las horas acumuladas.
2. Al guardar, el servidor congela los datos, la versión base, el fin previsto por el motor y la predicción disponible. Las importaciones posteriores no reescriben esa fotografía. Se permite una promesa abierta por partida y ensayo.
3. Verifica el saldo completo con fecha de aceptación, referencia del acta y código del verificador. El cierre es definitivo. Una aceptación posterior a la meta se etiqueta como incumplimiento. Sin aceptación documentada el registro queda pendiente, incluso si venció el plazo. Los roles y las referencias son declarativos en este MVP.
4. En Bitácora, revisa la emisión y la verificación. GRAIL las relaciona con la misma entidad de promesa y su partida. La identidad y el texto libre quedan en SQLite. El reinicio aísla las promesas anteriores y conserva el historial.
5. Descarga los ejemplos del ensayo en m² para evaluación supervisada. Se separan entradas originales y resultado. Quedan fuera los casos abiertos. Esta selección excluye trabajos nunca aceptados y puede sesgar una evaluación. No se reentrena automáticamente con estos ejemplos.

### Instalar el modelo sintético opcional

Desde la raíz del clon, con Python 3.12 y uv, utiliza un destino nuevo en el primer comando.

```bash
uv run --python 3.12 --with-requirements confiabilidad/requirements.txt python confiabilidad/experimento.py .local/simulacion-v2
mkdir -p mvp/.local
cp .local/simulacion-v2/modelo_plazo.json mvp/.local/
```

El panel usa la misma inferencia logística calibrada que el experimento, sin importar scikit-learn en el servidor. La copia local queda fuera de Git. Se guarda la versión y huella SHA-256 del modelo utilizado. Solo se habilita en la simulación DEMO-01 para m², jornadas de ocho horas, 7 a 28 días entre inicio y meta, equipos de 6, 8 o 12 personas con hasta dos faltantes, productividad de 0,11 a 0,35 m²/HH y capacidad prevista entre 0,79 y 1,57 veces el saldo. Estos límites aproximan los rangos del generador. La simulación se entrenó con terminaciones ficticias y su transferencia a otras actividades no está validada. El índice nunca cambia los cálculos o autorizaciones del motor.

Sin modelo compatible se puede registrar y verificar igualmente. Los datos de una obra real requieren evaluación independiente, identidad, validación documental y controles de acceso antes de uso operativo.

## Controller de obra y proveedores compatibles con OpenAI

Con el [panel local](http://127.0.0.1:8765/demo#controller) activo, elige **Controller**. El modo inicial usa reglas locales. Admite consultas de una partida por vez y no modifica la obra. Para probar el flujo, pregunta por la utilidad, compara las dotaciones de P165, confirma el archivo 04 y repite la comparación. La nueva respuesta debe identificar P040 y explicar por qué reforzar P165 ya no adelanta la recepción.

### Configuración del servidor

Desde `mvp/`, crea `.local/proveedores.json` siguiendo [el ejemplo](proveedores.example.json). Incluye únicamente los proveedores autorizados. Un perfil para un servidor Ollama que ya tenga el modelo instalado puede ser:

```json
{
  "ollama": {
    "base": "http://127.0.0.1:11434/v1",
    "modelo": "qwen2.5-coder:7b",
    "esquema": true,
    "timeout": 60
  }
}
```

- Cada alias elige una URL base terminada en `/v1` y un modelo. El gateway usa `POST /chat/completions`, sin streaming ni redirecciones. Solo admite HTTP sin TLS en loopback. El timeout de socket acepta de 1 a 90 segundos.
- En perfiles autenticados, `clave_env` contiene el **nombre** de una variable de entorno del proceso servidor. No pongas claves en JSON ni en el navegador. No hay carga automática de archivos .env.
- `esquema: true` solicita JSON Schema estricto. De forma predeterminada se pide un objeto JSON. Para endpoints sin soporte de formato usa `json: false` y desactiva `esquema`. Con `limitar_tokens: false` se omite `max_tokens`. Un proveedor incompatible activa las reglas locales.
- Si seleccionas un proveedor externo, recibirá la pregunta íntegra, versión, ensayo, código de partida y las instrucciones de clasificación. No escribas secretos ni información personal. El servidor no envía archivos, filas del cierre, textos de evidencia, responsables ni historiales automáticamente. No hay reenvío automático entre proveedores.
- Los perfiles se leen del disco. Vuelve a abrir la pestaña Controller para refrescar la lista. Si faltan o hay un error de configuración, puedes consultar por reglas.

### Qué verifica la aplicación

El agente selecciona herramientas de lectura para cierre, ruta, alternativas de P165, partida, promesas, memoria o decisión. El modelo devuelve un plan acotado con referencias a temas. El servidor rechaza campos adicionales, versiones incorrectas, partidas distintas o temas inválidos. Un plan no puede aportar cifras, prosa ni autorizaciones. El servidor construye la respuesta y las citas desde la misma fotografía de SQLite y el cálculo del motor. Antes de responder comprueba que siga vigente. El control de GRAIL usa las referencias ya sincronizadas del ensayo y comprueba su categoría y los valores de la última versión.

La interfaz identifica quién seleccionó los temas y avisa si se descartó la propuesta. Cada pregunta es independiente. La clasificación puede omitir matices. Sin soporte para escritura, ejecución de instrucciones, herramientas arbitrarias o evaluación de textos libres generados por un LLM. Mantener el servidor en localhost mientras no tenga autenticación ni permisos reales.

## Gemelos de obra

Abre [Gemelos](http://127.0.0.1:8765/demo#gemelos) para comparar las cuatro funciones o seleccionar una sola. Son vistas operativas de un mismo cierre con reglas deterministas. El controller puede seleccionarlas por lenguaje natural. El modelo no confirma condiciones ni toma decisiones.

| Gemelo | Datos de la ficha | Respaldo de P165 |
| --- | --- | --- |
| Dirección de obra | Recepción, utilidad, ruta crítica, holgura y compromiso | Presupuesto y atribuciones |
| Administración | Costos, órdenes de compra, vigencia y control del acta | Fabricación y oferta |
| Jefatura de terreno | Avance, saldo, cuadrilla, productividad y meta | Personal y frentes paralelos |
| Bodega | Disponible, cuarentena, consumo conciliado y reposición | Disponibilidad de placa |

Todas las partidas se pueden consultar. Solo P165 tiene ofertas de refuerzo y preguntas que alimentan la decisión. Las fichas de Terreno y Bodega excluyen montos. Seleccionar un rol no autentica a la persona. La API general y la bitácora de esta demo local siguen disponibles a quien use el panel.

### Ensayo de decisión

1. En Bodega de P165 revisa el faltante de placa del corte original. De 334,750 m² teóricos, resta 241,020 m² consumidos, 0 en terreno y 89,044 m² disponibles. Faltan 4,686 m². El saldo físico no se modifica al responder. Una rectificación de avance exige volver a conciliar los materiales.
2. Registra «No» o «Por verificar» con un folio o motivo. La condición queda abierta. En Decisión, una casilla con respuesta específica se actualiza desde Gemelos para evitar que un clic invalide el bloqueo.
3. Confirma los cuatro respaldos solo si el ejercicio aporta evidencia. Revisa la alternativa y el vencimiento. La jefatura simulada conserva la aprobación o el rechazo con motivo.
4. Pulsa **Actualizar memoria** tras la sincronización. Cada ficha muestra hasta tres respuestas de ese rol y partida entre los últimos 30 eventos verificados. GRAIL relaciona el rol con el evento y la partida. El folio libre se conserva solo en SQLite.
5. Antes de cerrar una decisión, cambia la dotación o aplica el archivo 04. Los respaldos vuelven a quedar pendientes. Los antecedentes anteriores siguen en la memoria, pero no autorizan la propuesta nueva. En el archivo 04, Dirección identifica que P040 controla la entrega.

Una oferta vencida, una decisión cerrada o la finalización de P165 impiden registrar nuevos respaldos para el refuerzo. Iniciar otro ensayo separa las respuestas anteriores.

## Investigación de H05

En un ensayo nuevo, abre **Controller**. Cada cambio confirmado vuelve a evaluar la recepción H05 y las promesas abiertas. El ciclo funciona localmente con reglas y respuestas simuladas. No requiere un proveedor de IA, no envía mensajes y el reloj avanza con las acciones del ensayo.

1. Con ocho personas en P165, la entrega prevista es el 4 de septiembre. Terreno debe confirmar si hay cuatro personas adicionales y frentes disponibles. Una respuesta desconocida deja la pregunta abierta. Si no hay capacidad, se investigan los respaldos del equipo actual.
2. Confirma la capacidad y simula doce personas. A2 proyecta entregar el 31 de agosto. Evitar $1.800.000 de extensión a cambio de $1.000.000 adicionales de refuerzo mejoraría la utilidad en $800.000 CLP.
3. Registra con referencia la reposición de placa en Bodega, la vigencia de la oferta en Administración y las atribuciones de gasto en Dirección. Prueba una negativa y luego corrígela con respaldo. Con las cuatro confirmaciones, abre **Decisión**. Solo jefatura puede aprobar o rechazar en el flujo simulado.
4. Tras aprobar, vuelve a **Controller** y registra el acta de Administración del 18 de abril. Con 268 m² acumulados faltan 2 m² para la meta de 270 y 0,62 m² para el pronóstico de 268,62. El acta conserva el cierre del día 15. Queda pendiente conciliar el costo real y verificar por separado las promesas.

Para probar un cambio de ruta, inicia otro ensayo e importa el ejemplo 04. El controller pregunta a Terreno por P040 porque reforzar P165 ya no adelanta la entrega. Confirmar la liberación requiere actualizar el programa por importación para cambiar las fechas.

La bitácora conserva cada evaluación. Con GRAIL activo se proyectan la fase, la partida y los pendientes por versión. El índice supervisado de plazo se puede recalcular al confirmar la dotación de una promesa abierta de P165 si coinciden el alcance, el equipo previsto y la versión del modelo. Se conserva el índice original. El modelo usa datos sintéticos.

## Investigación autónoma con DeepSeek Flash

En **Controller**, pulsa **Investigar con DeepSeek Flash** para ejecutar un ciclo o **Revisar localmente** para usar el motor sin IA. La casilla de seguimiento inicia un ciclo y lo repite al mostrar una versión nueva del mismo ensayo en Controller. Se desactiva al recargar la página o cambiar de ensayo. No hay vigilancia en segundo plano.

El perfil `deepseek` del [ejemplo](proveedores.example.json) usa `deepseek-flash`. El proceso debe recibir `DEEPSEEK_KEY` en su entorno. La opción `thinking: "disabled"` evita el razonamiento extendido en las dos selecciones de índices y roles. Deja esa opción fuera de los perfiles que no la admitan.

1. Flash ordena las consultas a los cuatro gemelos y elige una prueba disponible de ruta crítica, productividad observada o comparación de dotaciones.
2. OdinIA consulta las fichas del mismo cierre, revisa los antecedentes verificados por GRAIL y ejecuta la prueba en el motor. Si GRAIL está pendiente o inconsistente, se indica en el informe y se omiten los antecedentes.
3. Flash selecciona una evidencia por rol y prioriza una pregunta de contraste. Despliega los roles para consultar fuentes. Se mantienen visibles los demás contrastes, incluso si el modelo no los prioriza.
4. En un ensayo nuevo, confirma capacidad de doce personas y revisa la siguiente versión. Comprueba el déficit de rendimiento, la reposición de placa y el beneficio proyectado. Una confirmación después de un bloqueo genera una pregunta por el respaldo del cambio cuando GRAIL sincroniza ambas versiones. Vuelve a ejecutar el ciclo para incorporar memoria recién sincronizada.

Cada ciclo externo hace hasta dos solicitudes facturables. Solo para la demo sintética, envía fase, versión, ensayo, partida, alertas, estados, indicadores de las fichas, simulación y contrastes resumidos, incluidos los cambios de estado relevantes. Excluye archivos, folios libres, responsables, órdenes de compra e identificadores de GRAIL. Los planes inválidos activan la revisión local con aviso. El informe es temporal. No confirma evidencia, registra actas ni autoriza gasto.

## Chat de obra con evidencia de ejecución

Con el servidor local y el perfil DeepSeek Flash configurado, abre [Chat](http://127.0.0.1:8765/demo#chat). También puedes ejecutar `python3 conversar.py` desde `mvp/` con el servidor en 8765 para usar el agente desde una terminal. Ambos clientes invocan el mismo backend Python. La interfaz web usa HTML, CSS y JavaScript. El agente funciona sin abrir esa interfaz.

### Prueba para el jurado

1. En un ensayo nuevo pregunta «¿Conviene pasar de 8 a 12 personas en P165? Calcula el beneficio neto y revisa riesgos». Abre **Ver ejecución y fuentes**. Inspecciona las herramientas elegidas, los parámetros, el resultado de S05, la salida de Flash y los identificadores de las llamadas. Descarga el JSON.
2. Pregunta «¿Y si solo tengo 6?». La base sigue siendo ocho personas. Los netos esperados son +$800.000 para doce y −$880.000 para seis.
3. Importa y confirma `04_ruta.xlsx` en un ensayo de prueba. Repite la primera pregunta. P040 controla la entrega. El refuerzo de P165 no evita extensión y el neto esperado es −$1.000.000.

El modelo elige entre costos, Terreno, Dirección, Bodega, Administración, memoria GRAIL y el simulador. Puede solicitar una segunda ronda de fuentes. El motor calcula la red, el costo y las fechas. S05 devuelve los componentes de la diferencia. Flash calcula el neto y el servidor contrasta el resultado con la resta de componentes y la diferencia de utilidades. Una inconsistencia activa una corrección o un error visible. El control numérico no garantiza toda la interpretación en lenguaje natural. El registro exportado es una copia local editable.

Cada envío puede generar hasta cinco llamadas externas. Solo usa la obra sintética. Se comparten la consulta, hasta seis preguntas anteriores del hilo, el contexto del cierre y los resultados seleccionados. Las conversaciones se guardan en la pestaña por usuario y ensayo y se pueden eliminar. La terminal mantiene el contexto durante la sesión. El modo chat requiere Flash y no suplanta un fallo del modelo con una respuesta local. Las decisiones y autorizaciones permanecen en **Decisión**.

## Chat como inicio y ejecución en vivo

Al abrir [la demo](http://127.0.0.1:8765/demo) con permisos de edición se muestra el chat. Desde la barra lateral puedes revisar el resumen, la investigación H05 y los gemelos. Los enlaces directos como `/demo#resumen` y `/demo#controller` siguen disponibles. Abrir la aplicación no consume llamadas a Flash.

Envía la primera consulta sugerida. Durante la espera, **Ejecución en vivo** muestra los eventos del servidor y el tiempo transcurrido. Despliega una herramienta para inspeccionar los datos del cierre. Los pasos dependen de la consulta y pueden terminar en el mismo milisegundo. El texto del modelo se publica completo después de la verificación. Las correcciones quedan registradas sin mostrar el borrador rechazado.

Al terminar, abre **Cronología de la ejecución** o descarga el JSON del hilo. Los eventos se guardan en la pestaña hasta cerrar la sesión o la pestaña. Los hilos locales de versiones anteriores no se importan automáticamente. Una conexión interrumpida no se reanuda al recargar.

## Adjuntar documentos al chat

En [Chat](http://127.0.0.1:8765/demo#chat), pulsa **Adjuntar** o arrastra archivos a la conversación. Revisa la vista previa local. Escribe una pregunta o pulsa **Enviar** con el campo vacío para investigar riesgos y próximos pasos. El adjunto sigue activo en el hilo hasta quitarlo, sustituirlo, aplicarlo o recargar la página. Si vence, vuelve a subirlo.

- **Acta PDF, DOCX o TXT**. Adjunta un solo archivo de hasta 2 MB. Revisa el texto y marca la casilla para compartirlo con Flash en esa consulta. Las referencias corresponden a páginas de PDF, párrafos del cuerpo de Word o líneas de TXT UTF-8. Máximo 12.000 caracteres y 200 fragmentos. Los PDF necesitan texto seleccionable, hasta 30 páginas y el ejecutable local `pdftotext` (paquete `poppler-utils` en Ubuntu). No hay OCR. Las actas se consultan en modo de lectura.
- **Planillas CSV y XLSX**. Usa las plantillas de **Importar**. Hasta cinco archivos, 200 filas, 2 MB por archivo y 4 MB en conjunto. Cada partida puede aparecer una vez. Se valida todo el lote y se simula la obra antes de enviarlo a Flash. El modelo recibe las medidas modificadas y el impacto, sin archivos originales, nombres de archivos ni respaldos libres. Las herramientas consultan el escenario propuesto. GRAIL se reserva para el cierre confirmado. Si se simula además otra dotación, su beneficio toma la vista previa como base.
- **Confirmación**. Solo una planilla válida con cambios puede aplicarse. Después del análisis revisa los valores y pulsa **Aplicar al cierre** para confirmar. La operación invalida las verificaciones anteriores. Quitar el adjunto de la conversación deja el cierre intacto.

Usa únicamente datos sintéticos. El servidor conserva temporalmente hasta doce vistas previas en memoria. Son válidas por quince minutos como máximo y se invalidan al escribir en el ensayo. El historial local y la descarga JSON contienen el nombre del archivo, la respuesta, las citas seleccionadas y los datos de ejecución. El texto compartido puede aparecer en esas citas. El control de referencias comprueba que existan y muestra el original. La interpretación del modelo requiere revisión humana.

### Prueba de demostración

Adjunta `ejemplos/04_ruta.xlsx` a un ensayo nuevo. Pregunta «¿Cómo afecta la planilla a H05 y a la utilidad? ¿Qué debe revisar Dirección?». Compara el cierre del 4 de septiembre con la propuesta del 16. Deberías observar doce días adicionales y una variación de −$5.400.000. Quita la planilla para conservar el cierre.

## Memoria documental y contradicciones

En [Chat](http://127.0.0.1:8765/demo#chat) adjunta un acta, revisa la fecha de referencia y los datos detectados y pulsa **Archivar evidencia**. Este paso conserva el nombre y el texto extraído en SQLite. No requiere enviar el texto a Flash. Se crea una versión del ensayo sin cambiar los cálculos, las confirmaciones ni la decisión. Una planilla se archiva al confirmar su aplicación. Se conservan las medidas modificadas, la fila y la referencia de respaldo. No se conserva el binario de los adjuntos. Los documentos anteriores a esta función no se importan retroactivamente.

En [Archivo](http://127.0.0.1:8765/demo#archivo) se muestran los documentos del ensayo, el estado de sincronización y las diferencias entre fuentes. El archivo permanece en el servidor aunque se borre el chat. Un nuevo ensayo conserva el anterior por separado. Usa solo datos sintéticos.

### Reproducir dos discrepancias

1. Inicia el servidor con `--grail` y utiliza un ensayo de prueba. Archiva [acta-1.txt](demo-documental/acta-1.txt) con fecha 2030-04-15.
2. Adjunta [acta-2.txt](demo-documental/acta-2.txt) con la misma fecha. Comprueba la advertencia antes de archivar. Confirma y abre Archivo.
3. Revisa las dos fuentes de P165. Las dotaciones declaradas son ocho y doce personas. La reposición figura como confirmada en una fuente y sin confirmar en la otra. Recarga la página para comprobar la persistencia.
4. Cuando la sincronización termine, pulsa **Investigar en el chat** y envía la pregunta sugerida. Flash puede consultar las referencias verificadas sin recibir los textos originales de nuevo. Jefatura debe determinar qué evidencia corresponde usar.

### Alcance de la comparación

El detector compara valores explícitos por ensayo, fecha, partida y campo. Usa una partida por línea, cifras enteras sin separadores y la unidad del contrato para avance. Se admiten expresiones como «P165 · Dotación confirmada 8 personas», «P165 · Reposición de placa pendiente», «P165 · Avance aceptado 234 m²», «P040 · Días restantes 100», «P138 · Costo real 1200000 CLP» y «P138 · Costo pendiente 900000 CLP». Las propuestas, preguntas, cantidades en palabras y frases ambiguas pueden quedar sin clasificar. Un cambio de fecha queda como antecedente separado. La discrepancia no determina por sí sola cuál documento es correcto.

SQLite aporta el registro transaccional. El proyector escribe en GRAIL los valores estructurados y las relaciones `ARCHIVADO_EN`, `DOCUMENTA` y `DISCREPA_CON`, sin nombre de archivo ni texto libre. El chat consulta la copia local de observaciones verificadas por el proyector, con hasta doce hechos y ocho contrastes por partida. Si hay proyecciones pendientes, el archivo local sigue visible y el chat espera la verificación para usar la memoria.

### Extracción semántica y revisión automática

En un ensayo de prueba con DeepSeek Flash configurado, archiva [acta-1.txt](demo-documental/acta-1.txt). Adjunta [acta-libre.txt](demo-documental/acta-libre.txt) con la misma fecha. Revisa el texto, autoriza su envío y pulsa **Extraer e investigar con Flash**. En **Ver ejecución** puedes consultar el modelo, identificador y consumo de cada llamada.

El resultado esperado para P165 es una dotación de doce operarios y un despacho de placas sin confirmar. Los cuatro trabajadores adicionales son una propuesta futura. Comprueba las citas y marca los hechos que aceptas antes de pulsar **Archivar evidencia**. El texto íntegro y los hechos locales se archivan aunque no marques ninguna sugerencia.

Flash propone hasta doce hechos sobre los seis campos descritos arriba. El servidor comprueba la referencia, la partida y la correspondencia con el texto. Reconoce enteros en palabras de cero a veinte. Puede omitir datos o interpretar mal el contexto. La lectura local sigue disponible sin enviar texto.

Cada diferencia activa una consulta local a dos gemelos según el campo. El informe muestra indicadores del cierre disponible y su versión, que pueden corresponder a otra fecha que la del acta. Si hay varias diferencias, la operación con Flash solicita además una prioridad con valores e indicadores estructurados. Si ese paso falla se mantienen las investigaciones sin prioridad. La revisión queda registrada al archivar y GRAIL vincula los roles con el documento mediante `CONTRASTA`. Jefatura resuelve las diferencias. Archivar un acta mantiene intactos los cálculos de obra.

### Versión del servidor

El pie lateral del chat muestra los primeros ocho caracteres del commit. Al pasar el cursor por el código se ve el SHA completo. El servidor lo fija al arrancar. El chat lo consulta cada minuto mientras está visible y al volver a la pestaña.

En un clon de Git, reinicia el servidor después de cambiar de commit. Para desplegar sin `.git`, usa `git archive HEAD` desde la raíz o configura `ODINIA_COMMIT` con el SHA completo del código empaquetado. El identificador incluido en el archivo exportado tiene prioridad. Sin una referencia válida aparece «Versión no disponible». Los cambios locales sin commit no se reflejan en el SHA.
