// Integridad del importe y efectos que dependen del estado visible del panel.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { legible } = require('./legibilidad.cjs')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18906')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')

async function botonTema(p, tema) {
  const name = tema === 'dark' ? 'Activar modo claro' : 'Activar modo oscuro'
  const boton = p.getByRole('button', { name, exact: true })
  await boton.waitFor()
  const estado = await boton.evaluate(n => {
    const { width, height, left, right, top, bottom } = n.getBoundingClientRect()
    return {
      tema: getComputedStyle(document.documentElement).colorScheme,
      habilitado: n instanceof HTMLButtonElement && !n.disabled,
      visible: left >= 0 && right <= innerWidth && top >= 0 && bottom <= innerHeight &&
        width >= 44 && height >= 44,
    }
  })
  assert.equal(estado.tema, tema)
  assert(estado.habilitado, name + ' debe ser un botón nativo habilitado')
  assert(estado.visible, name + ' requiere un área visible de al menos 44 × 44 px')
  return boton
}

// El SVG tiene su propia paleta. Comprobar el fondo en CSS no detecta un símbolo
// que sigue al sistema en vez de respetar la elección manual del panel.
async function verificarMarca(p, tema) {
  const logo = p.locator('.marca51 img')
  await logo.evaluate(img => img.decode())
  const png = await logo.screenshot()
  const colores = await p.evaluate(async bytes => {
    const imagen = await createImageBitmap(new Blob([new Uint8Array(bytes)], { type: 'image/png' }))
    const { width, height } = imagen
    const ctx = new OffscreenCanvas(width, height).getContext('2d')
    ctx.drawImage(imagen, 0, 0)
    imagen.close()
    const rgb = (x, y) => [...ctx.getImageData(x * width, y * height, 1, 1).data].slice(0, 3)
    return { fondo: rgb(0.1, 0.5), losa: rgb(0.5, 0.58) }
  }, [...png])
  assert.deepEqual(colores, tema === 'dark'
    ? { fondo: [22, 35, 58], losa: [191, 208, 230] }
    : { fondo: [255, 255, 255], losa: [115, 153, 191] }, 'Paleta del logo en ' + tema)
}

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
    ctx.setDefaultTimeout(6000)
    const errores = []
    ctx.on('page', pagina => pagina.on('pageerror', e => errores.push(e.message)))
    await ctx.route('**/*', r => r.request().url().startsWith(base + '/') ? r.continue() : r.abort())

    // Elegir el tema contrario antes de entrar y conservarlo al recargar y al cambiar de vista.
    const sistema = process.env.PANEL_TEMA
    const elegido = sistema === 'dark' ? 'light' : 'dark'
    const cartera = await ctx.newPage()
    await cartera.setViewportSize({ width: 320, height: 740 })
    await cartera.goto(base)
    const selector = await botonTema(cartera, sistema)
    await selector.press('Space')
    const cambiado = await botonTema(cartera, elegido)
    assert(await cambiado.evaluate(n => n === document.activeElement), 'El botón perdió el foco')
    await cartera.reload()
    await botonTema(cartera, elegido)
    await require('./sesion.cjs').acceso(ctx, base)
    await cartera.reload()
    await cartera.getByRole('navigation', { name: 'Cartera' }).waitFor()
    await botonTema(cartera, elegido)

    const p = await ctx.newPage()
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
    await nav.locator('[aria-current][aria-label="Odin Agent"]').waitFor()
    const restaurar = await botonTema(p, elegido)
    await verificarMarca(p, elegido)
    await restaurar.click()
    await botonTema(p, sistema)
    await verificarMarca(p, sistema)
    await botonTema(cartera, sistema)
    await cartera.getByRole('button', { name: 'Mi cuenta' }).click()
    const apariencia = cartera.getByRole('combobox', { name: 'Apariencia en este navegador' })
    await cartera.emulateMedia({ colorScheme: elegido })
    await botonTema(cartera, sistema)
    await apariencia.selectOption('system')
    await botonTema(cartera, elegido)
    await cartera.emulateMedia({ colorScheme: sistema })
    await botonTema(cartera, sistema)
    // No debe pedir descartar datos al cambiar solo la apariencia.
    await cartera.getByRole('button', { name: 'Mis obras', exact: true }).click()
    await cartera.getByRole('heading', { name: 'Mis obras', exact: true }).waitFor()
    await cartera.goto(base + '/operacion')
    await (await botonTema(cartera, sistema)).click()
    await botonTema(p, elegido)
    await cartera.getByRole('button', { name: 'Mi cuenta' }).click()
    await cartera.locator('#preferencia-tema').selectOption('system')
    await botonTema(p, sistema)
    await cartera.close()
    console.log('✓ Tema por teclado y clic, foco, recarga, sistema y sincronización entre cartera, gestión y demo')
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
