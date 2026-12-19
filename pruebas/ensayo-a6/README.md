# A6 · Ensayo de presentación y contingencia

[Guion de cinco minutos y tres de preguntas](../../docs/ENSAYO_A6.md) · [Recorrido automatizado](../ensayo_a6.py) · [Generador del respaldo](../respaldo_a6.py)

Codex ejecutó dos recorridos completos en Chromium sobre copias independientes del ZIP `dc1c522d47debfe2440589da1af66a78c73d135f`. El tiempo que registra el script corresponde al navegador automatizado hasta la alerta. El equipo aún debe cronometrar su narración. La jefatura, la disponibilidad de recursos y el reloj se simularon con DEMO-01. Las llamadas de Flash fueron reales.

## Pregunta del dueño

**¿Conviene pasar de 8 a 12 personas en P165? Calcula el beneficio neto y revisa riesgos.**

| Evidencia | Resultado |
|---|---|
| [Informe inicial](01-resumen.png) | Utilidad inicial presupuestada de $74.658.830. La curva S y el resultado vigente proceden del cierre de 200 partidas. |
| [Respuesta de Flash](02-flash.png) · [Registro](flash.json) | En 2,739 s el modelo calculó $1.800.000 de extensión evitada menos $1.000.000 de refuerzo adicional. El motor validó $800.000 de diferencia entre las utilidades proyectadas. |
| [Cronología real](03-cronologia.png) | Tres llamadas a deepseek-flash. Eligió S05, R04, P02 y T06. El verificador descartó una respuesta intermedia y la siguiente pasó el control. Herramientas y latencias pueden variar. |
| [Respuesta con reglas locales](02-local.png) · [Registro](local.json) | Sin perfiles de proveedor, el motor calculó la misma diferencia de $800.000 e indicó los respaldos pendientes. También se probó pasar de Flash a reglas en el mismo chat. |
| [Cambio de dotación](04-imprevisto.png) | Con seis personas la entrega se retrasa ocho días. Con ocho, A2 queda sin dotación y A1 proyecta $43.926.426 al 4 de septiembre. |
| [Cuatro respuestas](05-gemelos.png) · [Decisión](06-decision.png) | Con doce personas y cuatro confirmaciones simuladas, jefatura aprueba A2. La tarea ADM-01-1-v8-A2 persiste al recargar. |
| [Control posterior](07-control.png) | Faltó el acta de 270 m². Al 18 de abril a las 15:01 se ve la alerta y queda pendiente conciliar el ahorro. |
| [Investigación de ELE](08-investigacion.png) · [Simulación de cartera](09-cartera.png) | El segundo corte deteriora utilidad y plazo. Al acortar siete días de ELE, EST queda sin holgura y el plazo mejora solo cinco días a un costo supuesto de $300.000. |

## Cómo repetir

Desde la raíz del clon con Git y Python, exportar HEAD. Para reconstruir el paquete ensayado, usar un clon en `dc1c522`. El ejecutor actualizado de esta rama se puede usar contra ese ZIP. El ZIP se entrega por separado y contiene instrucciones de inicio, aplicación, módulo de inferencia, datos sintéticos y CSV semanales. Se excluyen perfiles, claves, bases, memoria privada y dependencias opcionales. No es una copia de las obras guardadas por el usuario.

```sh
python3 pruebas/respaldo_a6.py OdinIA-local.zip
```

Para probar el paquete manualmente, extraerlo en una carpeta nueva y seguir `OdinIA/LEEME.txt`. Para automatizar el ensayo se requiere Python 3.12 con Playwright y Chromium o la variable CHROME con la ruta del ejecutable. Usar destinos nuevos.

```sh
python3 pruebas/ensayo_a6.py OdinIA-local.zip .local/ensayo-local
```

La prueba opcional conectada requiere DEEPSEEK_KEY en el entorno. Ejecutarla únicamente sobre un paquete propio y revisado. Usa tokens y envía al proveedor la pregunta sintética y los resultados de herramientas. El perfil se genera en una carpeta temporal y el registro omite claves, sesiones e identificadores del proveedor.

```sh
python3 pruebas/ensayo_a6.py OdinIA-local.zip .local/ensayo-flash --flash
```

La primera exportación omitía `confiabilidad/inferencia.py` y fallaba al activar la demo. Se corrigió el generador y se repitieron ambos recorridos. La copia local arrancó sin paquetes de terceros en el servidor, con entorno limpio, sin perfiles y con solicitudes externas bloqueadas en el navegador. No se desconectó físicamente el equipo de internet. Se verificaron 104 archivos y dos exportaciones idénticas. SHA-256 del ZIP ensayado en Linux

```text
85f0f5ff1420d2771be114cd55eab785b39958353ae6859855cdaff904cb1859
```

## Cambios del recorrido

[Evolución A1](https://github.com/hack-cchc-2026/avance-a-la-vista/pull/24) · [Alertas A2](https://github.com/hack-cchc-2026/avance-a-la-vista/pull/25) · [Investigaciones A3](https://github.com/hack-cchc-2026/avance-a-la-vista/pull/27) · [Intervención A4](https://github.com/hack-cchc-2026/avance-a-la-vista/pull/29) · [Aceptación A5](https://github.com/hack-cchc-2026/avance-a-la-vista/pull/30)
