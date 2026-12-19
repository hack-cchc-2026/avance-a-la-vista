# Revisión de la entrega previa de ChatGPT

Se compararon los 635 archivos extraídos con el ZIP local. El verificador confirmó las 634 entradas del manifiesto, que excluye el propio manifiesto. El inventario y las pruebas se concentran en los componentes reutilizables. La entrega original queda fuera de Git.

| Carpeta | Evidencia y decisión |
| --- | --- |
| 01_MVP_0_2 | Los 53 archivos del ZIP de referencia coinciden byte a byte. Pasaron las 11 pruebas. Conservar la adaptación de OdinIA del PR #2. |
| 02_Agente | Pasaron 14 pruebas de contratos, el ensayo MCP con ocho personas y las cinco consultas del SDK de GRAIL tras reabrir el proyecto. Aprovechar esquemas, validación de referencias y pruebas. Adaptar las seis herramientas al estado vigente de SQLite antes de usarlas para decidir. |
| 03_Frontend | Grafito y el cliente TypeScript aportan referencias visuales y de interacción. El cliente consume un contrato anterior. Usar la API 0.2 como referencia. |
| 04_BIM | Visor, geometría y generador IFC. Mantener como extensión opcional. No se regeneraron los modelos en esta revisión. |
| 05_Datos | Los 73 CSV coinciden con el conjunto local. Se ejecutó el validador JSON. Hay insumos de una obra y escenarios de prueba, insuficientes para validar el índice en obras independientes. |
| 06_Prototipos | Pasaron cinco pruebas de control económico y cuatro de P160. Conservar como contraste histórico. |
| 07_Taller | Incluye generadores, guiones y el texto fuente del charter que propone aprendizaje supervisado. No se ejecutó la reconstrucción integral del taller ni se identificó un modelo entrenado de confiabilidad. |

La consulta por entidad en el ensayo del SDK devolvió cuatro documentos, mientras la categoría del piso solicitado contenía tres. Aplicar el control de alcance del PR #3 antes de generar las variables históricas del modelo. Filtrar también por fecha de disponibilidad de la evidencia.

El [experimento supervisado](../confiabilidad/README.md) se mantiene separado de los cálculos de utilidad y de las decisiones humanas.
