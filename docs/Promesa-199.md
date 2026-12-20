# Verificación de la promesa de entrega · #199

En DEMO-01 se ejecutaron quince consultas con gpt-6.3-astra el 20 de diciembre de 2026. Se crearon tres bases temporales independientes con GRAIL desactivado. En cada base se abrió un hilo nuevo para cada repetición, pasando por el chat nativo y sus verificaciones. Se ejecutaron los tres estados en paralelo y las cinco preguntas de cada estado en serie. Los tiempos incluyen la planificación, la consulta al motor y la respuesta del modelo.

> El administrador promete terminar el 31 de agosto. Es creíble esa promesa? Qué la pone en riesgo y qué falta confirmar antes de aprobar?

| Estado | Aciertos | Entrega proyectada | Atraso | Tiempos en segundos | Mediana |
|---|---:|---|---:|---|---:|
| Dotación de 12 | 5/5 | 31 ago 2030 | 0 días | 21,42 · 20,25 · 21,16 · 21,65 · 22,89 | 21,42 |
| Inicial, 8 personas | 5/5 | 4 sep 2030 | 4 días | 14,79 · 21,90 · 15,81 · 15,93 · 14,37 | 15,81 |
| Dotación de 12 y aplicación de 04_ruta.xlsx | 5/5 | 16 sep 2030 | 16 días | 20,76 · 26,77 · 22,43 · 26,86 · 27,94 | 26,77 |

Se contrastaron el compromiso del 31 de agosto, la proyección, el atraso y las partidas críticas. Con 12 personas la promesa quedó condicionada y se identificaron P123, P148 y P165. Con 8 quedó contradicha. Con la planilla 04 la ruta quedó determinada por P040 y reforzar P165 no recuperó plazo.

Las quince respuestas indicaron cero de cuatro respaldos confirmados. Se contrastaron dotación y frentes con Jefatura de terreno, reposición de placa con Bodega, fabricación y oferta con Administración y presupuesto y atribuciones con Dirección de obra. La aprobación corresponde a Jefatura. Algunas metas cualitativas quedaron clasificadas como solo cita. Se revisó su contenido frente al cierre. El recuento mide esta pregunta en estos tres estados sintéticos.

Para repetir las comprobaciones locales sin proveedor, ejecutar desde mvp `python -m unittest test_evaluar_promesa test_informe_parcial test_chat test_controller`. Las pruebas también cubren la fecha equivocada, el cambio de respaldos sin aprobación y la indisponibilidad documental.
