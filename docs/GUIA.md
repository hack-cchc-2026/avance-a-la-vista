# Guía de instalación, ensayos y desarrollo de OdinIA

[Presentación del proyecto](../README.md) · [Historial y PR originales](../HISTORIAL.md) · [Arquitectura](ARQUITECTURA.md) · [Correcciones del Controller](AG19.md) · [Revisión del material de ChatGPT](REVISION_CODIGO_GPT.md)

Los comandos se ejecutan desde la raíz del repositorio salvo indicación expresa. Para reproducir el ejemplo del README, abre el panel integrado y sigue el [recorrido de revisión](#recorrido-de-revisión).

## Panel integrado P165 v5.6

[Recorrido de referencia de la versión anterior (5.5)](REVISION.md#recorrido-de-la-versión-55) · [Pruebas automatizadas](REVISION.md#pruebas)

El acceso muestra Plano flotante sobre blanco. El símbolo se mantiene estático cuando el navegador no ofrece WebGL2 o se prefiere reducir el movimiento. La instalación desde Git compila el frontend al primer arranque.

**¿Conviene reforzar una cuadrilla para recuperar plazo?** OdinIA compara la utilidad y la entrega proyectadas, identifica qué partida condiciona el término y reúne los respaldos para que jefatura decida. Los ejemplos son sintéticos y los importes están en CLP sin IVA.

### Probar el panel

Necesitas Python 3.10 o posterior con SQLite y, para compilar el frontend, Node.js 22.12 o posterior con npm. Desde la raíz del paquete ejecuta lo siguiente.

```bash
python3 iniciar.py
```

En Windows, abre `iniciar.bat` o ejecuta `py -3 iniciar.py`. El lanzador comprueba la huella de las fuentes, archivos compilados, recursos y dependencias. Si coinciden, basta Python. Si faltan archivos o cambiaron las fuentes, necesita Node y npm para reconstruir el panel. Para forzar la compilación usa `python3 iniciar.py --compilar`.

1. Abre [OdinIA local](http://127.0.0.1:8771/) si el navegador no se abre solo. Deja la terminal abierta.
2. Crea la primera cuenta administradora con una contraseña exclusiva de al menos 12 caracteres. No existe un usuario inicial compartido.
3. En **Mis obras**, pulsa **Cargar datos demo**. En accesos posteriores, el botón dice **Abrir demo**.
4. Comprueba que aparecen **$43.926.426**, entrega **4 de septiembre de 2030** y **8 personas**. La demo ya incluye 200 partidas, 22 tablas y 7 ejemplos. No requiere importar un ZIP.

La demo se carga solo al pulsar el botón. Para empezar por las tendencias, abre **Evolución → Nuevo ensayo**. Las obras propias y los ensayos semanales funcionan antes de cargar DEMO-01. El comparador de 6, 8 y 12 personas es exclusivo de P165 en DEMO-01.

La terminal identifica la base en uso. Por defecto React utiliza `.local/ensayos.sqlite3` y el arranque nativo usa `mvp/ensayos.sqlite3`. Para conservar la misma cartera en ambos, consulta [Selección de base con OBRA_DB](REVISION.md#selección-de-base-con-obra_db).

Si el puerto está ocupado, usa `python3 iniciar.py --puerto 8772`. Para detener el servidor pulsa Ctrl+C. Está limitado a la máquina local. Utiliza únicamente datos de prueba.

### Conversar con Odin Agent

En **Hoy**, usa el campo **Pregunta a Odin Agent** debajo de la utilidad y la entrega. Elige **Comparar dotaciones**, ajusta la pregunta y envíala. En móvil, abre **Odin Agent** para ver todas las sugerencias. La respuesta y las fuentes aparecen en la misma vista. Abre **Odin Agent** justo después de **Hoy** para continuar con el mismo borrador, consultar el historial o adjuntar una planilla. El acceso superior abre el panel lateral cuando hay espacio.

Para enviar una consulta desde **Hoy** o **Odin Agent**, habilita el proveedor al arrancar. Al pulsar **Enviar**, OdinIA usa el modelo elegido por el administrador. Compartir el texto de un acta sigue requiriendo autorización. El agente consulta las herramientas de la obra y cita cada resultado. Pulsa una referencia para revisar sus datos. Sin proveedor puedes explorar el cierre, importar archivos y comparar escenarios desde **Decisión**. El chat permanece deshabilitado. Usa datos sintéticos.

### Recorrido de revisión

En **Hoy**, abre **Ver desglose del impacto** y luego **Comparar escenarios**. Consultar las alternativas conserva el cierre activo. Al simular una nueva dotación se reinician los respaldos correspondientes. Comienza cada fila de la tabla con **Nuevo ensayo → Restaurar base**.

| Caso de DEMO-01 | 8 personas | 12 personas | Diferencia de utilidad |
|---|---|---|---|
| Base del 15 de abril | $43.926.426 · 4 sep | $44.726.426 · 31 ago | +$800.000 |
| Importar y aplicar 01 + 02 + 03 | $41.376.426 · 7 sep | $42.176.426 · 3 sep | +$800.000 |
| Importar y aplicar 04 | $38.526.426 · 16 sep | $37.526.426 · 16 sep | −$1.000.000 |

- **Decisión y control.** En el caso base, abre **Consultar a Terreno**. Registra referencias simuladas para personal, materiales, fabricación y atribuciones. En **Decisión → Jefatura**, revisa el escenario, aprueba o rechaza y escribe un motivo. Revisa la bitácora. Si se aprueba, registra el control de 268 m² frente a la meta de 270 m².
- **Carga múltiple.** En **Importar**, elige el ejemplo de carga múltiple. Revisa la vista previa antes de confirmar. En **Hoy** despliega la partida P165 y pasa de 8 a 12 personas. Se recuperan cuatro días y quedan tres de atraso.
- **Cambio de ruta.** Tras confirmar el ejemplo 04, P040 determina la fecha. Compara las 12 personas en **Decisión**. La aplicación muestra el costo adicional y bloquea el refuerzo que no recupera días.
- **Evidencia.** En el chat adjunta y archiva por separado las dos actas de [demo-documental](../mvp/demo-documental/) con fecha 2030-04-15. Revisa en **Archivo** las diferencias de personal y materiales. La revisión humana resuelve la discrepancia.

### Consultar y comparar en una obra propia

1. En **Mis obras** crea una obra con partidas o [importa el presupuesto y el programa CChC](../pruebas/importacion-b1/README.md). Usa datos sintéticos. Abre la obra para ver **Hoy** y revisa el costo directo en **Análisis**. Las secciones disponibles dependen de los datos de cada obra.
2. En **Consultar a Odin Agent** o **Odin Agent** elige una partida. Puedes preguntar por costos, avance y plazos de toda la obra. El historial de conversación es privado por cuenta, obra y partida. Antes de enviar revisa el modelo y el aviso de datos compartidos. Compartir texto de actas es opcional por consulta. Si se interrumpe la respuesta, pulsa **Actualizar** para comprobar si quedó registrada.
3. En **Partidas**, como editor o administrador, pulsa **Registrar oferta** en una partida pendiente. Indica una referencia, el costo total por ejecutar en CLP y la duración total en días corridos desde el inicio de la partida. El plazo incluye los días transcurridos al corte.
4. Abre **Decisión** para comparar cada oferta con el plan de esa revisión. La proyección recalcula dependencias, fecha de entrega y utilidad. Conserva los costos reales y gastos generales sin agregar penalizaciones. Una oferta no modifica el programa, aprueba gastos ni crea tareas. Guardar una nueva ficha inicia otra comparación. Archivar y restaurar conserva las ofertas.

Para vigilancia y ensayos semanales abre **Seguimiento y cortes semanales**. El [guion de cuatro semanas](../pruebas/cortes-semanales/README.md) usa otra obra y sus propios CSV. En esa misma vista, **Controller ejecutivo** permite comparar las obras y consultar los informes diarios.

### Alcance técnico

Esta copia combina el frontend React, TypeScript y Tailwind con el [motor de OdinIA de la rama oficial](../mvp/). La interfaz P165 y la vista nativa de seguimiento comparten sesión y API. Los cálculos, permisos, control de versiones y escrituras se resuelven en Python.

| Carpeta o archivo | Contenido |
|---|---|
| [iniciar.py](../iniciar.py) | Arranque integrado y comparación de alternativas con el motor |
| [frontend](../frontend/) | Panel, marca Plano flotante, paleta Amber Slate, pruebas y [licencias de terceros](../frontend/LICENCIAS.txt) |
| [mvp](../mvp/) | Motor, API, cuentas, Controller, datos sintéticos y panel de seguimiento |
| [confiabilidad](../confiabilidad/) | Experimento de predicción del plazo |
| [pruebas](../pruebas/) | CSV de cortes semanales y ensayo de memoria |
| [Guía técnica](REVISION.md) | Entorno de desarrollo, validación reproducible y opciones |

**El servidor arranca en modo local por defecto.** Se puede evaluar la demo, registrar documentos y consultar las reglas sin claves. El chat generativo y la extracción requieren habilitar un proveedor. Las llamadas externas pueden generar costos. El chat de obra muestra el modelo antes de enviar. El consentimiento se reinicia al cambiar de cierre o recargar. GRAIL y el índice de la demo son opcionales. Las cifras son proyecciones y la aprobación de jefatura se simula.

### Configurar el modelo de IA

En la cartera, abre **Configuración** como administrador. Desde una obra también puedes abrir el menú de tu cuenta y elegir **Configuración de OdinIA**. El panel integrado necesita el argumento `--habilitar-proveedor` al iniciar. El modo `--solo-local` impide usar esta conexión.

1. Comprueba el perfil actual. El perfil inicial usa la entrada `deepseek` de `mvp/.local/proveedores.json` y la variable que indica `clave_env`. El lanzador debe cargar esa variable antes de iniciar OdinIA.
2. Para probar otro modelo de la misma API deja el bearer vacío. Para otro proveedor introduce su URL base compatible con OpenAI y su propio token. Se exige HTTPS salvo para servicios en este equipo.
3. Pulsa **Cargar modelos** para consultar `GET /v1/models` o escribe el ID. El catálogo puede incluir modelos sin soporte para chat. **Probar conexión** solicita una respuesta JSON sin enviar información de la obra. La prueba puede tener costo.
4. **Guardar y activar** cambia el perfil predeterminado de todas las obras para las próximas llamadas. Hay un perfil activo a la vez. **Restaurar perfil inicial** retira la personalización. Los perfiles con otros nombres siguen disponibles donde se admite elegir el proveedor.

El bearer existente queda en el entorno si solo cambias de modelo. Para almacenar uno nuevo instala `python -m pip install -r mvp/requisitos-respaldo.txt` en el entorno del servidor. OdinIA guarda la configuración en `.local/<nombre de la base>.ia.sqlite3` junto a la base de obra y cifra los tokens nuevos con una clave en `.local/<nombre de la base>.ia.key`. Protege ambos archivos. Quien disponga de ambos puede recuperar la credencial. Los respaldos de obra excluyen estos archivos. Para migrar a otro equipo, configura allí el proveedor de nuevo.

## Ensayos y ejemplos

[Guion de presentación](ENSAYO_A6.md) · [Evidencia con Flash y reglas locales](../pruebas/ensayo-a6/README.md) · [Generar respaldo local](../pruebas/respaldo_a6.py)
[Importar presupuesto y programa CChC desde Mis obras](../pruebas/importacion-b1/README.md)

[Solicitar evidencia y resolver contradicciones en el Controller](../pruebas/evidencia-b2/README.md)

[Autorizar una intervención y verificar su resultado](../pruebas/decisiones-b3/README.md)

[Registrar y contrastar pronósticos de plazo](../pruebas/validacion-b4/README.md)

[Evaluar el presupuesto y verificar el costo final](../pruebas/validacion-b5/README.md)

[Medir productividad por especialidad y unidad](../pruebas/validacion-b6/README.md)

[Verificar disponibilidad de materiales por promesa](../pruebas/validacion-b7/README.md)

Controller digital de obra del equipo Avance a la Vista para la Hackatón CChC 2026. Ayuda al dueño a contrastar una promesa de recuperación con el avance validado, la fecha probable de entrega y la utilidad proyectada.

[Probar el controller proactivo con los cuatro gemelos](../mvp/README.md#investigación-de-h05).

## Iniciar y configurar la obra con la interfaz nativa

Desde `mvp/` ejecuta `python3 iniciar.py` y abre [OdinIA local](http://127.0.0.1:8765/). Crea la primera cuenta administradora en tu equipo. En **Mis obras** puedes comenzar desde cero o pulsar **Cargar datos demo**. En **Usuarios** asigna los roles y las obras disponibles para cada persona. La [guía local](../mvp/README.md#abrir-en-el-notebook-del-equipo) explica los cálculos y el alcance de cada rol.

Abre el [Controller ejecutivo de cartera](../mvp/README.md#controller-ejecutivo-de-cartera) para decidir qué obra atender primero y consultar la evidencia. Desde el [historial privado y los informes diarios](../mvp/README.md#memoria-ejecutiva-e-informes-diarios) puedes retomar una obra o ver cómo cambiaron sus alertas, costos y plazos. En las obras guardadas abre [Controller multiobra](../mvp/README.md#controller-multiobra) para consultar los gemelos de una partida, revisar la extracción de actas con Flash y seguir promesas de término. El Controller investiga riesgos en segundo plano y calcula un índice experimental de plazo cuando hay suficientes verificaciones en la obra y el modelo supera la prueba temporal. Para activar la sincronización independiente de cada proyecto inicia con `python3 iniciar.py --grail`.

## Cómo contribuir

El repositorio oficial es [hack-cchc-2026/avance-a-la-vista](https://github.com/hack-cchc-2026/avance-a-la-vista). La rama de integración es `main`. Trabajamos en ramas propias y enviamos los cambios por PR. Fernando (@fsmw) revisa los PR del equipo.

1. Clona el repositorio oficial con `git clone https://github.com/hack-cchc-2026/avance-a-la-vista.git`. Si ya tienes una copia, verifica que `git remote get-url origin` apunte al repositorio oficial.
2. Con el árbol limpio, ejecuta `git fetch origin` y `git switch --no-track -c feat/mi-cambio origin/main`.
3. Revisa el diff, ejecuta las pruebas, confirma tus cambios y sube la rama con `git push -u origin HEAD`. Excluye credenciales, bases locales y datos privados. Si solo tienes acceso de lectura, sube la rama a tu fork.
4. Abre el PR hacia `hack-cchc-2026/avance-a-la-vista:main`. Documenta cómo reproducir y probar el cambio. Solicita revisión a @fsmw y espera la aprobación antes de integrar.
5. Fernando integra con **Create a merge commit** para conservar el historial. Para el siguiente cambio, parte de `origin/main` actualizado.

**Revisión de cambios.** [CODEOWNERS](../.github/CODEOWNERS) designa a @fsmw para todos los archivos. Los demás integrantes deben trabajar en ramas, abrir un PR y esperar su aprobación. Si agregan cambios después de la revisión, deben solicitarla nuevamente. Antes de integrar, hay que resolver las conversaciones pendientes. Fernando puede integrar sus propios PR sin autoaprobarlos. El equipo debe evitar el push directo a `main`, el push forzado y la eliminación de la rama.

La asignación de revisor y la protección de rama se configuran por separado. El estado de las restricciones de GitHub se puede consultar en [las reglas de main](https://github.com/hack-cchc-2026/avance-a-la-vista/rules?ref=refs%2Fheads%2Fmain).

## Plan vigente

| Responsable | Trabajo |
| --- | --- |
| Fernando (@fsmw), con apoyo de Codex | Desarrollo principal, arquitectura, motor, API, GRAIL, integración y despliegue. Fernando conserva la decisión de aprobación. |
| Francisco | Interfaz web, importación, vista previa, decisión y bitácora. |
| Patricio | Validación independiente de costos y fechas, prueba sorpresa y acta de ensayo. |

Este plan sustituye las asignaciones de documentos y ramas anteriores. WhatsApp queda como opción si alcanza el tiempo.

## MVP 0.2 y arquitectura objetivo

El MVP local usa Python y SQLite. El jurado puede rectificar una partida, previsualizar un lote CSV/XLSX y confirmar o descartar el cambio. La referencia sintética DEMO-01 con ocho personas proyecta una utilidad de $43.926.426 CLP y entrega el 4 de septiembre de 2030.

- El motor calcula costos, ruta crítica y escenarios. La aplicación conserva las rectificaciones y decisiones por versión. La jefatura autoriza cada acción.
- GRAIL vincula las fuentes de origen de la demo con los eventos de cada ensayo. El agente contrasta esos antecedentes con el cierre vigente y cita las herramientas que consultó.
- El [Controller](../mvp/README.md#controller-de-obra-y-proveedores-compatibles-con-openai) admite proveedores compatibles con OpenAI `/v1`. El [agente](AG8.md) elige herramientas de lectura y simulación. El servidor comprueba permisos, cifras y citas. Sin proveedor siguen disponibles los indicadores y los filtros.
- El despliegue previsto es un VPS Ubuntu con respaldo local. El servidor de demostración debe permanecer en localhost.

## Datos y credenciales

El conjunto sintético autorizado de DEMO-01 se versiona en `mvp/demo/` junto con sus siete ejemplos. Mantén los demás archivos de obra, ZIP, bases SQLite, memoria local de GRAIL, credenciales y archivos `.env` fuera de Git. Usa datos sintéticos identificados como tales. Revisa siempre el contenido de `git diff --cached` antes de confirmar.

## Índice de confiabilidad de la promesa

**OdinIA usa aprendizaje supervisado para generar el índice de confiabilidad.** La primera versión estima, en una escala de 0 a 100, la probabilidad de que el alcance prometido se acepte a más tardar en la fecha comprometida. Se evalúa una promesa concreta con los antecedentes disponibles al emitirla. El índice es independiente de la utilidad conservada y de la evaluación de las personas.

La demo usa compromisos y resultados sintéticos para probar el entrenamiento y la calibración. La demo distingue estos experimentos de las reglas de factibilidad. Solo publicaremos probabilidades operativas después de validarlas con cierres reales independientes.

## Ejecutar el MVP con GRAIL

Para el panel integrado, ejecuta desde la raíz `python3 iniciar.py --grail` con los [requisitos de GRAIL](../mvp/requisitos-grail.txt) instalados. Para la interfaz nativa, desde `mvp/`, sigue la [guía local del MVP](../mvp/README.md) para iniciar con `python3 iniciar.py --grail` y activar la demo desde la cartera. En **Bitácora** puedes consultar las observaciones verificadas del ensayo actual. La [arquitectura](ARQUITECTURA.md) describe las siguientes etapas de integración.

En **Archivo → Explorar GRAIL** elige una partida y pulsa **Consultar evidencias**. La demo incorpora seis fuentes sintéticas al activar la sincronización y cargar la demo. El contador de documentos archivados incluye las actas guardadas y las planillas aplicadas. Las fuentes de origen y los eventos tienen contadores propios. Si hay más resultados, usa **Siguiente** o **Anterior**. El [detalle de cada página](E250-08.md) distingue límites de lectura, permisos, actas sin hechos y eventos pendientes.

Si quedan eventos pendientes, la consulta puede recuperar antecedentes históricos con la última versión verificada. Mientras se escribe el índice se protege la lectura. En la cronología del chat puedes distinguir una búsqueda sin coincidencias de una verificación pendiente y comprobar si la respuesta citó esa consulta. Consulta el [ensayo antes y después de archivar un acta](AG9-validacion.md).

### Registro de promesas

Abre [Promesas](http://127.0.0.1:8765/demo#promesas) con el servidor local activo. El MVP registra el saldo comprometido, conserva las condiciones de emisión y compara la fecha prometida con el acta de aceptación. El [modelo local opcional](../mvp/README.md#instalar-el-modelo-sintético-opcional) estima un índice experimental de plazo para casos sintéticos compatibles. La exportación de ejemplos verificados no modifica el modelo.

### Gemelos digitales de obra

En [Gemelos](http://127.0.0.1:8765/demo#gemelos) puedes consultar una partida desde Dirección, Administración, Terreno y Bodega. Cada rol muestra sus datos, una comprobación y la fuente. En P165 puedes registrar respuestas simuladas vinculadas a la decisión de refuerzo. El controller admite preguntas como «¿Qué reportan los cuatro gemelos de P165?» o «¿Qué material falta en Bodega para P165?». Consulta la [guía de ensayo](../mvp/README.md#gemelos-de-obra).
