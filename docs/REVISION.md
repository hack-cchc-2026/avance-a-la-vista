# Guía de revisión técnica

El [inicio de la raíz](../README.md) abre el panel React. El lanzador de `mvp/` sigue disponible para contrastar la implementación nativa en el puerto 8765 y usa una base independiente. No es necesario arrancar los dos servidores.

## Recorrido de la versión 5.5

Desde la raíz, ejecuta `python3 iniciar.py --solo-local` con Python 3.10 o superior, Node.js 22.12 o superior y npm. La primera compilación puede necesitar internet. Crea una cuenta de prueba. Usa exclusivamente ejemplos sintéticos. No se requieren credenciales de un proveedor.

### Chat de DEMO-01

1. En **Mis obras**, pulsa **Cargar datos demo**. En **Hoy** comprueba la utilidad de $43.926.426 y la entrega el 4 de septiembre. Elige una sugerencia y edítala. La consulta se envía únicamente al pulsar **Enviar** o Enter. Mayús + Enter inserta un salto de línea.
2. Abre **Odin Agent** en la barra lateral o en la navegación inferior. El borrador se conserva. Con --solo-local verifica que Enviar esté deshabilitado. Para consultar, arranca con --habilitar-proveedor y verifica que puedas enviar directamente con el modelo configurado. Para incluir las tres alternativas escribe «Compara 6, 8 y 12 personas en P165». Revisa la disponibilidad de personal y suministro antes de elegir. El caso con 12 personas proyecta $44.726.426 y entrega el 31 de agosto. Vuelve a **Hoy** y revisa la última respuesta y su fuente.
3. En un ensayo nuevo confirma el archivo 04 desde **Importar**. La pregunta de ruta debe referirse a P040. Con 8 y 12 personas la entrega permanece el 16 de septiembre. Para probar la carga múltiple, usa otro ensayo y confirma juntos 01, 02 y 03.
4. Abre las referencias de la respuesta. Cada turno requiere sesión vigente y un hilo. El servidor recupera hasta 20 turnos del mismo usuario, ensayo, hilo y cierre. Si falla el proveedor, aparece un error. Los adjuntos requieren autorización adicional para el texto y quedan fuera de la memoria conversacional del servidor.

Para reproducir la comparación con sobrecosto, restaura la base y pregunta en **Hoy** «¿Qué cambia de 8 a 12 trabajadores en P165 con un sobrecosto de materiales del 15 % en toda la obra?». El alza afecta ambas alternativas. La utilidad proyectada cambia de $12.778.961 a $13.578.961 y la entrega del 4 de septiembre al 31 de agosto. En **Odin Agent**, pregunta «Compara 6 y 8 personas en P165 sin sobrecosto». Con 6 personas se proyectan $880.000 menos y entrega el 8 de septiembre. Consultar mantiene el cierre.

### Cartera y seguimiento

1. **Mis obras → Importar CChC.** Selecciona presupuesto XLSX y programa XLSX o XML. Revisa UF, venta y distribución estimada. Descartar conserva la cartera. Confirmar crea una obra sin avance. Abre la ficha para comprobar las predecesoras, desfases y la línea base.
2. **Evolución → Nuevo ensayo → Cambio de ruta crítica.** Confirma las semanas 1 y 2 usando los ejemplos. En ELE compara un recorte de siete días con $8.019.000 pendientes. El motor proyecta cinco días de adelanto, $300.000 menos de utilidad y EST como restricción. Simular no genera una tarea.
3. **Autorizar intervención.** Con la cuenta administradora indica un responsable de prueba, meta 45 y control el 27 de enero de 2030. Marca la autorización y pulsa **Aprobar y crear tarea**. En **Revisar tarea → Actas** registra un TXT fechado el 27 de enero con dos líneas, `ELE. Avance validado 46 un.` y `ELE. Costo real 5888000 CLP.`. Selecciona el acta y valida el cierre. El resultado esperado es **cumplida**. La verificación de memoria es independiente y requiere GRAIL.
4. **Actas.** Archiva dos TXT del 28 de enero de 2030 con `ELE. Terreno confirma 8 personas.` y `ELE. Terreno confirma 12 personas.`. Solicita evidencia, registra una resolución con folio y revisa el historial. La solicitud es interna y conserva las dos fuentes.
5. **Promesas.** Registra una estimación humana opcional en una obra con corte. Al emitir se fija el pronóstico. El cierre financiero requiere otro corte, avance completo, saldo cero y comprobante. Plazo y costo se verifican por separado. En **Controller → Promesas** puedes registrar la especialidad, el rendimiento previo y la meta por hora-persona, además del material crítico y la fecha necesaria. En un corte posterior, verifica la producción y las horas con un folio. Registra los hitos de suministro. Solo la disponibilidad total confirmada determina el cumplimiento.

