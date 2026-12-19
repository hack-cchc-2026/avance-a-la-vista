# Avance a la Vista

Repositorio del equipo **Avance a la Vista** en el Hack 2026 CChC (18 al 20 de diciembre de 2026).

**Track:** Agentes para la obra

[Historial de desarrollo y enlaces a los PR originales de OdinIA](HISTORIAL.md)

# OdinIA

[Guion de presentación](docs/ENSAYO_A6.md) · [Evidencia con Flash y reglas locales](pruebas/ensayo-a6/README.md) · [Generar respaldo local](pruebas/respaldo_a6.py)
[Importar presupuesto y programa CChC desde Mis obras](pruebas/importacion-b1/README.md)

[Solicitar evidencia y resolver contradicciones en el Controller](pruebas/evidencia-b2/README.md)

[Autorizar una intervención y verificar su resultado](pruebas/decisiones-b3/README.md)

[Registrar y contrastar pronósticos de plazo](pruebas/validacion-b4/README.md)

[Evaluar el presupuesto y verificar el costo final](pruebas/validacion-b5/README.md)

[Medir productividad por especialidad y unidad](pruebas/validacion-b6/README.md)

[Verificar disponibilidad de materiales por promesa](pruebas/validacion-b7/README.md)

Controller digital de obra del equipo Avance a la Vista para la Hackatón CChC 2026. Ayuda al dueño a contrastar una promesa de recuperación con el avance validado, la fecha probable de entrega y la utilidad proyectada.

