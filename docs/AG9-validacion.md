# Evidencia y cambios de respuesta en GRAIL

## Qué conocimiento se conserva

Cada evento nuevo de la demo incluye la referencia al evento, ensayo y
conclusiones estructuradas del Controller. Entre ellas figuran la fase de
investigación, las verificaciones pendientes, la dotación propuesta y, cuando
se calcula, la variación de utilidad. La misma observación conserva las
respuestas de gemelos, las decisiones de jefatura y el resultado en plazo de
las promesas que correspondan al evento. GRAIL enlaza cada decisión con su
evento mediante la relación `RESUELVE`.

El proyecto de cada ensayo conserva su historial. Los eventos anteriores a
esta versión mantienen el resumen original. El conocimiento compartido se
construye desde campos validados de obra y el cálculo del Controller. Las
conversaciones privadas, los motivos en texto libre y los adjuntos no se
incorporan como conclusiones compartidas. Una propuesta del Controller sigue
siendo una propuesta hasta que jefatura registre la decisión.

## Ensayo con proveedor real

El 19 de diciembre de 2026 se ejecutó el chat nativo con `gpt-6.3-astra`
mediante CLIProxyAPI, GRAIL local y datos sintéticos en una base temporal.
En dos hilos independientes se preguntó qué dotación confirmaba un acta
archivada para P165. La pregunta pedía consultar GRAIL y no contenía la
cantidad de personas. El único cambio entre consultas fue archivar el acta
«P165. Terreno confirma 17 personas.» y sincronizarla.

| Cierre | Respuesta observada | Fuentes devueltas por la consulta de GRAIL citada |
| --- | --- | --- |
| v1 | sin acta [E1] [E2] | Seis archivos de origen y `eventos:1` |
| v2 | 17 personas. [E1] | Las anteriores y `eventos:2`, con el hecho de personal del acta |

La referencia identifica una llamada a la herramienta. No demuestra que el
modelo haya usado cada fila del resultado. El ensayo comprueba que la llamada
citada contiene la nueva evidencia y que cambia la conclusión. También se ensayó la pregunta sin nombrar la herramienta. En un intento, el
primer turno careció de una cita directa con evidencia de búsqueda verificada.
En otra ejecución se observó que el agente eligió buscar antecedentes,
contrastar documentos y volver a buscar antes de responder «sin acta».
Tras archivar el acta eligió buscar antecedentes y respondió «17 personas»
con la referencia [E1]. La elección de herramientas y citas puede variar.

## Reproducción

Desde la raíz, con los requisitos de GRAIL instalados y el perfil de IA
configurado, ejecutar el siguiente comando. Si el perfil se encuentra en
otra instalación, definir `OBRA_DB` con la ruta absoluta de su base para
localizar la configuración de IA. Las llamadas al proveedor pueden tener
costo. El ensayo crea y elimina su propia base de obra.

```sh
python mvp/ensayo_ag9.py --proveedor-real
python mvp/ensayo_ag9.py --proveedor-real --autonomo
```

La salida JSON contiene pregunta, modelo, respuestas y fuentes. El ensayo
falla si falta una cita verificada, si el hecho de personal no está en la
nueva evidencia o si la respuesta no cambia como se pidió. El modelo puede
variar la redacción o incumplir el formato solicitado.

Las pruebas de persistencia y aislamiento se ejecutan sin proveedor externo.

```sh
cd mvp
python -m unittest test_conocimiento
```
