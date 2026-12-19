# Pruebas automáticas para cada PR

[Pruebas de OdinIA](../.github/workflows/pruebas.yml) se ejecuta al abrir, reabrir o actualizar un PR y al integrar en `main`. En GitHub se puede repetir desde Actions una vez que el flujo está en la rama principal. Una actualización cancela la ejecución anterior de ese PR.

Cada comprobación parte de un checkout limpio en Ubuntu, con permisos de lectura y sin credenciales de servicios externos. Las tres comprobaciones son independientes. Un fallo del panel permite revisar también los resultados de Python.

| Comprobación | Qué valida |
| --- | --- |
| MVP con GRAIL | Pruebas del motor y la cartera con la memoria instalada, más una lectura de categorías sintéticas aisladas tras reabrir el proyecto. |
| Confiabilidad | Entrenamiento y evaluación con casos sintéticos y pruebas de los validadores. |
| Arranque y Chromium | Arranque sin usuarios, obras, demo ni servicio externo habilitado. Base compartida, compilación del panel, contraste y recorridos web con datos de ensayo. |

En **Checks**, abre el trabajo que falló para ver la prueba y el diagnóstico. El resumen de las suites Python cuenta ejecuciones, fallos, errores y omisiones. Una suite vacía, una prueba omitida o un resultado inesperado impiden que la comprobación pase. Si la instalación falla antes de descubrir pruebas, revisa el paso de dependencias. Las capturas y bases temporales se quedan en el entorno de ejecución.

## Repetir desde una copia limpia

Usa Python 3.12, Node.js 22.12 o posterior de la serie 22 y npm. El primer arranque de GRAIL puede descargar recursos de tokenización. Ejecuta desde la raíz en Linux con acceso a los registros de paquetes.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r mvp/requisitos-grail.txt
if [ -f mvp/requisitos-respaldo.txt ]; then
  python -m pip install -r mvp/requisitos-respaldo.txt
fi
python pruebas/ci.py mvp
python pruebas/grail_aislamiento.py
python -m pip install -r confiabilidad/requirements.txt
python pruebas/ci.py confiabilidad
deactivate

python3.12 pruebas/arranque.py -v
cd frontend
npm ci --include=dev --ignore-scripts
npx --no-install playwright install --with-deps chromium
npm test
```

El instalador de Chromium puede requerir permisos para instalar bibliotecas del sistema. Si tu equipo ya tiene Chromium, puedes indicar la ruta en `CHROME` y saltar la instalación del navegador. Consulta la [guía de recorridos](REVISION.md#pruebas) para ejecutar una sola suite.

Las respuestas externas se simulan. Estas comprobaciones cubren la integración y las reglas de negocio. La evaluación en terreno requiere datos independientes y se mantiene separada.
