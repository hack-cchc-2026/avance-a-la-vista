# Guía de revisión técnica

El [inicio de la raíz](../README.md) abre el panel React. El lanzador de `mvp/` sigue disponible para contrastar la implementación nativa en el puerto 8765 y usa una base independiente. No es necesario arrancar los dos servidores.

## Entorno y datos

- El panel compilado se sirve desde `frontend/dist/`. El estado del lanzador integrado se almacena bajo `.local/` en la raíz. Las cuentas, la sesión y los ensayos no se incluyen en Git.
- La demo usa exclusivamente los 29 archivos públicos de [DEMO-01](../mvp/demo/). El motor comprueba sus huellas al activar la obra. Los cortes semanales se cargan en orden en una obra separada.
- La ruta `/operacion` abre la vista del motor para seguimiento, investigaciones, carga semanal y Controller ejecutivo. El enlace **Ver semanas** de una obra conserva la selección. La pantalla de seguimiento devuelve a la cartera mediante el logotipo. Los ensayos semanales se modifican desde sus cortes.
- Los proveedores están apagados al iniciar. Para una prueba voluntaria consulta la [configuración del motor](../mvp/README.md#controller-de-obra-y-proveedores-compatibles-con-openai), guarda únicamente los perfiles necesarios en `mvp/.local/proveedores.json`, configura las credenciales en el entorno del servidor y arranca con `python3 iniciar.py --habilitar-proveedor`. Nunca incluyas claves en Vite ni en el navegador. Las consultas y documentos autorizados pueden salir del equipo. Usa solo datos sintéticos.
- Para la memoria opcional instala [los requisitos de GRAIL](../mvp/requisitos-grail.txt) en un entorno virtual con Python 3.12. Arranca con `python3 iniciar.py --grail`. La primera ejecución puede requerir red para descargar recursos del proveedor de tokenización. La demo y la cartera usan procesos independientes.
- El [modelo de plazo de DEMO-01](../mvp/README.md#instalar-el-modelo-sintético-opcional) se instala aparte. El índice por obra usa las verificaciones de esa obra. Una muestra insuficiente deja la estimación pendiente.

## Pruebas

Desde la raíz, con Python 3.12, ejecuta las pruebas del motor. Los casos con dependencias opcionales se omiten si faltan esas dependencias.

```bash
cd mvp
python3 -m unittest discover
cd ..
```

Para comprobar también el modelo, instala en el entorno virtual las dependencias de `confiabilidad/requirements.txt` y ejecuta `python3 -m unittest discover` desde `confiabilidad/`.

Para el frontend, desde la raíz sigue estos pasos.

```bash
cd frontend
npm ci --include=dev --ignore-scripts
npx playwright install chromium
npm test
```

El ejecutor compila, verifica contrastes y lanza seis pruebas con Chromium. Cada una crea un servidor local, un administrador de prueba y una base temporal. La carpeta de capturas es `.local/pruebas/`. Se pueden indicar un ejecutable de Chrome con la variable `CHROME` y un intérprete con `PYTHON`. Reserva los puertos 18885, 18892–18895 y 18898. El chat de las pruebas usa respuestas simuladas.

| Prueba | Comprobación |
|---|---|
| `espacio51` | Chat lateral, borradores, desglose, P040, cuatro cortes, regreso a la obra y consulta ejecutiva |
| `agentes18` | Dos obras, contradicción de actas, permisos y edición concurrente |
| `v5` | Cuentas, catálogo, cálculo de escenarios, archivo y permisos de lectura |
| `recorrido` | Carga múltiple, cambio de dotación, decisiones, control y conflictos |
| `chat` | Eventos, autorización por documento, trazas e historial |
| `interfaz` | Teclado, tacto emulado, movimiento reducido y diez vistas en cinco tamaños |

Tras compilar, `npm run pruebas -- espacio51` ejecuta un recorrido breve. Con los opcionales ya instalados, `npm run pruebas -- --grail --indice v5 recorrido` comprueba memoria e índice.

## Desarrollo

Para iterar en React deja el servidor integrado abierto en 8768. Desde `frontend/` ejecuta `npm run dev` y abre [Vite local](http://127.0.0.1:5173/). Al terminar, recompila con `npm run build`. El archivo de bloqueo fija las dependencias. Las rutas del motor se describen en [INTEGRACION.md](../mvp/INTEGRACION.md) y el diseño de memoria en [ARQUITECTURA.md](ARQUITECTURA.md).
