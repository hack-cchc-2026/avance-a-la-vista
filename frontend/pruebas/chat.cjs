// Solo contra iniciar.py --solo-local --bd-prueba y una base temporal en el estado inicial.
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const path = require('node:path')
const { chromium } = require('playwright')
const { acceso } = require('./sesion.cjs')

const url = process.env.PANEL_TEST
if (!/^http:\/\/127\.0\.0\.1:18\d{3}$/.test(url) || process.env.ENSAYO_TEMPORAL !== 'SI')
  throw new Error('Se requiere una base de pruebas en un puerto 18xxx.')
const origen = new URL(url).origin
const ejemplos = process.env.EJEMPLOS || path.resolve(__dirname, '../../mvp/demo/ejemplos')
const ruta = path.join(ejemplos, '04_ruta.xlsx')
const cita = 'Acta simulada de terreno para P165.'
const privado = 'FRAGMENTO-SIMULADO-SIN-CITAR'
const acta = {
  name: 'acta.txt',
  mimeType: 'text/plain',
  buffer: Buffer.from(cita + '\n' + privado),
}
const respuestaRuta = 'Simulación de la planilla. Revisar la ruta de P040.'
const respuestaActa = 'Lectura simulada del acta. Confirmar disponibilidad antes de decidir.'
const descartada = 'Resultado de otra versión que nunca debe mostrarse.'
const conflicto = 'El cierre cambió o la vista previa venció. Vuelve a consultar.'

// Playwright entrega una sola respuesta por fulfill. Para la prueba en vivo separamos sus
// bytes y retenemos el resultado hasta que la interfaz haya mostrado la primera herramienta.
function fragmentarRespuesta() {
  const solicitar = window.fetch.bind(window)
  window.fetch = async (...args) => {
    const r = await solicitar(...args)
    if (!r.headers.has('x-ensayo-progresivo')) return r
    const texto = await r.text()
    const corte = texto.lastIndexOf('\n', texto.length - 2) + 1
    const codificador = new TextEncoder()
    const inicio = codificador.encode(texto.slice(0, corte))
    const mitad = inicio.indexOf(0xc3) + 1 // La ó de Dirección queda entre dos lecturas.
    const flujo = new ReadableStream({
      start(control) {
        control.enqueue(inicio.slice(0, mitad))
        control.enqueue(inicio.slice(mitad))
        window.terminarEnsayo = () => {
          control.enqueue(codificador.encode(texto.slice(corte)))
          control.close()
        }
      },
    })
    return new Response(flujo, { status: r.status, headers: r.headers })
  }
}

