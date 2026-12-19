// La API de obra es real y efímera. Solo se simula la disponibilidad y respuesta del servicio de IA.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const { acceso } = require('./sesion.cjs')
const url = process.env.PANEL_TEST
assert.equal(url, 'http://127.0.0.1:18903')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const ctx = await browser.newContext({
      locale: 'es-CL',
      reducedMotion: 'reduce',
      serviceWorkers: 'block',
    })
    await acceso(ctx, url)
    const p = await ctx.newPage()
    p.setDefaultTimeout(6000)
    const errores = [],
      envios = []
    p.on('pageerror', (e) => errores.push(e.message))
    const estado = async () => (await p.request.get(url + '/api/estado')).json()
    const inicial = await estado()
    const {
      version,
      estado: { ronda: ensayo },
    } = inicial
    let servicio = false
    const alza =
      'Compara 6, 8 y 12 personas en P165 con sobrecosto de materiales del 15 % en toda la obra'
    const reglas = await p.request.post(url + '/api/controller', {
      data: { pregunta: alza, version, proveedor: 'reglas' },
    })
    assert(reglas.ok())
    const { comparativa, texto } = (await reglas.json()).bloques[0]
    assert.equal(comparativa.extra, 31147465)
    await ctx.route('**/*', async (r) => {
      const req = r.request(),
        u = new URL(req.url())
      if (u.origin !== url) {
        errores.push('Origen externo')
        return r.abort()
      }
      if (u.pathname === '/api/version' && servicio)
        return r.fulfill({ json: { flash: true, grail: false, commit: '' } })
      if (req.method() === 'GET') return r.continue()
      envios.push(req.postDataJSON())
      if (u.pathname === '/api/controller') return r.continue()
      if (u.pathname === '/api/chat/eventos' && servicio) {
        const eventos = [
          { tipo: 'cierre', ensayo, version, ms: 1 },
          { tipo: 'proveedor', id: 'diagnostico-interno', tokens: 123, ms: 15 },
          {
            tipo: 'resultado',
            version,
            ensayo,
            ms: 32,
            fuentes: ['S05'],
            texto: 'Consulta simulada con fuentes de la obra.',
            llamadas: [{ modelo: 'modelo-interno', id: 'diagnostico-interno', tokens: 123 }],
            pasos: [
              {
                ronda: 1,
                solicitud: { partida: 'P165' },
                datos: {
                  S05: {
                    personas: 12,
                    equipo_base: 8,
                    entrega_base: '2030-09-04',
                    entrega: '2030-08-31',
                  },
                },
              },
            ],
            operacion: { extension: 1800000, refuerzo: 1000000, deepseek: 800000, motor: 800000 },
            salida_modelo: { interno: 'diagnostico-interno' },
          },
        ]
        if (req.postDataJSON().pregunta === alza) {
          Object.assign(eventos.at(-1), {
            respaldo_local: true,
            comparativa,
            texto,
            operacion: null,
            llamadas: [],
            pasos: [],
          })
        }
        return r.fulfill({
          contentType: 'application/x-ndjson',
          body: eventos.map((e) => JSON.stringify(e)).join('\n') + '\n',
        })
      }
      errores.push(u.pathname)
      return r.abort()
    })
    const btn = (name) => p.getByRole('button', { name, exact: true })
    const campo = p.getByRole('textbox', { name: 'Mensaje para OdinIA' })
    const foto = async (nombre, width = 1440, height = 900) => {
      await p.setViewportSize({ width, height })
      await p.evaluate(async () => {
        await document.fonts.ready
        await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
      })
      await p.mouse.move(0, 0)
      assert.equal(await p.evaluate(() => document.documentElement.scrollWidth), width, nombre)
      await p.screenshot({ path: process.env.GUIA + '/55-' + nombre + '.png' })
    }
    await p.goto(url + '/demo')
    await campo.waitFor()
    assert.deepEqual(
      await p
        .locator('.rail51 .grupo51')
        .first()
        .getByRole('button')
        .evaluateAll((bs) => bs.map((b) => b.title)),
      ['Hoy', 'Chat IA', 'Análisis', 'Partidas', 'Importar']
    )
    for (const [w, h] of [
      [320, 640],
      [390, 844],
      [768, 1024],
      [820, 1180],
      [1024, 768],
      [1366, 768],
      [1440, 900],
    ])
      await foto('hoy-' + w, w, h)
    const comparar = inicial.sugerencias.find((q) => q.includes('12 personas'))
    assert(comparar)
    await btn(comparar).click()
    assert.equal(await campo.inputValue(), comparar)
    await campo.fill(comparar + ' Revisa riesgos.')
    await btn('Chat IA').click()
    await p.waitForURL(url + '/demo#chat')
    assert.equal(await campo.inputValue(), comparar + ' Revisa riesgos.')
    assert.equal(envios.length, 0)
    await campo.fill('')
    for (const [w, h] of [
      [320, 640],
      [390, 844],
      [768, 1024],
      [1024, 768],
      [1366, 768],
      [1440, 900],
    ])
      await foto('chat-' + w, w, h)
    await btn('Hoy').click()
    await btn(comparar).click()
    await campo.press('Enter')
    await p.locator('.ultimo55 .b54-respuesta').first().waitFor()
    assert.equal(envios.length, 1)
    assert.equal(envios[0].proveedor, 'reglas')
    assert.equal(envios[0].pregunta, comparar)
    assert.match(await p.locator('.ultimo55').innerText(), /Fuente · /)
    const tabla = p.getByRole('table', { name: 'Proyección por dotación' })
    await tabla.waitFor()
    assert.match(await tabla.innerText(), /Por confirmar/)
    assert.equal(await tabla.locator('tbody tr').count(), 2)
    assert.match(await tabla.innerText(), /44\.726\.426/)
    assert.match(await p.locator('.ultimo55').innerText(), /800\.000/)
    for (const [w, h] of [
      [320, 640],
      [390, 844],
      [1440, 900],
    ]) {
      await p.setViewportSize({ width: w, height: h })
      await tabla.scrollIntoViewIfNeeded()
      await foto('comparador-' + w, w, h)
      assert(await tabla.evaluate((el) => el.clientWidth <= el.parentElement.clientWidth))
    }
    await p.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
    await foto('respuesta')
    await btn('Abrir chat').click()
    await p.locator('.ch-log .b54-respuesta').first().waitFor()
    await btn('Volver al resumen').click()
    servicio = true
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    const modo = p.getByLabel('Motor del chat')
    await modo.waitFor()
    assert.equal(await modo.inputValue(), 'reglas')
    await modo.selectOption('flash')
    await btn(comparar).click()
    await foto('autorizar', 390, 844)
    await foto('asistida')
    assert.equal(envios.length, 1)
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    assert.deepEqual(envios[1].previas, [])
    assert.match(await p.locator('.ultimo55').innerText(), /800\.000/)
    await btn('Chat IA').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    await foto('simulada')
    const [file] = await Promise.all([p.waitForEvent('download'), btn('Descargar JSON').click()])
    const datos = await fs.readFile(await file.path(), 'utf8')
    const historial = await p.evaluate(() =>
      Object.entries(localStorage)
        .filter(([k]) => k.startsWith('p165.chat.v5.'))
        .map(([, v]) => v)
        .join('')
    )
    assert.match(historial, /"neto":800000/)
    assert.doesNotMatch(
      datos + historial,
      /diagnostico-interno|modelo-interno|deepseek|flash|salida_modelo|"tokens"|proveedor/i
    )
    const respuesta = JSON.parse(datos).turnos.at(-1).respuesta
    assert.equal(respuesta.operacion.neto, 800000)
    assert.equal(respuesta.operacion.neto, respuesta.operacion.motor)
    assert.equal(respuesta.consultas, 1)
    await p.reload()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    assert.equal(await modo.inputValue(), 'reglas')
    await modo.selectOption('flash')
    await campo.fill(alza)
    await btn('Enviar').click()
    const ultimo = p.locator('.ch-log .ch-turno').last()
    await ultimo.getByText('Cálculo local', { exact: true }).waitFor()
    assert.equal(await ultimo.locator('.ch-neto').count(), 0)
    assert.equal(await ultimo.locator('tbody tr').count(), 3)
    assert.match(await ultimo.innerText(), /13\.578\.961/)
    await p.reload()
    await p.getByText('Cálculo local', { exact: true }).waitFor()
    await modo.selectOption('flash')
    await campo.fill('¿Cuál es el plazo?')
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').nth(1).waitFor()
    assert.deepEqual(envios.at(-1).previas, [comparar])
    assert.equal((await estado()).version, version)
    assert.equal(ctx.pages().length, 1)
    assert.deepEqual(errores, [])
    console.log(
      '✓ Hoy ↔ Chat IA, borrador único, instrucciones del motor, fuentes, servicio simulado con autorización, respaldo local, JSON y recarga sin cambiar el cierre'
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
