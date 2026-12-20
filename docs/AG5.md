# AG5 · Memoria privada del diálogo

El agente puede retomar una conversación usando la pregunta, la respuesta visible y los supuestos y referencias del turno anterior. Una simulación conserva su carácter hipotético. El agente debe volver a comprobar las fuentes antes de usar una afirmación histórica como evidencia.

## Integración del servidor

El módulo `mvp/memoria_chat.py` trabaja con una ruta SQLite de la instalación y cinco valores de ámbito. El servidor obtiene el usuario de la sesión, verifica su acceso a la obra y determina el ensayo y la versión del cierre vigente. El cliente identifica el hilo con un UUID. El identificador de la demo es 0.

1. Llamar a `leer(db, **ambito)` al inicio del turno. Intercalar los mensajes devueltos después de las instrucciones del agente y antes de la nueva pregunta. El historial solo puede aportar roles `user` y `assistant`.
2. Ejecutar las herramientas con los permisos actuales. Las referencias históricas permiten localizar fuentes y resultados, pero no autorizan su lectura. No presentar cifras anteriores como vigentes sin comprobarlas.
3. Volver a comprobar la sesión y la revisión después de consultar al modelo. Llamar a `guardar(db, **ambito, pregunta=..., respuesta=..., supuestos=..., referencias=...)` únicamente si el turno terminó correctamente y está autorizado para reutilizarse. Los dos últimos campos son listas de textos. Usar identificadores de fuentes, sin volcar las salidas de herramientas.
4. Llamar a `borrar(db, **ambito)` cuando se elimina la conversación de ese cierre. Devuelve la cantidad de pares eliminados. Si el hilo atraviesa varios cierres, cada ámbito se gestiona por separado.

Mantener las conversaciones privadas fuera del contexto enviado a un proveedor externo sin consentimiento. Omitir turnos con adjuntos o contenido sensible. El almacén descarta patrones comunes de credenciales y trazas, pero no puede identificar secretos arbitrarios ni conocer la procedencia de una frase. Nunca pasar archivos, fragmentos originales de documentos, mensajes internos, claves o razonamiento privado. Si un turno incumple los límites o contiene un patrón sensible, `guardar` devuelve `False` y no escribe ese par.

## Persistencia y límites

El primer turno válido crea `.local/<nombre de la base>.chat.sqlite3` junto a la base de la instalación. En Unix, el archivo se crea con permisos 0600. La información está en texto claro en ese archivo local. No forma parte de los eventos de obra, las proyecciones de GRAIL ni las copias operacionales de obra. Para reutilizar una ruta con una instalación distinta debe retirarse también su archivo de chat.

Se conservan los últimos 20 turnos por ámbito y como máximo 200 por usuario en la instalación. El contexto recuperado ocupa hasta 24.000 caracteres en pares completos, desde el más antiguo al más reciente. Cada pregunta admite 800 caracteres, cada respuesta 12.000, hasta 24 supuestos de 512 caracteres y hasta 64 referencias de 256 caracteres, siempre dentro del máximo conjunto del contexto.

## Comprobación

Desde `mvp/`, ejecutar `python -m unittest -v test_memoria_chat`. La suite utiliza bases temporales sin acceso a proveedores ni a las obras de la instalación.

La lectura vuelve a validar cada par con los mismos límites de escritura. Si una fila antigua contiene JSON dañado, metadatos con roles, texto reservado o caracteres Unicode inválidos, se omite el turno completo. Las filas omitidas permanecen disponibles para el borrado del hilo. La lista opcional `ultimos_supuestos` se vacía en cada lectura y solo recibe los supuestos más recientes disponibles en el ámbito solicitado.

Para comprobar también la integración, ejecutar `python -m unittest -q test_memoria_chat test_contrato_escenario test_chat test_resguardo` desde `mvp/`. Las pruebas de memoria incluyen una lectura desde un proceso nuevo y la reutilización de la lista después de cambiar de revisión y borrar el hilo.
