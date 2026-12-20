# Despliegues durante pruebas y demostraciones

Antes de la presentación, quien opera el servicio debe congelar los despliegues hasta que termine la demo. Pausar la publicación automática si existe y confirmar que nadie vaya a reiniciar el servicio durante la sesión. Integrar cambios en GitHub y publicar en el servidor son operaciones distintas.

## Ventana de actualización

1. Agrupar los cambios y elegir un único commit publicado de `main` con los controles de GitHub Actions aprobados. Registrar el SHA anterior y preparar el nuevo código y el panel en una carpeta separada.
2. Avisar al equipo de pruebas antes de cada ventana. Indicar la hora, el SHA de destino y la posible interrupción. Esperar a que terminen las pruebas y evitar iniciar preguntas nuevas.
3. Configurar el gestor del servicio para enviar SIGTERM al servidor y conceder más de 120 segundos antes de forzar la salida. Reservar además tiempo para cerrar los procesos auxiliares de GRAIL. Confirmar que el proxy admite la duración de las consultas.
4. Detener la instancia anterior. Ambos lanzadores cierran el puerto de escucha y esperan hasta 120 segundos por las solicitudes admitidas. Si el proveedor queda bloqueado, el registro indica cuántas seguían activas al vencer el plazo. Esperar la salida del proceso antes de iniciar otro escritor sobre la misma base.
5. Iniciar la versión preparada con la configuración autorizada existente. Desde una sesión autenticada comprobar el commit en `/api/version`, revisar GRAIL según [la guía de revisión](REVISION.md) y ejecutar una pregunta sintética. Si hay errores, recuperar la versión anterior compatible con la base y verificarla antes de reabrir las pruebas.

Durante la parada puede haber un intervalo sin servicio. En el chat de la demo, si se corta la respuesta y se confirma que cambió el commit, aparece «OdinIA se actualizó. Vuelve a enviar la pregunta». Si no se puede confirmar la actualización, se informa el corte de conexión. Se recupera la pregunta en el hilo vigente, salvo que ya exista un borrador nuevo. Antes de reenviar, revisar si se registró la respuesta y confirmar de nuevo el permiso para compartir adjuntos. No hay reenvío automático.

## Prueba local

Desde la raíz, ejecutar `(cd mvp && python -m unittest -v test_servidor_http)` y `(cd frontend && npm run build && npm run pruebas -- chat chat55)`. En POSIX, la prueba inicia un proceso HTTP local con una respuesta sintética en dos partes. Envía SIGTERM tras la primera, verifica que se rechazan conexiones nuevas y libera la segunda antes de reiniciar en el mismo puerto. Otro caso retiene al proveedor con un plazo reducido de 0,1 segundos. Chromium simula cortes con y sin cambio de commit.

## Publicación detrás del proxy HTTPS

Para conservar el SHA de GitHub, configurar `ODINIA_HOST=odinia.cl` y `ODINIA_ORIGIN=https://odinia.cl` en el servicio y conservar Host y Origin en nginx. El proceso sigue escuchando en loopback. Desplegar un árbol limpio del SHA elegido, sin parches ni commits locales, sin sobrescribir `ODINIA_COMMIT`. Comprobar que el SHA sigue siendo el de origin/main antes de parar. Usar `KillMode=mixed` y `TimeoutStopSec=180s` en systemd para que el proceso principal gestione el cierre de GRAIL después de las solicitudes. Mantener pausado el temporizador automático durante la ventana de demo.
