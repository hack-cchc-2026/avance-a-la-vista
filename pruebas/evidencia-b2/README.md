# B2 · Solicitudes de evidencia por partida

En **Mis obras → Controller**, abre una partida. Los administradores y editores asignados pueden registrar actas y resolver diferencias. Los lectores pueden consultar el historial. El registro es interno, sin envíos por correo o WhatsApp.

## Recorrido reproducible

1. Crea un ensayo de cuatro semanas, entra en **Consultar Controller** y selecciona EST. En **Registrar documento** usa el 10 de enero de 2030 para todos los archivos.
2. Archiva dos TXT independientes. Escribe en el primero `EST. Terreno confirma 8 personas.` y en el segundo `EST. Terreno confirma 12 personas.`
3. Comprueba que aparecen ambas citas con número de evento, archivo, fragmento y línea. Pide a Jefatura de terreno la lista de asistencia firmada. [Ver solicitud](b2-1.png).
4. Registra el folio 34 y una decisión fundada en las ocho firmas verificadas. Comprueba que la alerta desaparece y se conserva el autor y la fecha UTC de ambas acciones. [Ver resolución](b2-2.png).
5. Al registrar un TXT con `EST. Terreno confirma 10 personas.`, elige **Sustituir** para el acta de 12. La diferencia vigente pasa a ser 8 frente a 10. La decisión anterior se conserva en el historial. [Ver recálculo](b2-3.png).
6. Sustituye la versión de 10 por una que confirme 8. La alerta se retira sin borrar los eventos anteriores. El seguimiento autónomo recoge los cambios en su próximo ciclo.

La sustitución es explícita, completa y para la misma fecha. Los CSV del ensayo conservan su propia ruta de carga. Resolver una diferencia no altera los costos, avances ni predicciones emitidas. El indicador de conflicto de las promesas nuevas considera solo diferencias vigentes sin resolver.

GRAIL recibe enlaces entre eventos y referencias acotadas. El destinatario, las citas literales, el fundamento y el respaldo permanecen en el registro local de la obra. El responsable es texto libre y el respaldo se identifica por referencia.

## Pruebas

Desde la raíz ejecuta `(cd mvp && python3 -m unittest -v test_evidencia_obra)`. La prueba del grafo requiere el entorno con GRAIL. Se usan una base temporal y documentos sintéticos.
