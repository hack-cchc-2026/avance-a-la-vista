# OdinIA · ¿Conviene reforzar la cuadrilla para recuperar un atraso?

Pasar de ocho a doce personas puede adelantar la entrega cuatro días o costar un millón de pesos sin recuperar un solo día. La diferencia está en **qué partida determina la fecha de entrega**.

OdinIA ayuda al dueño de la obra y a su jefatura a contrastar una promesa de recuperación con el avance validado, los costos y las actas. Al recibir un nuevo corte de obra, recalcula el plazo y la utilidad, muestra qué falta por confirmar y permite comparar alternativas. **Jefatura decide** si autoriza el refuerzo y deja registrado el motivo.

Si el agente interpreta mal un acta, quien hizo la consulta puede señalar la frase y proponer una corrección con su fuente. La persona administradora revisa la propuesta. Corregir una respuesta conserva el acta original.

[Probar la demo](#probar-la-demo) · [Guía técnica y ensayos](docs/GUIA.md)

## Una decisión de obra, de principio a fin

**1. Recibir el corte.** El equipo carga el avance y los costos, revisa la vista previa y confirma los cambios.

**2. Detectar el atraso.** OdinIA calcula qué actividad condiciona el término de la obra. En el caso base son los elementos metálicos.

**3. Pedir respaldo.** Antes de comprometer otra fecha, jefatura pregunta si hay personal, materiales y fabricación disponibles y quién puede autorizar el cambio. El equipo registra las respuestas y sus referencias.

**4. Comparar.** Con el mismo refuerzo, los dos ensayos sintéticos dan resultados distintos.

| Escenario | Entrega con 8 personas | Entrega con 12 personas | Cambio de utilidad proyectada |
|---|---|---|---:|
| Los elementos metálicos determinan el término | 4 de septiembre | 31 de agosto | +$800.000 |
| Las obras complementarias determinan el término | 16 de septiembre | 16 de septiembre | −$1.000.000 |

Las fechas corresponden a 2030 y los montos son pesos chilenos sin IVA. En el segundo ensayo, adelantar los elementos metálicos deja intacta la fecha de las obras complementarias. OdinIA bloquea ese refuerzo.

**5. Decidir y verificar.** En el caso base, jefatura aprueba o rechaza la propuesta con un motivo. La bitácora conserva la decisión. Si se aprueba, el control posterior compara los 268 m² ejecutados con los 270 m² comprometidos. Quedan 2 m² por explicar.

## Probar la demo

Comprueba los [requisitos de Python, SQLite, Node.js y npm](docs/GUIA.md#probar-el-panel). Ejecuta el comando desde la raíz del repositorio. La primera compilación puede requerir internet.

```bash
python3 iniciar.py --solo-local
```

Abre [OdinIA local](http://127.0.0.1:8771/), crea una cuenta administradora de prueba y elige **Mis obras → Cargar datos demo**. En **Decisión**, compara 8 y 12 personas. Para ver el segundo caso, restaura la base en **Nuevo ensayo**, confirma el ejemplo 04 en **Importar** y repite la comparación.

El panel local permite importar, simular y registrar decisiones sin claves. La comparación de cuadrillas corresponde a esta demo. El chat requiere habilitar un proveedor de IA y puede generar costos. La búsqueda documental en GRAIL también es opcional.

## Qué puede hacer el agente y quién lo controla

- **El motor calcula.** Python aplica las reglas de costos y programación a un cierre concreto. SQLite conserva las versiones, los permisos y las decisiones. Así se puede repetir una comparación sin pedirle al modelo que estime los montos.
- **El modelo investiga y redacta.** Elige herramientas de lectura y simulación. El servidor comprueba el acceso, las cifras y las referencias. Cuando falta respaldo, la respuesta puede quedar parcial. El agente no contrata personal ni emite órdenes de compra.
- **Las personas corrigen.** En el Controller de una obra propia, elige **Corregir respuesta**, marca el pasaje y selecciona un hecho del acta. La propuesta es privada hasta **Enviar a revisión**. Si el error está en la fuente, se rectifica en **Actas**. Validar una corrección permite crear una prueba para evitar que el error se repita.

## Qué falta para usarlo en una empresa

Los datos de la demo son **sintéticos** y la autorización de jefatura es simulada. El índice de confiabilidad de las promesas es experimental. Falta contrastarlo con cierres reales independientes antes de usarlo para tomar decisiones.

Para un piloto, la empresa debe designar a quien valida los avances y a quien autoriza los cambios, homologar códigos y unidades entre presupuesto, programa y actas, y acordar la frecuencia de los cortes. También debe definir accesos por obra, respaldos y qué información puede salir a un proveedor externo. Usa solo datos de prueba en esta instalación.

## Autoría y herramientas

**Avance a la Vista · Hack 2026 CChC · Agentes para la obra.** Fernando está a cargo de la arquitectura, el motor y la integración. Francisco se ocupa de la interfaz, las importaciones y la bitácora. Patricio tiene a cargo la validación independiente de costos y fechas. El equipo definió las reglas de obra y los controles de evidencia y decisión.

El proyecto usa Python, SQLite, React, TypeScript y Tailwind, además de GRAIL para la memoria documental. Los modelos y servicios de IA, como DeepSeek, son externos. El equipo usó Codex como apoyo al desarrollo y las pruebas, y revisó material generado con ChatGPT. La [guía técnica](docs/GUIA.md) reúne los ensayos, las dependencias, las licencias del panel y el historial de desarrollo.
