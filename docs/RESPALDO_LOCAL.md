# C2 · Copia y recuperación local de OdinIA

El respaldo cubre la cartera, las cuentas y permisos, las obras propias, los ensayos semanales y sus actas, decisiones, controles e historial. Incluye la ficha y la demo cuando existen, junto con los proyectos GRAIL vinculados a observaciones verificadas. Las observaciones pendientes se mantienen en la cola SQLite. La recuperación elimina las sesiones y las propuestas temporales de extracción. Los archivos de configuración, las claves externas y el historial del navegador quedan fuera de la copia.

## Preparar una vez

Guía para Linux, con los comandos ejecutados en la raíz del repositorio. Usa Python 3.12 en un entorno virtual. Las dependencias de GRAIL son necesarias para comprobar las observaciones que ya estaban verificadas.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r mvp/requisitos-respaldo.txt -r mvp/requisitos-grail.txt 'pyarrow==24.0.0'
.venv/bin/python mvp/respaldo.py inicializar --clave "$HOME/.config/odinia/respaldo.key"
```

La creación falla si ya existe el archivo de clave. Conserva un duplicado seguro de la clave aparte del directorio de copias. Perderla impide la recuperación. Los archivos `.odin` usan cifrado autenticado Fernet y contienen datos privados, incluidos los hashes de contraseña. Mantén la clave y el directorio fuera del repositorio, con permisos 0600 y 0700 respectivamente y bajo la cuenta que ejecuta el proceso.

## Crear y automatizar

Elige la ruta absoluta **Base de obra** que imprime el lanzador. El ejemplo usa la base nativa predeterminada. Para React puede ser `$PWD/.local/ensayos.sqlite3`. Si ambos lanzadores comparten `OBRA_DB`, usa ese mismo valor. Indica el nombre base aunque solo exista su archivo asociado `.gestion.sqlite3`. Así se conserva la cartera sin activar DEMO-01.

```sh
export OBRA_DB="$PWD/mvp/ensayos.sqlite3"
.venv/bin/python mvp/respaldo.py crear \
  --clave "$HOME/.config/odinia/respaldo.key" \
  --directorio "$HOME/RespaldosOdinIA" --conservar 7
```

Una ejecución correcta devuelve el nombre del archivo y los totales conciliados en JSON. La retención predeterminada es de siete copias válidas creadas para la misma ruta y clave. La rotación ocurre al terminar la escritura y comprobar el descifrado. Al cambiar la clave o mover la base se inicia otra serie. Gestiona las series anteriores por separado.

Para automatizar una copia diaria a las 02:15, adapta las rutas de este ejemplo de crontab a la cuenta local y revisa los errores del programador. El proyecto no instala tareas automáticamente.

```cron
15 2 * * * /ruta/odinia/.venv/bin/python /ruta/odinia/mvp/respaldo.py crear --base /ruta/odinia/mvp/ensayos.sqlite3 --directorio "$HOME/RespaldosOdinIA" --clave "$HOME/.config/odinia/respaldo.key" --conservar 7
```

El programa reserva brevemente la escritura en SQLite y usa su API de copia para incluir las transacciones confirmadas en WAL. Si GRAIL está escribiendo, falta un proyecto confirmado o se detecta una inconsistencia, la operación falla y mantiene las copias anteriores. Reintenta cuando termine la proyección. Una marca persistente de escritura interrumpida requiere que el proyector recupere primero esa obra.

La herramienta está dimensionada para el MVP. Necesita espacio temporal para las bases y proyectos en claro, en una carpeta privada transitoria, y memoria para el archivo comprimido y cifrado completo. Usa un volumen local protegido con espacio suficiente. Una copia en el mismo disco sigue expuesta a fallas físicas del equipo.

## Ensayar una recuperación independiente

Usa una carpeta **nueva** cuyo padre exista. Sustituye el nombre de ejemplo por el archivo exacto devuelto por `crear`.

```sh
.venv/bin/python mvp/respaldo.py restaurar \
  --clave "$HOME/.config/odinia/respaldo.key" \
  --copia "$HOME/RespaldosOdinIA/archivo.odin" \
  --destino "$HOME/OdinIA-recuperada"
```

Antes de publicar el destino, la herramienta comprueba la autenticidad, la integridad SQLite, las referencias, los totales del inventario y, mediante el SDK de GRAIL, el identificador exacto de cada observación confirmada en su categoría. Si falla alguna comprobación, el directorio de destino queda sin crear. La estructura restaurada usa siempre el nombre base `ensayos.sqlite3` dentro del nuevo directorio.

Para revisar la recuperación con las cuentas existentes, usa otro puerto y la ruta devuelta. La cuenta debe volver a iniciar sesión. El modo local mantiene deshabilitadas las consultas externas.

```sh
OBRA_DB="$HOME/OdinIA-recuperada/ensayos.sqlite3" .venv/bin/python iniciar.py --puerto 8772 --solo-local --grail
```

Compara el inventario antes de abrir el servidor, porque el proyector puede procesar las observaciones pendientes durante el arranque. En Mis obras, revisa una partida con actas, una decisión y su cierre.

## Prueba reproducible

```sh
cd mvp
../.venv/bin/python -m unittest -v test_respaldo
```

Las seis pruebas usan directorios efímeros. La recuperación integral crea una cartera sintética y una demo, proyecta ambas, retira los archivos originales de sus rutas y restaura en una carpeta independiente. Compara la obra y todas las entradas de memoria, incluidos sus contenidos e identificadores. Vuelve a abrir la cuenta y verifica el cierre desde el Controller. Para considerar completa la prueba se requiere que no haya omisiones.

| Evidencia sintética comprobada | Total |
|---|---:|
| Obras | 1 |
| Actas | 7 |
| Decisiones y controles | 1 de cada tipo |
| Observaciones verificadas de cartera | 21 |
| Observaciones verificadas de demo | 1 |
| Pendientes en este ensayo | 0 |

También se prueban la copia sin demo con WAL, la rotación por clave, la preservación de sesiones solo en el origen, la clave incorrecta, los permisos, el archivo truncado, la demo incompleta, una memoria ausente, el escritor activo y la negativa a sobrescribir un destino existente.
