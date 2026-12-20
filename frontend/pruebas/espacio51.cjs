// Navegación y aislamiento. Exclusivo del lanzador de ensayo con servidor sin proveedores.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18895')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')

async function probarVariaciones(p, click) {
  const guardar = async (ruta, accion) => {
    const [respuesta] = await Promise.all([p.waitForResponse(base + '/api/' + ruta), accion()])
    assert.equal(respuesta.status(), 200)
    const cierre = await respuesta.json()
    await p.locator('.superior51[data-version="' + cierre.version + '"]').waitFor()
    return cierre
  }
  await click('Abrir demo')
  await click('Nuevo ensayo')
  await guardar('accion', () => click('Restaurar base'))
  await p.locator('.detalles51 summary').click()
  const doce = await guardar('accion', () => p.getByRole('radio', { name: '12', exact: true }).click())
  const { ac, etc } = doce.calculo.partidas.find((fila) => fila.id === 'P019')
  const nota = p.getByRole('region', { name: 'Nota del Controller' })
  const titulo = nota.getByRole('heading')
  assert.equal(await titulo.innerText(), '+$800.000 frente a 8 personas')
  // En la última carga se traspasan $10.000 de costo pendiente a real sin cambiar el total.
  const pendientes = 'Faltan 4 respaldos para comprometer el 31 de agosto'
  for (const [real, restante, variacion, mensaje] of [
    [ac, etc - 500000, 500000, '+$500.000 frente a la carga anterior'],
    [ac, etc, -500000, '−$500.000 frente a la carga anterior'],
    [ac + 10000, etc - 10000, 0, pendientes],
  ]) {
    await click('Importar')
    await p.getByLabel('Adjuntar archivos').setInputFiles({
      name: 'costos-simulados.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(`partida_id,ac_clp,etc_clp\nP019,${real},${restante}\n`),
    })
    await click('Ver vista previa')
    const cierre = await guardar('aplicar', () => click('Aplicar al cierre'))
    assert.equal(cierre.historial[0].detalle.impacto.utilidad, variacion)
    assert.equal(await titulo.innerText(), mensaje)
  }
  await p.reload()
  assert.equal(await titulo.innerText(), pendientes)
  const form = p.locator('.inv-solicitud form:visible')
  for (const [n, esperado] of [
    'Faltan 3 respaldos para comprometer el 31 de agosto',
    'Faltan 2 respaldos para comprometer el 31 de agosto',
    'Falta 1 respaldo para comprometer el 31 de agosto',
    'Pendiente de jefatura',
  ].entries()) {
    await click('Revisar respaldos')
    await form.locator('input[value=si]').locator('..').click()
    await form.locator('input[name=referencia]').fill('Respaldo simulado ' + (n + 1))
    await guardar('accion', () => form.locator('button[type=submit]').click())
    await click('Hoy')
    assert.equal(await titulo.innerText(), esperado)
  }
  console.log('✓ Variaciones positiva, negativa y nula tras importar. Respaldos actualizados al confirmar')
}

