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
  buffer: Buffer.from(privado + '\n' + cita),
}
const respuestaRuta = 'Revisar la ruta de P040 [E1] según la planilla simulada [E2].'
const respuestaCosto = 'Revisar el costo de P019 [E1] según la planilla simulada [E2].'
const costoPlanilla = 'P019 · Costo pendiente 1255239 → 1755239'
const respaldoPlanilla = 'RESPALDO-PRIVADO-SIMULADO'
const respuestaActa = 'Contrasta el cierre [E1] con el acta simulada [E2].'
const respuestaCierre = 'Revisa la fecha de entrega del cierre [E1].'
const diferenciaActa = 'Diferencia simulada · v2 F1 frente a adjunto F2'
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
  const partida = planilla ? adjunto.filas[0].id : 'cierre'
  const herramienta = planilla ? 'consultar_direccion' : 'cierre'
  const datos = planilla
    ? { rol: 'Dirección', criticas: adjunto.impacto.despues.criticas.join(', '), holgura: 0 }
    : { utilidad: calculo.utilidad, entrega: calculo.entrega, personas: estado.personas }
  if (caso === 'acta') Object.assign(datos, {
    fragmentos: { F9: { texto: 'FILA-PRIVADA' } },
    filtros: ['/ruta?code=FILTRO-PRIVADO', '/ruta?q=uno&key=FILTRO-PRIVADO', 'sid: FILTRO-PRIVADO',
      'Set-Cookie: FILTRO-PRIVADO', 'Bearer=FILTRO-PRIVADO', 'dato\0FILTRO-PRIVADO'],
    nota: 'Bearer PRUEBA-SINTETICA',
    token: 'TOKEN-PRIVADO', openai_api_key: 'CLAVE-SINTETICA', destino: '[origen](https://reservado.invalid)',
  })
  const solicitud = { herramienta, partida, argumentos: planilla ? { partida } : {}, referencia: 'E1' }
  const pasos = [{ ronda: 1, solicitud, datos: { [codigo]: datos } }]
  const discrepancias = adjunto && !planilla ? [diferenciaActa] : []
  const total = planilla ? adjunto.filas.length : Object.keys(adjunto?.fragmentos ?? {}).length
  const flujo = [inicio]
  if (adjunto)
    flujo.push({
      tipo: 'documento',
      ms: 1,
      clase: planilla ? 'planilla' : 'texto',
      fragmentos: total,
    })
  if (discrepancias.length) flujo.push({ tipo: 'contraste', ms: 3, cantidad: discrepancias.length })
  flujo.push(
    { tipo: 'consulta', ms: 5, ronda: 1 },
    { tipo: 'proveedor', ms: 150, ronda: 1, tokens: 100 },
    { tipo: 'plan', ms: 151, herramientas: [herramienta], partida },
    { tipo: 'herramienta', ms: 152, codigo, partida, datos }
  )
  if (caso === 'corte') return flujo // EOF sin resultado ni evento de error.
  const textoPlanilla = partida === 'P019' ? respuestaCosto : respuestaRuta
  const texto = caso === 'divergente' ? descartada : planilla ? textoPlanilla : adjunto ? respuestaActa : respuestaCierre
  const citas = []
  if (adjunto) {
    // El acta se consulta desde la segunda línea, sin exponer el primer fragmento.
    const desde = planilla ? 1 : 2
    const id = 'F' + desde
    const fragmento = planilla
      ? { origen: 'planilla 1, fila 2', texto: partida === 'P019' ? costoPlanilla : 'P040 · Días restantes automático → 151' }
      : adjunto.fragmentos[id]
    const doc = {
      tipo: planilla ? 'planilla' : 'texto', total, aplicado: false,
      discrepancias,
    }
    citas.push({ id, ...fragmento })
    pasos.push({
      ronda: 1,
      solicitud: { herramienta: 'leer_adjunto', partida: 'leer_adjunto', argumentos: { desde }, referencia: 'E2' },
      datos: { DOC: doc },
    })
    flujo.push(
      { tipo: 'plan', ms: 152, herramientas: ['leer_adjunto'], partida: 'leer_adjunto' },
      { tipo: 'herramienta', ms: 153, codigo: 'DOC', partida: 'leer_adjunto', datos: doc }
    )
  }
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
      suficiencia: caso === 'acta' ? [{
        id: 'O1', objetivo: 'Disponibilidad', estado: 'solo_cita',
        detalle: 'Fuente citada · interpretación sin verificar', referencias: ['E1']
      }] : undefined,
      fuentes: adjunto ? [codigo, 'DOC'] : [codigo],
      referencias: pasos.map(p => p.solicitud.referencia),
      ...(adjunto ? { discrepancias, citas } : { guardado: true }),
      pasos,
      llamadas: [100, 120].map((tokens, i) => ({ modelo: 'simulado', tokens, id: 'prueba-' + i })),
    }
  )
  return flujo
}

