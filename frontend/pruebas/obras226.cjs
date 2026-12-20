// Dos obras sintéticas con el mismo código de partida en una base efímera.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18908')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const api = base + '/api/gestion'

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      reducedMotion: 'reduce',
      viewport: { width: 1360, height: 850 },
    })
    p.setDefaultTimeout(8500)
    const errores = []
    p.on('pageerror', e => errores.push(e.message))
    await p.route('**/*', r => {
      const req = r.request()
      const url = req.url()
      if (!url.startsWith(base + '/') || url.includes('/chat/') || url === api + '/decision' ||
          (url === api + '/agentes' && req.postDataJSON().accion !== 'ver')) {
        errores.push('Solicitud inesperada ' + url)
        return r.abort()
      }
      return r.continue()
    })

    const boton = (name, desde = p) => desde.getByRole('button', { name, exact: true })
    const nav = p.getByRole('navigation', { name: 'Secciones', exact: true })
    const destino = name => boton(name, nav)
    const resumen = p.getByRole('region', { name: 'Resumen ejecutivo' })
    const tabla = p.getByRole('table', { name: 'Ofertas y plan vigente de 1', exact: true })
    const referencia = nombre => tabla.getByRole('rowheader', { name: nombre })
    const verificarFila = async (nombre, celdas) => {
      const fila = tabla.getByRole('row').filter({ has: p.getByRole('rowheader', { name: nombre }) })
      const visibles = await fila.getByRole('cell').allInnerTexts()
      assert.deepEqual(visibles.map(s => s.replace(/\s+/g, ' ').trim()), celdas, nombre)
    }
    const estado = async () => (await p.request.get(api)).json()
    const post = async (ruta, data, esperado = 200) => {
      const r = await p.request.post(api + '/' + ruta, { data })
      assert.equal(r.status(), esperado, ruta)
      return r.json()
    }
    const enviar = async (nombre, ruta) => {
      const respuesta = p.waitForResponse(r => r.url() === api + '/' + ruta &&
        (ruta !== 'ofertas' || r.request().postDataJSON().accion !== 'ver'))
      const [r] = await Promise.all([respuesta, boton(nombre).click()])
      const datos = await r.json()
      assert.equal(r.status(), 200, nombre + ' ' + (datos.error || ''))
      return datos
    }
    const completar = async (campos, desde = p) => {
      for (const [k, valor] of Object.entries(campos))
        await desde.locator('input[name="' + k + '"]').fill(String(valor))
    }
    const foto = async (nombre, width) => {
      await p.setViewportSize({ width, height: width < 500 ? 844 : 850 })
      await p.evaluate(async () => {
        await document.fonts.ready
        await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))
      })
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), nombre + width)
      if (nombre === 'ofertas') {
        const recortes = await tabla.locator('tbody :is(th, td, small)').evaluateAll(celdas =>
          celdas.filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.innerText))
        assert.deepEqual(recortes, [], 'Celdas recortadas a ' + width + ' px')
        // En el móvil la barra de navegación permanece fija durante el desplazamiento.
        if (width < 768) await tabla.evaluate(t => t.scrollIntoView({ block: 'start' }))
      }
      await p.screenshot({
        path: path.join(process.env.GUIA, '226-' + nombre + '-' + width + '.png'),
        animations: 'disabled',
        fullPage: width >= 768,
      })
    }
    const abrir = async nombre => {
      const fila = p.getByRole('article', { name: nombre, exact: true })
      await boton('Abrir obra', fila).and(p.locator(':enabled')).press('Enter')
      await resumen.getByRole('heading', { name: nombre, exact: true }).waitFor()
      assert.match(await resumen.innerText(), /Datos sintéticos/)
      assert.equal(await destino('Decisión').count(), 0)
    }
    const abrirChat = async codigo => {
      await destino('Odin Agent').click()
      await p.locator('.ao[aria-busy=false]').waitFor()
      assert.equal(await p.getByRole('combobox', { name: 'Partida', exact: true }).inputValue(), codigo)
      assert.equal(await p.getByRole('textbox', { name: 'Pregunta a Odin Agent' }).inputValue(), '')
    }
    const ofertar = async (nombre, pendiente, dias) => {
      await completar({ nombre, pendiente, dias })
      const datos = await enviar('Guardar oferta', 'ofertas')
      assert.equal(datos.partida, '1')
      await referencia(nombre).waitFor()
      return datos.ofertas.find(o => o.nombre === nombre)
    }
    const comprobarPlan = async (original, codigos) => {
      const actual = (await estado()).obras.find(o => o.id === original.id)
      assert.deepEqual(actual, { ...original, partidas_con_ofertas: codigos })
    }

    assert((await estado()).inicial)
    await post('registro', { nombre: 'Dirección simulada', usuario: 'qa.obras', clave: randomUUID() })
    await p.goto(base)
    await boton('Nueva obra').click()
    await p.locator('[name=sintetico]').check()
    await completar({
      nombre: 'Biblioteca municipal', inicio: '2030-04-01', termino: '2030-04-10',
      contrato: 10_000_000, generales: 500_000,
    })
    for (const fila of [
      { codigo: '1', actividad: 'Fundaciones', dias: 4, cantidad: 5, precio: 700_000,
        avance: 1, real: 700_000, pendiente: 2_800_000 },
      { codigo: 'ELE', actividad: 'Instalaciones eléctricas', dias: 6, precio: 4_000_000,
        pre: '1', pendiente: 4_000_000 },
    ]) {
      await boton('Agregar partida').click()
      await completar(fila, p.locator('.ct-partida').last())
    }
    await enviar('Guardar obra', 'obra')
    const [manual] = (await estado()).obras
    assert.deepEqual([manual.utilidad, manual.entrega], [2_000_000, '2030-04-10'])
    await abrir(manual.nombre)
    assert.equal(await destino('Archivo').count(), 0)
    await foto('resumen', 1360)
    await abrirChat('1')
    await destino('Gemelos').click()
    await p.getByRole('group', { name: 'Secciones del Controller' })
      .getByRole('button', { name: 'Gemelos', pressed: true }).waitFor()
    await destino('Bitácora').click()
    await p.getByText('Revisión 1', { exact: true }).first().waitFor()
    await destino('Análisis').click()
    await p.getByRole('heading', { name: 'Costo directo por partida' }).waitFor()
    assert.match(await p.getByRole('main').innerText(), /\$8\.000\.000/)
    await foto('analisis', 1360)
    await destino('Partidas').click()
    await boton('Registrar oferta 1').click()
    const rapida = await ofertar('Turno extendido', 3_050_000, 2)
    assert.deepEqual(rapida.cambio, { dias: -2, costo: 250_000, utilidad: -250_000 })
    assert.deepEqual([rapida.entrega, rapida.utilidad], ['2030-04-08', 1_750_000])
    await destino('Decisión').waitFor()
    const economica = await ofertar('Abastecimiento local', 2_600_000, 5)
    assert.deepEqual(economica.cambio, { dias: 1, costo: -200_000, utilidad: 200_000 })
    assert.deepEqual([economica.entrega, economica.utilidad], ['2030-04-11', 2_200_000])
    assert.deepEqual(await tabla.getByRole('columnheader').allTextContents(),
      ['Referencia', 'Pendiente', 'Fin de partida', 'Entrega de obra', 'Utilidad'])
    await verificarFila('Plan vigente', [
      '$2.800.000', '4 abr 2030 4 días', '10 abr 2030 En fecha', '$2.000.000',
    ])
    await verificarFila(rapida.nombre, [
      '$3.050.000', '2 abr 2030 2 días', '8 abr 2030 2 días antes · En fecha', '$1.750.000 −$250.000',
    ])
    await verificarFila(economica.nombre, [
      '$2.600.000', '5 abr 2030 5 días', '11 abr 2030 1 día después · 1 día de atraso', '$2.200.000 +$200.000',
    ])
    await comprobarPlan(manual, ['1'])
    for (const width of [1360, 768, 320, 390]) await foto('ofertas', width)
    await boton('Volver a partidas').click()
    await boton('Comparar ofertas 1').waitFor()
    await foto('partidas', 390)
    await destino('Más').click()
    await p.getByRole('dialog', { name: 'Más opciones' }).waitFor()
    await p.keyboard.press('Escape')
    await destino('Más').and(p.locator(':focus')).waitFor()
    await destino('Más').click()
    await boton('Bitácora', p.getByRole('dialog', { name: 'Más opciones' })).click()
    await p.getByRole('main').and(p.locator(':focus')).waitFor()
    await p.getByText('Revisión 1', { exact: true }).first().waitFor()
    await destino('Hoy').click()
    await resumen.waitFor()
    await destino('Partidas').click()
    await boton('Comparar ofertas 1').click()
    p.once('dialog', d => d.dismiss())
    await boton('Retirar Abastecimiento local').click()
    await referencia(economica.nombre).waitFor()
    p.once('dialog', d => d.accept())
    const retiro = await enviar('Retirar Abastecimiento local', 'ofertas')
    assert.deepEqual(retiro.ofertas.map(o => o.id), [rapida.id])
    await referencia(economica.nombre).waitFor({ state: 'hidden' })
    await comprobarPlan(manual, ['1'])
    console.log('✓ Obra manual, navegación móvil, dos ofertas con impactos opuestos y retiro sin modificar el plan')

    await p.setViewportSize({ width: 1360, height: 850 })
    await boton('Mis obras').click()
    await boton('Importar CChC').click()
    for (const [campo, name] of [
      ['presupuesto', 'Descargar plantilla de presupuesto'],
      ['programa', 'Descargar ejemplo de carta Gantt'],
    ]) {
      const [descarga] = await Promise.all([p.waitForEvent('download'), p.getByRole('link', { name }).click()])
      await p.locator('[name=' + campo + ']').setInputFiles(await descarga.path())
    }
    await enviar('Ver vista previa', 'cchc')
    assert.equal((await estado()).obras.length, 1)
    const { id } = await enviar('Confirmar importación', 'cchc')
    const importada = (await estado()).obras.find(o => o.id === id)
    assert.equal(importada.nombre, 'Centro vecinal')
    assert.equal(importada.cchc.tareas.length, 2)
    await abrir(importada.nombre)
    await abrirChat('1')
    await destino('Archivo').click()
    await p.getByText('Costo directo', { exact: true }).waitFor()
    await destino('Partidas').click()
    await boton('Registrar oferta 1').click()
    const primera = importada.partidas.find(f => f.codigo === '1')
    const otra = await ofertar('Cuadrilla de ensayo', primera.pendiente - 100_000, primera.dias + 1)
    assert.deepEqual(otra.cambio, { dias: 1, costo: -100_000, utilidad: 100_000 })
    assert.doesNotMatch(await tabla.innerText(), /Turno extendido/)
    await comprobarPlan(importada, ['1'])
    await comprobarPlan(manual, ['1'])
    await foto('cchc', 1360)
    console.log('✓ Plantillas CChC reimportadas, montos y dependencias preservados, ofertas aisladas por obra')

    const lector = { usuario: 'qa.lector', clave: randomUUID() }
    await post('usuario', { ...lector, nombre: 'Inspección', rol: 'lector', activa: true, obras: [manual.id] })
    await post('salir', {})
    await post('entrar', lector)
    const { yo, obras } = await estado()
    assert.equal(yo.usuario, lector.usuario)
    assert.deepEqual(obras.map(o => o.id), [manual.id])
    await p.goto(base)
    const fila = p.getByRole('article', { name: manual.nombre, exact: true })
    await boton('Abrir obra', fila).and(p.locator(':enabled')).click()
    await destino('Decisión').click()
    await referencia(rapida.nombre).waitFor()
    assert.doesNotMatch(await tabla.innerText(), /Cuadrilla de ensayo|Abastecimiento local/)
    assert.equal(await boton('Guardar oferta').count(), 0)
    assert.equal(await boton('Retirar Turno extendido').count(), 0)
    await foto('lector', 1360)
    await boton('Volver a partidas').click()
    await boton('Comparar ofertas 1').waitFor()
    assert.equal(await boton('Registrar oferta ELE').count(), 0)
    const solicitud = { cuenta: yo.id, id: manual.id, revision: manual.revision, partida: '1' }
    await post('ofertas', { ...solicitud, accion: 'registrar',
      nombre: 'Prueba de permisos', dias: 3, pendiente: 2_500_000 }, 403)
    await post('ofertas', { ...solicitud, accion: 'retirar', oferta: rapida.id }, 403)
    await post('ofertas', { ...solicitud, accion: 'ver', id: importada.id, revision: importada.revision }, 403)
    assert.deepEqual(errores, [])
    console.log('✓ Lector sin permisos de edición ni acceso a cotizaciones de otra obra')
  } finally {
    await browser.close()
  }
}

probar().catch(e => {
  console.error(e)
  process.exitCode = 1
})
