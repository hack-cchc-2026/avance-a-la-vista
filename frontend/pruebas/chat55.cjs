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
      colorScheme: process.env.PANEL_TEMA,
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
        const plazo = req.postDataJSON().pregunta === '¿Cuál es el plazo?'
        const codigo = plazo ? 'C01' : 'S05'
        const herramienta = plazo ? 'cierre' : 'simular_dotacion'
        const argumentos = plazo ? {} : { personas: 12 }
        const oferta = inicial.calculo.escenarios.find(e => e.personas === 12)
        const evidencia = plazo ? { entrega: inicial.calculo.entrega, atraso: inicial.calculo.atraso } : {
          ...oferta, partida: 'P165', base_personas: inicial.estado.personas,
          moneda: 'CLP', alcance: 'obra', alza_materiales_pct: 0,
          neto: oferta.utilidad - inicial.calculo.utilidad,
          ahorro_extension: inicial.calculo.extension - oferta.extension,
          refuerzo_adicional: oferta.refuerzo - inicial.calculo.refuerzo,
        }
        const eventos = [
          { tipo: 'cierre', ensayo, version, ms: 1 },
          { tipo: 'consulta', ronda: 1, ms: 2 },
          { tipo: 'plan', herramientas: [herramienta], partida: herramienta, ms: 4 },
          { tipo: 'herramienta', partida: herramienta, codigo, referencia: 'E1', datos: evidencia, ms: 6 },
          { tipo: 'herramienta', codigo: 'GRAIL', partida: 'buscar_grail', referencia: 'E2', datos: memoria, ms: 10 },
          { tipo: 'proveedor', id: 'diagnostico-interno', tokens: 123, ms: 15 },
          { tipo: 'verificacion', ms: 31 },
          {
            tipo: 'resultado', nativo: true,
            version,
            ensayo,
            ms: 32,
            fuentes: [codigo], referencias: ['E1'],
            texto: 'Consulta simulada con fuentes de la obra. ' + (plazo
              ? 'Entrega prevista el ' + evidencia.entrega + ' [E1].'
              : 'Con 12 personas el neto es CLP ' + evidencia.neto + ' [E1].'),
            llamadas: [{ modelo: 'modelo-interno', id: 'diagnostico-interno', tokens: 123 }],
            pasos: [
              {
                ronda: 1,
                solicitud: { partida: herramienta, herramienta, argumentos, referencia: 'E1' },
                datos: { [codigo]: evidencia },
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
    const campo = p.getByRole('textbox', { name: 'Mensaje para Odin Agent' })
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
    assert.equal(await campo.getAttribute('placeholder'), 'Pregunta a Odin Agent…')
    await btn('Buscar en la obra').click()
    const buscar = p.getByRole('combobox', { name: 'Buscar en la obra' })
    for (const termino of ['chat', 'Odin Agent']) {
      await buscar.fill(termino)
      await p.getByRole('option', { name: /^Odin Agent\b/ }).waitFor()
    }
    await buscar.press('Escape')
    assert.deepEqual(
      await p
        .locator('.rail51 .grupo51')
        .first()
        .getByRole('button')
        .evaluateAll((bs) => bs.map((b) => b.getAttribute('aria-label'))),
      ['Hoy', 'Odin Agent', 'Análisis', 'Partidas', 'Importar']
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
    // El resumen no anticipa el resultado del refuerzo. La comparación se abre desde el menú.
    assert.equal(await p.getByRole('region', { name: 'Nota del Controller' }).count(), 0)
    await btn('Decisión').click()
    await p.locator('#comparador').waitFor()
    assert.equal((await estado()).version, version)
    await btn('Hoy').click()
    // Sin preguntas sugeridas. La consulta la escribe la persona.
    assert.equal(await p.locator('.atajos55, .preguntas55').count(), 0)
    const preguntaVisible = '¿Cómo cambiarían la utilidad y la entrega al pasar de 8 a 12 personas?'
    await campo.fill(preguntaVisible)
    assert.equal(await campo.inputValue(), preguntaVisible)
    await campo.fill(preguntaVisible + ' Revisa riesgos.')
    await btn('Odin Agent').click()
    await p.waitForURL(url + '/demo#chat')
    assert.equal(await campo.inputValue(), preguntaVisible + ' Revisa riesgos.')
    assert.equal(envios.length, 0)
    await campo.fill('')
    for (const [w, h] of [
      [320, 640],
      [390, 844],
      [768, 1024],
      [1024, 768],
      [1366, 768],
      [1440, 900],
    ]) {
      await foto('chat-' + w, w, h)
      const titulo = p.getByRole('heading', { level: 1, name: 'Odin Agent', exact: true })
      assert.equal(await titulo.innerText(), 'Odin Agent')
    }
    await btn('Hoy').click()
    await campo.fill(preguntaVisible)
    assert(await btn('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(envios.length, 0)
    assert.equal(await campo.inputValue(), preguntaVisible)
    servicio = true
    await p.evaluate(() => window.dispatchEvent(new Event('online')))
    await p.locator('.envio55:enabled').waitFor()
    assert.equal(await p.getByRole('checkbox', { name: /Autorizar envío a/ }).count(), 0)
    assert.equal(await p.getByText(/Se comparte la pregunta/).count(), 0)
    await campo.fill(preguntaVisible)
    for (const width of [320, 390, 768]) {
      await foto('aviso-' + width, width, 844)
      const area = await campo.boundingBox()
      const envio = await btn('Enviar').boundingBox()
      const aviso = await btn('Qué se envía').boundingBox()
      assert(area.width > width * 0.45, 'El aviso no puede comprimir la pregunta')
      assert(Math.abs(area.y + area.height / 2 - envio.y - envio.height / 2) < 2)
      assert(aviso.y >= area.y + area.height, 'El aviso va bajo la consulta')
      assert.equal(await campo.inputValue(), preguntaVisible)
    }
    await foto('envio-directo', 390, 844)
    await btn('Qué se envía').click()
    await p.getByRole('dialog').getByText(/11 llamadas con costo/).waitFor()
    await p.keyboard.press('Escape')
    assert(await btn('Enviar').isEnabled())
    await foto('asistida')
    assert.equal(envios.length, 0)
    await btn('Enviar').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    assert.equal(envios[0].pregunta, preguntaVisible)
    assert.equal(envios[0].consentimiento, true)
    await p.locator('.ultimo55').getByRole('button', { name: 'Ver detalles' }).click()
    await p.locator('.ultimo55').getByText('Cifras y referencias comprobadas').waitFor()
    await btn('Consultar evidencia E1').click()
    await p.locator('.ch-detalle').getByText('Simulador (S05)').waitFor()
    await btn('Volver a la respuesta').click()
    await btn('Odin Agent').click()
    await p.getByText('Consulta simulada con fuentes de la obra.').waitFor()
    await foto('simulada')
    assert.match(await p.locator('.ch-log .ch-firma').last().innerText(), /^Odin Agent\b/)
    await p.locator('.ch-log .ch-turno').last().getByRole('button', { name: 'Ver detalles' }).click()
    const traza = p.locator('.ch-traza').filter({ hasText: 'Cronología de la ejecución' }).last()
    await traza.locator('summary').first().click()
    const memoria = traza.locator('li').filter({ hasText: 'Consulta de memoria (GRAIL)' })
    await memoria.locator('summary').click()
    await memoria.getByText('2 eventos pendientes').waitFor()
    await memoria.getByText('[E2] Consultada sin cita directa').waitFor()
    await memoria.getByText('Pavimento de terciado estructural del Bloque D', { exact: true }).waitFor()
    assert.equal(await memoria.getByText('0 elementos').count(), 0)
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
    assert.equal(respuesta.pasos[0].solicitud.referencia, 'E1')
    assert.deepEqual(respuesta.fuentes, ['S05'])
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
    await ultimo.getByRole('button', { name: 'Ver detalles' }).click()
    await ultimo.getByRole('button', { name: 'Consultar evidencia E1' }).click()
    await ultimo.locator('.ch-detalle').getByText('Costos (C01)').waitFor()
    await btn('Volver a la respuesta').click()
    assert.equal(envios.at(-1).hilo, envios[0].hilo)
    assert(!Object.hasOwn(envios.at(-1), "previas"))
    await campo.fill('Consulta anterior')
    await btn('Enviar').click()
    await p.locator('.ch-log .ch-turno').last().getByRole('alert').waitFor()
    assert.equal(await p.getByText('Resultado de protocolo antiguo').count(), 0)
    assert.equal((await estado()).version, version)
    assert.equal(ctx.pages().length, 1)
    assert.deepEqual(errores, [])
    console.log(
      '✓ Hoy ↔ Odin Agent, borrador único, instrucciones del motor, fuentes, servicio simulado con envío directo, rechazo de respaldo local, JSON y recarga sin cambiar el cierre'
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