Para obtener el par XLSX mínimo de la prueba CChC, ejecuta desde `mvp/` este ejemplo en una terminal compatible con Bash. Los archivos se generan en una carpeta temporal nueva. Las cifras sirven para probar la conciliación y no representan una obra real.

```bash
python3 - <<'PYTHON'
from base64 import b64decode
from pathlib import Path
from tempfile import mkdtemp
from test_cchc import archivos
destino = Path(mkdtemp(prefix="ejemplo-cchc-"))
ejemplo = archivos()
for k in ("presupuesto", "programa"):
    (destino / (k + ".xlsx")).write_bytes(b64decode(ejemplo[k]))
print(destino)
PYTHON
```

## Selección de base con OBRA_DB

El panel integrado abre la dirección [127.0.0.1:8771](http://127.0.0.1:8771/) y toma por defecto `.local/ensayos.sqlite3`. El lanzador nativo conserva `mvp/ensayos.sqlite3` en el puerto 8765. Ambos informan la ruta de la base, de la cartera y de las memorias en la terminal antes de atender solicitudes. Si existe otra instalación en la ruta predeterminada alternativa se muestra un aviso.

Si ya hay dos bases, detén los servidores y elige la ruta de la base de obra cuya cartera vas a utilizar. Ningún lanzador fusiona sus datos. Desde la raíz, en Bash o Zsh, para usar la del panel integrado en ambos lanzadores puedes ejecutar lo siguiente.

```bash
export OBRA_DB="$PWD/.local/ensayos.sqlite3"
python3 iniciar.py --solo-local
# Tras detener el primero con Ctrl+C
python3 mvp/iniciar.py
```

Para usar la instalación nativa selecciona en cambio `export OBRA_DB="$PWD/mvp/ensayos.sqlite3"`. La ruta debe ser absoluta. En PowerShell se puede usar `$env:OBRA_DB = Join-Path $PWD '.local/ensayos.sqlite3'`. No apuntes a la base terminada en `.gestion.sqlite3`. Al cambiar de puerto se inicia sesión de nuevo.

Junto a `obra.sqlite3` se conserva `obra.sqlite3.gestion.sqlite3`. La memoria se guarda bajo `.grail/obra.sqlite3/` y `.grail/obra.sqlite3.gestion.sqlite3/`. Conserva el conjunto al respaldar la instalación apagada. El lanzador React da prioridad a `--bd-prueba` sobre la variable de entorno, exige una ruta nueva sin memoria previa, reserva los puertos 18xxx y bloquea los proveedores en esas pruebas.

## Entorno y datos

- El panel compilado se sirve desde `frontend/dist/`. Por defecto el estado del lanzador integrado se almacena bajo `.local/` en la raíz. Las cuentas, la sesión y los ensayos no se incluyen en Git.
- La demo usa exclusivamente los 30 archivos públicos de [DEMO-01](../mvp/demo/). El motor comprueba sus huellas al activar la obra. Los cortes semanales se cargan en orden en una obra separada.
- La ruta `/operacion` abre la vista del motor para seguimiento, investigaciones, carga semanal y Controller ejecutivo. El enlace **Ver semanas** de una obra conserva la selección. La pantalla de seguimiento devuelve a la cartera mediante el logotipo. Los ensayos semanales se modifican desde sus cortes.
- Los proveedores están apagados al iniciar. Para una prueba voluntaria consulta la [configuración del motor](../mvp/README.md#controller-de-obra-y-proveedores-compatibles-con-openai), guarda únicamente los perfiles necesarios en `mvp/.local/proveedores.json`, configura las credenciales en el entorno del servidor y arranca con `python3 iniciar.py --habilitar-proveedor`. Nunca incluyas claves en Vite ni en el navegador. Las consultas y documentos autorizados pueden salir del equipo. Usa solo datos sintéticos.
- Para la memoria opcional instala [los requisitos de GRAIL](../mvp/requisitos-grail.txt) en un entorno virtual con Python 3.12. Arranca con `python3 iniciar.py --grail`. La primera ejecución puede requerir red para descargar recursos del proveedor de tokenización. La demo y la cartera usan procesos independientes.
- El [modelo de plazo de DEMO-01](../mvp/README.md#instalar-el-modelo-sintético-opcional) se instala aparte. El índice por obra usa las verificaciones de esa obra. Una muestra insuficiente deja la estimación pendiente.

## Comprobación de la compilación

`frontend/dist/huella.json` registra los archivos de entrada y salida. La instalación precompilada incluye las fuentes, los scripts, los 12 CSV, la configuración y las dependencias declaradas. Si se mantienen intactos, puede ejecutarse con Python sin instalar Node. Una reconstrucción usa el archivo de bloqueo actualizado y necesita npm. Si la compilación falla, el servidor se detiene. Se puede forzar con `python3 iniciar.py --compilar`.

Con Node disponible, desde la raíz, `python3 -B pruebas/arranque.py` prueba en una carpeta temporal ambos lanzadores con una base de prueba, el nuevo arranque, los cambios de fuentes y de lockfile y el bloqueo de una compilación inválida.

## Pruebas

Para replicar el flujo de GitHub, sigue la [guía de pruebas automáticas](PRUEBAS_CI.md), incluidas las dependencias de GRAIL y respaldo. Para una comprobación básica, desde la raíz, con Python 3.12, ejecuta las pruebas del motor. Los casos con dependencias opcionales se omiten si faltan esas dependencias.

```bash
cd mvp
python3 -m unittest discover
cd ..
```

Para comprobar también el modelo, instala en el entorno virtual las dependencias de `confiabilidad/requirements.txt` y ejecuta `python3 -m unittest discover` desde `confiabilidad/`.

Para el frontend, desde la raíz sigue estos pasos.

```bash
cd frontend
npm ci --include=dev --ignore-scripts
npx playwright install chromium
npm test
```

El ejecutor compila, verifica contrastes y lanza once recorridos con Chromium. Cada uno crea un servidor local, un administrador de prueba y una base temporal. La carpeta de capturas es `.local/pruebas/`. Se pueden indicar un ejecutable de Chrome con la variable `CHROME` y un intérprete con `PYTHON`. Reserva los puertos 18885, 18892–18896, 18898, 18899, 18901–18903. Las reglas locales usan el motor. Las respuestas de Flash están simuladas.

| Prueba | Comprobación |
|---|---|
| `chat55` | Hoy, Odin Agent, envío bloqueado sin proveedor, borrador compartido, IA simulada, rechazo de respaldo local, historial y descarga de evidencia |
| `integracion54` | Chat local, importación CChC, autorización, actas, resolución, pronóstico humano y cierre financiero |
| `intervencion53` | Dos cortes, simulación de ELE, aviso de edición sin corte, revisión obsoleta y evidencia sin gastos |
| `decision53` | Origen de las cifras, comprobante de Bodega, respuesta interrumpida, recuperación sin duplicar y rechazo |
| `evolucion52` | Tres casos semanales, 12 cortes, informe de obra propia, bloqueo de CSV obsoleto, Flash simulado y contraste opcional con GRAIL |
| `espacio51` | Chat lateral, borradores, desglose, P040, dos ensayos, cuatro cortes, regreso a la obra e investigación nativa |
| `agentes18` | Dos obras, contradicción de actas, permisos y edición concurrente |
| `v5` | Cuentas, catálogo, cálculo de escenarios, archivo y permisos de lectura |
| `recorrido` | Carga múltiple, cambio de dotación, decisiones, control y conflictos |
| `chat` | Eventos, autorización por documento, trazas e historial |
| `interfaz` | Teclado, tacto emulado, movimiento reducido y diez vistas en cinco tamaños |

Tras compilar, `npm run pruebas -- espacio51` ejecuta un recorrido breve. Con los opcionales ya instalados, `npm run pruebas -- --grail --indice evolucion52 v5 recorrido` comprueba memoria e índice.

## Alcance de la revisión

En Mis obras se pulsa **Cargar datos demo** para activar voluntariamente la obra de ejemplo. A partir de entonces aparece **Abrir demo**. El comparador P165 se limita a DEMO-01. Evolución recibe el historial por revisión de las obras propias y los ensayos semanales.

## Desarrollo

Para iterar en React deja el servidor integrado abierto en 8771. Desde `frontend/` ejecuta `npm run dev` y abre [Vite local](http://127.0.0.1:5173/). Al terminar, recompila con `npm run build`. El archivo de bloqueo fija las dependencias. Las rutas del motor se describen en [INTEGRACION.md](../mvp/INTEGRACION.md) y el diseño de memoria en [ARQUITECTURA.md](ARQUITECTURA.md).

## Aceptación nativa del Charter

Con Python 3.12, Playwright para Python y Chromium, ejecuta desde la raíz de esta distribución en una carpeta de resultados nueva.

```sh
python3 -B pruebas/aceptacion_charter.py .local/charter-v55 --copia-local --verificador "Ensayo local"
```

Puedes indicar el navegador instalado en `CHROME`. El guion toma una copia temporal del motor y sus recursos y espera la URL después de las rutas de base. En un clon, omitir `--copia-local` prueba el commit de HEAD mediante una exportación Git. La ejecución local se distingue por el campo de commit vacío si la copia no contiene una identidad de exportación. Los [resultados de v5.4](p165/v53/charter/resultados.json) están separados del registro original de #30.

## Comparación de cartera y decisión de la demo

- La lectura de `POST /api/gestion/ejecutivo` usa un objeto vacío, sin crear una pregunta en el historial. El panel comprueba cuenta, obra y revisión. En la vista histórica se conserva la investigación de ese corte. La recomendación actual se muestra al volver al último corte.
- `POST /api/gestion/simular` recibe obra, revisión, partida, fuente, caso si lo hay, reducción y nuevo total pendiente. El motor determina los límites, recalcula y devuelve tanto el cambio como el valor proyectado. Un 409 obliga a actualizar el plan.
- En DEMO-01, `POST /api/accion` incluye la propuesta y el identificador de decisión. Al perder una respuesta, reintenta desde el mismo diálogo. La interfaz comprueba la coincidencia del recibo. Un motivo distinto con el mismo identificador produce conflicto. Reiniciar la demo abre otro ensayo.

Para repetir las comprobaciones adicionales con el modelo y GRAIL, instala los componentes opcionales en una copia de pruebas independiente. Desde `frontend/` ejecuta `npm run pruebas -- --grail --indice intervencion53 evolucion52 v5 recorrido` después de compilar.

## Verificación de GRAIL después de un despliegue

El servicio del panel usa el lanzador de la raíz. Comprueba en el gestor del servicio el ejecutable, los argumentos y el directorio de trabajo reales. Si se omite `--grail`, el proyector local queda desactivado. La cola de SQLite puede conservar eventos sin verificar aunque los datos del cierre sigan disponibles.

1. En la copia de despliegue, ejecuta `git fetch origin main`, `git status --short` y `git rev-parse HEAD origin/main`. Usa un árbol limpio de la revisión publicada aprobada y comprueba con `git merge-base --is-ancestor HEAD origin/main` que pertenece a la rama. Guarda el SHA completo. Si usas un paquete, genera el archivo con `git archive` de esa revisión. Comprueba que no se esté heredando un valor obsoleto de `ODINIA_COMMIT`.
2. En el entorno de Python 3.12 del servicio, instala `python -m pip install -r mvp/requisitos-grail.txt` y valida `python -m pip check`. Conserva la base, los permisos, el puerto y la configuración autorizada del proveedor. Añade `--grail` al comando de inicio existente y reinicia el servicio. Evita iniciar otro escritor sobre la misma base.
3. Desde una sesión autorizada, abre `/api/version`. Comprueba que `commit` coincide con el SHA completo, `grail` es verdadero y `grail_estado` indica `activo`. Si indica `recuperando`, comprueba los registros de ambos escritores. Si la consulta devuelve 401, inicia sesión antes de evaluar el estado.
4. En **Archivo → Explorar GRAIL** de la demo sintética, pulsa **Actualizar** y confirma las seis fuentes y todos los eventos verificados. El estado activo solo acredita que los procesos están en ejecución. En Odin Agent consulta los costos real, pendiente y final de P019, el respaldo de la dotación de 12 personas y el ranking de sobrecostos. Contrasta cada cifra con su ficha y cada referencia con su fuente. Registra por separado cualquier fallo de cálculo o de citas.
5. Conserva como evidencia el SHA, la hora, los recuentos y los resultados de las tres consultas sintéticas, sin cookies ni claves. Si la revisión no coincide o la cola permanece detenida, informa el despliegue como pendiente de verificación.

Para comprobar el comportamiento local usa `(cd mvp && python -m unittest test_bloqueos test_suficiencia test_supervisor_grail test_paginacion_grail)` y `(cd frontend && npm run build && npm run pruebas -- v5 chat && npm run pruebas -- --grail v5)`. Con el proyector desactivado, el chat informa «Memoria documental desactivada» cuando necesita evidencia sin verificar. Mantiene las fuentes verificadas y puede acudir a otras herramientas autorizadas.
