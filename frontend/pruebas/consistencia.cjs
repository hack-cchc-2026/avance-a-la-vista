// Base efímera y modo local. La muestra de resultados simula dos informes, sin invocar modelos.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
const { chromium } = require('playwright')
const url = process.env.PANEL_TEST
assert.equal(url, 'http://127.0.0.1:18904')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const gestion = url + '/api/gestion'
const informes = gestion + '/consistencia'

function muestra(simulado) {
  const fila = {
    intentos: 5, exitos: 4, tasa: 80, pass5: 0, ms: 1500, tokens: 6200,
    usd_por_exito: 0.0034, fallos_agente: 0, fallos_proveedor: 1,
    fases: {
      recuperacion: null, planificacion: 100, ejecucion: 80,
      respaldo: 80, abstencion: null, respuesta: 80,
    },
  }
  const tarea = { ...fila, nombre: 'Cambio de cuadrilla en el mismo hilo' }
  if (simulado) {
    Object.assign(tarea, {
      intentos: 1, exitos: 1, tasa: 100, pass5: null, fallos_proveedor: 0, usd_por_exito: null,
      tokens: null, fases: { ...fila.fases, ejecucion: 100, respaldo: 100, respuesta: 100 },
    })
  }
  const extra = {
    ...tarea, nombre: 'Disponibilidad de placa', exitos: 0, tasa: 0,
    pass5: simulado ? null : 0, fallos_agente: tarea.intentos, fallos_proveedor: 0,
    usd_por_exito: null, fases: { ...tarea.fases, ejecucion: 0, respaldo: 0, respuesta: 0 },
  }
  return {
    modelo: simulado ? 'qa-local' : 'qa-remoto',
    estrategia: simulado ? 'normal' : 'compacta',
    modo: simulado ? 'simulado' : 'real',
    version: 'p165-v1', fecha: '2026-01-01T18:00:00Z',
    total: {
      ...tarea, nombre: 'Todas las tareas', intentos: tarea.intentos * 2, tasa: tarea.tasa / 2,
      fallos_agente: extra.fallos_agente, tokens: simulado ? null : 12400,
      usd_por_exito: simulado ? null : 0.0068,
    },
    categorias: [{ ...tarea, nombre: 'Simulación' }, { ...extra, nombre: 'Inventario' }],
    tareas: [tarea, extra],
  }
}

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({ colorScheme: process.env.PANEL_TEMA, locale: 'es-CL', viewport: { width: 1350, height: 880 } })
    const errores = []
    p.setDefaultTimeout(6000)
    p.on('pageerror', e => errores.push(e.message))
    p.on('dialog', async d => { errores.push('Diálogo inesperado'); await d.dismiss() })
    await p.route('**/*', r => {
      const req = r.request()
      if (!req.url().startsWith(url + '/') || (req.url() === gestion + '/ia' && req.postDataJSON().accion !== 'ver')) {
        errores.push('Solicitud no autorizada')
        return r.abort()
      }
      return r.continue()
    })
    const post = async (ruta, data) => {
      const r = await p.request.post(gestion + '/' + ruta, { data })
      assert.equal(r.status(), 200)
    }
    assert.equal((await p.request.get(informes)).status(), 401)
    await post('registro', { usuario: 'qa.admin', nombre: 'Prueba de calidad', clave: randomUUID() })
    await p.goto(url + '/?vista=configuracion')
    await p.getByText('Aún no hay informes de consistencia').waitFor()
    const actualizar = p.getByRole('button', { name: 'Actualizar informes' })
    const comparacion = p.getByRole('region', { name: 'Consistencia del Controller' })
    let error = false
    await p.route(informes, r => {
      assert.equal(r.request().method(), 'GET')
      if (error) return r.fulfill({ status: 503, json: { error: 'ORIGEN-PRIVADO' } })
      return r.fulfill({ json: { informes: [muestra(false), muestra(true)] } })
    })
    await actualizar.click()
    const remoto = comparacion.locator('tbody tr').filter({ hasText: 'qa-remoto' })
    const local = comparacion.locator('tbody tr').filter({ hasText: 'qa-local' })
    await remoto.getByText('4 de 10').waitFor()
    await comparacion.getByText(/Los informes difieren/).waitFor()
    await comparacion.getByText(/Solo las filas de proveedor real/).waitFor()
    assert.match(await remoto.innerText(), /Proveedor real/)
    assert.match(await remoto.innerText(), /1 del proveedor/)
    assert.match(await remoto.innerText(), /0,0068/)
    assert.match(await local.innerText(), /Simulación/)
    assert.match(await local.innerText(), /—/)
    const filtro = comparacion.getByRole('combobox')
    await filtro.selectOption({ label: 'Inventario' })
    await remoto.getByText('0 de 5').waitFor()
    await filtro.selectOption({ label: 'Cambio de cuadrilla en el mismo hilo' })
    await remoto.getByText('4 de 5').waitFor()
    assert.match(await remoto.innerText(), /0,0034/)
    await comparacion.getByRole('button', { name: 'Por fase' }).click()
    await comparacion.getByRole('table', { name: 'Éxito por fase' }).waitFor()
    assert.equal(await remoto.locator('td').count(), 6)
    assert.match(await remoto.innerText(), /80 %/)
    for (const width of [1280, 1024, 390, 320]) {
      await p.setViewportSize({ width, height: 820 })
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'Desborde en ' + width)
    }
    await comparacion.getByRole('button', { name: 'Resumen' }).click()
    await local.getByText('1 de 1').waitFor()
    error = true
    await actualizar.click()
    await comparacion.getByRole('alert').waitFor()
    assert.doesNotMatch(await comparacion.innerText(), /ORIGEN-PRIVADO|qa-remoto/)
    await p.getByRole('button', { name: 'Mis obras', exact: true }).click()
    await p.unroute(informes)
    const u = { usuario: 'qa.lector', nombre: 'Lectura', clave: randomUUID(), rol: 'lector', activa: true, obras: [] }
    await post('usuario', u)
    await post('entrar', u)
    assert.equal((await p.request.get(informes)).status(), 403)
    await p.goto(url + '/?vista=configuracion')
    await p.getByRole('button', { name: 'Mis obras', exact: true }).waitFor()
    assert.equal(await comparacion.count(), 0)
    assert.deepEqual(errores, [])
    console.log('✓ Informes administrativos, tareas, fases, ausencia de datos, móviles y sesión de lectura')
  } finally {
    await browser.close()
  }
}

probar().catch(e => { console.error(e); process.exitCode = 1 })
