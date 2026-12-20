// Obras sintéticas en una base efímera. Solo se simula la lista de alertas del ciclo en segundo plano.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
const path = require('node:path')
const { chromium } = require('playwright')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18905')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const gestion = base + '/api/gestion'

const obra = {
  nombre: 'Centro deportivo', inicio: '2027-02-01', termino: '2027-02-12',
  contrato: 20_000_000, generales: 2_000_000,
  partidas: [
    { codigo: 'P01', actividad: 'Fundaciones', unidad: 'un', cantidad: 8, precio: 1_000_000,
      avance: 2, real: 2_200_000, pendiente: 6_000_000, dias: 10, pre: [] },
    { codigo: 'P02', actividad: 'Estructuras', unidad: 'un', cantidad: 5, precio: 1_000_000,
      avance: 0, real: 0, pendiente: 5_300_000, dias: 7, pre: ['P01'] },
  ],
}

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      reducedMotion: 'reduce',
    })
    p.setDefaultTimeout(7500)
    const errores = []
    p.on('pageerror', e => errores.push(e.message))
    await p.route('**/*', r => {
      const req = r.request()
      if (!req.url().startsWith(base + '/') || req.url().includes('/chat/') ||
          (req.url() === gestion + '/agentes' && req.postDataJSON().accion !== 'ver')) {
        errores.push('Solicitud inesperada ' + req.url())
        return r.abort()
      }
      return r.continue()
    })
    async function post(ruta, data) {
      const r = await p.request.post(gestion + '/' + ruta, { data })
      assert.equal(r.status(), 200, ruta)
      return r.json()
    }
    assert((await (await p.request.get(gestion)).json()).inicial)
    await post('registro', { usuario: 'qa.obras', nombre: 'Obras simuladas', clave: randomUUID() })
    const crear = (cambios = {}) =>
      post('obra', { accion: 'guardar', sintetico: true, obra: { ...obra, ...cambios } })
    const { id } = await crear()
    await crear({ nombre: 'Gimnasio', termino: '2027-02-17', contrato: 12_500_000 })
    await crear({
      nombre: 'Cancha',
      partidas: [
        { ...obra.partidas[0], avance: 8, dias: 17, real: 8_000_000, pendiente: 0 },
        { ...obra.partidas[1], pre: [] },
      ],
    })
    await crear({ nombre: 'Piscina', partidas: [] })
    await p.route(gestion, async r => {
      const respuesta = await r.fetch()
      const datos = await respuesta.json()
      const centro = datos.obras?.find(o => o.id === id)
      if (centro) centro.abiertos = ['P02']
      await r.fulfill({ response: respuesta, json: datos })
    })

    const boton = (name, raiz = p) => raiz.getByRole('button', { name, exact: true })
    const resumen = p.getByRole('region', { name: 'Resumen ejecutivo' })
    async function abrir(nombre) {
      const fila = p.getByRole('article', { name: nombre, exact: true })
      await boton('Abrir obra', fila).and(p.locator(':enabled')).press('Enter')
      await resumen.waitFor()
      await p.getByRole('heading', { name: nombre, exact: true, level: 1 }).waitFor()
      assert.match(await p.getByRole('main').innerText(), /Datos sintéticos/)
    }
    async function foto(nombre, width) {
      await p.setViewportSize({ width, height: 850 })
      await p.evaluate(() => document.fonts.ready)
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), nombre + width)
      await p.screenshot({ path: path.join(process.env.GUIA, nombre + '-' + width + '.png'), fullPage: true })
    }
    const partida = p.getByRole('combobox', { name: 'Partida', exact: true })
    async function verificarPartida(accion, codigo) {
      const [r] = await Promise.all([p.waitForResponse(gestion + '/agentes'), accion()])
      assert.equal(r.status(), 200)
      assert.equal((await r.json()).partida, codigo)
      await p.locator('.ao[aria-busy="false"]').waitFor()
      assert.equal(await partida.inputValue(), codigo)
    }
    async function consultar(accion, codigo) {
      await verificarPartida(() => boton(accion).click(), codigo)
      await boton('← Resumen ejecutivo').click()
      await resumen.waitFor()
    }

    await p.goto(base)
    await abrir(obra.nombre)
    const texto = await resumen.innerText()
    for (const valor of [/\$4\.500\.000/, /22,5\s*%/, /90\s*%/, /17 feb 2027/, /5 días de atraso/,
      /\$15\.000\.000/, /15,38\s*%/, /Estructuras · \$300\.000/])
      assert.match(texto, valor)
    const criticas = resumen.getByRole('region', { name: 'Partidas críticas abiertas' })
    assert.deepEqual(await criticas.locator('li > span:first-child').allTextContents(), ['Fundaciones', 'Estructuras'])
    for (const ancho of [320, 390, 768, 1360]) await foto('resumen-obra', ancho)
    await consultar('Consultar Estructuras', 'P02')
    await p.unroute(gestion)
    // Una revisión concurrente no debe devolver al usuario a la selección inicial.
    await verificarPartida(() => boton('Revisar Fundaciones').click(), 'P01')
    await verificarPartida(() => partida.selectOption('P02'), 'P02')
    await post('obra', { id, revision: 1, accion: 'guardar', obra: { ...obra, contrato: 16_000_000 } })
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await verificarPartida(() => boton('Recargar obra').click(), 'P02')
    await boton('← Resumen ejecutivo').click()
    await resumen.getByText(/Revisión 2/).waitFor()
    assert.match(await resumen.innerText(), /Margen\s*3,12\s*%/)
    await consultar('Consultar a Odin Agent', 'P01')
    await boton('Abrir programación').press('Enter')
    await p.getByRole('heading', { name: 'Partidas y programación' }).and(p.locator(':focus')).waitFor()
    await boton('Volver a mis obras').click()
    await abrir(obra.nombre)
    await boton('Ver evolución').click()
    await p.getByRole('heading', { name: 'Aún no hay cortes' }).waitFor()
    assert.equal(await p.getByLabel('Cambiar obra').inputValue(), String(id))
    await boton('Mis obras').click()

    await abrir('Gimnasio')
    const deficit = await resumen.innerText()
    assert.match(deficit, /En fecha/)
    assert.match(deficit, /−\$3\.000\.000/)
    assert.match(deficit, /[−-]24\s*%/)
    await foto('resumen-deficit', 768)
    await consultar('Revisar Estructuras', 'P02')
    await boton('Volver a mis obras').click()
    await abrir('Cancha')
    const prioridad = resumen.getByRole('region', { name: 'Prioridad de la obra' })
    assert.match(await prioridad.innerText(), /terminada/)
    assert.doesNotMatch(await prioridad.innerText(), /Quedan 0/)
    assert.equal(await criticas.getByRole('listitem').count(), 0)
    await consultar('Revisar Fundaciones', 'P01')
    await boton('Volver a mis obras').click()
    await abrir('Piscina')
    assert.doesNotMatch(await resumen.innerText(), /\$0\b|\b0\s*%/)
    await foto('resumen-vacio', 390)
    await boton('Agregar partidas').click()
    await boton('Agregar partida').waitFor()

    const lector = { usuario: 'qa.lector', clave: randomUUID() }
    await post('usuario', { ...lector, nombre: 'Inspector', rol: 'lector', activa: true, obras: [id] })
    await post('salir', {})
    await post('entrar', lector)
    await p.goto(base)
    await abrir(obra.nombre)
    assert.equal(await boton('Editar ficha').count(), 0)
    await foto('resumen-lector', 1360)
    await boton('Ver ficha').click()
    assert(await p.getByLabel('Nombre de obra').isDisabled())
    assert.equal(await boton('Guardar obra').count(), 0)
    assert.deepEqual(errores, [])
    console.log('✓ Resumen de obras · cifras, atraso, sobrecosto, alertas, partida, evolución, vacío y lector')
  } finally {
    await browser.close()
  }
}

probar().catch(e => {
  console.error(e)
  process.exitCode = 1
})
