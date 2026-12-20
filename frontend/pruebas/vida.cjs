// Integridad del importe y efectos que dependen del estado visible del panel.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { legible } = require('./legibilidad.cjs')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18906')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')

async function prueba() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME,
    ignoreDefaultArgs: ['--hide-scrollbars'],
  })
  try {
    const ctx = await browser.newContext({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1366, height: 760 },
    })
    await require('./sesion.cjs').acceso(ctx, base)
    const p = await ctx.newPage()
    p.setDefaultTimeout(6000)
    const errores = []
    p.on('pageerror', e => errores.push(e.message))
    await p.route('**/*', r => r.request().url().startsWith(base + '/') ? r.continue() : r.abort())

    const nav = p.locator('.rail51 nav')
    const ir = name => nav.getByRole('button', { name, exact: true }).click()
    const final = p.locator('.importe51 .cifra-final')
    const capa = p.locator('.importe51 .cifra-capa')
    // La cancelación debe funcionar incluso si el giro no termina por sí solo.
    const pausarGiro = async () => {
      await capa.waitFor({ state: 'attached' })
      const activo = await p.locator('.importe51').evaluate(n => {
        const animaciones = n.getAnimations({ subtree: true })
        animaciones.forEach(a => a.pause())
        return n.querySelector('.cifra-final').getAnimations().some(a => a.playState === 'paused')
      })
      assert(activo)
    }
    const { yo } = await (await ctx.request.get(base + '/api/gestion')).json()
    const marca = 'odinia-visita-' + yo.id + '-0-hoy'
    const hora = Date.UTC(2026, 3, 15, 12)
    await p.clock.setFixedTime(hora)
    await p.goto(base + '/demo#chat')
    await nav.locator('[aria-current][aria-label="Chat IA"]').waitFor()
    assert.equal(await p.evaluate(() => getComputedStyle(document.documentElement).colorScheme), process.env.PANEL_TEMA)
    assert.equal(await p.evaluate(k => localStorage.getItem(k), marca), null)
    await ir('Hoy')
    await pausarGiro()
    assert.equal(await capa.getAttribute('aria-hidden'), 'true')
    assert.equal(await final.textContent(), '$43.926.426')
    assert.equal(await p.evaluate(k => localStorage.getItem(k), marca), String(hora))
    await p.emulateMedia({ reducedMotion: 'reduce' })
    await capa.waitFor({ state: 'detached' })
    assert.equal(await final.evaluate(n => getComputedStyle(n).opacity), '1')

    const comparar = p.locator('.siguiente51 .alternativa51')
    await legible(comparar)
    await comparar.hover()
    await legible(comparar)
    for (const width of [1024, 1366]) {
      await p.setViewportSize({ width, height: 700 })
      await p.locator('.rail51 nav[data-mas-abajo]').waitFor()
      assert(await nav.evaluate(n => n.scrollWidth === n.clientWidth))
      await nav.locator('button').last().focus()
      await p.locator('.rail51 nav:not([data-mas-abajo])').waitFor()
      await ir('Hoy')
    }

    await p.emulateMedia({ reducedMotion: 'no-preference' })
    await ir('Análisis')
    const grafico = p.locator('.curva-analisis .graph')
    await grafico.press('End')
    await grafico.press('Home')
    for (const sel of ['.point.ganado', '.point.sample.selected'])
      assert.equal(await grafico.locator(sel).evaluate(n => getComputedStyle(n).opacity), '1')
    await ir('Hoy')
    await final.waitFor()
    assert.equal(await capa.count(), 0)

    await ir('Análisis')
    await p.clock.setFixedTime(hora + 4 * 3600000)
    await ir('Hoy')
    await pausarGiro()
    async function accion(datos) {
      const { version } = await (await ctx.request.get(base + '/api/estado')).json()
      const cambio = await ctx.request.post(base + '/api/accion', { data: { ...datos, version } })
      assert.equal(cambio.status(), 200)
    }
    await accion({ accion: 'dotacion', personas: 12 })
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await final.filter({ hasText: '$44.726.426' }).waitFor({ state: 'attached' })
    assert.equal(await capa.count(), 0)
    assert.equal(await final.evaluate(n => getComputedStyle(n).opacity), '1')

    // Una declaración de Terreno por sí sola no respalda el escenario sugerido.
    await ir('Análisis')
    await accion({ accion: 'dotacion', personas: 8 })
    await accion({
      accion: 'investigar', clave: 'capacidad', partida: 'P165', gemelo: 'terreno',
      respuesta: 'si', referencia: 'Terreno confirma cuatro personas y dos frentes',
    })
    await p.clock.setFixedTime(hora + 8 * 3600000)
    await p.reload()
    await p.locator('.valor51').getByText(/Escenario por respaldar/).waitFor()
    await p.evaluate(() => document.fonts.ready)
    assert.equal(await p.evaluate(k => localStorage.getItem(k), marca), String(hora + 8 * 3600000))
    assert.equal(await capa.count(), 0)
    assert.equal(await final.textContent(), '$44.726.426')
    assert.match(await p.locator('.base-dotacion').innerText(), /\$43\.926\.426/)
    assert.deepEqual(errores, [])
    console.log('✓ Visita visible, movimiento reducido, contraste, navegación, curva y cambio de cierre')
  } finally {
    await browser.close()
  }
}
prueba().catch(e => {
  console.error(e)
  process.exitCode = 1
})