async function prueba() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const ctx = await browser.newContext({
      colorScheme: process.env.PANEL_TEMA,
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
        u.endsWith('/api/chat/eventos') ||
        (u.endsWith('/api/gestion/investigar') && r.request().postDataJSON().accion !== 'ver')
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
        () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
      )
      assert(
        await p.evaluate(() => document.documentElement.scrollWidth === innerWidth),
        'Ancho ' + width
      )
    }
    const foto = async (nombre, ancho = 1440) => {
      await ventana(ancho)
      await p.mouse.move(1, 1)
      await p.screenshot({
        path: (process.env.EVIDENCIA_PANEL || '../.local/pruebas') + '/' + nombre + '.png',
        animations: 'disabled',
        style: '.flotante:not(.error){display:none!important}',
      })
    }
    const estado = async () => (await p.request.get(base + '/api/estado')).json()
    await p.goto(base + '/demo')
    await p.locator('.cifras51').waitFor()
    const inicio = await estado()
    await foto('Hoy')
    const buscar = btn('Buscar en la obra')
    const ayuda = buscar.locator('kbd')
    assert(await ayuda.isHidden())
    await buscar.hover()
    assert(await ayuda.isVisible())
    await p.keyboard.press('Escape')
    assert(await ayuda.isHidden())
    await p.mouse.move(1, 1)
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
    for (const ancho of [768, 960]) {
      await ventana(ancho)
      const riel = p.locator('.rail51')
      const secciones = riel.getByRole('navigation', { name: 'Secciones' })
      const botones = secciones.getByRole('button')
      assert.equal(await botones.nth(0).getAttribute('aria-label'), 'Hoy')
      assert.equal(await botones.nth(1).getAttribute('aria-label'), 'Odin Agent')
      const etiqueta = p.locator('.ayuda-riel51')
      await botones.nth(1).focus()
      await p.keyboard.press('Tab')
      await etiqueta.waitFor()
      assert.equal(await etiqueta.innerText(), 'Análisis')
      await p.keyboard.press('Escape')
      await etiqueta.waitFor({state: 'hidden'})
      await botones.nth(1).hover()
      await etiqueta.locator('span').hover()
      assert.equal(await etiqueta.innerText(), 'Odin Agent')
      await p.keyboard.press('Escape')
      await click('Mostrar secciones')
      const indice = p.getByRole('dialog', { name: 'Secciones' })
      await indice.getByRole('button', { name: 'Gemelos' }).waitFor()
      await p.keyboard.press('Escape')
      await indice.waitFor({state: 'hidden'})
      assert(await btn('Mostrar secciones').evaluate(el => el === document.activeElement))
      const nav = await secciones.boundingBox()
      const pie = await riel.locator('.pie51').boundingBox()
      assert(nav.height > 0 && nav.y + nav.height <= pie.y + 1, 'Secciones antes del pie a ' + ancho)
    }
    await foto('movil', 390)
    assert.match(await p.locator('.siguiente51').innerText(), /Pasar de 8 a 12 personas en Pavimento de terciado estructural del Bloque D/)
    await click('Preguntas del corte')
    const menu = p.getByRole('dialog', { name: 'Preguntas del corte' })
    const consulta = menu.getByRole('group', { name: 'Preguntas del corte' }).getByRole('button').first()
    const sugerida = await consulta.getAttribute('title')
    assert.match(sugerida, /Pavimento de terciado estructural del Bloque D/)
    await consulta.click()
    await menu.waitFor({ state: 'hidden' })
    const borradorMovil = p.getByRole('textbox', { name: 'Mensaje para Odin Agent' })
    await p.waitForFunction(() => document.activeElement?.tagName === 'TEXTAREA')
    assert.equal(await borradorMovil.inputValue(), sugerida)
    await borradorMovil.fill('')
    await ventana(1440)
    await click('Abrir Odin Agent')
    const campo = p.getByRole('textbox', { name: 'Mensaje para Odin Agent' })
    await campo.waitFor()
    assert(await p.locator('.chat51-lateral').isVisible())
    await p.getByRole('heading', { level: 2, name: 'Odin Agent', exact: true }).waitFor()
    await btn('Revisar localmente').waitFor()
    await foto('acoplado')
    await p.locator('.ch-ideas button').first().click()
    const borrador = await campo.inputValue()
    const vigente = await estado()
    assert.match(vigente.sugerencias[0], /P165/)
    assert.equal(borrador, sugerida)
    await click('Ampliar Odin Agent')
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
    await click('Abrir Odin Agent')
    await campo.press('Escape')
    await p.locator('.chat51-lateral').waitFor({ state: 'hidden' })
    assert.equal(await fecha(), seleccion)
    await click('Abrir Odin Agent')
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
    await click('Abrir Odin Agent')
    assert.equal(await campo.inputValue(), borrador)
    await click('Volver a Promesas')
    assert.equal(await codigo.inputValue(), 'OF-02')
    await click('Archivo')
    await click('Adjuntar en Odin Agent')
    assert.equal(await campo.inputValue(), borrador)
    await click('Volver a Archivo')
    await click('Hoy')
    await click('Abrir Odin Agent')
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
    await click('Abrir Odin Agent')
    await bandeja.waitFor()
    assert.equal((await estado()).version, inicio.version)
    console.log(
      '✓ Borrador de promesa, consulta y planilla conservados al ampliar y volver. Sin cambios al cierre'
    )
    await click('Revisar en Importar')
    await btn('Aplicar al cierre').waitFor()
    assert.match(await p.locator('.filas-cambio').innerText(), /Espejos y cristales de servicios comunes/)
    const [r] = await Promise.all([
      p.waitForResponse(base + '/api/aplicar'),
      click('Aplicar al cierre'),
    ])
    assert.equal(r.status(), 200)
    const actualizado = await r.json()
    assert.equal(actualizado.calculo.entrega, '2026-09-16')
    assert.equal(actualizado.calculo.utilidad, 38526426)
    await p
      .getByText(/La entrega depende de Espejos y cristales de servicios comunes/)
      .first()
      .waitFor()
    await click('Abrir Odin Agent')
    await click('Ampliar Odin Agent')
    if (await bandeja.isVisible())
      await bandeja.getByRole('button', { name: /^Quitar( adjunto)?$/ }).click()
    const vigentes = await estado()
    assert.match(vigentes.sugerencias[0], /P040/)
    const preguntas = p.getByRole('group',{name:'Preguntas del corte'}).getByRole('button')
    const titulos = await preguntas.evaluateAll(nodos => nodos.map(n => n.title))
    assert.match(titulos[0], /Espejos y cristales de servicios comunes/)
    assert(!titulos.some(t => /\b(?:P\d{3}|H05)\b/.test(t)))
    assert(!vigentes.sugerencias.join(' ').includes('P165'))
    await campo.fill('Compara las alternativas de dotación de P165 y la ruta crítica')
    assert(await btn('Enviar').isDisabled())
    assert.equal(await p.locator('.b54-respuesta').count(), 0)
    assert.equal(vigentes.calculo.escenarios.find(e => e.personas === 12).utilidad, 37526426)
    await click('Volver al resumen')
    assert.match(await p.locator('.siguiente51').innerText(), /La entrega depende de Espejos y cristales de servicios comunes/)
    assert.equal(await p.locator('.proyeccion51 .maqueta51').count(), 0)
    await p.keyboard.press('Control+k')
    const primera = p.getByRole('listbox', { name: 'Destinos' }).getByRole('option').first()
    assert.match(await primera.innerText(), /Espejos y cristales de servicios comunes/)
    await p.keyboard.press('Escape')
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
      .getByText(/La entrega depende de Espejos y cristales de servicios comunes/)
      .waitFor()
    assert.match(
      await p.locator('.cp-option').filter({ hasText: '12 personas' }).innerText(),
      /1\.000\.000/
    )
    assert.equal(await btn('Simular con 12 personas').count(), 0)
    assert.equal((await estado()).version, actualizado.version)
    console.log('✓ P040 fija la entrega después de 04 y el chat vuelve al cierre actualizado')
    // La vista de operación y React comparten sesión. Otro ensayo no cambia DEMO-01.
    await p.getByRole('link', { name: 'Volver a mis obras' }).click()
    await p.getByRole('link', { name: 'Seguimiento y cortes semanales' }).click()
    const regresar = () => p.getByRole('link', { name: 'Volver a la cartera de OdinIA' }).click()
    const crearEnsayo = async (escenario) => {
      await p.getByText('Simular cuatro semanas de obra', { exact: true }).click()
      const [r] = await Promise.all([
        p.waitForResponse(base + '/api/gestion/semanal'),
        p.locator('[data-accion="iniciarSemana:' + escenario + '"]').click(),
      ])
      assert.equal(r.status(), 200)
      await p.getByLabel(escenario + '-01.example.csv').waitFor()
      return (await r.json()).id
    }
    const ruta = await crearEnsayo('ruta')
    for (let semana = 1; semana <= 4; semana++) {
      const archivo = 'ruta-0' + semana + '.example.csv'
      await p.getByLabel(archivo).setInputFiles('../pruebas/cortes-semanales/' + archivo)
      await click('Aplicar archivo y analizar')
      await p
        .locator('summary')
        .filter({ hasText: 'Semana ' + semana + ' ·' })
        .waitFor()
    }
    await p.getByText('Cuatro semanas completadas', { exact: true }).waitFor()
    assert.match(await p.locator('details.card[open]').innerText(), /4\.900\.000/)
    assert.equal((await estado()).version, actualizado.version)
    await p.locator('#menu').getByRole('button', { name: 'Mis obras' }).click()
    const margen = await crearEnsayo('margen')
    assert.notEqual(margen, ruta)
    const verSemanas = async (nombre, id) => {
      await regresar()
      const obra = p.locator('.ct-fila').filter({ hasText: nombre })
      const enlace = obra.getByRole('link', { name: 'Ver semanas' })
      assert.equal(await enlace.getAttribute('href'), '/operacion?ensayo=' + id)
      await enlace.click()
      // La cartera transitoria tiene el mismo nombre en un h2 antes de cargar el ensayo.
      await p.getByRole('heading', { level: 1, name: 'Ensayo · ' + nombre, exact: true }).waitFor()
      assert.match(await p.locator('.title .over').textContent(), new RegExp('Ensayo ' + id + ' ·'))
    }
    await verSemanas('Pérdida de margen', margen)
    await p.getByLabel('margen-01.example.csv').waitFor()
    await verSemanas('Cambio de ruta crítica', ruta)
    await p.getByText('Cuatro semanas completadas', { exact: true }).waitFor()
    console.log(
      '✓ Ver semanas abre la obra correcta en dos ensayos independientes con la misma sesión'
    )

    const revisarCambio = async () => {
      await click('Controller ejecutivo')
      await p.locator('#evolucionCartera > summary').click()
      const selector = p.locator('#obraCorte')
      if ((await selector.inputValue()) !== String(ruta)) await selector.selectOption(String(ruta))
      const cambio = p
        .locator('#serieCartera .parCortes')
        .filter({ hasText: '13/01/2026 · v2 → 20/01/2026 · v3' })
        .locator('.causaCorte[data-tipo="ruta"]')
      const [r] = await Promise.all([
        p.waitForResponse(base + '/api/gestion/investigar'),
        cambio.getByRole('button', { name: '¿Qué explica el cambio en la ruta crítica al 20/01/2026?' }).click(),
      ])
      assert.equal(r.status(), 200)
      const informe = await r.json()
      assert.equal(informe.obra, ruta)
      assert.equal(informe.sintetico, true)
      assert.equal(informe.partida, 'ELE')
      assert.equal(informe.tipo, 'ruta')
      assert.equal(informe.modo, 'Reglas locales')
      assert.deepEqual(informe.llamadas, [])
      assert.deepEqual(
        informe.pasos.map((p) => p.fecha),
        ['2026-01-13', '2026-01-20']
      )
      assert.match(informe.hechos.join(' '), /Atraso de obra de 4 a 5 días/)
      assert.match(informe.hipotesis, /secuencia de ejecución/)
      const panel = cambio.locator('.resultadoCausa')
      await panel.getByText('Hechos comprobados en los cortes').waitFor()
      for (const sel of ['.over', 'h3', 'p', 'small'])
        await require('./legibilidad.cjs').legible(panel.locator(sel).first())
      const texto = await panel.textContent()
      assert(texto.includes('Obra #' + ruta + ' · Ensayo · Cambio de ruta crítica · ELE'))
      assert(texto.includes('Hipótesis por verificar'))
      assert(texto.includes(informe.hipotesis))
      for (const hecho of informe.hechos) assert(texto.includes(hecho))
      for (const [indice, paso] of informe.pasos.entries()) {
        const fuentes = await panel.locator('.ledger').nth(indice).textContent()
        assert(
          fuentes.includes(
            paso.fecha.split('-').reverse().join('/') + ' · v' + paso.revision + ' · ELE'
          )
        )
        assert.deepEqual(paso.citas.map((c) => c.tipo).sort(), ['acta', 'programa'])
        for (const cita of paso.citas) assert(fuentes.includes(cita.tipo + ' #' + cita.evento))
      }
      assert(texto.includes('Análisis local · 0 llamadas'))
      return informe
    }
    const informe = await revisarCambio()
    await p.reload()
    assert.deepEqual(await revisarCambio(), informe)
    console.log(
      '✓ Controller ejecutivo, cortes 13/20 ene, investigación ELE y cuatro fuentes persistentes sin Flash'
    )
    await p.locator('#informesCartera summary').click()
    await p.locator('#consultaEjecutiva select[name="foco"]').selectOption('administracion')
    assert.equal(await p.locator('#consultaEjecutiva input[name="pregunta"]').count(), 0)
    await click('Investigar')
    await p.locator('#memoriaCartera summary').filter({ hasText: '1 de 20' }).click()
    await p
      .locator('#memoriaCartera')
      .getByText('Costos', { exact: true })
      .waitFor()
    const alta = await p.request.post(base + '/api/gestion/obra', {
      data: {
        accion: 'guardar',
        obra: {
          nombre: 'Control operativo', inicio: '2026-01-01', termino: '2026-04-01',
          contrato: 400, generales: 20, partidas: [],
        },
      },
    })
    assert.equal(alta.status(), 200)
    await click('Controller ejecutivo')
    await btn('Ver ensayos sintéticos').waitFor()
    assert.match(await p.locator('#vista').innerText(), /Control operativo/)
    assert.doesNotMatch(await p.locator('#vista').innerText(), /Pérdida de margen/)
    await click('Ver ensayos sintéticos')
    await btn('Ver cartera operativa').waitFor()
    assert.match(await p.locator('#vista').innerText(), /Pérdida de margen/)
    assert.doesNotMatch(await p.locator('#vista').innerText(), /Control operativo/)
    await regresar()
    await btn('Abrir demo').waitFor()
    assert.equal((await estado()).version, actualizado.version)
    assert.equal(ctx.pages().length, 1)
    console.log('✓ Cuatro cortes, consulta ejecutiva local e historial sin modificar la demo')
    await probarVariaciones(p, click)
    assert.deepEqual(errores, [])
  } finally {
    await browser.close()
  }
}
prueba().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