// Eventos nativos de chat_nativo. Los datos de la obra vienen del motor de pruebas.
function eventos(panel, caso, adjunto) {
  const { version, estado, calculo } = panel
  const ensayo = estado.ronda
  const inicio = { tipo: 'cierre', ms: 0, version, ensayo }
  if (caso === 'conflicto') return [{ tipo: 'error', codigo: 409, error: conflicto }]
  const planilla = !!adjunto?.impacto
  const codigo = planilla ? 'P02' : 'C01'
  const partida = planilla ? 'P040' : 'P165'
  const datos = planilla
    ? { rol: 'Dirección', criticas: adjunto.impacto.despues.criticas.join(', '), holgura: 0 }
    : { utilidad: calculo.utilidad, entrega: calculo.entrega, personas: estado.personas }
  if (caso === 'acta') Object.assign(datos, {
    fragmentos: { F9: { texto: 'FILA-PRIVADA' } },
    nota: 'Bearer PRUEBA-SINTETICA',
    token: 'TOKEN-PRIVADO', openai_api_key: 'CLAVE-SINTETICA', destino: '[origen](https://reservado.invalid)',
  })
  const solicitud = { consultar: [codigo], partida, personas: estado.personas }
  const flujo = [inicio]
  if (adjunto)
    flujo.push({
      tipo: 'documento',
      ms: 1,
      clase: planilla ? 'planilla' : 'texto',
      fragmentos: planilla ? adjunto.filas.length : Object.keys(adjunto.fragmentos).length,
    })
  if (caso === 'acta') flujo.push({ tipo: 'contraste', ms: 3, cantidad: 1 })
  flujo.push(
    { tipo: 'consulta', ms: 5, ronda: 1 },
    { tipo: 'proveedor', ms: 150, ronda: 1, tokens: 100 },
    { tipo: 'plan', ms: 151, herramientas: [codigo], partida },
    { tipo: 'herramienta', ms: 152, codigo, partida, datos }
  )
  if (caso === 'corte') return flujo // EOF sin resultado ni evento de error.
  const texto = caso === 'divergente' ? descartada : planilla ? respuestaRuta : respuestaActa
  const referencia = planilla
    ? { origen: 'planilla 1, fila ' + adjunto.filas[0].fila, texto: 'P040 · Días restantes' }
    : adjunto?.fragmentos.F1
  flujo.push(
    { tipo: 'consulta', ms: 153, ronda: 2 },
    { tipo: 'proveedor', ms: 300, ronda: 2, tokens: 120 },
    { tipo: 'verificacion', ms: 301 },
    {
      tipo: 'resultado', nativo: true,
      ms: 302,
      ensayo,
      version: caso === 'divergente' ? version + 1 : version,
      texto,
      fuentes: planilla ? [codigo, 'DOC'] : [codigo],
      suficiencia: caso === 'acta' ? [{
        id: 'O1', objetivo: 'Disponibilidad', estado: 'solo_cita',
        detalle: 'Fuente citada · interpretación sin verificar', referencias: ['E1']
      }] : undefined,
      operacion: null,
      discrepancias: caso === 'acta' ? ['Diferencia simulada · v2 F1 frente a adjunto F1'] : [],
      citas: referencia ? [{ id: 'F1', ...referencia }] : [],
      salida_modelo: { texto, fuentes: [codigo], neto: null, ...(referencia && { citas: ['F1'] }) },
      pasos: [{ ronda: 1, propuesta: solicitud, solicitud, datos: { [codigo]: datos, ...(planilla ? { DOC: { aplicado: false } } : {}) } }],
      llamadas: [100, 120].map((tokens, i) => ({ modelo: 'simulado', tokens, id: 'prueba-' + i })),
    }
  )
  return flujo
}

