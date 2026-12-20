// A4 en React con el motor local, un ensayo semanal y una cartera temporal.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium, request } = require('playwright')
const { acceso } = require('./sesion.cjs')

const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18899')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const api = base + '/api/gestion/'

async function prueba() {
  const navegador = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const contexto = await navegador.newContext({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1440, height: 900 },
      reducedMotion: 'reduce',
    })
    await acceso(contexto, base)
    const p = await contexto.newPage()
    p.setDefaultTimeout(10000)
    const errores = []
    p.on('pageerror', (e) => errores.push(e.message))
    await p.route('**/*', (ruta) => {
      const req = ruta.request()
      const datos = req.method() === 'POST' ? req.postDataJSON() : {}
      if (
        !req.url().startsWith(base + '/') ||
        req.url().includes('/api/chat/') ||
        datos.flash ||
        datos.accion === 'flash' ||
        (req.url() === api + 'ejecutivo' && 'pregunta' in datos)
      ) {
        errores.push('Solicitud ajena a la comparación local de solo lectura')
        return ruta.abort()
      }
      return ruta.continue()
    })
    const boton = (name) => p.getByRole('button', { name, exact: true })
    const dialogo = p.getByRole('dialog')
    const entrada = p.getByRole('region', { name: 'Intervención del Controller' })
    const efecto = dialogo.getByRole('region', { name: 'Efecto en la obra' })
    const recorte = dialogo.getByLabel('Días a recortar')
    const saldo = dialogo.getByLabel('Nuevo costo pendiente total')
    async function enviar(nombre, ruta, codigo = 200) {
      const [r] = await Promise.all([
        p.waitForResponse(api + ruta, { timeout: 30000 }),
        boton(nombre).click(),
      ])
      assert.equal(r.status(), codigo, nombre)
      return r.json()
    }
    async function informe() {
      const r = await contexto.request.post(api + 'ejecutivo', { data: {} })
      assert.equal(r.status(), 200)
      const datos = await r.json()
      assert.deepEqual(datos.historial, [])
      assert.deepEqual(datos.llamadas, [])
      assert.equal(datos.obras.length, 1)
      return datos.obras[0]
    }
    async function encuadre(width, nombre) {
      await p.setViewportSize({ width, height: width === 390 ? 844 : 900 })
      await p.evaluate(() => document.fonts.ready)
      await p.evaluate(
        () => new Promise((fin) => requestAnimationFrame(() => requestAnimationFrame(fin)))
      )
      assert(
        await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        'Página a ' + width
      )
      if (await dialogo.isVisible()) {
        assert(
          await dialogo.evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
          'Diálogo a ' + width
        )
        const controles = await dialogo
          .locator('.iv-reducir > *')
          .evaluateAll((els) => els.map((el) => el.getBoundingClientRect().top))
        assert.equal(controles.length, 3)
        assert(Math.max(...controles) - Math.min(...controles) <= 2, 'Selector de días a ' + width)
        if (width === 390 && nombre === 'movil') await boton('Editar supuestos').waitFor()
      }
      if (nombre)
        await p.screenshot({
          path: path.join(process.env.VISTAS, 'iv53-' + nombre + '.png'),
          animations: 'disabled',
        })
    }

    await p.goto(base + '/?vista=evolucion')
    await boton('Nuevo ensayo').click()
    await dialogo.getByRole('radio', { name: /Cambio de ruta crítica/ }).check()
    const { id } = await enviar('Crear ensayo', 'semanal')
    for (const n of [1, 2]) {
      await dialogo.waitFor({ state: 'hidden' })
      await boton('Cargar semana ' + n).click()
      await boton('Usar ejemplo de esta semana').click()
      await dialogo.getByText('ruta-0' + n + '.example.csv').waitFor()
      assert.equal((await enviar('Confirmar corte', 'semanal')).id, id)
    }
    await dialogo.waitFor({ state: 'hidden' })
    await entrada.getByRole('heading', { name: /Instalación eléctrica/ }).waitFor()
    await entrada.getByText(/−\$500\.000 de utilidad/).waitFor()
    await encuadre(1440, 'obra')
    const antes = await informe()
    assert.equal(antes.id, id)
    assert.equal(antes.revision, 3)
    assert.equal(antes.principal.partida, 'ELE')
    assert.equal(antes.impacto.dias, 1)
    assert.equal(antes.impacto.utilidad, -500000)
    assert.equal(antes.utilidad, 6050000)
    await boton('Comparar alternativas').click()
    assert(await boton('Simular impacto').isDisabled())
    await recorte.fill('7')
    await saldo.fill('')
    assert.equal(await saldo.inputValue(), '')
    assert(await boton('Simular impacto').isDisabled())
    await saldo.pressSequentially('8.019.000')
    assert.equal(await saldo.inputValue(), '8.019.000')
    assert(await boton('Simular impacto').isEnabled())
    const r = await enviar('Simular impacto', 'simular')
    assert.equal(r.partida, 'ELE')
    assert.equal(r.fuente, antes.principal.fuente)
    assert.equal(r.dias, -5)
    assert.equal(r.utilidad, -300000)
    assert.equal(r.entrega, '2030-02-07')
    assert.deepEqual(r.nuevas, ['EST'])
    for (const texto of ['−$300.000', '5 días antes', '$5.750.000', '7 feb 2030'])
      await efecto.getByText(texto, { exact: true }).waitFor()
    await efecto.getByText(/Estructura.* queda sin holgura/).waitFor()
    await encuadre(1440, 'resultado')
    await encuadre(1024)
    await encuadre(768)
    await encuadre(390, 'movil')
    await boton('Editar supuestos').click()
    await encuadre(390, 'formulario')
    assert.equal(await recorte.inputValue(), '7')
    await enviar('Simular impacto', 'simular')
    await efecto.getByText('−$300.000', { exact: true }).waitFor()
    await boton('Editar supuestos').click()
    const despues = await informe()
    for (const campo of ['revision', 'entrega', 'utilidad', 'impacto'])
      assert.deepEqual(despues[campo], antes[campo], 'Simular no debe cambiar ' + campo)
    await boton('Restar un día').click()
    assert.equal(await recorte.inputValue(), '6')
    assert.equal(await efecto.getByText('−$300.000', { exact: true }).count(), 0)
    await dialogo.locator('summary').filter({ hasText: 'Evidencia' }).click()
    await dialogo.getByText(/Verificación/).waitFor()
    await boton('Investigar Instalación eléctrica').click()
    const partida = p.getByRole('combobox', { name: 'Partida', exact: true })
    await partida.waitFor()
    assert.equal(await partida.inputValue(), 'ELE')
    await boton('← Evolución').click()
    await boton('Comparar alternativas').click()
    await recorte.fill('7')
    await saldo.fill('8019000')

    // El segundo cliente registra otro corte real mientras el primero mantiene el borrador.
    const otro = await request.newContext({ storageState: await contexto.storageState() })
    try {
      const archivo = path.join(__dirname, '../../pruebas/cortes-semanales/ruta-03.example.csv')
      const externo = await otro.post(api + 'semanal', {
        data: {
          accion: 'cargar',
          id,
          revision: 3,
          semana: 3,
          csv: fs.readFileSync(archivo, 'utf8'),
        },
      })
      assert.equal(externo.status(), 200)
    } finally {
      await otro.dispose()
    }
    await enviar('Simular impacto', 'simular', 409)
    await boton('Actualizar plan').click()
    await boton('Cargar semana 4').waitFor()
    await p.locator('section.iv[data-revision="4"]').waitFor()
    assert.equal((await informe()).revision, 4)
    const obra = {
      nombre: 'Prueba de edición sin corte',
      inicio: '2030-01-01',
      termino: '2030-01-31',
      contrato: 1600,
      generales: 200,
      partidas: [
        {
          codigo: 'E01',
          actividad: 'Estructura',
          cantidad: 20,
          unidad: 'm²',
          avance: 2,
          precio: 50,
          real: 100,
          pendiente: 900,
          dias: 6,
          pre: [],
        },
      ],
    }
    const propia = await contexto.request.post(api + 'obra', {
      data: { accion: 'guardar', obra, corte: '2030-01-05' },
    })
    assert.equal(propia.status(), 200)
    const oid = (await propia.json()).id
    const edicion = await contexto.request.post(api + 'obra', {
      data: { accion: 'guardar', obra: { ...obra, contrato: 1800 }, id: oid, revision: 1 },
    })
    assert.equal(edicion.status(), 200)
    await p.goto(base + '/?vista=evolucion&obra=' + oid)
    await entrada.getByText(/Hay cambios posteriores al corte/).waitFor()
    await p.locator('section.iv[data-revision="2"]').waitFor()
    assert.equal(await boton('Comparar alternativas').count(), 0)
    assert.deepEqual(errores, [])
    console.log(
      'A4 · ELE, 5 días antes, −$300.000 y EST sin holgura. Plan intacto, evidencia, Controller, conflicto 409 y cuatro anchos.'
    )
  } finally {
    await navegador.close()
  }
}

prueba().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
