// Navegación y aislamiento. Exclusivo del lanzador de ensayo con servidor sin proveedores.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18895')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
async function prueba() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const ctx = await browser.newContext({
      locale: 'es-CL',
      viewport: { width: 1440, height: 900 },
      reducedMotion: 'reduce',
    })
    await require('./sesion.cjs').acceso(ctx, base)
    const p = await ctx.newPage(),
      errores = []
    p.setDefaultTimeout(5200)
    p.on('pageerror', (e) => errores.push(e.message))
    await p.route('**/*', (r) => {
      const u = r.request().url()
      if (
        (!u.startsWith(base + '/') && !u.startsWith('blob:')) ||
        u.endsWith('/api/chat/eventos')
      ) {
        errores.push('Envío inesperado')
        return r.abort()
      }
      return r.continue()
    })
    const btn = (name) => p.getByRole('button', { name, exact: true }),
      click = (name) => btn(name).click()
    const ventana = async (width) => {
      await p.setViewportSize({ width, height: width === 390 ? 844 : 900 })
      await p.evaluate(() => document.fonts.ready)
      await p.evaluate(
        () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))),
      )
      assert(
        await p.evaluate(() => document.documentElement.scrollWidth === innerWidth),
        'Ancho ' + width,
      )
    }
    const foto = async (nombre, ancho = 1440) => {
      await ventana(ancho)
      await p.mouse.move(1, 1)
      await p.screenshot({
        path: '../.local/pruebas/' + nombre + '.png',
        animations: 'disabled',
        style: '.flotante:not(.error){display:none!important}',
      })
    }
    const estado = async () => (await p.request.get(base + '/api/estado')).json()
    await p.goto(base + '/demo')
    await p.locator('.cifras51').waitFor()
    const inicio = await estado()
    await foto('Hoy')
    const detalle = p.locator('.calculo51')
    await detalle.locator('summary').click()
    assert.deepEqual(await detalle.locator('dd').allTextContents(), [
      '+$1.000.000',
      '−$1.800.000',
      '+$800.000',
    ])
    await foto('Desglose')
    await detalle.locator('summary').click()
    await click('Contraer navegación')
    assert(await p.locator('.rail51').evaluate((n) => n.offsetWidth < 80))
    await click('Expandir navegación')
    await foto('movil', 390)
    await ventana(1440)
    await click('Chat')
    const campo = p.getByRole('textbox', { name: 'Mensaje para OdinIA' })
    await campo.waitFor()
    assert(await p.locator('.chat51-lateral').isVisible())
    await btn('Revisar localmente').waitFor()
    await foto('acoplado')
    await p.locator('.ch-ideas button').first().click()
    const borrador = await campo.inputValue()
    assert.match(borrador, /12 personas/)
    await click('Ampliar chat')
    assert.equal(await campo.inputValue(), borrador)
    await click('Revisar localmente')
    await p.getByRole('dialog').waitFor()
    assert((await p.getByRole('dialog').boundingBox()).width > 150)
    await p.keyboard.press('Escape')
    await click('Volver al resumen')
    await click('Análisis')
    await p.locator('.graph').waitFor()
    await foto('analisis')
    await click('Fecha anterior')
    const fecha = () => p.locator('.chart-calendar time').getAttribute('datetime')
    const seleccion = await fecha()
    assert.notEqual(seleccion, inicio.calculo.corte)
    await click('Chat')
    await campo.press('Escape')
    await p.locator('.chat51-lateral').waitFor({ state: 'hidden' })
    assert.equal(await fecha(), seleccion)
    await click('Chat')
    await click('Ver datos')
    await ventana(975)
    assert(await p.locator('dialog table').isVisible())
    assert.equal(await fecha(), seleccion)
    await p.keyboard.press('Escape')
    console.log('✓ Barra plegable, gráfica, Escape independiente y diálogos al cambiar el ancho')
    await ventana(1440)
    await click('Promesas')
    const codigo = p.locator('.pm-form input[name=responsable]')
    await codigo.fill('OF-02')
    await click('Chat')
    assert.equal(await campo.inputValue(), borrador)
    await click('Volver a Promesas')
    assert.equal(await codigo.inputValue(), 'OF-02')
    await click('Archivo')
    await click('Adjuntar en el chat')
    assert.equal(await campo.inputValue(), borrador)
    await click('Volver a Archivo')
    await click('Hoy')
    await click('Chat')
    await p.locator('.ch-ejemplo').click()
    const bandeja = p.getByRole('region', { name: 'Adjunto de la consulta' })
    await bandeja.waitFor()
    const texto = await campo.inputValue()
    await ventana(1000)
    await p.waitForURL(base + '/demo#chat')
    await bandeja.waitFor()
    assert.equal(await campo.inputValue(), texto)
    await click('Volver al resumen')
    await ventana(1440)
    await click('Chat')
    await bandeja.waitFor()
    assert.equal((await estado()).version, inicio.version)
    console.log(
      '✓ Borrador de promesa, consulta y planilla conservados al ampliar y volver. Sin cambios al cierre',
    )
    await click('Revisar en Importar')
    await btn('Aplicar al cierre').waitFor()
    const [r] = await Promise.all([
      p.waitForResponse(base + '/api/aplicar'),
      click('Aplicar al cierre'),
    ])
    assert.equal(r.status(), 200)
    const actualizado = await r.json()
    assert.equal(actualizado.calculo.entrega, '2030-09-16')
    assert.equal(actualizado.calculo.utilidad, 38526426)
    await p
      .getByText(/P040 fija la entrega/)
      .first()
      .waitFor()
    await click('Chat')
    await click('Ampliar chat')
    await click('Volver al resumen')
    assert.match(await p.locator('.siguiente51').innerText(), /P040 fija la entrega/)
    await foto('Hoy-P040')
    await detalle.locator('summary').click()
    assert.deepEqual(await detalle.locator('dd').allTextContents(), [
      '+$1.000.000',
      '$0',
      '−$1.000.000',
    ])
    await detalle.locator('summary').click()
    await click('Comparar escenarios')
    await p.locator('.cp-option').filter({ hasText: '12 personas' }).click()
    await p
      .locator('.cp-efecto')
      .getByText(/P040 fija la entrega/)
      .waitFor()
    assert.match(
      await p.locator('.cp-option').filter({ hasText: '12 personas' }).innerText(),
      /1\.000\.000/,
    )
    assert.equal(await btn('Simular con 12 personas').count(), 0)
    assert.equal((await estado()).version, actualizado.version)
    console.log('✓ P040 fija la entrega después de 04 y el chat vuelve al cierre actualizado')
    // La vista de operación y React comparten sesión. Otro ensayo no cambia DEMO-01.
    await p.getByRole('link', { name: 'Volver a mis obras' }).click()
    await p.getByRole('link', { name: 'Seguimiento y cortes semanales' }).click()
    await p.getByText('Simular cuatro semanas de obra', { exact: true }).click()
    await p.locator('[data-accion="iniciarSemana:ruta"]').click()
    for (let semana = 1; semana <= 4; semana++) {
      const archivo = 'ruta-0' + semana + '.example.csv'
      await p.getByLabel(archivo).setInputFiles('../pruebas/cortes-semanales/' + archivo)
      await click('Aplicar archivo y analizar')
      await p.locator('summary').filter({ hasText: 'Semana ' + semana + ' ·' }).waitFor()
    }
    await p.getByText('Cuatro semanas completadas', { exact: true }).waitFor()
    assert.match(await p.locator('details.card[open]').innerText(), /4\.900\.000/)
    assert.equal((await estado()).version, actualizado.version)
    await p.getByRole('link', { name: 'Volver a la cartera de OdinIA' }).click()
    await p.getByRole('link', { name: 'Ver semanas' }).click()
    await p.getByText('Cuatro semanas completadas', { exact: true }).waitFor()
    await click('Controller ejecutivo')
    await p.locator('#informesCartera summary').click()
    await p.locator('#consultaEjecutiva input[name="pregunta"]').fill('¿Qué obras tienen sobrecostos?')
    await click('Investigar')
    await p.locator('#memoriaCartera summary').filter({ hasText: '1 de 20' }).click()
    await p.locator('#memoriaCartera').getByText('¿Qué obras tienen sobrecostos?', { exact: true }).waitFor()
    assert.equal((await estado()).version, actualizado.version)
    assert.equal(ctx.pages().length, 1)
    assert.deepEqual(errores, [])
    console.log('✓ Cuatro cortes, consulta ejecutiva local e historial sin modificar la demo')
  } finally {
    await browser.close()
  }
}
prueba().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
