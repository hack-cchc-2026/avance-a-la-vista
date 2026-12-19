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
    assert.equal(reglas.status(), 422)
    const comparativa = { extra: 31147465 }
    const texto = 'Respuesta local sin verificar'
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
    await btn('Comparar sin IA').click()
    await p.locator('#comparador:focus').waitFor()
    assert.equal((await estado()).version, version)
    await btn('Hoy').click()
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
    assert(await btn('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(envios.length, 0)
    assert.equal(await campo.inputValue(), comparar)
    servicio = true
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    const modo = p.getByRole('checkbox', { name: /Autorizar envío a/ })
    await modo.waitFor()
    assert.equal(await modo.isChecked(), false)
    await modo.check()
    await btn(comparar).click()
    for (const width of [320, 390, 768]) {
      await foto('permiso-' + width, width, 844)
      const area = await campo.boundingBox()
      const envio = await btn('Enviar').boundingBox()
      const permiso = await modo.boundingBox()
      assert(area.width > width * 0.45, 'El permiso no puede comprimir la pregunta')
      assert(Math.abs(area.y + area.height / 2 - envio.y - envio.height / 2) < 2)
      assert(permiso.y >= area.y + area.height, 'El permiso va bajo la consulta')
      assert.equal(await campo.inputValue(), comparar)
    }
    await foto('autorizar', 390, 844)
    await btn('Qué se envía').click()
    await p.getByRole('dialog').getByText(/8 llamadas con costo/).waitFor()
    await p.keyboard.press('Escape')
    assert(await modo.isChecked())
    await foto('asistida')
    assert.equal(envios.length, 0)
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    assert.equal(envios[0].consentimiento, true)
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
    assert.equal(await modo.isChecked(), false)
    await modo.check()
    await campo.fill(alza)
    await btn('Enviar').click()
    const ultimo = p.locator('.ch-log .ch-turno').last()
    await ultimo.getByRole('alert').waitFor()
    assert.equal(await ultimo.locator('table').count(), 0)
    await p.reload()
    assert.equal(await modo.isChecked(), false)
    await modo.check()
    await campo.fill('¿Cuál es el plazo?')
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').nth(1).waitFor()
    assert(!Object.hasOwn(envios.at(-1), "previas"))
    assert.equal((await estado()).version, version)
    assert.equal(ctx.pages().length, 1)
    assert.deepEqual(errores, [])
    console.log(
      '✓ Hoy ↔ Chat IA, borrador único, instrucciones del motor, fuentes, servicio simulado con autorización, rechazo de respaldo local, JSON y recarga sin cambiar el cierre'
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
