# Cuatro semanas en el Centro Comunitario de Rancagua

Archivos sintéticos de carga manual. No se importan al iniciar OdinIA, al activar DEMO-01 ni al crear un ensayo. Los tres ensayos parten del mismo contrato de $53.000.000, con un costo previsto de $46.000.000 y entrega el 7 de febrero de 2030. Cada uno crea una obra independiente.

## Presentación en vivo

1. Desde `mvp`, inicia `python3 iniciar.py`. Con una cuenta administradora, abre **Mis obras → Simular cuatro semanas de obra → Cambio de ruta crítica → Crear ensayo**.
2. En el selector de archivos, elige `ruta-01.example.csv` y pulsa **Aplicar archivo y analizar**. Los CSV están en `pruebas/cortes-semanales/`.
3. Pregunta al público dónde reforzaría la cuadrilla. Muestra los cinco avisos. En estructuras faltan tres personas y un despacho. Electricidad ya tiene $450.000 de sobrecosto. El atraso afecta también a recepción.
4. Sube `ruta-02.example.csv`. Estructuras ya tiene nueve personas y suministro confirmado. Electricidad tiene dos de cuatro y un despacho pendiente. Abre **Investigar ELE** y consulta «¿Qué falta en bodega y qué impacto tiene esta partida en la entrega?». En Evidencia compartida abre las citas del corte.
5. Vuelve a **Mis obras → Ver semanas**. Sube `ruta-03.example.csv` y luego `ruta-04.example.csv`. Aunque se normalizan personal y despacho, electricidad aún tiene 30 unidades pendientes. La obra sigue diez días tarde.
6. Crea otro ensayo para mostrar una decisión distinta. El historial anterior se conserva. Para improvisar, edita una copia del siguiente CSV antes de subirlo. Por ejemplo, cambia el suministro de ELE en la segunda semana a `confirmado`. La alerta de bodega desaparece, pero el plazo sigue dependiendo de la duración informada.

## Resultados de control

Cada celda muestra los días de atraso y la utilidad proyectada en millones de pesos chilenos. La semana 1 es común.

| Alternativa y prefijo del archivo | 13 ene | 20 ene | 27 ene | 3 feb |
|---|---:|---:|---:|---:|
| Recuperación · `recuperacion` | 4 / 6,55 | 2 / 6,20 | 0 / 6,10 | 0 / 6,20 |
| Ruta crítica · `ruta` | 4 / 6,55 | 5 / 6,05 | 10 / 5,30 | 10 / 4,90 |
| Margen · `margen` | 4 / 6,55 | 0 / 4,50 | 0 / 1,50 | 0 / −1,20 |

- **Recuperación.** En la segunda semana el problema de suministro pasa a la red sanitaria. En la tercera se recupera el plazo, aunque continúan dos sobrecostos. Al final se conservan $6.200.000 de los $7.000.000 de utilidad inicial.
- **Ruta crítica.** El frente que determina la entrega cambia de estructuras a electricidad. Reforzar estructuras deja de adelantar la recepción.
- **Margen.** Desde la segunda semana se cumple el plazo. Los sobrecostos al cuarto corte suman $8.200.000 y superan la utilidad inicial.

## Información semanal

CSV UTF-8 separado por punto y coma. Mantén el encabezado, escenario y fecha. Cada corte requiere las tres filas. Los códigos son EST para estructuras, ELE para electricidad y SAN para red sanitaria. Cada frente comprende 100 unidades y requiere una dotación de referencia de 8, 4 y 3 personas respectivamente.

| Responsable | Columnas | Qué informar |
|---|---|---|
| Oficina técnica | escenario, fecha, partida | Identificación de la serie, domingo del corte y código del frente |
| Terreno e inspección | avance_acumulado, personas | Unidades aceptadas acumuladas y personas confirmadas en la semana |
| Administración | costo_real_clp, costo_pendiente_clp | Gasto acumulado y estimación del gasto restante en pesos enteros |
| Planificación | dias_restantes | Días corridos previstos después del corte. Cero al completar el frente |
| Bodega | suministro | confirmado o pendiente |

Los acumulados no pueden disminuir. Si una fila es inválida, se rechaza la semana completa. Una carga confirmada guarda una revisión, tres actas y el diagnóstico local del Controller. Las etiquetas de continuidad comparan partida y área con el corte anterior. Varias alertas pueden referirse a una misma causa. Guardar manualmente la ficha de la obra interrumpe la secuencia para proteger los cambios.

Los tres frentes arrancan en paralelo el 7 de enero. El cierre de un frente se registra al final de la semana en que se informa el 100 %. Después del último frente quedan cuatro días de pruebas y recepción por $2.000.000. Por eso el avance valorizado llega al 95,24 % antes de la recepción. Los gastos generales son fijos en $4.000.000. Este ensayo no añade multas ni gastos por día de atraso. La dotación y los despachos generan alertas. La duración y el costo pendiente los informa el equipo en cada corte.

El tiempo avanza con cada carga. No se requieren claves de IA ni conexión a sistemas externos para el análisis local. El ensayo usa la cartera de obras y su propio programa, separado de DEMO-01.
