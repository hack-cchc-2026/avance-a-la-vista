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
        const memoria = { estado: 'pendiente', evidencias: [], pendientes: 2 }
        const eventos = [
          { tipo: 'cierre', ensayo, version, ms: 1 },
          { tipo: 'herramienta', codigo: 'GRAIL', partida: 'buscar_grail', referencia: 'E2', datos: memoria, ms: 10 },
          { tipo: 'proveedor', id: 'diagnostico-interno', tokens: 123, ms: 15 },
          {
            tipo: 'resultado', nativo: true,
            version,
            ensayo,
            ms: 32,
            fuentes: ['S05'],
            texto: 'Consulta simulada con fuentes de la obra.',
            llamadas: [{ modelo: 'modelo-interno', id: 'diagnostico-interno', tokens: 123 }],
            pasos: [
              {
                ronda: 1,
                solicitud: { partida: 'P165', herramienta: 'simular_dotacion', referencia: 'E1' },
                datos: {
                  S05: {
                    personas: 12, neto: 800000, ahorro_extension: 1800000, refuerzo_adicional: 1000000,
                    equipo_base: 8,
                    entrega_base: '2030-09-04',
                    entrega: '2030-08-31',
                  },
                },
              },
              {
                ronda: 1,
                solicitud: { partida: 'buscar_grail', herramienta: 'buscar_grail', referencia: 'E2', argumentos: { entidad: 'P165' } },
                datos: { GRAIL: memoria },
              },
            ],

            salida_modelo: { interno: 'diagnostico-interno' },
          },
        ]
        if (req.postDataJSON().pregunta === 'Consulta anterior') {
          delete eventos.at(-1).nativo
          eventos.at(-1).texto = 'Resultado de protocolo antiguo'
        }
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
    assert(await btn('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(envios.length, 0)
    assert.equal(await campo.inputValue(), comparar)
    servicio = true
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    await p.locator('.envio55:enabled').waitFor()
    assert.equal(await p.getByRole('checkbox', { name: /Autorizar envío a/ }).count(), 0)
    assert.equal(await p.getByText(/Se comparte la pregunta/).count(), 0)
    await btn(comparar).click()
    await foto('envio-directo', 390, 844)
    await foto('asistida')
    assert.equal(envios.length, 0)
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    assert.equal(envios[0].consentimiento, true)
    await p.locator('.ultimo55').getByText('Cifras y referencias comprobadas').waitFor()
    await btn('Chat IA').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    await foto('simulada')
    const traza = p.locator('.ch-traza').filter({ hasText: 'Cronología de la ejecución' }).last()
    await traza.locator('summary').first().click()
    await traza.getByText('GRAIL · Consulta de memoria').click()
    await traza.getByText('2 eventos pendientes').waitFor()
    await traza.getByText('E2 · Consultada sin cita directa').waitFor()
    await traza.getByText('P165', { exact: true }).waitFor()
    assert.equal(await traza.getByText('0 elementos').count(), 0)
    await foto('grail-pendiente')
    await traza.locator('summary').first().click()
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
    const sim = respuesta.pasos[0].datos.S05
    assert.equal(sim.neto, 800000)
    assert.equal(sim.neto, sim.ahorro_extension - sim.refuerzo_adicional)
    assert.equal(respuesta.consultas, 1)
    await p.reload()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    await campo.fill(alza)
    await btn('Enviar').click()
    const ultimo = p.locator('.ch-log .ch-turno').last()
    await ultimo.getByRole('alert').waitFor()
    assert.equal(await ultimo.locator('table').count(), 0)
    await p.reload()
    await campo.fill('¿Cuál es el plazo?')
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').nth(1).waitFor()
    assert(!Object.hasOwn(envios.at(-1), "previas"))
    await campo.fill('Consulta anterior')
    await btn('Enviar').click()
    await p.locator('.ch-log .ch-turno').last().getByRole('alert').waitFor()
    assert.equal(await p.getByText('Resultado de protocolo antiguo').count(), 0)
    assert.equal((await estado()).version, version)
    assert.equal(ctx.pages().length, 1)
    assert.deepEqual(errores, [])
    console.log(
      '✓ Hoy ↔ Chat IA, borrador único, instrucciones del motor, fuentes, envío directo al servicio configurado, rechazo de respaldo local, JSON y recarga sin cambiar el cierre'
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
