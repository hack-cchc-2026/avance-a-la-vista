// La cartera y los permisos son del servidor local. Solo se simula el flujo NDJSON.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
const path = require('node:path')
const { chromium } = require('playwright')
const url = process.env.PANEL_TEST
assert.equal(url, 'http://127.0.0.1:18907')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const gestion = url + '/api/gestion'

function simularFlujo() {
  const original = window.fetch
  window.peticiones = []
  window.fetch = (ruta, opciones) => {
    if (ruta !== '/api/gestion/chat/eventos') return original(ruta, opciones)
    const cuerpo = JSON.parse(opciones.body)
    window.peticiones.push(cuerpo)
    const { cuenta_activa, id, revision, partida, cursor } = cuerpo
    const flujo = new ReadableStream({
      start(control) {
        opciones.signal.addEventListener('abort', () => {
          window.cancelada = true
          control.error(opciones.signal.reason)
        }, { once: true })
        window.emitir = (evento, fin) => {
          const linea = JSON.stringify({ cuenta_activa, obra: id, revision, partida, cursor, ...evento })
          const bytes = new TextEncoder().encode(linea + (fin === 'corte' ? '' : '\n'))
          // Fragmentar un carácter acentuado en dos lecturas.
          const posicion = bytes.findIndex(b => b === 195) + 1 || 5
          control.enqueue(bytes.slice(0, posicion))
          control.enqueue(bytes.slice(posicion))
          if (fin) control.close()
        }
        window.emitir({ tipo: 'consulta', datos: 'Borrador privado' })
      },
    })
    return Promise.resolve(new Response(flujo, { headers: { 'Content-Type': 'application/x-ndjson' } }))
  }
}

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1360, height: 900 },
      reducedMotion: 'reduce',
    })
    p.setDefaultTimeout(6500)
    const errores = []
    p.on('pageerror', e => errores.push(e.message))
    await p.route('**/*', r => {
      const ruta = r.request().url()
      if (!ruta.startsWith(url + '/') || ruta.includes('/chat/eventos')) {
        errores.push('Solicitud no permitida')
        return r.abort()
      }
      return r.continue()
    })
    await p.route(gestion + '/agentes', async r => {
      const solicitud = r.request().postDataJSON()
      assert.equal(solicitud.accion, 'ver')
      assert.equal(solicitud.cuenta_activa, 1)
      const respuesta = await r.fetch()
      const vista = await respuesta.json()
      const proveedores = [{ id: 'ensayo', modelo: 'Simulador local', externo: false }]
      return r.fulfill({ response: respuesta, json: { ...vista, proveedores } })
    })
    async function post(ruta, data) {
      const r = await p.request.post(gestion + '/' + ruta, { data })
      assert.equal(r.status(), 200, ruta)
    }
    assert((await (await p.request.get(gestion)).json()).inicial)
    await post('registro', { nombre: 'Ensayo local', usuario: 'qa.chat', clave: randomUUID() })
    await post('obra', {
      accion: 'guardar', sintetico: true,
      obra: {
        nombre: 'Centro vecinal', inicio: '2030-04-01', termino: '2030-05-01',
        contrato: 2000, generales: 100,
        partidas: ['Estructura', 'Cubierta'].map((actividad, i) => ({
          codigo: 'P00' + (i + 1), actividad, cantidad: 120, avance: 6, unidad: 'm²',
          real: 40, pendiente: 860, precio: 8, dias: 12, pre: [],
        })),
      },
    })
    await p.addInitScript(simularFlujo)
    await p.goto(url)
    await p.locator('.ct-fila').getByRole('button', { name: 'Consultar a Odin Agent', exact: true }).click()
    const panel = p.locator('.ao')
    const boton = name => panel.getByRole('button', { name, exact: true })
    const campo = panel.getByRole('textbox', { name: 'Pregunta a Odin Agent' })
    const selector = panel.getByRole('combobox', { name: 'Partida', exact: true })
    const avance = panel.locator('.ao-envio [role=status]')
    const peticiones = () => p.evaluate(() => window.peticiones)
    const emitir = (evento, fin) => p.evaluate(([e, f]) => window.emitir(e, f), [evento, fin])
    const preguntar = async pregunta => {
      await campo.fill(pregunta)
      await campo.press('Enter')
      await avance.filter({ hasText: 'Consultando al modelo' }).waitFor()
      assert(await selector.isDisabled())
      assert(await campo.isDisabled())
      assert.doesNotMatch(await panel.innerText(), /Borrador privado/)
    }
    const actualizar = async () => {
      const antes = await campo.inputValue()
      const [r] = await Promise.all([p.waitForResponse(gestion + '/agentes'), boton('Actualizar').click()])
      assert.equal(r.status(), 200)
      await p.locator('.ao[aria-busy=false]').waitFor()
      assert.equal(await campo.inputValue(), antes)
    }
    const foto = async (ancho, nombre) => {
      await p.setViewportSize({ width: ancho, height: 900 })
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
      if (ancho < 768) await panel.locator('.ao-envio').evaluate(el => el.scrollIntoView({ block: 'center' }))
      if (process.env.GUIA) await p.screenshot({
        path: path.join(process.env.GUIA, 'chat-propio-' + nombre + '-' + ancho + '.png'), fullPage: ancho >= 768,
      })
    }
    const pregunta = '¿En qué fecha termina la obra?'
    await p.setViewportSize({ width: 390, height: 832 })
    await preguntar(pregunta)
    const [solicitud] = await peticiones()
    assert.equal(solicitud.accion, 'chat')
    assert.equal(solicitud.cuenta_activa, 1)
    assert.equal(solicitud.consentimiento, true)
    assert.equal(solicitud.compartir_texto, false)
    assert.equal(solicitud.partida, 'P001')
    assert.equal(solicitud.proveedor, 'ensayo')
    assert.deepEqual(solicitud.perfil, { modelo: 'Simulador local', externo: false })
    await emitir({ tipo: 'verificacion' })
    await avance.filter({ hasText: 'Verificando cifras y citas' }).waitFor()
    assert(await avance.evaluate(el => el.getBoundingClientRect().bottom < innerHeight - 60))
    await foto(390, 'progreso')
    const turno = {
      id: 1, pregunta, conclusion: 'Proyección de término el 2030-04-25 [E1].', nativo: true,
      revision: solicitud.revision, cursor: solicitud.cursor, proveedor: 'ensayo',
      referencias: ['E1'], llamadas: [],
      pasos: [{ referencia: 'E1', rol: 'cierre', dato: 'Fecha de prueba' }],
    }
    await emitir({ tipo: 'resultado', chat: [turno] }, 'fin')
    const respuesta = panel.locator('article').filter({ hasText: pregunta })
    await respuesta.getByText(/Proyección de término el 25 abr 2030/).waitFor()
    assert.equal(await campo.inputValue(), '')
    for (const ancho of [320, 390, 768, 1360]) await foto(ancho, 'turno')
    await respuesta.getByRole('button', { name: 'Ver detalles' }).press('Enter')
    await respuesta.getByText('Fuentes y ejecución').click()
    await respuesta.getByText(/Fecha de prueba/).waitFor()
    await panel.getByRole('group', { name: 'Preguntas de esta partida' })
      .getByRole('button', { name: /Estructura/ }).first().click()
    const sugerencia = await campo.inputValue()
    assert.match(sugerencia, /Estructura/)
    await campo.press('Enter')
    await avance.filter({ hasText: 'Consultando al modelo' }).waitFor()
    assert.equal((await peticiones())[1].pregunta, sugerencia.replace('Estructura', 'P001'))
    await boton('Cancelar consulta').press('Enter')
    await panel.getByText(/Dejaste de recibir la respuesta/).waitFor()
    assert(await p.evaluate(() => window.cancelada))
    assert.equal(await campo.inputValue(), sugerencia)
    assert(await boton('Consultar Estructura').isDisabled())
    await actualizar()
    await preguntar(pregunta)
    await emitir({ tipo: 'resultado', chat: [turno] }, 'corte')
    await panel.getByRole('alert').filter({ hasText: 'respuesta completa' }).waitFor()
    assert(await boton('Consultar Estructura').isDisabled())
    assert.equal(await respuesta.count(), 0)
    await actualizar()
    await preguntar(pregunta)
    await emitir({ tipo: 'resultado', chat: [{ ...turno, pasos: [null] }] }, 'fin')
    await panel.getByRole('alert').filter({ hasText: 'respuesta completa' }).waitFor()
    assert.equal(await respuesta.count(), 0)
    assert(await boton('Consultar Estructura').isDisabled())
    await actualizar()
    await preguntar(pregunta)
    await emitir({ tipo: 'resultado', partida: 'P002', chat: [turno] }, 'fin')
    await panel.getByRole('alert').filter({ hasText: 'Cambió la obra' }).waitFor()
    assert.equal(await respuesta.count(), 0)
    await actualizar()
    p.once('dialog', d => d.accept())
    await selector.selectOption('P002')
    await boton('Consultar Cubierta').waitFor()
    assert.equal(await campo.inputValue(), '')
    await preguntar('¿Cómo avanza la cubierta?')
    await emitir({ tipo: 'error', codigo: 500, error: 'Detalle confidencial' }, 'fin')
    await panel.getByRole('alert').filter({ hasText: 'se interrumpió' }).waitFor()
    assert.doesNotMatch(await panel.innerText(), /Detalle confidencial/)
    assert.deepEqual((await peticiones()).map(x => x.partida), [...Array(5).fill('P001'), 'P002'])
    await actualizar()
    p.once('dialog', d => d.accept())
    for (const [seccion, codigo] of [['Gemelos', 'P001'], ['Promesas', 'P002']]) {
      const pestana = panel.locator('.ao-tabs').getByRole('button', { name: seccion, exact: true })
      await pestana.click()
      await selector.selectOption(codigo)
      await p.locator('.ao[aria-busy=false]').waitFor()
      assert.equal(await pestana.getAttribute('aria-pressed'), 'true')
      assert.equal(await selector.inputValue(), codigo)
    }
    assert.deepEqual(errores, [])
    console.log('✓ Chat de obra propia · progreso, UTF-8, fuente, cancelación, corte y cambio de partida')
  } finally {
    await browser.close()
  }
}
probar().catch(e => {
  console.error(e)
  process.exitCode = 1
})