async function ensayo() {
  const navegador = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    const contexto = await navegador.newContext({
      serviceWorkers: 'block',
      locale: 'es-CL',
      viewport: { width: 1366, height: 768 },
    })
    await acceso(contexto, origen)
    const p = await contexto.newPage()
    p.setDefaultTimeout(6500)
    const errores = []
    const consultas = []
    const tokens = []
    let siguiente
    let extraccion
    const lecturas = []
    const archivos = []
    let version = { commit: 'ab'.repeat(20), flash: true, grail: false }
    p.on('pageerror', (e) => errores.push(e.message))
    await p.addInitScript(fragmentarRespuesta)
    await contexto.route('**/*', async (route) => {
      const req = route.request()
      const destino = new URL(req.url())
      if (destino.origin === origen) {
        if (req.method() === 'GET' && destino.pathname === '/api/version') {
          return version ? route.fulfill({ json: version }) : route.abort()
        }
        if (req.method() === 'POST' && destino.pathname === '/api/chat/eventos' && siguiente) {
          const { caso, flujo } = siguiente
          siguiente = null
          consultas.push(req.postDataJSON())
          return route.fulfill({
            contentType: 'application/x-ndjson; charset=utf-8',
            headers: caso === 'progresivo' ? { 'x-ensayo-progresivo': '1' } : {},
            body: flujo.map((e) => JSON.stringify(e) + '\n').join(''),
          })
        }
        if (extraccion && req.method() === 'POST' && destino.pathname === '/api/chat/extraer') {
          lecturas.push(req.postDataJSON())
          return lecturas.length === 1
            ? route.fulfill({ status: 503, json: { error: 'DeepSeek Flash sin conexión.' } })
            : route.fulfill({ json: extraccion })
        }
        if (extraccion && req.method() === 'POST' && destino.pathname === '/api/accion') {
          archivos.push(req.postDataJSON())
          return route.fulfill({ status: 422, json: { error: 'Archivo simulado sin escritura.' } })
        }
        const lectura = req.method() === 'GET' && !destino.pathname.startsWith('/api/chat/')
        const previa =
          req.method() === 'POST' &&
          ['/api/previsualizar', '/api/chat/documentos', '/api/chat/borrar'].includes(
            destino.pathname
          )
        if (lectura || previa) return route.continue()
      }
      errores.push('Petición bloqueada · ' + req.method() + ' ' + destino.pathname)
      return route.abort()
    })
    const estado = async () => {
      const r = await p.request.get(origen + '/api/estado', { maxRedirects: 0 })
      assert.equal(r.status(), 200)
      return r.json()
    }
    const inicio = await estado()
    const boton = (name) => p.getByRole('button', { name, exact: typeof name === 'string' })
    const click = (name) => boton(name).click()
    const ver = (texto) => p.getByText(texto, { exact: true }).first().waitFor()
    const campo = p.getByRole('textbox', { name: 'Mensaje para OdinIA' })
    const bandeja = p.getByRole('region', { name: 'Adjunto de la consulta' })
    const permiso = bandeja.getByRole('checkbox')
    const quitar = () => bandeja.getByRole('button', { name: /^Quitar( adjunto)?$/ }).click()
    const almacen = () => p.evaluate(() => JSON.stringify(localStorage))
    const sinDatosPrivados = (texto) => {
      for (const valor of [...tokens, privado, acta.buffer.toString('base64'), descartada, 'FILA-PRIVADA', 'PRUEBA-SINTETICA', 'TOKEN-PRIVADO', 'CLAVE-SINTETICA', 'reservado.invalid'])
        assert(!texto.includes(valor), 'El historial contiene datos privados o de otra versión.')
      assert.doesNotMatch(texto, /"(token|base64)"\s*:/)
    }
    async function adjuntar(archivo, servicio) {
      const [r] = await Promise.all([
        p.waitForResponse(origen + '/api/' + servicio),
        p.locator('#archivo-chat').setInputFiles(archivo),
      ])
      assert.equal(r.status(), 200)
      const doc = await r.json()
      assert.equal(doc.version, inicio.version)
      assert(doc.token, 'El motor debe devolver una vista previa válida.')
      tokens.push(doc.token)
      await bandeja.waitFor()
      return doc
    }
    async function enviar(caso, pregunta, adjunto) {
      await campo.fill(pregunta)
      siguiente = { caso, flujo: eventos(inicio, caso, adjunto) }
      const cantidad = consultas.length
      await Promise.all([p.waitForResponse(origen + '/api/chat/eventos'), click('Enviar')])
      assert.equal(consultas.length, cantidad + 1)
      const body = consultas.at(-1)
      assert.equal(body.modo, 'chat')
      assert.equal(body.version, inicio.version)
      assert.equal(body.pregunta, pregunta)
      assert.equal(body.consentimiento, true)
      assert(!Object.hasOwn(body, "previas"))
      assert(body.documento === adjunto?.token, 'El identificador de documento no coincide.')
      assert.equal(!!body.compartir_texto, adjunto?.tipo === 'texto')
      assert(!JSON.stringify(body).includes(privado))
    }
    await p.goto(origen + '/demo')
    await click('Chat')
    await click('Ampliar chat')
    await campo.waitFor()
    await p.waitForURL(origen + '/demo#chat')
    const pie = p.locator('.ch-dialogo .estado52')
    await pie.getByText('abababab').waitFor()
    const servidor = p.locator('.rail51 .srv-id')
    await servidor.getByText('abababab').waitFor()
    assert(await servidor.evaluate((e) => e.getBoundingClientRect().bottom <= innerHeight))
    await servidor.click()
    await p
      .getByRole('dialog', { name: 'Versión del servidor' })
      .getByText(version.commit)
      .waitFor()
    await p.keyboard.press('Escape')
    await p.setViewportSize({ width: 390, height: 844 })
    await pie.getByText('Servidor', { exact: true }).waitFor()
    await pie.locator('.srv-id').click()
    await p
      .getByRole('dialog', { name: 'Versión del servidor' })
      .getByText(version.commit)
      .waitFor()
    await p.keyboard.press('Escape')
    await p.setViewportSize({ width: 1366, height: 768 })
    await pie.getByText('Servicio externo configurado').waitFor()
    await pie.getByText('GRAIL inactivo').waitFor()
    version = null
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await pie.getByText('Estado sin confirmar').waitFor()
    assert.equal(await pie.locator('code').textContent(), 'abababab')
    version = { commit: '', flash: false, grail: false }
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    await pie.getByText('Sin SHA').waitFor()
    await pie.getByText('Servicio externo inactivo').waitFor()
    await campo.fill('¿Qué utilidad proyecta la obra?')
    assert(await boton('Enviar').isDisabled())
    await p.getByText(/El chat requiere un proveedor de IA configurado/).waitFor()
    assert.equal(consultas.length, 0)
    version = { commit: 'cd'.repeat(20), flash: true, grail: true }
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await pie.getByText('cdcdcdcd').waitFor()
    await servidor.getByText('cdcdcdcd').waitFor()
    await pie.getByText('GRAIL activo').waitFor()
    console.log('✓ Versión, servicios, pérdida de conexión y recuperación al volver a la pestaña')
    assert.equal(await p.getByRole('checkbox', { name: /Autorizar envío a/ }).count(), 0)
    assert(await boton('Enviar').isEnabled())
    const lote = await adjuntar(ruta, 'previsualizar')
    assert.deepEqual(lote.errores, [])
    assert.deepEqual(
      lote.filas.map((fila) => fila.id),
      ['P040']
    )
    assert.equal(lote.impacto.utilidad, -5400000)
    assert.equal(lote.impacto.despues.entrega, '2030-09-16')
    await bandeja.getByText('Sin aplicar').waitFor()
    await bandeja.locator('summary').filter({ hasText: 'Revisar cambios' }).click()
    assert.match(await bandeja.innerText(), /−\$5\.400\.000/)
    assert.match(await bandeja.innerText(), /P040/)
    assert.equal(consultas.length, 0)
    assert.deepEqual(await estado(), inicio)
    const primera = '¿Qué cambia en la ruta con esta planilla?'
    await enviar('progresivo', primera, lote)
    await ver('Ejecución en vivo')
    await p.locator('.ch-traza summary').filter({ hasText: 'P02 · Dirección · P040' }).click()
    await p
      .locator('dd')
      .filter({ hasText: /^Dirección$/ })
      .first()
      .waitFor()
    assert(await boton('Enviar').isDisabled())
    assert.equal(await p.getByText(respuestaRuta).count(), 0)
    await p.evaluate(() => window.terminarEnsayo())
    await ver(respuestaRuta)
    await ver('Cronología de la ejecución')
    await p.getByText('Ver ejecución y fuentes', { exact: true }).click()
    await ver('Ronda 1 · P040')
    await ver('Simulación sin aplicar al consultar')
    await click('Revisar en Importar')
    await boton('Aplicar al cierre').waitFor()
    assert(await boton('Aplicar al cierre').isEnabled())
    assert.match(await p.locator('main').innerText(), /38\.526\.426/)
    assert.deepEqual(await estado(), inicio)
    await click('Descartar')
    assert.deepEqual(await estado(), inicio)
    await click('Hoy')
    await ver('Resumen ejecutivo')
    await click('Chat')
    await click('Ampliar chat')
    await ver(respuestaRuta)
    await quitar()
    assert.deepEqual(await estado(), inicio)
    console.log(
      '✓ Planilla simulada, ejecución progresiva, fuentes y navegación sin aplicar cambios'
    )

    const doc = await adjuntar(acta, 'chat/documentos')
    assert.equal(doc.fragmentos.F2.texto, privado)
    await bandeja.getByText(/Revisar texto extraído/).click()
    await bandeja.getByText(privado).waitFor()
    const segunda = '¿Qué dice el acta?'
    await campo.fill(segunda)
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(consultas.length, 1)
    await permiso.check()
    await enviar('acta', segunda, doc)
    await ver(respuestaActa)
    await ver('Hay interpretaciones sin verificar')
    await ver('Objetivos con respaldo · 0 de 1')
    assert(await p.locator('.ch-objetivos[open]').getByText(/Fuente citada · interpretación sin verificar/).isVisible())
    await ver('Diferencia simulada · v2 F1 frente a adjunto F1')
    const traza = p.locator('.ch-turno').last().locator('.ch-traza').first()
    await traza.locator('summary').first().click()
    await ver('Comparación con GRAIL · 1 diferencia')
    await p.locator('blockquote').filter({ hasText: cita }).waitFor()
    await campo.fill('¿Puedo volver a consultarla?')
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    const [descarga] = await Promise.all([p.waitForEvent('download'), click('Descargar JSON')])
    const texto = await fs.readFile(await descarga.path(), 'utf8')
    assert.doesNotMatch(texto, /deepseek|flash|"modelo"/i)
    const historial = JSON.parse(texto)
    assert(historial && texto.includes(respuestaRuta) && texto.includes(respuestaActa))
    assert(texto.includes(cita))
    for (const datos of [texto, await almacen()]) {
      sinDatosPrivados(datos)
      assert.doesNotMatch(datos, /prueba-[01]|salida_modelo|deepseek|flash|"tokens"|"modelo"/i)
    }
    const { yo } = await (await p.request.get(origen + '/api/gestion')).json()
    const prefijo = 'p165.chat.v5.' + yo.id + '.demo.' + inicio.estado.ronda + '.'
    const ajeno = 'Hilo privado de otra cuenta, otra obra u otro ensayo'
    await p.evaluate(
      ({ prefijo, ajeno }) => {
        const key = Object.keys(localStorage).find((k) => k.startsWith(prefijo))
        if (!key) throw Error('No se encontró el historial de la cuenta actual.')
        const h = JSON.parse(localStorage.getItem(key))
        h.turnos[0].pregunta = ajeno
        h.actualizado += 1000
        const otras = [
          prefijo.replace(/v5\.\d+\./, 'v5.99999.'),
          prefijo.replace('.demo.', '.otra.'),
          prefijo.replace(/\.\d+\.$/, '.99999.'),
        ]
        for (const base of otras) localStorage.setItem(base + h.id, JSON.stringify(h))
      },
      { prefijo, ajeno }
    )
    await p.reload()
    await ver(respuestaRuta)
    assert.equal(await p.getByText(ajeno).count(), 0)
    await p.evaluate((ajeno) => {
      for (const k of Object.keys(localStorage)) {
        if (k.startsWith('p165.chat.v5.') && localStorage.getItem(k).includes(ajeno))
          localStorage.removeItem(k)
      }
    }, ajeno)
    await ver(respuestaActa)
    assert.equal(await bandeja.count(), 0)
    console.log(
      '✓ Consentimiento por consulta, citas, exportación privada y persistencia tras recargar'
    )

    const ejemploLibre = path.resolve(__dirname, '../../mvp/demo-documental/acta-libre.txt')
    const libre = await adjuntar(ejemploLibre, 'chat/documentos')
    const propuesta = {
      ...libre.propuesta,
      hechos: [
        { ref: 'F1', partida: 'P165', campo: 'personal', valor: 12, metodo: 'deepseek-flash' },
        {
          ref: 'F2',
          partida: 'P165',
          campo: 'placa',
          valor: 'sin confirmar',
          metodo: 'deepseek-flash',
        },
      ],
    }
    const token = 'simulacion-de-lectura'
    tokens.push(token)
    extraccion = { token, version: libre.version, propuesta, descartados: 1, llamadas: [] }
    await click('Revisar acta')
    const dialogo = p.getByRole('dialog')
    const extraer = boton('Extraer e investigar con asistencia externa')
    assert(await extraer.isDisabled())
    const autorizacion = dialogo.getByRole('checkbox', { name: /Autorizo el envío/ })
    await autorizacion.check()
    await extraer.click()
    await ver('503 · El servicio no pudo completar la consulta. Revisa los datos y vuelve a intentarlo.')
    assert(!(await autorizacion.isChecked()))
    assert(await extraer.isDisabled())
    await autorizacion.check()
    await extraer.click()
    const hecho = dialogo.locator('[data-hecho="1"]')
    await hecho.waitFor()
    assert.deepEqual(
      lecturas,
      Array(2).fill({
        version: libre.version,
        token: libre.token,
        compartir_texto: true,
      })
    )
    assert.equal(await dialogo.locator('[data-hecho]:checked').count(), 0)
    await hecho.check()
    await click('Archivar evidencia')
    assert.equal(archivos.length, 0)
    await click('Confirmar archivo')
    await ver('422 · Archivo simulado sin escritura.')
    assert.deepEqual(archivos, [
      {
        accion: 'archivar',
        version: libre.version,
        token,
        corte: libre.propuesta.corte,
        seleccion: [1],
      },
    ])
    extraccion = undefined
    const nuevaFecha = '2030-04-16'
    await dialogo.getByLabel('Fecha de referencia').fill(nuevaFecha)
    assert.equal(await boton('Archivar evidencia').count(), 0)
    const [r] = await Promise.all([
      p.waitForResponse(origen + '/api/chat/documentos'),
      click('Actualizar lectura'),
    ])
    const fechada = await r.json()
    assert.equal(fechada.propuesta.corte, nuevaFecha)
    tokens.push(fechada.token)
    await extraer.waitFor()
    assert(await extraer.isDisabled())
    await click('Volver al chat')
    assert(!(await permiso.isChecked()))
    sinDatosPrivados(await almacen())
    await quitar()
    console.log(
      '✓ Selección semántica, consentimiento, cambio de token y fecha sin escrituras ni proveedor externo'
    )
    await click('Nueva conversación')
    assert.equal(await p.getByText(respuestaActa).count(), 0)
    await enviar('corte', 'Simular corte de conexión')
    await ver('La conexión terminó sin una respuesta verificada.')
    await enviar('divergente', 'Simular otra versión')
    await ver(/El cierre cambió\. Vuelve a consultar\.|La respuesta pertenece a otro cierre\./)
    assert.equal(await p.getByText(descartada).count(), 0)
    const nueva = await adjuntar(ruta, 'previsualizar')
    await enviar('conflicto', 'Simular vencimiento del documento', nueva)
    await bandeja
      .getByRole('alert')
      .filter({ hasText: /vencida|venció/ })
      .waitFor()
    await campo.fill('¿Sigue vigente?')
    assert(await boton('Enviar').isDisabled())
    sinDatosPrivados(await almacen())
    await click('Eliminar conversación')
    await click('Eliminar del navegador')
    await p.reload()
    await ver(respuestaActa)
    assert(!(await almacen()).includes('Simular corte de conexión'))
    const otra = await contexto.newPage()
    await otra.goto(origen + '/demo#chat')
    await otra.getByText(respuestaActa, { exact: true }).waitFor()
    await p.evaluate(() => {
      const normal = Storage.prototype.setItem
      Storage.prototype.setItem = function (k, v) {
        if (k.startsWith('p165.chat.v5.'))
          throw new DOMException('Sin espacio', 'QuotaExceededError')
        return normal.call(this, k, v)
      }
    })
    await enviar('corte', 'Sin espacio para guardar')
    await ver(/Sin espacio en el navegador/)
    await otra.getByRole('button', { name: 'Eliminar conversación', exact: true }).click()
    await otra.getByRole('button', { name: 'Eliminar del navegador', exact: true }).click()
    await ver(/Otra pestaña cambió o eliminó/)
    assert.equal(await p.getByText(respuestaActa).count(), 0)
    await p.reload()
    await campo.waitFor()
    await otra.close()
    await enviar('corte', 'Tras eliminar el historial')
    await ver('La conexión terminó sin una respuesta verificada.')
    assert.equal(consultas.length, 7)
    await p.evaluate((respuesta) => {
      const key = Object.keys(localStorage).find((k) => k.startsWith('p165.chat.v5.'))
      const h = JSON.parse(localStorage.getItem(key))
      h.turnos[0].respuesta = { ...respuesta, citas: false }
      localStorage.setItem(key, JSON.stringify(h))
    }, historial.turnos[1].respuesta)
    await p.reload()
    await ver('Hay conversaciones que este navegador no pudo recuperar.')
    await p.evaluate(() => {
      const key = Object.keys(localStorage).find((k) => k.startsWith('p165.chat.v5.'))
      const h = JSON.parse(localStorage.getItem(key))
      h.turnos[0].respuesta = false
      localStorage.setItem(key, JSON.stringify(h))
    })
    await p.reload()
    await ver('Hay conversaciones que este navegador no pudo recuperar.')
    await p.evaluate(() => {
      const key = Object.keys(localStorage).find((k) => k.startsWith('p165.chat.v5.'))
      const h = JSON.parse(localStorage.getItem(key))
      delete h.turnos[0].respuesta
      h.turnos[0].eventos = [{ tipo: 'plan', ms: 1, herramientas: 'no válido' }]
      localStorage.setItem(key, JSON.stringify(h))
    })
    await p.reload()
    await ver('Hay conversaciones que este navegador no pudo recuperar.')
    await campo.waitFor()
    console.log(
      '✓ Sincronización del borrado, privacidad entre pestañas y descarte de historial dañado'
    )
    assert.deepEqual(errores, [])
    assert.deepEqual(await estado(), inicio)
    console.log(
      '✓ Corte, versión divergente, conflicto 409 y eliminación sin escrituras ni llamadas externas'
    )
    await enviar('acta', 'Pregunta exclusiva del cierre original')
    await ver(respuestaActa)
    const cambio = await p.request.post(origen + '/api/accion', {
      data: {version: inicio.version, accion: 'dotacion', personas: 12}
    })
    assert.equal(cambio.status(), 200)
    const nuevo = await estado()
    assert.notEqual(nuevo.version, inicio.version)
    await p.reload()
    await ver(respuestaActa)
    const flujo = eventos(nuevo, 'nativo')
    flujo.splice(1, 0, { tipo: 'cobertura', escenarios: [8, 12], ms: 2 })
    flujo.splice(-1, 0, { tipo: 'bloqueo', ms: 300, datos: {
      codigo: 'sin_resultados', causa: 'Los filtros no devolvieron coincidencias.', reintentable: false,
    } }, { tipo: 'correccion', ms: 301 })
    Object.assign(flujo.at(-1), {
      nativo: true, fuentes: ['I07'], cobertura: [8, 12],
      texto: 'Compara **ambas dotaciones** [E1].',
      parcial: 'rondas',
      suficiencia: [
        { id: 'O1', objetivo: 'Verificar índice', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] },
        { id: 'O2', objetivo: 'Revisar la orden', estado: 'sin_resultados', detalle: 'Sin coincidencias', referencias: [] }
      ],
      pasos: [{ ronda: 1, solicitud: { partida: 'P165', herramienta: 'confiabilidad',
        referencia: 'E1', argumentos: { partida: 'P165' } },
        hechos: [{ partida: 'P165', indicador: 'indice', valor: '76', ruta: '/indice' }],
        datos: { I07: { origen: 'Muestra sintética', dimension: 'Plazo', indice: 76 } } }],
      salida_modelo: { reasoning_content: 'contenido privado simulado' },
    })
    await campo.fill('Compara 8 y 12')
    siguiente = { caso: 'nativo', flujo }
    await click('Enviar')
    await ver('1 corrección')
    await traza.locator('summary').first().click()
    await traza.locator('summary').filter({ hasText: 'Los filtros no devolvieron coincidencias.' }).waitFor()
    assert.equal(consultas.at(-1).version, nuevo.version)
    assert(!Object.hasOwn(consultas.at(-1), "previas"))
    assert(!(await almacen()).includes('contenido privado simulado'))
    console.log('✓ El cierre nuevo conserva el historial sin reenviar preguntas anteriores')
    await ver('Dotaciones evaluadas · 8, 12 personas')
    await ver('Objetivos con respaldo · 1 de 2')
    await ver('O2 · Revisar la orden')
    await click('Consultar evidencia E1')
    await ver('Muestra sintética')
    await p.getByText('P165 · indice · 76').click()
    await ver('/indice')
    await click('Volver a la respuesta')
    await p.setViewportSize({ width: 360, height: 800 })
    await p.reload()
    await ver('Objetivos con respaldo · 1 de 2')
    await ver('O2 · Revisar la orden')
    await click('Consultar evidencia E1')
    await ver('Muestra sintética')
    await p.getByText('P165 · indice · 76').click()
    await ver('/indice')
    assert.equal(await p.getByText('contenido privado simulado').count(), 0)
    assert(await p.locator('.ch-detalle').evaluate(el => el.scrollWidth <= el.clientWidth))
    assert.deepEqual(errores, [])
    console.log('✓ Citas interactivas y cobertura del agente tras recargar en móvil')
    await click('Volver a la respuesta')
    for (const [codigo, causa] of [
      ['plan_invalido', 'falta precisar la consulta'],
      ['herramienta_rechazada', 'falta corregir los datos de la consulta'],
      ['cita_invalida', 'quedan datos sin respaldo en las fuentes'],
    ]) {
      const resultado = {
        ...flujo.at(-1), parcial: codigo, cobertura: [],
        texto: '¿Qué corte deseas verificar?', aclaracion: true, fuentes: [], pasos: [],
        suficiencia: codigo === 'plan_invalido' ? [] : [flujo.at(-1).suficiencia[1]],
      }
      await campo.fill('Verificar el cuarto corte')
      siguiente = { caso: 'nativo', flujo: [flujo[0], resultado] }
      await click('Enviar')
      await ver('Investigación parcial · ' + causa)
    }
    await p.reload()
    await ver('Investigación parcial · falta precisar la consulta')
    await ver('Investigación parcial · quedan datos sin respaldo en las fuentes')
    assert.deepEqual(errores, [])
    console.log('✓ El chat conserva aclaraciones y parciales diferenciados al recargar')
  } finally {
    await navegador.close()
  }
}

ensayo().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