async function ensayo() {
  const navegador = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    const contexto = await navegador.newContext({
      colorScheme: process.env.PANEL_TEMA,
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
    const ultimo = p.locator('.ch-turno').last()
    const abrirDetalles = (turno = ultimo) => turno.getByRole('button', { name: 'Ver detalles', exact: true }).click()
    const sinCitas = texto => texto.replace(/ \[E\d+\]/g, '')
    const costoVisible = sinCitas(respuestaCosto).replace('P019', 'Proyecto sanitario y aguas lluvias del Bloque B')
    const rutaVisible = sinCitas(respuestaRuta).replace('P040', 'Espejos y cristales de servicios comunes')
    const cerrarAvisoHistorial = async () => {
      const aviso = p.getByRole('alert').filter({ hasText: 'Hay conversaciones que este navegador no pudo recuperar.' })
      if (await aviso.isVisible()) await aviso.getByRole('button', { name: 'Cerrar' }).click()
    }
    const campo = p.getByRole('textbox', { name: 'Mensaje para Odin Agent' })
    const ayudaReenvio = 'Revisa la pregunta y pulsa Enviar.'
    async function editarFallida(pregunta, cierre, vista) {
      const antes = consultas.length
      const original = consultas.at(-1)
      await campo.fill('Borrador de prueba')
      await ultimo.getByRole('button', { name: 'Editar y reenviar' }).press('Enter')
      assert.equal(await campo.inputValue(), pregunta)
      assert(await campo.evaluate(el => document.activeElement === el))
      assert.equal(consultas.length, antes)
      await p.getByRole('status').filter({ hasText: ayudaReenvio }).waitFor()
      assert.equal(await campo.getAttribute('aria-describedby'), 'ch-limite')
      assert(await boton('Enviar').isEnabled())
      await p.locator('.ch-dialogo').screenshot({ path: process.env.GUIA + '/183-' + vista + '.png' })
      siguiente = { caso: 'cierre', flujo: eventos(cierre, 'cierre') }
      await Promise.all([p.waitForResponse(origen + '/api/chat/eventos'), campo.press('Enter')])
      await ultimo.getByText(sinCitas(respuestaCierre), { exact: true }).waitFor()
      assert.equal(consultas.length, antes + 1)
      assert.deepEqual(consultas.at(-1), original)
      assert.equal(await p.getByText(ayudaReenvio).count(), 0)
      assert.deepEqual(errores, [])
    }
    const bandeja = p.getByRole('region', { name: 'Adjunto de la consulta' })
    const permiso = bandeja.getByRole('checkbox')
    const quitar = () => bandeja.getByRole('button', { name: /^Quitar( adjunto)?$/ }).click()
    const almacen = () => p.evaluate(() => JSON.stringify(localStorage))
    const sinDatosPrivados = (texto) => {
      for (const valor of [...tokens, privado, respaldoPlanilla, acta.buffer.toString('base64'), descartada, 'FILA-PRIVADA', 'PRUEBA-SINTETICA', 'TOKEN-PRIVADO', 'CLAVE-SINTETICA', 'reservado.invalid', 'FILTRO-PRIVADO'])
        assert(!texto.includes(valor), 'El historial contiene datos privados o de otra versión.')
      assert.doesNotMatch(texto, /"(token|base64)"\s*:|"fragmentos"\s*:\s*(?:\{|\[)/)
    }
    async function adjuntar(archivo, servicio, versionCierre = inicio.version) {
      const [r] = await Promise.all([
        p.waitForResponse(origen + '/api/' + servicio),
        p.locator('#archivo-chat').setInputFiles(archivo),
      ])
      assert.equal(r.status(), 200)
      const doc = await r.json()
      assert.equal(doc.version, versionCierre)
      assert(doc.token, 'El motor debe devolver una vista previa válida.')
      tokens.push(doc.token)
      await bandeja.waitFor()
      return doc
    }
    async function enviar(caso, pregunta, adjunto, cierre = inicio) {
      await campo.fill(pregunta)
      siguiente = { caso, flujo: eventos(cierre, caso, adjunto) }
      const cantidad = consultas.length
      await Promise.all([p.waitForResponse(origen + '/api/chat/eventos'), click('Enviar')])
      assert.equal(consultas.length, cantidad + 1)
      const body = consultas.at(-1)
      assert.equal(body.modo, 'chat')
      assert.equal(body.version, cierre.version)
      assert.equal(body.pregunta, pregunta)
      assert.equal(body.consentimiento, true)
      assert(!Object.hasOwn(body, "previas"))
      assert(body.documento === adjunto?.token, 'El identificador de documento no coincide.')
      assert.equal(!!body.compartir_texto, adjunto?.tipo === 'texto')
      assert(!JSON.stringify(body).includes(privado))
      assert(!Object.hasOwn(body, 'fragmentos'))
    }
    await p.goto(origen + '/demo')
    const cuenta = p.getByRole('button', { name: 'Cuenta de usuario', exact: true })
    const servidor = p.locator('.v5-menu .srv-id')
    const abrirCuenta = async () => {
      if ((await cuenta.getAttribute('aria-expanded')) !== 'true') await cuenta.click()
      await servidor.waitFor()
    }
    const soporte = p.getByRole('dialog', { name: 'Estado del sistema' })
    const abrirSoporte = async (commit) => {
      await abrirCuenta()
      await servidor.click()
      await soporte.getByText(commit, { exact: true }).waitFor()
      assert(await soporte.evaluate((d) => d.scrollWidth <= d.clientWidth))
    }
    const cerrarSoporte = async () => {
      await p.keyboard.press('Escape')
      await soporte.waitFor({ state: 'hidden' })
      assert(await servidor.evaluate((b) => document.activeElement === b))
      await p.keyboard.press('Escape')
      await servidor.waitFor({ state: 'hidden' })
      assert(await cuenta.evaluate((b) => document.activeElement === b))
    }
    const servicios = async (grail, externo) => {
      for (const [nombre, valor] of [['GRAIL', grail], ['Servicio externo', externo]]) {
        const fila = soporte.locator('dl > div').filter({ hasText: nombre })
        await fila.getByText(valor, { exact: true }).waitFor()
      }
    }
    assert.equal(await p.locator('.rail51 .srv-id').count(), 0)
    await abrirSoporte(version.commit)
    await cerrarSoporte()
    await click('Abrir Odin Agent')
    await boton('Ampliar Odin Agent').waitFor()
    assert.equal(await p.locator('.ch-dialogo .estado52').count(), 0)
    await click('Ampliar Odin Agent')
    await campo.waitFor()
    await p.waitForURL(origen + '/demo#chat')
    await abrirCuenta()
    await servidor.getByText('Estado del sistema').waitFor()
    assert.doesNotMatch(await p.locator('body').innerText(), /abababab|GRAIL inactivo|Servicio externo configurado/)
    assert.doesNotMatch(await servidor.getAttribute('title'), /abababab/)
    assert(await servidor.evaluate((e) => e.getBoundingClientRect().bottom <= innerHeight))
    await abrirSoporte(version.commit)
    await servicios('Inactivo', 'Configurado')
    // No sobrescribir el portapapeles real durante el ensayo.
    await p.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: { writeText: async (texto) => { window.shaCopiado = texto } },
      })
    })
    await soporte.getByRole('button', { name: 'Copiar identificador' }).click()
    await soporte.getByText('Identificador copiado').waitFor()
    assert.equal(await p.evaluate(() => window.shaCopiado), version.commit)
    await p.evaluate(() => {
      delete navigator.clipboard
      delete window.shaCopiado
    })
    await cerrarSoporte()
    await p.setViewportSize({ width: 390, height: 844 })
    await abrirSoporte(version.commit)
    await servicios('Inactivo', 'Configurado')
    await cerrarSoporte()
    await p.setViewportSize({ width: 1366, height: 768 })
    await abrirCuenta()
    const ultimaVersion = version.commit
    version = null
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await servidor.getByText('Estado sin confirmar').waitFor()
    await abrirSoporte(ultimaVersion)
    await soporte.getByText('Última versión conocida').waitFor()
    await soporte.getByText(/No se pudo consultar el servidor/).waitFor()
    assert.equal(await soporte.locator('dl').count(), 0)
    version = { commit: '', flash: false, grail: false }
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    await soporte.getByText('Identificador no disponible').waitFor()
    await servicios('Inactivo', 'Inactivo')
    assert.equal(await soporte.locator('code').count(), 0)
    assert.equal(await soporte.getByRole('button', { name: 'Copiar identificador' }).count(), 0)
    await soporte.getByRole('button', { name: 'Cerrar' }).click()
    await soporte.waitFor({ state: 'hidden' })
    await cuenta.click()
    await campo.fill('¿Qué utilidad proyecta la obra?')
    assert(await boton('Enviar').isDisabled())
    await p.getByText(/Un administrador debe configurar la IA para habilitar Odin Agent/).waitFor()
    assert.equal(consultas.length, 0)
    version = { commit: 'cd'.repeat(20), flash: true, grail: true }
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await abrirSoporte(version.commit)
    await servicios('Activo', 'Configurado')
    await cerrarSoporte()
    assert.doesNotMatch(await p.locator('body').innerText(), /cdcdcdcd/)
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
    assert.equal(lote.impacto.despues.entrega, '2026-09-16')
    await bandeja.getByText('Sin aplicar').waitFor()
    await bandeja.locator('summary').filter({ hasText: 'Revisar cambios' }).click()
    assert.match(await bandeja.innerText(), /−\$5\.400\.000/)
    assert.match(await bandeja.innerText(), /Espejos y cristales de servicios comunes/)
    assert.equal(consultas.length, 0)
    assert.deepEqual(await estado(), inicio)
    const primera = '¿Qué cambia en la ruta con esta planilla?'
    await enviar('progresivo', primera, lote)
    await ver('Ejecución en vivo')
    await p.locator('.ch-traza summary').filter({ hasText: 'Dirección (P02) para Espejos y cristales de servicios comunes' }).click()
    await p
      .locator('dd')
      .filter({ hasText: /^Dirección$/ })
      .first()
      .waitFor()
    assert(await boton('Enviar').isDisabled())
    assert.equal(await p.getByText(rutaVisible).count(), 0)
    await p.evaluate(() => window.terminarEnsayo())
    await ver(rutaVisible)
    await abrirDetalles()
    await ver('Cronología de la ejecución')
    await p.getByText('Ver ejecución y fuentes', { exact: true }).click()
    await ver('[E1] Ronda 1 (consultar direccion)')
    await ver('[E2] Ronda 1 (leer adjunto)')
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
    await click('Abrir Odin Agent')
    await click('Ampliar Odin Agent')
    await ver(rutaVisible)
    await quitar()
    assert.deepEqual(await estado(), inicio)
    console.log(
      '✓ Planilla simulada, ejecución progresiva, fuentes y navegación sin aplicar cambios'
    )

    const doc = await adjuntar(acta, 'chat/documentos')
    assert.equal(doc.fragmentos.F1.texto, privado)
    await bandeja.getByText(/Revisar texto extraído/).click()
    await bandeja.getByText(privado).waitFor()
    const segunda = '¿Qué dice el acta?'
    await campo.fill(segunda)
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(consultas.length, 1)
    await permiso.check()
    version = { ...version, modelo: 'Modelo alternativo simulado' }
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await p.getByText(/Modelo alternativo simulado\. Hasta 11 llamadas con costo/).waitFor()
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    await permiso.check()
    await enviar('acta', segunda, doc)
    await ver(sinCitas(respuestaActa))
    await ultimo.getByText('Hay interpretaciones sin verificar').waitFor()
    await abrirDetalles()
    assert.doesNotMatch(await ultimo.innerText(), /Cifras y referencias comprobadas/)
    await ver('Objetivos con respaldo (0 de 1)')
    assert(await p.locator('.ch-objetivos[open]').getByText(/Fuente citada · interpretación sin verificar/).isVisible())
    await p.locator('.ch-discrepancias').getByText(diferenciaActa, { exact: true }).waitFor()
    const traza = p.locator('.ch-turno').last().locator('.ch-traza').first()
    await traza.locator('summary').first().click()
    await ver('1 diferencia con la memoria de obra')
    await p.locator('blockquote').filter({ hasText: cita }).waitFor()
    await campo.fill('¿Puedo volver a consultarla?')
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    const [descarga] = await Promise.all([p.waitForEvent('download'), click('Descargar JSON')])
    const texto = await fs.readFile(await descarga.path(), 'utf8')
    assert.doesNotMatch(texto, /deepseek|flash|"modelo"|"tokens"|"llamadas"/i)
    const historial = JSON.parse(texto)
    assert(historial && texto.includes(respuestaRuta) && texto.includes(respuestaActa))
    assert.deepEqual(historial.turnos[1].respuesta.citas, [{ id: 'F2', ...doc.fragmentos.F2 }])
    assert.deepEqual(historial.turnos[1].respuesta.discrepancias, [diferenciaActa])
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
    await ver(rutaVisible)
    assert.equal(await p.getByText(ajeno).count(), 0)
    await p.evaluate((ajeno) => {
      for (const k of Object.keys(localStorage)) {
        if (k.startsWith('p165.chat.v5.') && localStorage.getItem(k).includes(ajeno))
          localStorage.removeItem(k)
      }
    }, ajeno)
    await ver(sinCitas(respuestaActa))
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
    await ver('El servicio no pudo completar la consulta. Revisa los datos y vuelve a intentarlo.')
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
    await ver('Archivo simulado sin escritura.')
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
    const nuevaFecha = '2026-04-16'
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
    await click('Volver a Odin Agent')
    assert(!(await permiso.isChecked()))
    sinDatosPrivados(await almacen())
    await quitar()
    console.log(
      '✓ Selección semántica, consentimiento, cambio de token y fecha sin escrituras ni proveedor externo'
    )
    await click('Nueva conversación')
    assert.equal(await p.getByText(sinCitas(respuestaActa)).count(), 0)
    await enviar('corte', 'Simular corte de conexión')
    await ver('La conexión terminó sin una respuesta verificada.')
    assert.equal(await campo.inputValue(), 'Simular corte de conexión')
    await editarFallida('Simular corte de conexión', inicio, 'completo')
    version = { ...version, commit: 'de'.repeat(20) }
    await enviar('corte', 'Consulta durante el despliegue')
    await ver('OdinIA se actualizó. Vuelve a enviar la pregunta.')
    assert.equal(await campo.inputValue(), 'Consulta durante el despliegue')
    await enviar('divergente', 'Simular otra versión')
    await ver(/El cierre cambió\. Vuelve a consultar\.|La respuesta pertenece a otro cierre\./)
    assert.equal(await p.getByText(descartada).count(), 0)
    // Recuperar otra pregunta invalida la autorización del acta en preparación.
    const antesDeEditar = consultas.length
    await adjuntar(acta, 'chat/documentos')
    await permiso.check()
    await ultimo.getByRole('button', { name: 'Editar y reenviar' }).press('Enter')
    assert(!(await permiso.isChecked()))
    assert(await boton('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(consultas.length, antesDeEditar)
    await quitar()
    const nueva = await adjuntar(ruta, 'previsualizar')
    await enviar('conflicto', 'Simular vencimiento del documento', nueva)
    await bandeja
      .getByRole('alert')
      .filter({ hasText: /vencida|venció/ })
      .waitFor()
    await campo.fill('¿Sigue vigente?')
    await ultimo.getByRole('button', { name: 'Editar y reenviar' }).press('Enter')
    assert.equal(await campo.inputValue(), 'Simular vencimiento del documento')
    assert(await boton('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(consultas.length, antesDeEditar + 1)
    sinDatosPrivados(await almacen())
    await click('Eliminar conversación')
    await click('Eliminar del navegador')
    // Tras el reenvío correcto se borra también la memoria del servidor antes de recargar.
    await ver(sinCitas(respuestaActa))
    await p.reload()
    await ver(sinCitas(respuestaActa))
    assert(!(await almacen()).includes('Simular corte de conexión'))
    const otra = await contexto.newPage()
    await otra.goto(origen + '/demo#chat')
    await otra.getByText(sinCitas(respuestaActa), { exact: true }).waitFor()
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
    assert.equal(await p.getByText(sinCitas(respuestaActa)).count(), 0)
    await p.reload()
    await campo.waitFor()
    await otra.close()
    await enviar('corte', 'Tras eliminar el historial')
    await ver('La conexión terminó sin una respuesta verificada.')
    assert.equal(consultas.length, 9)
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
    await enviar('cierre', 'Pregunta exclusiva del cierre original')
    await ver(sinCitas(respuestaCierre))
    const cambio = await p.request.post(origen + '/api/accion', {
      data: {version: inicio.version, accion: 'dotacion', personas: 12}
    })
    assert.equal(cambio.status(), 200)
    const nuevo = await estado()
    assert.notEqual(nuevo.version, inicio.version)
    await p.reload()
    await ver(sinCitas(respuestaCierre))
    const flujo = eventos(nuevo, 'nativo')
    flujo.splice(1, 0, { tipo: 'cobertura', escenarios: [8, 10, 12], ms: 2 })
    flujo.splice(-1, 0, { tipo: 'bloqueo', ms: 300, datos: {
      codigo: 'sin_resultados', causa: 'Los filtros no devolvieron coincidencias.', reintentable: false,
    } }, { tipo: 'correccion', ms: 301 })
    const simular = (referencia, personas, tasa = 0) => {
      const oferta = nuevo.calculo.escenarios.find(e => e.personas === personas)
      const datos = oferta ? {
        entrega: oferta.entrega, personas, atraso: oferta.atraso, utilidad: oferta.utilidad,
        refuerzo: oferta.refuerzo, tiene_cotizacion: true, neto: oferta.utilidad - nuevo.calculo.utilidad,
      } : {
        personas, entrega: '2026-09-02', atraso: 2, tiene_cotizacion: false, utilidad: null, neto: null,
      }
      return {
        ronda: 1, solicitud: { partida: 'P165', herramienta: 'simular_dotacion', referencia },
        datos: { S05: { ...datos, base_personas: nuevo.estado.personas, moneda: 'CLP',
          alcance: 'obra', alza_materiales_pct: tasa } },
      }
    }
    Object.assign(flujo.at(-1), {
      nativo: true, fuentes: ['I07', 'S05'], referencias: ['E1', 'E3', 'E4', 'E5'], cobertura: [8, 10, 12],
      texto: 'Compara **las dotaciones [E1]**. Con 8 personas [E3] al 2026-09-04 CLP 43926426. Neto -$800000 frente a 12 [E4]. 10 personas [E5] sin oferta.',
      suficiencia: [
        { id: 'O1', objetivo: 'Verificar índice', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] },
      ],
      pasos: [{ ronda: 1, solicitud: { partida: 'P165', herramienta: 'confiabilidad',
        referencia: 'E1', argumentos: { partida: 'P165' } },
        hechos: [{ partida: 'P165', indicador: 'indice', valor: '76', ruta: '/indice' }],
        datos: { I07: { origen: 'Muestra sintética', dimension: 'Plazo', indice: 76 } } },
        simular('E2', 8, 15), // Descartada por el agente durante la verificación.
        simular('E3', 8), simular('E4', 12), simular('E5', 10)],
      salida_modelo: { reasoning_content: 'contenido privado simulado' },
    })
    await campo.fill('Compara 8, 10 y 12 personas')
    siguiente = { caso: 'nativo', flujo }
    await click('Enviar')
    await abrirDetalles()
    await ver('1 corrección')
    await traza.locator('summary').first().click()
    await traza.locator('summary').filter({ hasText: 'Los filtros no devolvieron coincidencias.' }).waitFor()
    assert.equal(consultas.at(-1).version, nuevo.version)
    assert(!Object.hasOwn(consultas.at(-1), "previas"))
    assert(!(await almacen()).includes('contenido privado simulado'))
    console.log('✓ El cierre nuevo conserva el historial sin reenviar preguntas anteriores')
    await ver('Se evaluaron 8, 10, 12 personas')
    const tabla = p.getByRole('table', { name: 'Proyección por dotación' }).last()
    assert.equal(await tabla.locator('tbody tr').count(), 3)
    assert.match(await tabla.innerText(), /44\.726\.426/)
    assert.match(await tabla.innerText(), /−\$800\.000/)
    assert.match(await tabla.innerText(), /Sin cotización/)
    assert.equal(await tabla.getByText('Solo cotización').count(), 2)
    await ver('Neto frente a 12 personas en CLP sin IVA. Sin alza de materiales')
    const sintesis = p.locator('.ch-texto').filter({ hasText: 'las dotaciones' }).first()
    assert((await sintesis.innerText()).includes('4 sep 2026 $43.926.426. Neto −$800.000'))
    assert((await almacen()).includes('2026-09-04 CLP 43926426'))
    const evidenciaIndice = p.locator('.ch-turno').last().getByRole('button', { name: 'Consultar evidencia E1' })
    await ver('Objetivos con respaldo (1 de 1)')
    await evidenciaIndice.click()
    await ver('Muestra sintética')
    await p.getByText('Pavimento de terciado estructural del Bloque D indice 76').click()
    await ver('/indice')
    await click('Volver a la respuesta')
    await p.setViewportSize({ width: 360, height: 800 })
    await p.reload()
    await abrirDetalles()
    await ver('Objetivos con respaldo (1 de 1)')
    await evidenciaIndice.click()
    await ver('Muestra sintética')
    await p.getByText('Pavimento de terciado estructural del Bloque D indice 76').click()
    await ver('/indice')
    assert.equal(await p.getByText('contenido privado simulado').count(), 0)
    assert(await p.locator('.ch-detalle').evaluate(el => el.scrollWidth <= el.clientWidth))
    assert.deepEqual(errores, [])
    console.log('✓ Citas interactivas y cobertura del agente tras recargar en móvil')
    await click('Volver a la respuesta')
    const ausencia = 'P250 no existe en esta obra. No corresponde atribuirle costos, aumentos de presupuesto ni aprobaciones.'
    const ausente = {
      tipo: 'resultado', nativo: true, version: nuevo.version, ensayo: nuevo.estado.ronda, ms: 0,
      texto: ausencia, parcial: 'partida_ausente', aclaracion: false, guardado: false,
      llamadas: [], pasos: [], fuentes: [], referencias: [], suficiencia: [], cobertura: [], metas: [],
    }
    await campo.fill('¿Cuánto costó P250 y quién aprobó su aumento de 50 millones?')
    siguiente = { caso: 'nativo', flujo: [flujo[0], ausente] }
    await click('Enviar')
    await ultimo.getByText(ausencia, { exact: true }).waitFor()
    await p.reload()
    await ultimo.getByText(ausencia, { exact: true }).waitFor()
    await abrirDetalles()
    await ultimo.getByText('Investigación parcial, la partida no existe en esta obra').waitFor()
    assert.doesNotMatch(await ultimo.innerText(), /Sincronización pendiente|Cifras y referencias comprobadas/)
    console.log('✓ P250 ausente antes de investigar y después de recargar')
    for (const [codigo, causa] of [
      ['plan_invalido', 'falta precisar la consulta'],
      ['herramienta_rechazada', 'falta corregir los datos de la consulta'],
      ['cita_invalida', 'No se pudieron verificar todas las citas'],
    ]) {
      const resultado = {
        ...flujo.at(-1), parcial: codigo, cobertura: [],
        texto: '¿Qué corte deseas verificar?', aclaracion: true, fuentes: [], pasos: [], referencias: [],
        suficiencia: codigo === 'plan_invalido' ? [] : [{
          id: 'O2', objetivo: 'Revisar la orden', estado: 'sin_resultados', detalle: 'Sin coincidencias', referencias: [],
        }],
      }
      await campo.fill('Verificar el cuarto corte')
      siguiente = { caso: 'nativo', flujo: [flujo[0], resultado] }
      await click('Enviar')
      await ultimo.getByText('¿Qué corte deseas verificar?', { exact: true }).waitFor()
      if (codigo === 'cita_invalida') {
        await ultimo.getByText(causa).waitFor()
        assert.equal(await ultimo.getByRole('button', { name: 'Ver detalles' }).getAttribute('aria-expanded'), 'false')
      }
      await abrirDetalles()
      if (codigo !== 'cita_invalida') await ver('Investigación parcial, ' + causa)
      assert.doesNotMatch(await ultimo.innerText(), /Cifras y referencias comprobadas/)
    }
    await p.reload()
    await ultimo.getByText('No se pudieron verificar todas las citas').waitFor()
    await abrirDetalles(p.locator('.ch-turno').nth(-3))
    await abrirDetalles()
    await ver('Investigación parcial, falta precisar la consulta')
    assert.equal(await ultimo.getByText('No se pudieron verificar todas las citas').count(), 1)
    assert.deepEqual(errores, [])
    console.log('✓ El chat conserva aclaraciones y parciales diferenciados al recargar')

    await p.setViewportSize({ width: 1366, height: 768 })
    await click('Nueva conversación')
    const parcial = structuredClone(flujo)
    Object.assign(parcial.at(-1), {
      texto: 'Índice verificado [E1]. Falta revisar la orden [E3] [E4].\nSincronización pendiente para O2 [E3].',
      parcial: 'rondas', cobertura: [], referencias: ['E1', 'E3', 'E4'],
      suficiencia: [
        ...flujo.at(-1).suficiencia,
        { id: 'O2', objetivo: 'Revisar la orden', estado: 'sincronizacion', detalle: 'Sincronización pendiente', referencias: ['E3', 'E4'] },
      ],
    })
    await campo.fill('Revisa la orden antes de recomendar una dotación')
    siguiente = { caso: 'nativo', flujo: parcial }
    await click('Enviar')
    const verificarParcial = async () => {
      const verMas = ultimo.getByRole('button', { name: 'Ver detalles', exact: true })
      await verMas.waitFor()
      assert.equal(await verMas.getAttribute('aria-expanded'), 'false')
      assert.match(await ultimo.innerText(), /Índice verificado\. Falta revisar la orden\./)
      assert.doesNotMatch(await ultimo.innerText(), /\[E\d+\]|Objetivos con respaldo|Cronología|Sincronización pendiente|O2 ·/)
      const cantidad = consultas.length
      const ancho = p.viewportSize().width
      await cerrarAvisoHistorial()
      const captura = estado => p.locator('.ch-dialogo').screenshot({ path: process.env.GUIA + '/169-' + ancho + '-' + estado + '.png' })
      await captura('lectura')
      await verMas.press('Enter')
      await ver('Objetivos con respaldo (1 de 2)')
      await captura('detalle')
      await ultimo.getByRole('button', { name: 'Ocultar detalles' }).press('Escape')
      assert.equal(await verMas.getAttribute('aria-expanded'), 'false')
      assert(await verMas.evaluate(el => el === document.activeElement))
      await abrirDetalles()
      assert.equal(consultas.length, cantidad)
      await ver('[O2] Revisar la orden')
      await ver('Investigación parcial por límite de rondas')
      const turno = p.locator('.ch-turno').last()
      assert.equal(await turno.getByText('Cifras y referencias comprobadas').count(), 0)
      assert.equal(await turno.getByRole('table').count(), 0)
    }
    await verificarParcial()
    await p.setViewportSize({ width: 360, height: 800 })
    await p.reload()
    await verificarParcial()
    await p.setViewportSize({ width: 1366, height: 768 })
    for (const activa of [6, 8, 12]) {
      await click('Nueva conversación')
      const simulaciones = structuredClone(flujo)
      const equipos = [6, 8, 12]
      const utilidad = nuevo.calculo.escenarios.find(e => e.personas === activa).utilidad
      const pasos = equipos.map((n, i) => {
        const paso = simular('E' + (i + 1), n)
        const s = paso.datos.S05
        Object.assign(s, { base_personas: activa, neto: s.utilidad - utilidad })
        return paso
      })
      Object.assign(simulaciones.at(-1), {
        texto: 'Compara los refuerzos [E1] [E2] [E3].', pasos, parcial: undefined, suficiencia: undefined,
        fuentes: ['S05'], referencias: ['E1', 'E2', 'E3'], cobertura: equipos,
      })
      await campo.fill('Compara 6, 8 y 12 personas según costo de refuerzo')
      siguiente = { caso: 'nativo', flujo: simulaciones }
      await click('Enviar')
      await abrirDetalles()
      const filas = p.locator('.ch-turno').last().locator('.comparar55 tbody tr')
      await filas.first().waitFor()
      for (const [i, costo] of ['$0', '$920.000', '$1.920.000'].entries()) {
        assert.equal(await filas.nth(i).getByText('Refuerzo total ' + costo, { exact: true }).count(), 1)
        assert.equal(await filas.nth(i).getByText('Actual', { exact: true }).count(), Number(equipos[i] === activa))
      }
    }
    for (const [tasa, alcance, aplicada, mensaje] of [
      [15, 'obra', false, /El alza de materiales quedó sin aplicar/],
      [15, 'P165', true, /Los escenarios usan supuestos distintos/],
      [0, 'obra', true, /Los escenarios usan supuestos distintos/],
      [0, 'P165', true, /Los escenarios usan supuestos distintos/],
    ]) {
      await click('Nueva conversación')
      const simulaciones = structuredClone(flujo)
      const resultado = simulaciones.at(-1)
      const base = simular('E3', 8, tasa)
      const refuerzo = simular('E4', 12, 15)
      Object.assign(refuerzo.datos.S05, { alcance, alza_aplicada: aplicada })
      Object.assign(resultado, {
        texto: 'Dotación vigente [E3] y alternativa [E4].',
        parcial: undefined, suficiencia: undefined,
        pasos: [base, refuerzo], fuentes: ['S05'], referencias: ['E3', 'E4'], cobertura: [8, 12],
      })
      await campo.fill('Compara el costo de materiales')
      siguiente = { caso: 'nativo', flujo: simulaciones }
      await click('Enviar')
      const turno = p.locator('.ch-turno').last()
      await turno.getByText(mensaje).waitFor()
      assert.equal(await turno.getByText('Cifras y referencias comprobadas').count(), 0)
      assert.equal(await turno.getByRole('table', { name: 'Proyección por dotación' }).count(), 0)
    }
    await click('Nueva conversación')
    const recuperadas = [6, 8, 12].map((personas, i) => {
      const paso = simular('E' + (i + 2), personas)
      delete paso.datos.S05.disponible
      paso.datos.S05.extension = nuevo.calculo.escenarios.find(e => e.personas === personas).extension
      Object.assign(paso.datos.S05, {
        partida: 'P165', costo_dia_atraso_clp: 450000, tiene_cotizacion: true,
        fuente: { version: nuevo.version, corte: nuevo.calculo.corte },
      })
      return paso
    })
    const refs = recuperadas.map(paso => paso.solicitud.referencia)
    const rescate = {
      ...flujo.at(-1), parcial: 'cita_invalida', fuentes: ['S05'], cobertura: [],
      referencias: refs, guardado: false,
      texto: 'Simulación parcial de P165 en pesos chilenos.\n' +
        recuperadas.map(paso => '- ' + paso.datos.S05.personas + ' personas, por día de atraso $450.000 [' +
          paso.solicitud.referencia + '].').join('\n') + '\nLa simulación no confirma disponibilidad de la cuadrilla.',
      pasos: [simular('E1', 8, 15), ...recuperadas],
      suficiencia: [{ id: 'O1', objetivo: 'Comparar dotaciones', estado: 'recuperada',
        detalle: 'Cálculos disponibles', referencias: refs }],
    }
    await campo.fill('Compara 6, 8 y 12 personas en P165')
    siguiente = { caso: 'nativo', flujo: [flujo[0], rescate] }
    await click('Enviar')
    const proyecciones = ultimo.getByRole('region', { name: 'Simulación parcial de Pavimento de terciado estructural del Bloque D' })
    for (const width of [1366, 768, 320]) {
      await p.setViewportSize({ width, height: 800 })
      if (width === 320) await p.reload()
      await proyecciones.waitFor()
      await ultimo.getByText('No se pudieron verificar todas las citas').waitFor()
      assert.equal(await proyecciones.getByRole('listitem').count(), 3)
      assert.match(await proyecciones.innerText(), /\$450\.000/)
      assert.match(await proyecciones.innerText(), /no confirma disponibilidad/)
      for (const [i, paso] of recuperadas.entries()) {
        const fila = proyecciones.getByRole('listitem').nth(i)
        const { utilidad, refuerzo, extension, personas } = paso.datos.S05
        assert.match(await fila.innerText(), new RegExp(personas + ' personas'))
        for (const valor of [utilidad, refuerzo, extension]) {
          assert((await fila.innerText()).includes('$' + valor.toLocaleString('es-CL')))
        }
        assert(await fila.evaluate(el => el.scrollWidth <= el.clientWidth))
      }
      await p.locator('.ch-dialogo').screenshot({ path: process.env.GUIA + '/216-' + width + '.png' })
    }
    await abrirDetalles()
    await ultimo.getByRole('button', { name: 'Consultar evidencia E4' }).click()
    await ultimo.getByRole('region', { name: 'Evidencia E4' })
      .getByText('Costo por día de atraso', { exact: true }).waitFor()
    assert.doesNotMatch(await ultimo.innerText(), /Cifras y referencias comprobadas/)
    await click('Volver a la respuesta')
    console.log('✓ Los escenarios recuperados muestran solo los cálculos citados y conservan la advertencia')
    await click('Nueva conversación')
    const memoria = {
      estado: 'verificada', version_consultada: nuevo.version, evidencias: [
        { tipo: 'Dotación', version: inicio.version, vigencia: 'historica', fuente: 'eventos:1' },
        { tipo: 'Dotación', version: nuevo.version, vigencia: 'revision_actual', fuente: 'Terreno' },
        { tipo: 'Acta', version: inicio.version, vigencia: 'historica', folio: 'D04', fragmento: 'F4' },
        { tipo: 'Acta', version: nuevo.version, vigencia: 'revision_actual', folio: 'D05', fragmento: 'F4' },
      ],
    }
    await campo.fill('¿Cuál era la dotación anterior?')
    siguiente = { caso: 'nativo', flujo: [flujo[0], {
      ...flujo.at(-1), fuentes: ['GRAIL'], referencias: ['E1'], cobertura: [], suficiencia: [],
      texto: 'En un cierre anterior había 8 personas [E1]. En el actual hay 12 personas [E1].',
      pasos: [{ ronda: 1, solicitud: { partida: 'P165', herramienta: 'buscar_grail', referencia: 'E1' },
        datos: { GRAIL: memoria }, hechos: [
          { indicador: 'personas', valor: '8', historico: true, segmento: 1, ruta: '/evidencias/0/personas' },
          { indicador: 'personas', valor: '12', segmento: 2, ruta: '/evidencias/1/personas' },
        ] }],
    }] }
    await click('Enviar')
    await ultimo.getByText('En un cierre anterior había 8 personas. En el actual hay 12 personas.').waitFor()
    await p.reload()
    await ultimo.getByText('En un cierre anterior había 8 personas. En el actual hay 12 personas.').waitFor()
    await abrirDetalles()
    await ultimo.getByRole('button', { name: 'Consultar evidencia E1' }).first().click()
    const detalle = ultimo.getByRole('region', { name: 'Evidencia E1' })
    await detalle.getByText(/Antecedente histórico.*personas 8/).waitFor()
    await detalle.getByText('Dotación (cierre anterior ' + inicio.version + ')').waitFor()
    await detalle.getByText('Dotación (cierre consultado ' + nuevo.version + ')').waitFor()
    await detalle.getByText(/Acta D04, fragmento F4 \(cierre anterior/).waitFor()
    await detalle.getByText(/Acta D05, fragmento F4 \(cierre consultado/).waitFor()
    await cerrarAvisoHistorial()
    await p.locator('.ch-dialogo').screenshot({ path: process.env.GUIA + '/217-320.png' })
    await click('Volver a la respuesta')
    await p.setViewportSize({ width: 1366, height: 768 })
    console.log('✓ Las evidencias del mismo corte distinguen el cierre anterior del consultado')
    for (const vigencia of [undefined, 'historica']) {
      await click('Nueva conversación')
      await campo.fill('¿Qué fecha de entrega tenemos?')
      const evidencias = [{ fuente: 'eventos:1', version: inicio.version, vigencia }]
      siguiente = { caso: 'nativo', flujo: [flujo[0], {
        ...flujo.at(-1), fuentes: ['GRAIL'], referencias: ['E1'], cobertura: [], suficiencia: [],
        texto: 'Entrega proyectada 2026-09-04 previa autorización de jefatura [E1].',
        pasos: [{ ronda: 1, solicitud: { partida: 'P165', herramienta: 'buscar_grail', referencia: 'E1' },
          datos: { GRAIL: { estado: 'verificada', evidencias } } }],
      }] }
      await click('Enviar')
      await ultimo.getByText(/cierres anteriores sin identificar/).waitFor()
      await p.reload()
      await ultimo.getByText(/cierres anteriores sin identificar/).waitFor()
      assert.doesNotMatch(await ultimo.innerText(), /Entrega proyectada|2026-09-04|4 sep 2026/)
      await abrirDetalles()
      await ultimo.getByText(/Entrega proyectada 4 sep 2026/).waitFor()
      assert.doesNotMatch(await ultimo.innerText(), /Cifras y referencias comprobadas/)
    }
    console.log('✓ Un turno antiguo sin vigencia conserva el original solo en los detalles')
    await click('Nueva conversación')
    await campo.fill('¿Es creíble la promesa de entrega?')
    siguiente = { caso: 'nativo', flujo: [flujo[0], {
      ...flujo.at(-1), fuentes: ['C01', 'GRAIL'], referencias: ['E1', 'E2'], cobertura: [],
      parcial: 'cita_invalida', texto: 'La promesa está condicionada [E1].\nO2 · Fuente localizada [E2]',
      suficiencia: [{ id: 'O2', objetivo: 'Antecedentes', estado: 'recuperada',
        detalle: 'Fuente localizada', referencias: ['E2'] }],
      pasos: [
        { ronda: 1, solicitud: { partida: 'P165', herramienta: 'evaluar_promesa', referencia: 'E1' },
          datos: { C01: { promesa: 'Condicionada' } } },
        { ronda: 1, solicitud: { partida: 'P165', herramienta: 'buscar_grail', referencia: 'E2' },
          datos: { GRAIL: memoria } },
      ],
    }] }
    await click('Enviar')
    await ultimo.getByText('La promesa está condicionada.', { exact: true }).waitFor()
    assert.doesNotMatch(await ultimo.innerText(), /cierres anteriores sin identificar|Fuente localizada/)
    console.log('✓ Un antecedente solo en el balance no oculta la evaluación vigente')
    await click('Nueva conversación')
    await campo.fill('¿Qué tres partidas tienen mayor sobrecosto?')
    const partidas = [{ partida: 'P063', desvio_clp: 2454748 }, { partida: 'P008', desvio_clp: 2082630 },
      { partida: 'P033', desvio_clp: 1541829 }]
    siguiente = { caso: 'nativo', flujo: [flujo[0], {
      ...flujo.at(-1), fuentes: ['RANK'], referencias: ['E1'], cobertura: [], suficiencia: [],
      texto: 'Sobrecostos de P063, P008 y P033 [E1].',
      pasos: [{ ronda: 1, solicitud: { partida: 'ranking_partidas', herramienta: 'ranking_partidas', referencia: 'E1' },
        datos: { RANK: { unidad: 'CLP', fuente: { version: nuevo.version }, partidas } } }],
    }] }
    await click('Enviar')
    await abrirDetalles()
    await ultimo.getByRole('button', { name: 'Consultar evidencia E1' }).click()
    await detalle.getByText('Sobrecosto proyectado', { exact: true }).waitFor()
    assert.deepEqual(await detalle.locator('dt:visible').allTextContents(), [
      'Aislación térmica del Bloque D',
      'Barandas y pasamanos del Bloque C',
      'Moldaje de sobrecimientos del Bloque D',
    ])
    assert.deepEqual(await detalle.locator('dd:visible').allTextContents(),
      partidas.map(f => '$' + f.desvio_clp.toLocaleString('es-CL')))
    console.log('✓ Las partidas conservan el orden del motor y los montos en pesos')
    await click('Nueva conversación')
    const incompleto = structuredClone(flujo)
    Object.assign(incompleto.at(-1), {
      texto: 'Investigación parcial. Revisa los resultados por objetivo.',
      parcial: 'tiempo', cobertura: [], pasos: [], fuentes: [], referencias: [],
      suficiencia: [{ id: 'O1', objetivo: 'Revisar plazo', detalle: 'Falta evidencia', estado: 'sin_resultados', referencias: [] }],
    })
    await campo.fill('¿Qué plazo está respaldado?')
    siguiente = { caso: 'nativo', flujo: incompleto }
    await click('Enviar')
    await abrirDetalles()
    await ver('Investigación parcial por límite de tiempo')
    await ver('No pude verificar la respuesta con los antecedentes disponibles.')
    await ver('Objetivos con respaldo (0 de 1)')
    const sinDocumento = structuredClone(incompleto)
    sinDocumento.at(-1).discrepancias = ['Diferencia sin documento.']
    await campo.fill('Revisa el plazo sin adjuntos')
    siguiente = { caso: 'nativo', flujo: sinDocumento }
    await click('Enviar')
    await p.locator('.ch-turno').last().getByRole('alert').waitFor()
    assert(!(await almacen()).includes('Diferencia sin documento.'))
    console.log('✓ Investigación parcial sin cifras ni fuentes inventadas')
    console.log('✓ Aviso sin tabla para alza pendiente, alcances distintos o tasas diferentes')
    await click('Nueva conversación')
    const fragmento = { origen: 'línea 1', texto: 'P165 · Dotación simulada de 10 personas.' }
    const diferencia = 'P165 · Dotación · v1 F1 = 8 frente a adjunto F1 = 10'
    const referencia = { id: 'F1', ...fragmento }
    const interno = 'identificador-interno-simulado'
    const evidencia = {
      tipo: 'texto', total: 1, aplicado: false,
      discrepancias: [diferencia],
    }
    const cierre = { version: nuevo.version, ensayo: nuevo.estado.ronda }
    const resultado = {
      ...cierre, tipo: 'resultado', nativo: true, ms: 250,
      texto: 'Contrasta el acta [E1] [E3] con el cierre [E2].',
      fuentes: ['DOC', 'C01'], referencias: ['E1', 'E3', 'E2'],
      citas: [{ ...referencia, diagnostico: interno }], discrepancias: [diferencia],
      llamadas: [{ modelo: 'simulado', tokens: 120, id: interno }],
      pasos: [
        {
          ronda: 1,
          solicitud: { partida: 'leer_adjunto', herramienta: 'leer_adjunto', argumentos: {}, referencia: 'E1', id: interno },
          hechos: [{ ruta: '/fragmentos/F1/texto', origen: 'F1 · línea 1' }],
          datos: { DOC: evidencia },
        },
        {
          ronda: 1,
          solicitud: { partida: 'cierre', herramienta: 'cierre', argumentos: {}, referencia: 'E2' },
          datos: { C01: { personas: nuevo.estado.personas } },
        },
        {
          ronda: 2,
          solicitud: { partida: 'leer_adjunto', herramienta: 'leer_adjunto', argumentos: { desde: 1 }, referencia: 'E3' },
          datos: { DOC: evidencia },
        },
      ],
    }
    const eventosActa = [
      { tipo: 'cierre', ...cierre, ms: 0 },
      { tipo: 'documento', clase: 'texto', fragmentos: 1, ms: 0 },
      { tipo: 'contraste', cantidad: 1, ms: 0 },
      { tipo: 'herramienta', codigo: 'DOC', partida: 'leer_adjunto', datos: evidencia, ms: 120 },
      { tipo: 'relectura', referencia: 'E1', pagina: 2, ms: 140, datos: { pagina: privado } },
    ]
    async function consultarActa(pregunta, respuesta) {
      const [previa] = await Promise.all([
        p.waitForResponse(origen + '/api/chat/documentos'),
        p.locator('#archivo-chat').setInputFiles({ ...acta, buffer: Buffer.from(fragmento.texto) }),
      ])
      const documento = await previa.json()
      assert.equal(documento.version, nuevo.version)
      assert.deepEqual(documento.fragmentos.F1, fragmento)
      tokens.push(documento.token)
      await campo.fill(pregunta)
      await permiso.check()
      siguiente = { caso: 'nativo', flujo: [...eventosActa, respuesta] }
      await Promise.all([p.waitForResponse(origen + '/api/chat/eventos'), click('Enviar')])
      assert.equal(consultas.at(-1).documento, documento.token)
      assert.equal(consultas.at(-1).compartir_texto, true)
      assert(!JSON.stringify(consultas.at(-1)).includes(fragmento.texto))
    }
    const verificarActa = async () => {
      await abrirDetalles()
      await p.locator('.ch-turno blockquote').filter({ hasText: fragmento.texto }).waitFor()
      assert.equal(await p.locator('.ch-turno blockquote').count(), 1)
      await p.locator('.ch-discrepancias').getByText(diferencia, { exact: true }).waitFor()
      assert(!(await almacen()).includes(interno))
    }
    await consultarActa('¿Coincide el acta simulada con el cierre?', resultado)
    await verificarActa()
    await p.reload()
    await verificarActa()
    const [archivoActa] = await Promise.all([p.waitForEvent('download'), click('Descargar JSON')])
    const registroActa = await fs.readFile(await archivoActa.path(), 'utf8')
    const turnoActa = JSON.parse(registroActa).turnos.at(-1)
    assert.deepEqual(turnoActa.eventos.find(e => e.tipo === 'relectura'),
      { tipo: 'relectura', referencia: 'E1', pagina: 2, ms: 140 })
    const exportada = turnoActa.respuesta
    assert.deepEqual(exportada.citas, [referencia])
    assert.deepEqual(exportada.discrepancias, [diferencia])
    assert(!registroActa.includes(interno))
    sinDatosPrivados(registroActa)

    const soloActa = {
      ...resultado, texto: 'Falta el contraste con la obra.', referencias: ['E1'],
      parcial: 'acciones', fuentes: ['DOC'], citas: [referencia],
      suficiencia: [{ id: 'O1', objetivo: 'Revisar el acta', detalle: 'Fuente localizada', estado: 'recuperada', referencias: ['E1'] }],
    }
    await consultarActa('Comprueba la orden adjunta.', soloActa)
    await abrirDetalles(p.locator('.ch-turno').filter({ hasText: 'Comprueba la orden adjunta.' }))
    await ver('Investigación parcial por límite de acciones')
    await p.locator('.ch-turno').last().locator('blockquote').filter({ hasText: fragmento.texto }).waitFor()
    await p.locator('.ch-turno').last().getByRole('button', { name: 'Consultar evidencia E1' }).click()
    await click('Volver a la respuesta')
    const cualitativa = {
      ...resultado, texto: 'Revisar el acta antes de conciliar [E1] [E2].', referencias: ['E1', 'E2'],
      citas: [], pasos: [{ ...resultado.pasos[0], hechos: [] }, resultado.pasos[1]],
    }
    await consultarActa('Compara los respaldos de terreno.', cualitativa)
    await ver(sinCitas(cualitativa.texto))
    assert.equal(await p.locator('.ch-turno').last().locator('blockquote').count(), 0)
    const alterada = { ...referencia, texto: 'Texto ajeno a los fragmentos citados.' }
    const paginaAlterada = {
      ...resultado.pasos[2],
      hechos: [{ ruta: '/fragmentos/F1/texto', origen: 'F1 · línea 2' }],
    }
    for (const [caso, cambio] of [
      ['Cita alterada', { citas: [alterada] }],
      ['Cita alterada en parcial', { ...soloActa, citas: [alterada] }],
      ['Identificador de cita inválido', { citas: [{ ...referencia, id: 'F0' }] }],
      ['Cita duplicada', { citas: [referencia, referencia] }],
      ['Origen alterado', { citas: [{ ...referencia, origen: 'línea 2' }] }],
      ['Referencia documental omitida', { referencias: ['E2'] }],
      ['Objetivo sin evidencia vinculada', { suficiencia: [{ id: 'O1', objetivo: 'Revisar el acta',
        detalle: 'Con respaldo', estado: 'confirmada', referencias: ['E99'] }] }],
      ['Citas vacías con F1 explícito', { ...cualitativa, texto: 'Revisa F1 [E1] y el cierre [E2].' }],
      ['Hechos sin citas', { citas: [] }],
      ['Hecho nuevo sin origen', {
        pasos: [{ ...resultado.pasos[0], hechos: [{ ruta: '/fragmentos/F1/texto' }] }, ...resultado.pasos.slice(1)],
      }],
      ['Discrepancia alterada', { discrepancias: ['Diferencia ajena al acta.'] }],
      ['Falta la referencia de obra', { texto: 'Revisa el acta [E1] [E3].', referencias: ['E1', 'E3'] }],
      ['Referencia inexistente', { texto: resultado.texto + ' Revisa también [E9].' }],
      ['Referencia sin fuente declarada', {
        texto: resultado.texto + ' Revisa también [E4].',
        pasos: [...resultado.pasos, {
          ronda: 2, solicitud: { partida: 'P165', referencia: 'E4' }, datos: { B03: { partida: 'P165' } },
        }],
      }],
      ['Resultado anterior sin pasos', { nativo: false, pasos: [], texto: 'Sin respaldo del motor.' }],
      ['Páginas incompatibles', { pasos: [...resultado.pasos.slice(0, 2), paginaAlterada] }],
    ]) {
      await consultarActa(caso, { ...resultado, ...cambio })
      await p.locator('.ch-turno').filter({ hasText: caso }).getByRole('alert').waitFor()
    }
    assert(!(await almacen()).includes(alterada.texto))
    assert(!(await almacen()).includes('Diferencia ajena al acta.'))
    await consultarActa('Aclara la pregunta.', {
      ...resultado, aclaracion: true, texto: '¿Qué dato del acta quieres revisar?',
      citas: [], fuentes: [], referencias: [], pasos: [],
    })
    await abrirDetalles()
    await ver('Aclaración solicitada')
    // En versiones anteriores el origen solo figuraba en la cita y la aclaración conservaba diferencias.
    await p.evaluate((prefijo) => {
      const clave = Object.keys(localStorage).find(k => k.startsWith(prefijo) &&
        JSON.parse(localStorage.getItem(k)).turnos.at(-1).pregunta === 'Aclara la pregunta.')
      if (!clave) throw Error('Falta el hilo del acta para comprobar compatibilidad.')
      const hilo = JSON.parse(localStorage.getItem(clave))
      delete hilo.turnos[0].respuesta.pasos[0].hechos[0].origen
      hilo.turnos.at(-1).respuesta.discrepancias = ['Diferencia antigua sin fuente']
      localStorage.setItem(clave, JSON.stringify(hilo))
    }, prefijo)
    await p.reload()
    await abrirDetalles()
    await ver('Aclaración solicitada')
    await abrirDetalles(p.locator('.ch-turno').filter({ hasText: 'Comprueba la orden adjunta.' }))
    await ver('Investigación parcial por límite de acciones')
    await ver(sinCitas(cualitativa.texto))
    assert.equal(await p.getByText('Diferencia antigua sin fuente').count(), 0)
    const [anterior] = await Promise.all([p.waitForEvent('download'), click('Descargar JSON')])
    const historialAnterior = await fs.readFile(await anterior.path(), 'utf8')
    assert(!historialAnterior.includes('Diferencia antigua sin fuente'))
    assert.deepEqual(JSON.parse(historialAnterior).turnos[0].respuesta.citas, [referencia])
    sinDatosPrivados(await almacen())
    assert.deepEqual(errores, [])
    console.log('✓ Acta nativa, páginas solapadas, citas, discrepancias, aclaración y rechazo de evidencia incoherente')

    await click('Nueva conversación')
    const costo = await adjuntar({
      name: 'P019.csv', mimeType: 'text/csv',
      buffer: Buffer.from('partida_id,etc_clp,respaldo\nP019,1755239,' + respaldoPlanilla + '\n'),
    }, 'previsualizar', nuevo.version)
    assert.deepEqual(costo.filas[0].cambios, [{ campo: 'etc_clp', antes: 1255239, despues: 1755239 }])
    for (const [pregunta, cambio] of [
      ['Identificador de planilla ajeno', { id: 'F99' }],
      ['Fila de planilla alterada', { origen: 'planilla 1, fila 3' }],
      ['Importe de planilla alterado', { texto: costoPlanilla.replace('1755239', '1755240') }],
      ['Importe truncado', { texto: 'P019 · Costo pendiente' }],
      ['¿Qué cambia en la partida de la planilla?', null],
    ]) {
      const pasos = eventos(nuevo, 'planilla', costo)
      if (cambio) Object.assign(pasos.at(-1).citas[0], cambio)
      siguiente = { caso: 'planilla', flujo: pasos }
      await campo.fill(pregunta)
      await Promise.all([p.waitForResponse(origen + '/api/chat/eventos'), click('Enviar')])
      const cuerpo = consultas.at(-1)
      assert.equal(cuerpo.documento, costo.token)
      assert(!JSON.stringify(cuerpo).includes(respaldoPlanilla))
      assert(!JSON.stringify(cuerpo).includes(costoPlanilla))
      if (cambio) await p.locator('.ch-turno').filter({ hasText: pregunta }).getByRole('alert').waitFor()
      else await ver(costoVisible)
    }
    await p.reload()
    await ver(costoVisible)
    const [planilla] = await Promise.all([p.waitForEvent('download'), click('Descargar JSON')])
    const exportacion = await fs.readFile(await planilla.path(), 'utf8')
    const registros = JSON.parse(exportacion).turnos
    assert(registros.slice(0, 4).every(t => t.error && !t.respuesta))
    assert.deepEqual(registros.at(-1).respuesta.citas, [
      { id: 'F1', origen: 'planilla 1, fila 2', texto: costoPlanilla },
    ])
    sinDatosPrivados(exportacion)
    sinDatosPrivados(await almacen())
    assert.deepEqual(errores, [])
    console.log('✓ Planilla P019 cotejada con identificador, fila e importes de la vista previa')

    await click('Nueva conversación')
    await click('Hoy')
    await ver('Resumen ejecutivo')
    await click('Abrir Odin Agent')
    await boton('Ampliar Odin Agent').waitFor()
    const dotacion = eventos(nuevo, 'nativo')
    const personas = nuevo.estado.personas
    const frase = 'El cierre vigente registra ' + personas + ' personas. Aún no pude verificar sus nombres.'
    Object.assign(dotacion.at(-1), {
      texto: frase + ' [E1]\nO2 · Sincronización pendiente',
      parcial: 'fuentes',
      suficiencia: [
        { id: 'O1', objetivo: 'Verificar la dotación del cierre', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] },
        { id: 'O2', objetivo: 'Revisar la nómina', estado: 'sincronizacion', detalle: 'Sincronización pendiente', referencias: [] },
      ],
    })
    await campo.fill('¿Cuántas personas hay en el cierre y quiénes son?')
    siguiente = { caso: 'nativo', flujo: dotacion }
    await click('Enviar')
    await ver(frase)
    const panel = p.locator('.ch-acoplado .ch-dialogo')
    assert.equal((await panel.locator('.ch-texto').innerText()).trim(), frase)
    await cerrarAvisoHistorial()
    await panel.screenshot({ path: process.env.GUIA + '/169-panel-lectura.png' })
    await abrirDetalles()
    await ver('Objetivos con respaldo (1 de 2)')
    const soloEstados = structuredClone(dotacion)
    soloEstados.at(-1).texto = 'O1 · Con respaldo [E1]\nO2 · Sincronización pendiente'
    await panel.locator('.detalle-turno > button').evaluate(el => el.scrollIntoView({ block: 'start' }))
    await panel.screenshot({ path: process.env.GUIA + '/169-panel-detalle.png' })
    await ultimo.getByRole('button', { name: 'Ocultar detalles' }).press('Escape')
    await boton('Ampliar Odin Agent').waitFor()
    await ver(frase)
    await campo.fill('Consulta los objetivos verificados del cierre')
    siguiente = { caso: 'nativo', flujo: soloEstados }
    await click('Enviar')
    await ver('Hay información verificada. Abre los detalles para consultar los objetivos con respaldo.')
    await abrirDetalles()
    await ultimo.getByText('Objetivos con respaldo (1 de 2)').waitFor()
    assert.deepEqual(errores, [])
    await enviar('corte', 'Corte desde el panel lateral', undefined, nuevo)
    await ver('La conexión terminó sin una respuesta verificada.')
    await editarFallida('Corte desde el panel lateral', nuevo, 'lateral')
    console.log('✓ Editar y reenviar exige un envío explícito y único en pantalla completa y panel lateral')
    const originalPregunta = '¿Qué pasa con P165 y H05?'
    const respuestaNombres = eventos(nuevo, 'cierre')
    respuestaNombres.at(-1).texto = 'H05 se proyecta 4 días tarde. **P165** y P123. Reforzar P165 no adelanta H05. ' +
      'Aislación térmica (P063), EINS-P165-104, AP165 y P165_X. FAB123, PRU123 y RECEP. Revisar (P019). $100.000 el 15/04/2026 [E1].'
    siguiente = { caso: 'cierre', flujo: respuestaNombres }
    await campo.fill(originalPregunta)
    await click('Enviar')
    for (const vista of ['lateral', 'completa']) {
      if (vista === 'completa') await click('Ampliar Odin Agent')
      const respuesta = ultimo.locator('.ch-texto')
      await respuesta.locator('strong').first().waitFor()
      assert.equal(await ultimo.locator('.ch-yo').innerText(), '¿Qué pasa con Pavimento de terciado estructural del Bloque D y la entrega final de la obra?')
      assert.equal(consultas.at(-1).pregunta, originalPregunta)
      assert.equal(await respuesta.locator('strong').first().innerText(), 'Pavimento de terciado estructural del Bloque D')
      const visible = await respuesta.innerText()
      assert.match(visible, /^La entrega final de la obra se proyecta 4 días tarde/)
      assert.match(visible, /Accesorios y grifería del Bloque D. Reforzar Pavimento de terciado estructural no adelanta la entrega final de la obra/)
      assert.match(visible, /Aislación térmica del Bloque D, EINS-P165-104, AP165 y P165_X. Fabricación, Pruebas y Recepción/)
      assert.match(visible, /Revisar Proyecto sanitario y aguas lluvias del Bloque B/)
      assert.match(visible, /\$100\.000 el 15\/04\/2026/)
    }
    assert.deepEqual(errores, [])
    assert((await almacen()).includes('**P165** y P123. Reforzar P165 no adelanta H05.'))
    assert((await almacen()).includes('15/04/2026 [E1]'))
    console.log('✓ Los nombres visibles conservan la pregunta original al enviar y conservan énfasis, identificadores, fechas y montos')
    console.log('✓ El panel lateral conserva la salvedad y cierra solo el detalle con Escape')

  } finally {
    await navegador.close()
  }
}

ensayo().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
