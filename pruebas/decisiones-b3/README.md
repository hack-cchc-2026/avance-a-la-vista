# B3 · Decisiones y control por obra

En **Controller ejecutivo**, compara el plan actual con la intervención simulada en una partida con alerta y saldo. Un administrador puede aprobar la alternativa, indicar responsable, meta acumulada y fecha de control. El servidor recalcula la simulación y comprueba la revisión y la evidencia antes de guardar. La aprobación no cambia la programación, el presupuesto ni los costos ejecutados de la ficha.

El número de la aprobación identifica la tarea. Repetir la misma solicitud devuelve ese número. Mientras esté abierta no se puede autorizar otra intervención en esa partida. El responsable es una referencia interna, sin mensajes externos.

## Recorrido en Chromium

1. Crea un ensayo **Cambio de ruta crítica** y carga los CSV [semana 1](../cortes-semanales/ruta-01.example.csv) y [semana 2](../cortes-semanales/ruta-02.example.csv).
2. En **Controller ejecutivo → Comparar alternativas**, simula recortar siete días en ELE con saldo de $8.019.000. Frente al plan base, se proyectan cinco días de adelanto y $300.000 de costo adicional.
3. Define una meta de 45 unidades al 27 de enero de 2030 y aprueba. [Ver comparación y aprobación](b3-aprobar.png). Comprueba que figura [una tarea con acta pendiente](b3-tarea.png).
4. En **Revisar tarea → Registrar documento**, carga un TXT para el 27 de enero con estas dos líneas.

```text
ELE. Avance validado 46 un.
ELE. Costo real 5888000 CLP.
```

5. En la partida, selecciona el acta y pulsa **Validar y cerrar tarea**. Vuelve a la cartera para comprobar [el resultado y la proyección en GRAIL](b3-cierre.png). Con GRAIL habilitado, actualiza la cartera tras la sincronización.

## Reglas del control

- El administrador o un editor asignado valida el acta. Los lectores solo consultan. Se admite también un acta generada por un corte semanal posterior.
- El acta debe registrarse después de la aprobación, corresponder a la partida y tener fecha desde el inicio de partida o último corte, el que sea posterior. Debe aportar avance y costo acumulados sin retrocesos ni contradicciones pendientes en esos valores.
- El servidor verifica meta, fecha del acta y costo real acumulado frente al tope de la partida (real al aprobar más nuevo saldo). Una condición fallida deja el resultado como incumplido. Un control parcial no acredita el ahorro ni la fecha final proyectada de la obra.
- Si se sustituye el acta de cierre se vuelve a validar la misma tarea. El historial conserva el control previo. GRAIL vincula la aprobación con su fuente y el cierre con la decisión y el acta. El nombre del responsable permanece en la base local.

Desde la raíz ejecuta `(cd mvp && python3 -m unittest -v test_decisiones)`. La prueba de proyección requiere el entorno con GRAIL.
