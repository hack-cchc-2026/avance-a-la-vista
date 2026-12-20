// Se interrumpe la respuesta al navegador solo después de que el motor guardó la decisión.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path')
const { acceso } = require('./sesion.cjs')

async function probar() {
  const url = process.env.PANEL_TEST
  const navegador = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  try {
    const contexto = await navegador.newContext({
      colorScheme: process.env.PANEL_TEMA,
      viewport: { width: 1440, height: 900 },
      locale: 'es-CL',
      reducedMotion: 'reduce',
    })
    await acceso(contexto, url)
    const p = await contexto.newPage()
    const errores = []
    p.on('pageerror', (error) => errores.push(error.message))
    p.setDefaultTimeout(8500)
    const boton = (name) => p.getByRole('button', { name, exact: true })
    const texto = (contenido) => p.getByText(contenido, { exact: true }).first().waitFor()
    const estado = async () => (await p.request.get(url + '/api/estado')).json()
    const api = url + '/api/accion'
    const cambiar = async (datos) => {
      const r = await p.request.post(api, { data: { version: (await estado()).version, ...datos } })
      assert.equal(r.status(), 200)
      return r.json()
    }
    const enviar = async (nombre, codigo) => {
      const [r] = await Promise.all([p.waitForResponse(api), boton(nombre).click()])
      assert.equal(r.status(), codigo)
      return r.json()
    }
    const capturar = async (nombre) => {
      if (!process.env.VISTAS) return
      await p.evaluate(() => document.fonts.ready)
      await p.mouse.move(0, 0)
      await p.screenshot({
        path: path.join(process.env.VISTAS, nombre + '.png'),
        animations: 'disabled',
      })
    }
    const decision = async () => {
      await p.goto(url + '/demo')
      await boton('Decisión').click()
      await boton('Jefatura').click()
    }

    await p.goto(url + '/demo')
    await boton('Origen de las cifras').click()
    const fuentes = p.getByRole('dialog')
    const inicial = await estado()
    const pesos = (n) => '$' + n.toLocaleString('es-CL')
    for (const campo of ['presupuesto', 'venta', 'utilidad', 'utilidad_inicial', 'costo']) {
      assert((await fuentes.innerText()).includes(pesos(inicial.calculo[campo])), campo)
    }
    await fuentes.locator('summary').click()
    assert((await fuentes.innerText()).includes('dependencias_cpm.csv'))
    await capturar('fuentes53')
    await p.keyboard.press('Escape')
    await cambiar({ accion: 'dotacion', personas: 12 })
    for (const clave of ['personal', 'fabrica', 'facultad'])
      await cambiar({ accion: 'validar', valor: true, clave })
    await decision()
    await texto('3 de 4')
    assert.match(await p.locator('#respaldo-material').innerText(), /Falta comprobante/)
    assert(await boton('Aprobar 12 personas').isDisabled())
    const lista = await cambiar({ accion: 'validar', valor: true, clave: 'material' })
    await decision()
    await texto('4 de 4')
    await boton('Aprobar 12 personas').click()
    assert((await p.locator('dialog header').textContent()).includes(lista.propuesta_id))
    const motivo = 'Refuerzo simulado con cuatro respaldos vigentes.'
    await p.locator('dialog textarea').fill(motivo)

    let original
    await p.route(
      api,
      async (ruta) => {
        original = ruta.request().postDataJSON()
        const r = await ruta.fetch()
        assert.equal(r.status(), 200)
        assert.equal((await r.json()).repetida, false)
        await ruta.abort('connectionreset')
      },
      { times: 1 }
    )
    await boton('Confirmar aprobación').click()
    await boton('Reintentar decisión').waitFor()
    assert.equal(original.propuesta_id, lista.propuesta_id)
    assert(original.id_decision)
    assert.equal(original.motivo, motivo)
    const primera = await estado()
    assert.equal(primera.version, lista.version + 1)
    const tarea = primera.estado.decision.tarea_id
    assert.equal(tarea, 'ADM-01-' + original.propuesta_id)
    const recibida = await enviar('Reintentar decisión', 200)
    assert.equal(recibida.repetida, true)
    assert.deepEqual(recibida.recibo, primera.estado.decision)
    assert.equal(recibida.version, primera.version)
    assert.equal(recibida.historial.filter((h) => h.detalle.tarea_id === tarea).length, 1)
    await texto('Recibo recuperado. Se conservó la decisión original.')
    await texto(tarea)
    await p.locator('.flotante').waitFor({ state: 'hidden' })
    await capturar('decision53-recibo')
    await p.setViewportSize({ width: 390, height: 844 })
    await p.locator('.dc-side').evaluate((el) => el.scrollIntoView({ block: 'start' }))
    assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert(
      (await p.locator('.dc-top').boundingBox()).y >=
        (await p.locator('.superior51').boundingBox()).height
    )
    await capturar('decision53-recibo-movil')
    await p.setViewportSize({ width: 1440, height: 900 })
    const cambio = await p.request.post(api, { data: { ...original, motivo: 'Otro motivo' } })
    assert.equal(cambio.status(), 409)
    assert.equal((await estado()).version, primera.version)
    await boton('Bitácora').click()
    await p
      .getByText('Tarea ' + tarea, { exact: false })
      .first()
      .waitFor()

    // Un cierre vencido en otra sesión invalida la firma, aunque permita un nuevo rechazo.
    await cambiar({ accion: 'reiniciar', confirmar: 'NUEVO_ENSAYO' })
    await decision()
    await boton('Rechazar').click()
    await p.locator('dialog textarea').fill('Falta respaldo de Bodega.')
    const vencida = await cambiar({ accion: 'vencer' })
    await enviar('Confirmar rechazo', 409)
    await texto('La propuesta cambió. Vuelve a revisar el escenario y sus respaldos.')
    assert(await boton('Confirmar rechazo').isDisabled())
    assert.equal((await estado()).estado.decision, null)
    await p.keyboard.press('Escape')
    await boton('Rechazar').click()
    assert.equal(await p.locator('dialog textarea').inputValue(), '')
    await p.locator('dialog textarea').fill('Oferta vencida en el ensayo.')
    const final = await enviar('Confirmar rechazo', 200)
    await texto('Propuesta rechazada')
    assert.equal(final.recibo.propuesta_id, vencida.propuesta_id)
    assert.equal(final.recibo.tarea_id, undefined)
    assert.equal(final.repetida, false)
    assert.equal(final.estado.decision.resultado, 'rechazar')
    assert.deepEqual(errores, [])
    console.log(
      '✓ Bodega, respuesta perdida, recuperación de una sola tarea y rechazo sin tarea tras conflicto de versión'
    )
  } finally {
    await navegador.close()
  }
}

probar().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
