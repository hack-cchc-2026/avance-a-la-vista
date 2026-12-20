// Esta suite escribe en una base de pruebas. Exige dirección de loopback y confirmación explícita.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const url = process.env.PANEL_TEST
if (!/^http:\/\/127\.0\.0\.1:18\d{3}$/.test(url) || process.env.ENSAYO_TEMPORAL !== 'SI')
  throw new Error('Usa una base temporal y define PANEL_TEST y ENSAYO_TEMPORAL=SI.')
const dir = process.env.EJEMPLOS || '../mvp/demo/ejemplos'
const muestras = ['01_avance.csv', '02_costo.xlsx', '03_plazo.csv'].map((n) => path.join(dir, n))
const vistas = process.env.VISTAS
const registros = []
async function ensayo() {
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined })
  const contexto = await b.newContext({
    colorScheme: process.env.PANEL_TEMA,
    viewport: { width: 1366, height: 768 },
    hasTouch: true,
    locale: 'es-CL',
    reducedMotion: 'no-preference',
  })
  await require('./sesion.cjs').acceso(contexto,url)
  const p = await contexto.newPage()
  const errores = []
  const trafico = []
  p.setDefaultTimeout(5200)
  p.on('pageerror', (e) => errores.push(e.message))
  await contexto.route('**/*', (ruta) => {
    const destino = ruta.request().url()
    if (destino.startsWith(url + '/') || destino.startsWith('blob:')) return ruta.continue()
    errores.push('Origen inesperado')
    return ruta.abort()
  })
  p.on('request', (r) => {
    if (r.method() === 'POST') trafico.push(new URL(r.url()).pathname)
  })
  const boton = (name, tab = p) => tab.getByRole(
    ['6','8','12'].includes(name) ? 'radio' : 'button',
    { name, exact: typeof name === 'string' },
  )
  const click = (name, tab = p) => boton(name, tab).click()
  const ver = (t) => p.getByText(t, { exact: true }).first().waitFor()
  const estado = async () => (await p.request.get(url + '/api/estado')).json()
  const version = async (v) => {
    const cabecera = p.locator('.superior51[data-version="' + v + '"]')
    await cabecera.waitFor()
    assert.match(await cabecera.locator('.obra51').getAttribute('aria-label'), /simula/i)
    assert.doesNotMatch(await cabecera.innerText(), /Datos simulados|\bv[0-9]+\b/i)
  }
  const foto = async (name, fullPage = true) => {
    if (!vistas) return
    await p.evaluate(() => document.fonts.ready)
    await p.mouse.move(0, 0)
    await require('./guia.cjs')(p, name, process.env.GUIA)
    await p.screenshot({
      path: path.join(vistas, name + '.png'),
      fullPage,
      animations: 'disabled',
      style: '.flotante{display:none!important}',
    })
  }
  const escribir = async (fn, operacion = 'accion') => {
    const [res] = await Promise.all([
      p.waitForResponse((r) => r.url() === url + '/api/' + operacion),
      fn(),
    ])
    assert.equal(res.status(), 200)
    const json = await res.json()
    await version(json.version)
    return json
  }
  const operar = (nombre) => escribir(() => click(nombre))
  const confirmar = () => escribir(() => click('Aplicar al cierre'), 'aplicar')
  const reiniciar = async () => {
    await click('Nuevo ensayo')
    const r = await operar('Restaurar base')
    await ver('Resumen ejecutivo')
    assert.equal(r.calculo.utilidad, 43926426)
    assert.equal(r.estado.personas, 8)
    return r
  }
  const resumen = async (paso, personas, utilidad, entrega, fecha, atraso) => {
    await p
      .locator('.cifras51 .importe51 .cifra-final')
      .filter({ hasText: new Intl.NumberFormat('es-CL').format(utilidad) })
      .waitFor()
    await ver(fecha)
    const r = await estado()
    await version(r.version)
    assert.deepEqual(
      [r.estado.personas, r.calculo.utilidad, r.calculo.entrega, r.calculo.atraso],
      [personas, utilidad, entrega, atraso],
    )
    if (await p.locator('.detalles51:not([open])').count()) await p.locator('.detalles51 summary').click()
    assert.equal(await boton(String(personas)).isChecked(), true)
    registros.push({
      paso,
      version: r.version,
      ensayo: r.estado.ronda,
      personas,
      utilidad,
      entrega,
      atraso,
      criticas: r.calculo.criticas,
      modificadas: r.calculo.partidas.filter((x) => x.modificado).map((x) => x.id),
    })
    console.log('✓', paso, personas, utilidad, entrega, 'v' + r.version)
    return r
  }
  async function responder(respuesta = 'si', referencia = 'Respaldo simulado', avance) {
    const form = p.locator('.inv-solicitud form:visible')
    if (avance != null) await form.locator('input[name=avance]').fill(String(avance))
    else
      await form
        .locator('input[value="' + respuesta + '"]')
        .locator('..')
        .click()
    await form.locator('input[name=referencia]').fill(referencia)
    return escribir(() => form.locator('button[type=submit]').click())
  }
  async function preguntar(tema, captura = false) {
    const antes = await estado()
    const previas = trafico.length
    await click(await p.locator('main[aria-label="Análisis"]').isVisible() ? 'Odin Agent' : 'Preguntar a Odin Agent')
    const campo = p.getByRole('textbox', { name: 'Mensaje para Odin Agent' })
    await campo.fill(tema)
    assert(await boton('Enviar').isDisabled())
    await campo.press('Enter')
    assert.equal(await campo.inputValue(), tema)
    assert(!trafico.slice(previas).some(x => ['/api/controller','/api/chat/eventos'].includes(x)))
    if (captura) await foto('08-Consulta', false)
    await campo.fill('')
    await click(/Volver a /)
    assert.equal((await estado()).version, antes.version)
  }
  const lote = async (archivos = muestras) => {
    await click('Importar')
    await p.locator('input[type=file]').setInputFiles(archivos)
    const [resp] = await Promise.all([
      p.waitForResponse((r) => r.url() === url + '/api/previsualizar'),
      click('Ver vista previa'),
    ])
    await ver('Vista previa')
    assert.equal(resp.status(), 200)
    return resp.json()
  }
  const ejemplo = async (nombre) => {
    await click('Importar')
    await click(nombre)
    await ver('Vista previa')
  }
  try {
    await p.goto(url+'/demo')
    await ver('Resumen ejecutivo')
    if ((await estado()).version !== 1) await reiniciar()
    const inicio = await resumen('Base', 8, 43926426, '2026-09-04', '4 sep 2026', 4)
    assert.equal(inicio.calculo.partidas.length, 200)
    await foto('01-Base')
    await click('Partidas')
    await p.locator('#fila-P018').click()
    await p.locator('#fila-P019').click()
    const [descarga] = await Promise.all([
      p.waitForEvent('download'),
      (async () => {
        await click('Plantilla de Proyecto sanitario y aguas lluvias del Bloque B')
        await click('Excel (.xlsx)')
      })(),
    ])
    assert.match(descarga.suggestedFilename(), /Cierre_P019_v\d+\.xlsx/)
    await foto('02-Catalogo')
    await click('Importar')
    await foto('03-Importar')
    const previa = await lote()
    assert(previa.token && previa.errores.length === 0)
    assert.deepEqual(previa.filas.map((x) => x.id).sort(), ['P123', 'P138', 'P160'])
    assert.equal(previa.impacto.utilidad, -2550000)
    assert.equal(previa.impacto.dias, 3)
    assert.deepEqual(await estado(), inicio)
    await foto('04-Previa')
    const cargado = await confirmar()
    assert.equal(cargado.version, inicio.version + 1)
    await p.reload()
    const a1 = await resumen('Lote aplicado y recargado', 8, 41376426, '2026-09-07', '7 sep 2026', 7)
    assert.deepEqual(cargado, a1)
    await foto('05-Lote-8')
    assert(await boton('12').isEnabled())
    await p.setViewportSize({ width: 390, height: 844 })
    const a2 = await escribir(() => boton('12').tap())
    await resumen('Lote tras cambio táctil', 12, 42176426, '2026-09-03', '3 sep 2026', 3)
    assert.deepEqual(a2.estado.cambios, a1.estado.cambios)
    assert.equal(a2.version, a1.version + 1)
    assert.deepEqual(a2.calculo.curva, a1.calculo.curva)
    assert.deepEqual(
      [a2.historial[0].detalle.impacto.utilidad, a2.historial[0].detalle.impacto.dias],
      [800000, -4],
    )
    await ver('+$800.000')
    await foto('06-Movil-12', false)
    await p.locator('.contexto-movil').click()
    const corte = p.locator('dialog .detalle-cierre')
    assert(await corte.isVisible())
    assert.match(await corte.innerText(), /12 personas en Pavimento de terciado estructural del Bloque D/)
    await p.keyboard.press('Escape')
    await p.setViewportSize({ width: 1366, height: 768 })
    await p.reload()
    await resumen('Persistencia de A2', 12, 42176426, '2026-09-03', '3 sep 2026', 3)
    await foto('07-Lote-12')
    await click('Análisis')
    await p.locator('.graph').focus()
    await p.keyboard.press('ArrowLeft')
    await p.keyboard.press('ArrowRight')
    assert.deepEqual(await p.locator('.chart-tooltip b').allTextContents(), [
      '$822.426.437',
      '$800.855.453',
      '$831.693.701',
      '−$30.838.248',
      '−$21.570.984',
    ])
    await p.keyboard.press('Escape')
    assert.equal((await estado()).calculo.utilidad, 42176426)
    await preguntar('¿Cuál es la utilidad prevista?', true)
    await click('Decisión')
    await ver('Contradicha')
    assert.match(await p.locator('.costes-refuerzo').innerText(), /\+\$1\.000\.000/)
    assert.match(await p.locator('.costes-refuerzo').innerText(), /−\$1\.800\.000/)
    await foto('09-Decision')
    await click('Probar 8,5 h/m²')
    await p.waitForSelector('dialog tbody tr')
    await p.keyboard.press('Escape')
    assert.equal((await estado()).version, a2.version)
    await click('Jefatura')
    assert(await boton('Aprobar 12 personas').isDisabled())
    await click('Controller')
    for (let k = 0; k < 4; k++) await responder('si', 'Respaldo simulado ' + k)
    await click('Revisar para decidir')
    await ver('4 de 4')
    await ver('Contradicha')
    await click('Jefatura')
    await click('Aprobar 12 personas')
    await p
      .locator('dialog textarea')
      .fill('Ensayo sintético. El refuerzo recupera cuatro días y quedan tres de atraso.')
    await foto('10-Jefatura', false)
    const aprobado = await operar('Confirmar aprobación')
    assert.equal(aprobado.estado.decision.responsable, 'ADM-01')
    assert.equal(aprobado.estado.decision.meta, 270)
    assert.equal(aprobado.calculo.promesa, 'Contradicha')
    await operar('Avanzar sin acta')
    await ver('Falta el acta')
    await foto('11-Sin-acta')
    await click('Bitácora')
    if (process.env.GRAIL === 'SI') {
      await p.getByText('Verificada', { exact: true }).waitFor({ timeout: 55000 })
      await p.locator('.memoria-obra summary').click()
      assert.match(await p.locator('.memoria-obra').innerText(), /42\.176\.426/)
      await foto('12-Memoria')
    }
    console.log('✓ Cierre, CV y SV, Controller, tensión, cuatro respaldos, aprobación y alerta')
    await reiniciar()
    await click('Promesas')
    const llenar = async (datos) => {
      for (const [k, v] of Object.entries(datos)) await p.locator('input[name=' + k + ']').fill(v)
    }
    await llenar({
      responsable: 'ADM-01',
      necesidad: '2026-04-16',
      meta: '2026-04-28',
      equipo_confirmado: '8',
      rendimiento_previo: '0,1202',
      evidencia: 'EVI-01',
    })
    await p.locator('[name=pedido_confirmado]').selectOption('si')
    await p.locator('[name=bloqueo]').selectOption('no')
    const emision = await operar('Registrar y evaluar')
    const promesa = emision.promesas[0]
    assert.equal(promesa.cantidad, 91)
    if (process.env.INDICE === 'SI') assert.equal(promesa.indice, 38.1)
    await foto('13-Promesa')
    await click('Hoy')
    await p.locator('.detalles51 summary').click()
    await operar('12')
    await click('Promesas')
    await ver('Verificar con acta')
    await p.getByText('Verificar con acta', { exact: true }).click()
    await llenar({ aceptacion: '2026-04-30', acta: 'ACTA-01', verificador: 'CONTROL-01' })
    const cierre = (await operar('Confirmar resultado definitivo')).promesas[0]
    assert.equal(cierre.resultado.plazo, 0)
    assert.equal(cierre.resultado.atraso, 2)
    assert.equal(cierre.equipo_plan, 8)
    assert.equal(cierre.indice, promesa.indice)
    await ver('Fuera de plazo')
    await foto('14-Acta')
    console.log('✓ Promesa congelada y verificación tardía. Índice', promesa.indice ?? 'sin modelo')
    await reiniciar()
    await ejemplo(/Cambio de ruta/)
    await confirmar()
    await click('Decisión')
    await ver('Revisar Espejos y cristales de servicios comunes')
    await ver('Menor costo con 6 personas')
    await click('Controller')
    assert((await estado()).calculo.criticas.includes('P040'))
    await preguntar('Comparar dotaciones de P165')
    const trabado = await responder('no', 'Acceso cerrado en P040')
    assert.equal(trabado.estado.restriccion, 'no')
    await foto('24-Ruta-P040')
    await click('Hoy')
    await p.locator('.detalles51 summary').click()
    assert(await boton('12').isDisabled())
    await click('Gemelos')
    await p.locator('.gm-evidencia').waitFor()
    assert.equal(await p.locator('.gm-form').count(), 0)
    await click('Decisión')
    assert(await boton('12').isDisabled())
    await click('Jefatura')
    assert.equal(await boton('Aprobar 8 personas').count(), 0)
    await click('Rechazar')
    await p.locator('textarea').fill('El frente P040 condiciona la recepción.')
    const rechazo = await operar('Confirmar rechazo')
    assert.equal(rechazo.estado.decision.resultado, 'rechazar')
    assert(!rechazo.estado.decision.responsable)
    await foto('15-Rechazo')
    await reiniciar()
    const err = await lote([path.join(dir, '99_errores.csv')])
    assert(!err.token && err.errores.length === 4)
    assert(await boton('Aplicar al cierre').isDisabled())
    await foto('16-Errores')
    await click('Descartar')
    await ejemplo(/Recuperar plazo/)
    const recuperar = await confirmar()
    assert.equal(recuperar.calculo.utilidad, 45126426)
    await reiniciar()
    await click('Partidas')
    await click('Simular cambio')
    const costoReal = p.getByRole('textbox', { name: 'Costo real (CLP)' })
    const costoPendiente = p.getByRole('textbox', { name: 'Costo pendiente (CLP)' })
    await costoReal.fill('3233000')
    await click(/Probar con/)
    assert.equal(await costoReal.inputValue(), '3233000')
    assert.equal(await costoPendiente.inputValue(), '1755239')
    const editor = p.locator('.editor-partida')
    assert((await editor.innerText()).includes('Nuevo $1.755.239 (+$500.000)'))
    for (const invalido of ['1234567890123', '1.000']) {
      await costoReal.fill(invalido)
      assert.equal(await costoReal.inputValue(), invalido)
      assert(await boton('Ver impacto').isDisabled())
      assert(await editor.getByText('Usa hasta 12 dígitos sin separadores.').isVisible())
    }
    await costoReal.fill('0')
    assert((await editor.innerText()).includes('Nuevo $0'))
    await costoReal.fill('')
    await click('Ver impacto')
    await ver('Vista previa')
    assert.equal((await confirmar()).calculo.utilidad, 43426426)
    await reiniciar()
    await lote()
    await confirmar()
    const repetido = await lote()
    assert(!repetido.token && !repetido.filas.length && (await boton('Aplicar al cierre').isDisabled()))
    console.log('✓ 04, rechazo, 99, 06, P019 y reimportación sin cambios')
    await reiniciar()
    await lote()
    const otra = await p.context().newPage()
    await otra.goto(url+'/demo')
    await otra.locator('.detalles51 summary').click()
    await click('12', otra)
    await ver('Volver a revisar')
    assert(await boton('Aplicar al cierre').isDisabled())
    await click('Nuevo ensayo')
    await click('8', otra)
    await p.locator('dialog [role=alert]').waitFor()
    assert(await boton('Restaurar base').isDisabled())
    await click('Cancelar')
    await otra.close()
    await reiniciar()
    const antigua = await lote()
    // Una escritura de otro cliente sin notificación local fuerza la recuperación del HTTP 409.
    const externa = await p.request.post(url + '/api/accion', {
      data: { version: antigua.version, accion: 'dotacion', personas: 12 },
    })
    assert.equal(externa.status(), 200)
    const [conflicto] = await Promise.all([
      p.waitForResponse((r) => r.url() === url + '/api/aplicar'),
      click('Aplicar al cierre'),
    ])
    assert.equal(conflicto.status(), 409)
    await ver('Volver a revisar')
    await version(antigua.version + 1)
    assert.deepEqual((await estado()).estado.cambios, {})
    await click('Volver a revisar')
    await ver('$42.176.426')
    await click('Descartar')
    await reiniciar()
    await click('Decisión')
    await operar('12')
    await click('Controller')
    await responder('si', 'Acta 18')
    await click('Decisión')
    await click('8')
    await click('Cambiar y reiniciar')
    await ver('0 de 4')
    const vencida = await operar('Simular vencimiento')
    assert.deepEqual(vencida.estado.checks, {})
    await click('Jefatura')
    assert(await boton('Aprobar 8 personas').isDisabled())
    await reiniciar()
    await click('Controller')
    assert.equal((await estado()).calculo.utilidad, 43926426)
    await preguntar('¿Cuál es la utilidad prevista?')
    const equipos = (await estado()).calculo.escenarios
    assert.equal(equipos.at(-1).utilidad - equipos[1].utilidad, 800000)
    await preguntar('Comparar dotaciones de P165')
    await click('Ver gemelo')
    await p.locator('.gm-evidencia').waitFor()
    assert.match(await p.locator('.gm-evidencia').innerText(), /Jefatura de terreno/)
    assert.equal(await p.locator('.gm-form').count(), 0)
    await click('Responder en Controller')
    await foto('17-Capacidad')
    const capacidad = await responder('si', 'Terreno confirma cuatro personas y dos frentes')
    assert.deepEqual(
      [capacidad.estado.personas, capacidad.calculo.utilidad, capacidad.calculo.entrega],
      [12, 44726426, '2026-08-31'],
    )
    assert.deepEqual(Object.keys(capacidad.estado.checks), ['personal'])
    await p
      .locator('.inv-solicitud form:visible')
      .getByText(/4,686 m²/)
      .waitFor()
    await p.locator('.inv-informe').getByText('Escenario por respaldar').waitFor()
    assert.match(await p.locator('.inv-informe').innerText(), /Cierre vigente · 8 personas/)
    await click('Ver informe para jefatura')
    const informe = p.locator('dialog.ic-dialog')
    await informe.getByText(/Cuenta .* UTC · Declarada sin documento/).waitFor()
    assert.match(await informe.innerText(), /Cierre vigente · 8 personas · .43.926.426/)
    await informe.getByRole('button', { name: 'Cerrar', exact: true }).click()
    await click('Hoy')
    await p.locator('.valor51').getByText(/Escenario por respaldar · 12 personas/).waitFor()
    assert.match(await p.locator('.valor51').innerText(), /Cierre vigente · 8 personas · Utilidad .43.926.426/)
    await click('Controller')
    await foto('18-Doce')
    await click('Ver gemelo')
    const select = p.locator('.gm-seleccion select')
    assert.equal(await select.locator('option').count(), 200)
    await select.selectOption('P040')
    await p.locator('.gm-roles').waitFor()
    assert.equal(await p.locator('.gm-form').count(), 0)
    await select.selectOption('P165')
    await p.locator('.gm-form').waitFor()
    for (const rol of ['Dirección', 'Administración', 'Jefatura', 'Bodega']) {
      await p.locator('.gm-roles button').filter({ hasText: rol }).click()
      await p.locator('.gm-evidencia h2').filter({ hasText: rol }).waitFor()
    }
    assert.match(await p.locator('.gm-inventario').innerText(), /8,190 L/)
    assert.equal(await p.locator('.gm-inventario tbody tr').count(), 3)
    assert.match(await p.locator('.gm-faltante').innerText(), /4,686 m²/)
    await foto('19-Bodega')
    async function ficha(respuesta) {
      const form = p.locator('.gm-form')
      await form
        .locator('input[value="' + respuesta + '"]')
        .locator('..')
        .click()
      await form.locator('input[name=referencia]').fill('Evidencia simulada de bodega')
      return operar('Guardar respuesta')
    }
    const pendiente = await ficha('desconocido')
    assert(!pendiente.estado.checks.material)
    const negativo = await ficha('no')
    assert.equal(negativo.investigacion.fase, 'Bloqueada')
    await click('Decisión')
    await click('Jefatura')
    assert(await boton('Aprobar 12 personas').isDisabled())
    await click('Revisión')
    await p.locator('#respaldo-material').click()
    await ficha('si')
    await click('Controller')
    await responder('si', 'Oferta de ejemplo vigente')
    const listo = await responder('si', 'Presupuesto de prueba')
    assert.equal(listo.investigacion.fase, 'Para jefatura')
    assert(!listo.estado.decision)
    assert.deepEqual(await p.locator('.inv-cambio dd').allTextContents(),
      ['$1.920.000', '$920.000', '$1.000.000', '$1.800.000'])
    assert.equal(await p.locator('.inv-informe').getAttribute('data-tono'), 'listo')
    await foto('20-Listo')
    await click('Revisar para decidir')
    await click('Jefatura')
    await click('Aprobar 12 personas')
    await p.locator('dialog textarea').fill('Ensayo de refuerzo con cuatro respaldos.')
    await operar('Confirmar aprobación')
    await click('Registrar acta')
    await p.setViewportSize({ width: 390, height: 844 })
    const acta = await responder(null, 'ACTA-SIMULADA-18', 268)
    assert.equal(acta.investigacion.fase, 'Control registrado')
    assert.match(acta.investigacion.recomendacion, /-2 m²/)
    assert.equal(await p.locator('.inv-brecha dd').textContent(), '−2 m²')
    assert.equal(await p.locator('.inv-informe').getAttribute('data-tono'), 'atencion')
    await foto('21-Acta-Movil')
    await p.setViewportSize({ width: 1366, height: 768 })
    await foto('22-Acta')
    await click('Decisión')
    assert.equal(await boton('Avanzar sin acta').count(), 0)
    await click('Bitácora')
    if (process.env.GRAIL === 'SI') await verificacion()
    async function verificacion() {
      await p.getByText('Verificada', { exact: true }).waitFor({ timeout: 55000 })
    }
    const bitacora = p.locator('.bitacora')
    await bitacora.getByText(/Cuenta .* UTC · Declarada sin documento, Terreno confirma cuatro personas y dos frentes/).waitFor()
    await bitacora.getByText(/Cuenta .* UTC · Acta o folio declarado, Acta 18/).waitFor()
    await foto('23-Bitacora')
    console.log('✓ Capacidad, rol correcto, 200 partidas, pendientes, bloqueo, decisión y acta 268/270')
    await reiniciar()
    await click('Controller')
    await responder()
    await lote()
    const rectificado = await confirmar()
    assert.deepEqual(rectificado.estado.reportes, {})
    assert.deepEqual(rectificado.estado.checks, {})
    await reiniciar()
    assert.deepEqual(errores, [])
    assert(!trafico.includes('/api/chat/eventos'))
    console.log('✓ Conflicto entre pestañas en carga y reinicio, sin peticiones externas ni errores JS')
    if (vistas)
      fs.writeFileSync(path.join(vistas, 'resultados.json'), JSON.stringify(registros, null, 2))
  } catch (e) {
    console.error('Vista al fallar', (await p.locator('body').innerText()).slice(-420))
    throw e
  } finally {
    await b.close()
  }
}
ensayo().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
