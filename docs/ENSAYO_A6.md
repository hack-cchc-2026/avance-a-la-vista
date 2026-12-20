# OdinIA · ¿Podemos entregar el 31 de agosto?

Guion para una persona al teclado y otra que narra. Duración objetivo de cinco minutos más tres de preguntas. El caso corresponde a DEMO-01, H05 y P165. Todas las cifras son sintéticas, en CLP sin IVA. Los códigos A0, A1 y A2 de esta demo representan dotaciones.

## Antes de empezar

1. En una carpeta nueva, descomprime el respaldo. Ejecuta `python3 mvp/iniciar.py --puerto 8776` desde OdinIA. En Windows usa `py -3 mvp/iniciar.py --puerto 8776`. Abre http://127.0.0.1:8776/, crea tu cuenta y pulsa **Cargar datos demo**. El ZIP funciona con Python 3.10 o superior con SQLite. No necesita conexión ni instalaciones con pip.
2. En el equipo conectado usa una copia independiente con el perfil Flash del servidor. Verifica el commit al pie del chat y que la dotación inicial sea ocho. Si ya se tomó una decisión, usa **Nuevo ensayo** en la demo. El historial se conserva. Prepara el respaldo en otro puerto para alternar sin mezclar cuentas.
3. El chat conectado recibe la pregunta y los datos de las herramientas solicitadas. Usa solo datos sintéticos. Si Flash falla, elige **Reglas locales**, vuelve a escribir la pregunta y enseña la fuente. El modo local procesa preguntas independientes. Para actas permite revisión y archivo local. Para aplicar planillas usa **Importar datos**. El ZIP no contiene claves, usuarios, conversaciones ni memoria privada.

## Cinco minutos

| Tiempo | Acción y relato |
|---|---|
| 0:00–0:40 | En **Resumen** muestra la curva S y el presupuesto. La venta de $1.717.103.572 menos $1.642.444.742 da una utilidad inicial de $74.658.830. En **Odin Agent** pregunta «¿Conviene pasar de 8 a 12 personas en P165? Calcula el beneficio neto y revisa riesgos.» |
| 0:40–1:20 | En **Decisión** elige 6. Quedan 91 m² de P165. La holgura inicial de 21 días del programa se agotó. La ruta por fabricación, montaje y pruebas proyecta recepción el 8 de septiembre, ocho días tarde. |
| 1:20–2:00 | Introduce el imprevisto. «Terreno solo confirma ocho». Elige 8. A2 queda sin dotación. A1 entrega el 4 de septiembre con $43.926.426 de utilidad. Pregunta qué cambiaría si hubiera cuatro personas más. |
| 2:00–3:00 | Elige 12. La fecha vuelve al 31 de agosto y la utilidad a $44.726.426. Revisa que aprobar esté bloqueado. Muestra el faltante de placa, el ritmo observado de 268,62 m² frente a la meta de 270 y la vigencia de la oferta hasta el 16 de abril a las 06:45. |
| 3:00–4:10 | En **Gemelos**, abre **Registrar respuesta** para cada rol. Solo en este ensayo confirma con referencias simuladas la asistencia y los frentes, la recepción de placa, la oferta y las atribuciones. En **Decisión**, selecciona Jefatura, escribe el motivo y aprueba. Muestra la tarea de ADM-01. Recarga y comprueba que permanece. |
| 4:10–5:00 | Pulsa **Avanzar sin acta**. El reloj simulado llega al 18 de abril a las 15:01. Muestra la alerta y la falta de conciliación. Cierra preguntando «¿Qué medición debemos exigir antes de reconocer el ahorro?» |

## Qué se puede afirmar

- **Presupuesto y costo.** En Resumen abre **Origen de las cifras y alcance del ensayo**. El motor suma costos directos, saldos, gastos generales, refuerzo y extensión. El índice de utilidad conservada de 59,9 compara utilidad proyectada con utilidad inicial. La confiabilidad supervisada de promesas es otra medida.
- **Plazo.** El motor recalcula la red de `dependencias_cpm.csv` con `supuestos_ruta.csv`, avance y oferta simulada. Los 21 días corresponden a la referencia inicial del Charter, página 20. La holgura vigente de P165 en la ruta crítica es cero.
- **Beneficio proyectado.** Cuatro días de extensión a $450.000 por día dan $1.800.000 evitables. El refuerzo adicional cuesta $1.000.000 según las ofertas. En Flash, abre la cronología y **Ver ejecución y fuentes**. El modelo elige herramientas y calcula la diferencia con S05. El servidor verifica los $800.000 contra la diferencia de utilidades. En local el Controller consulta el motor directamente. No presentar el cálculo local como una inferencia.
- **Decisión.** El rol de jefatura y las respuestas de los gemelos son simulaciones. La aprobación crea una tarea de verificación. Sin acta, el ahorro real queda pendiente.

## Tres minutos de preguntas y cartera

Desde **Mis obras → Simular cuatro semanas de obra → Cambio de ruta crítica** crea un ensayo independiente. Carga `ruta-01.example.csv` y luego `ruta-02.example.csv` de `pruebas/cortes-semanales`. En **Controller ejecutivo** muestra los dos cortes, el deterioro de $500.000 y un día más de plazo. En **Último corte → Cambio de ruta crítica → Ver investigación** abre la evidencia de ELE. La dotación pasa de cuatro a dos y hay un suministro pendiente. Son indicios.

En **Comparar alternativas**, recorta siete días de ELE y usa 8019000 como costo pendiente total. Pulsa **Simular impacto**. EST queda sin holgura. La entrega se adelantaría cinco días, con $300.000 menos de utilidad. El caso continúa abierto. La simulación no ordena el refuerzo.

Si el equipo principal falla, retoma en el respaldo. El respaldo empieza vacío y no replica las decisiones de otra instalación. Para repetir desde cero, detén el servidor con Ctrl+C y extrae el ZIP en una carpeta nueva.