[Probar el controller proactivo con los cuatro gemelos](mvp/README.md#investigación-de-h05).

## Iniciar y configurar la obra

Desde `mvp/` ejecuta `python3 iniciar.py` y abre [OdinIA local](http://127.0.0.1:8765/). Crea la primera cuenta administradora en tu equipo. En **Mis obras** puedes comenzar desde cero o pulsar **Cargar datos demo**. En **Usuarios** asigna los roles y las obras disponibles para cada persona. La [guía local](mvp/README.md#abrir-en-el-notebook-del-equipo) explica los cálculos y el alcance de cada rol.

Abre el [Controller ejecutivo de cartera](mvp/README.md#controller-ejecutivo-de-cartera) para decidir qué obra atender primero y consultar la evidencia. Desde el [historial privado y los informes diarios](mvp/README.md#memoria-ejecutiva-e-informes-diarios) puedes retomar una obra o ver cómo cambiaron sus alertas, costos y plazos. En las obras guardadas abre [Controller multiobra](mvp/README.md#controller-multiobra) para consultar los gemelos de una partida, revisar la extracción de actas con Flash y seguir promesas de término. El Controller investiga riesgos en segundo plano y calcula un índice experimental de plazo cuando hay suficientes verificaciones en la obra y el modelo supera la prueba temporal. Para activar la sincronización independiente de cada proyecto inicia con `python3 iniciar.py --grail`.

## Cómo contribuir

El repositorio oficial es [hack-cchc-2026/avance-a-la-vista](https://github.com/hack-cchc-2026/avance-a-la-vista). La rama de integración es `main`. Trabajamos en ramas propias y enviamos los cambios por PR. Fernando (@fsmw) revisa los PR del equipo.

1. Clona el repositorio oficial con `git clone https://github.com/hack-cchc-2026/avance-a-la-vista.git`. Si ya tienes una copia, verifica que `git remote get-url origin` apunte al repositorio oficial.
2. Con el árbol limpio, ejecuta `git fetch origin` y `git switch --no-track -c feat/mi-cambio origin/main`.
3. Revisa el diff, ejecuta las pruebas, confirma tus cambios y sube la rama con `git push -u origin HEAD`. Excluye credenciales, bases locales y datos privados. Si solo tienes acceso de lectura, sube la rama a tu fork.
4. Abre el PR hacia `hack-cchc-2026/avance-a-la-vista:main`. Documenta cómo reproducir y probar el cambio. Solicita revisión a @fsmw y espera la aprobación antes de integrar.
5. Fernando integra con **Create a merge commit** para conservar el historial. Para el siguiente cambio, parte de `origin/main` actualizado.

**Revisión de cambios.** [CODEOWNERS](.github/CODEOWNERS) designa a @fsmw para todos los archivos. Los demás integrantes deben trabajar en ramas, abrir un PR y esperar su aprobación. Si agregan cambios después de la revisión, deben solicitarla nuevamente. Antes de integrar, hay que resolver las conversaciones pendientes. Fernando puede integrar sus propios PR sin autoaprobarlos. El equipo debe evitar el push directo a `main`, el push forzado y la eliminación de la rama.

La asignación de revisor y la protección de rama se configuran por separado. El estado de las restricciones de GitHub se puede consultar en [las reglas de main](https://github.com/hack-cchc-2026/avance-a-la-vista/rules?ref=refs%2Fheads%2Fmain).

## Plan vigente

| Responsable | Trabajo |
| --- | --- |
| Fernando (@fsmw), con apoyo de Codex | Desarrollo principal, arquitectura, motor, API, GRAIL, integración y despliegue. Fernando conserva la decisión de aprobación. |
| Francisco | Interfaz web, importación, vista previa, decisión y bitácora. |
| Patricio | Validación independiente de costos y fechas, prueba sorpresa y acta de ensayo. |

Este plan sustituye las asignaciones de documentos y ramas anteriores. WhatsApp queda como opción si alcanza el tiempo.

## MVP 0.2 y arquitectura objetivo

El MVP local usa Python y SQLite. El jurado puede rectificar una partida, previsualizar un lote CSV/XLSX y confirmar o descartar el cambio. La referencia sintética DEMO-01 con ocho personas proyecta una utilidad de $43.926.426 CLP y entrega el 4 de septiembre de 2030.

- El motor calcula costos, ruta crítica y escenarios. La aplicación conserva las rectificaciones y decisiones por versión. La jefatura autoriza cada acción.
- GRAIL registra los eventos del ensayo y sus partidas críticas o rectificadas por versión. Será la capa central de conocimiento para agentes y gemelos digitales.
- El [Controller](mvp/README.md#controller-de-obra-y-proveedores-compatibles-con-openai) admite proveedores compatibles con OpenAI `/v1`. El modelo selecciona temas y el servidor verifica el plan, calcula y cita las fuentes. También funciona con reglas locales.
- El despliegue previsto es un VPS Ubuntu con respaldo local. El servidor de demostración debe permanecer en localhost.

## Datos y credenciales

El conjunto sintético autorizado de DEMO-01 se versiona en `mvp/demo/` junto con sus siete ejemplos. Mantén los demás archivos de obra, ZIP, bases SQLite, memoria local de GRAIL, credenciales y archivos `.env` fuera de Git. Usa datos sintéticos identificados como tales. Revisa siempre el contenido de `git diff --cached` antes de confirmar.

## Índice de confiabilidad de la promesa

**OdinIA usa aprendizaje supervisado para generar el índice de confiabilidad.** La primera versión estima, en una escala de 0 a 100, la probabilidad de que el alcance prometido se acepte a más tardar en la fecha comprometida. Se evalúa una promesa concreta con los antecedentes disponibles al emitirla. El índice es independiente de la utilidad conservada y de la evaluación de las personas.

La demo usa compromisos y resultados sintéticos para probar el entrenamiento y la calibración. La demo distingue estos experimentos de las reglas de factibilidad. Solo publicaremos probabilidades operativas después de validarlas con cierres reales independientes.

## Ejecutar el MVP con GRAIL

Sigue la [guía local del MVP](mvp/README.md) para iniciar con `python3 iniciar.py --grail` y activar la demo desde la cartera. En **Bitácora** puedes consultar las observaciones verificadas del ensayo actual. La [arquitectura](docs/ARQUITECTURA.md) describe las siguientes etapas de integración.

### Registro de promesas

Abre [Promesas](http://127.0.0.1:8765/demo#promesas) con el servidor local activo. El MVP registra el saldo comprometido, conserva las condiciones de emisión y compara la fecha prometida con el acta de aceptación. El [modelo local opcional](mvp/README.md#instalar-el-modelo-sintético-opcional) estima un índice experimental de plazo para casos sintéticos compatibles. La exportación de ejemplos verificados no modifica el modelo.

### Gemelos digitales de obra

En [Gemelos](http://127.0.0.1:8765/demo#gemelos) puedes consultar una partida desde Dirección, Administración, Terreno y Bodega. Cada rol muestra sus datos, una comprobación y la fuente. En P165 puedes registrar respuestas simuladas vinculadas a la decisión de refuerzo. El controller admite preguntas como «¿Qué reportan los cuatro gemelos de P165?» o «¿Qué material falta en Bodega para P165?». Consulta la [guía de ensayo](mvp/README.md#gemelos-de-obra).
