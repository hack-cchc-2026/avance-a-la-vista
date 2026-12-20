// Requiere el servidor de pruebas local, sin proveedores, y una base de datos nueva.
const assert = require('node:assert/strict')
const { setTimeout: esperar } = require('node:timers/promises')
const path = require('node:path')
const { chromium } = require('playwright')
const { acceso } = require('./sesion.cjs')

const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18896')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const conGrail = process.env.GRAIL === 'SI'
const api = base + '/api/gestion'
const fechas = ['2026-01-13', '2026-01-20', '2026-01-27', '2026-02-03']
// Importes y atraso de control publicados en pruebas/cortes-semanales/README.md.
const casos = [
  {
    id: 'ruta',
    nombre: 'Cambio de ruta crítica',
    alerta: 'Cambio de ruta crítica',
    partida: 'ELE',
    tipo: 'ruta',
    semana: 2,
    utilidad: [6550000, 6050000, 5300000, 4900000],
    atraso: [4, 5, 10, 10],
  },
  {
    id: 'margen',
    nombre: 'Pérdida de margen',
    alerta: 'Pérdida de margen',
    partida: 'EST',
    tipo: 'margen',
    semana: 4,
    utilidad: [6550000, 4500000, 1500000, -1200000],
    atraso: [4, 0, 0, 0],
  },
  {
    id: 'recuperacion',
    nombre: 'Recuperación de plazo',
    alerta: 'Plazo recuperado',
    partida: 'EST',
    tipo: 'plazo',
    semana: 3,
    utilidad: [6550000, 6200000, 6100000, 6200000],
    atraso: [4, 2, 0, 0],
  },
]

async function prueba() {
  const navegador = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const contexto = await navegador.newContext({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1440, height: 900 },
      hasTouch: true,
      reducedMotion: 'reduce',
    })
    await acceso(contexto, base)
    const p = await contexto.newPage()
    p.setDefaultTimeout(8500)
    const errores = []
    p.on('pageerror', (e) => errores.push(e.message))
    await p.route('**/*', (ruta) => {
      const req = ruta.request()
      if (
        !req.url().startsWith(base + '/') ||
        req.url().includes('/api/chat/eventos') ||
        (req.url() === api + '/investigar' && req.postDataJSON().accion === 'flash')
      ) {
        errores.push('Solicitud externa o consulta al servicio externo')
        return ruta.abort()
      }
      return ruta.continue()
    })
    const boton = (name) => p.getByRole('button', { name, exact: true })
    const dialogo = p.getByRole('dialog')
    const grafico = p.getByRole('slider', { name: 'Corte en el gráfico' })
    const archivo = (caso, n) =>
      path.join(__dirname, '../../pruebas/cortes-semanales', caso + '-0' + n + '.example.csv')
    const plantilla = p.getByLabel('Seleccionar CSV', { exact: true })
    const estado = async () => (await contexto.request.get(base + '/api/estado')).json()
    async function consultar(id, revision) {
      const r = await contexto.request.post(api + '/evolucion', { data: { id, revision } })
      assert.equal(r.status(), 200)
      return (await r.json()).cortes
    }
    async function solicitar(ruta, accion, nombre, codigo = 200) {
      const [r] = await Promise.all([
        p.waitForResponse(
          (respuesta) =>
            respuesta.url() === api + '/' + ruta &&
            respuesta.request().postDataJSON().accion === accion,
          { timeout: 45000 }
        ),
        boton(nombre).click(),
      ])
      assert.equal(r.status(), codigo, nombre)
      return r
    }
    async function captura(nombre, ancho) {
      await p.setViewportSize({ width: ancho, height: ancho === 390 ? 844 : 900 })
      await p.evaluate(() => document.fonts.ready)
      await p.evaluate(
        () => new Promise((fin) => requestAnimationFrame(() => requestAnimationFrame(fin)))
      )
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), nombre)
      await p.screenshot({
        path: path.join(process.env.VISTAS, 'evolucion52-' + nombre + '.png'),
        animations: 'disabled',
      })
    }
    async function cargar(caso, id, n) {
      await boton('Cargar semana ' + n).click()
      if (caso.id === 'ruta' && n === 1) {
        await plantilla.setInputFiles(archivo('margen', 1))
        await solicitar('semanal', 'cargar', 'Confirmar corte', 422)
        await dialogo.getByRole('alert').waitFor()
        assert.deepEqual(await consultar(id, 1), [])
        await boton('Quitar archivo').click()
      }
      if (caso.id === 'recuperacion' && n === 1) {
        await boton('Usar ejemplo de esta semana').click()
      } else {
        await plantilla.setInputFiles(archivo(caso.id, n))
      }
      await boton('Confirmar corte').waitFor()
      assert.equal(
        (await consultar(id, n)).length,
        n - 1,
        'La vista previa no debe aplicar cambios'
      )
      const confirmacion = await solicitar('semanal', 'cargar', 'Confirmar corte')
      assert.equal((await confirmacion.json()).id, id)
      await dialogo.waitFor({ state: 'hidden' })
      if (caso.id === 'ruta' && n === 1) {
        const duplicado = await contexto.request.post(api + '/semanal', {
          data: confirmacion.request().postDataJSON(),
        })
        assert.equal(duplicado.status(), 409)
      }
      const cortes = await consultar(id, n + 1)
      assert.deepEqual(
        cortes.map((c) => c.fecha),
        fechas.slice(0, n)
      )
      assert.deepEqual(
        cortes.map((c) => c.utilidad),
        caso.utilidad.slice(0, n)
      )
      assert.deepEqual(
        cortes.map((c) => c.atraso),
        caso.atraso.slice(0, n)
      )
    }
    async function comprobarFlashSimulado(informe) {
      // Solo el navegador ve Servicio externo configurado. Tanto éxito como caída se interceptan
      // antes del servidor. Fuera de esta prueba, la ruta global rechaza cualquier envío.
      const envios = []
      const version = base + '/api/version'
      const endpoint = api + '/investigar'
      const simularVersion = (ruta) =>
        ruta.fulfill({ json: { commit: '', grail: false, flash: true } })
      const simularConsulta = (ruta) => {
        const datos = ruta.request().postDataJSON()
        if (datos.accion !== 'flash') return ruta.fallback()
        envios.push(datos)
        if (envios.length > 1) return ruta.fulfill({status:422,json:{error:'Sin respuesta del agente.'}})
        return ruta.fulfill({
          json: {
            ...informe,
            modo: 'DeepSeek Flash',
            evidencias: { E1: { clave: informe.prioridad } },
            llamadas: [{ modelo: 'Flash simulado', tokens: 42, id: null }],
          },
        })
      }
      const actualizar = () => p.evaluate(() => window.dispatchEvent(new Event('focus')))
      await p.route(version, simularVersion)
      await p.route(endpoint, simularConsulta)
      try {
        await actualizar()
        const permiso = dialogo.getByRole('checkbox', { name: /Autorizar al servicio externo/ })
        const enviar = boton('Investigar con asistencia externa')
        await permiso.waitFor()
        const hechos = await dialogo.locator('.ic-hechos').innerText()
        assert(await enviar.isDisabled())
        await permiso.check()
        await permiso.uncheck()
        assert(await enviar.isDisabled())
        assert.equal(envios.length, 0)
        for (const modo of ['Consulta asistida', 'Sin respuesta del agente.']) {
          const previas = envios.length
          await permiso.check()
          assert.equal(envios.length, previas)
          await solicitar('investigar', 'flash', 'Investigar con asistencia externa', previas ? 422 : 200)
          await dialogo.getByText(modo, { exact: true }).waitFor()
          assert.doesNotMatch(await dialogo.innerText(), /deepseek|flash/i)
          assert.equal(envios.length, previas + 1)
          assert.deepEqual(envios.at(-1), {
            accion: 'flash',
            consentimiento: true,
            id: informe.obra,
            revision: 5,
            tipo: informe.tipo,
            analisis: informe.analisis,
          })
          assert.equal(await permiso.isChecked(), false)
          assert(await enviar.isDisabled())
          assert.equal(await dialogo.locator('.ic-hechos').innerText(), hechos)
          await dialogo.getByText(/Consulta asistida, 42 tokens/).waitFor()
          await dialogo.getByText(/\[E1\]/).waitFor()
        }
      } finally {
        await p.unroute(endpoint, simularConsulta)
        await p.unroute(version, simularVersion)
        await actualizar()
      }
      await dialogo.getByText('La consulta con IA está desactivada.', { exact: true }).waitFor()
      console.log(
        '✓ Servicio externo simulado en A3 · permiso por consulta y conservación del informe ante falla'
      )
    }
    async function investigar(caso, id) {
      await p.locator('[role="slider"][aria-valuemax="4"]').waitFor()
      const historial = p.getByRole('region', { name: 'Comparación por fecha' })
      assert.equal(await historial.locator('tbody tr').count(), 4)
      await boton('Ver corte del 20 ene 2026').click()
      assert.equal(await grafico.getAttribute('aria-valuenow'), '2')
      const marca = grafico.locator('svg g[transform]')
      const vigente = await marca.getAttribute('transform')
      await grafico.hover({ position: { x: 10, y: 40 } })
      await grafico.getByText('13 ene 2026', { exact: true }).waitFor()
      assert.equal(await marca.getAttribute('transform'), vigente)
      assert.equal(await grafico.getAttribute('aria-valuenow'), '2')
      await p.mouse.move(1, 1)
      await grafico.press('Home')
      assert.equal(await grafico.getAttribute('aria-valuenow'), '1')
      assert.notEqual(await marca.getAttribute('transform'), vigente)
      for (let n = 1; n < caso.semana; n++) await grafico.press('ArrowRight')
      assert.equal(await grafico.getAttribute('aria-valuenow'), String(caso.semana))
      await boton('Margen').click()
      assert.match(await grafico.getAttribute('aria-valuetext'), /%/)
      await boton('Entrega').click()
      assert.match(await grafico.getAttribute('aria-valuetext'), /feb 2026/)
      await boton('Utilidad').click()
      const importe = Math.abs(caso.utilidad[caso.semana - 1]).toLocaleString('es-CL')
      assert((await grafico.getAttribute('aria-valuetext')).includes(importe))
      const alerta = p
        .getByRole('group', { name: 'Selecciona una alerta' })
        .getByRole('button')
        .filter({ hasText: caso.alerta })
      await alerta.click()
      assert.equal(await alerta.getAttribute('aria-pressed'), 'true')
      await p.mouse.move(1, 1)
      await p.evaluate(() => window.scrollTo(0, 0))
      await captura(caso.id, 1440)
      const r = await solicitar('investigar', 'ver', 'Investigar alerta')
      const informe = await r.json()
      assert.equal(informe.obra, id)
      assert.equal(informe.tipo, caso.tipo)
      assert.equal(informe.partida, caso.partida)
      assert.deepEqual(
        informe.pasos.map((paso) => paso.fecha),
        fechas.slice(caso.semana - 2, caso.semana)
      )
      assert.deepEqual(
        informe.pasos.map((paso) => paso.citas.length),
        [2, 2]
      )
      assert.deepEqual(informe.llamadas, [])
      if (caso.tipo === 'ruta') assert.equal(informe.pasos[1].suministro, 'pendiente')
      if (caso.tipo === 'margen') assert.match(informe.hechos.join(' '), /2\.700\.000.*1\.500\.000/)
      await dialogo.getByText('Hechos comprobados', { exact: true }).waitFor()
      await dialogo.getByText('Hipótesis por verificar', { exact: true }).waitFor()
      await dialogo.getByText('La consulta con IA está desactivada.', { exact: true }).waitFor()
      assert.equal(await boton('Investigar con asistencia externa').count(), 0)
      await captura('informe-' + caso.id, 1440)
      if (caso.id === 'ruta') {
        await captura('informe-movil', 390)
        assert(await dialogo.evaluate((d) => d.scrollWidth <= d.clientWidth))
        await dialogo.getByText('Fuentes y ejecución', { exact: true }).tap()
        await dialogo.getByText('0 llamadas registradas', { exact: true }).waitFor()
      }
      if (conGrail) {
        // La sincronización de la obra es asíncrona. Consultar hasta que estén las dos actas y programas.
        const limite = Date.now() + 45000
        let verificadas = 0
        do {
          const respuesta = await solicitar('investigar', 'local', 'Contrastar con GRAIL')
          const contraste = await respuesta.json()
          assert.deepEqual(contraste.llamadas, [])
          verificadas = contraste.pasos.flatMap((paso) => paso.citas).filter((c) => c.grail).length
          if (verificadas === 4) break
          await esperar(1500)
        } while (Date.now() < limite)
        assert.equal(verificadas, 4, caso.nombre)
        await dialogo.getByText(/4 de 4 referencias verificadas/).waitFor()
      } else {
        assert.equal(await boton('Contrastar con GRAIL').count(), 0)
        if (caso.id === 'ruta') await comprobarFlashSimulado(informe)
      }
      const refresco = p.waitForResponse(
        (r) => r.url() === api + '/semanal' && r.request().postDataJSON().accion === 'ver'
      )
      await p.keyboard.press('Escape')
      await refresco
      assert.equal(await grafico.getAttribute('aria-valuenow'), String(caso.semana))
      await dialogo.waitFor({ state: 'hidden' })
      if (caso.id === 'ruta') {
        await p.evaluate(() => window.scrollTo(0, 0))
        await captura('compacta', 320)
        await captura('movil', 390)
        await boton('3 alertas').tap()
        assert(await p.locator('#alertas-corte').evaluate((d) => d === document.activeElement))
        await boton('Corte siguiente').tap()
        assert.equal(await grafico.getAttribute('aria-valuenow'), '3')
        await p.setViewportSize({ width: 1440, height: 900 })
      }
      console.log(
        '✓ ' +
          caso.nombre +
          ' · cuatro cortes e investigación ' +
          caso.partida +
          (conGrail ? ' · 4/4 respaldos en GRAIL' : ' · fuentes locales')
      )
    }

    const demo = await estado()
    await p.goto(base + '/?vista=evolucion')
    await boton('Nuevo ensayo').waitFor()
    await captura('inicio', 1440)
    const obras = new Set()
    for (const caso of casos) {
      await boton('Nuevo ensayo').click()
      await dialogo.getByRole('radio', { name: new RegExp(caso.nombre) }).check()
      const creacion = await solicitar('semanal', 'crear', 'Crear ensayo')
      const { id } = await creacion.json()
      assert(id > 0 && !obras.has(id))
      obras.add(id)
      await dialogo.waitFor({ state: 'hidden' })
      for (let n = 1; n <= 4; n++) await cargar(caso, id, n)
      await investigar(caso, id)
    }
    const cartera = await (await contexto.request.get(api)).json()
    assert.equal(cartera.obras.length, 3)
    assert(cartera.obras.every((o) => obras.has(o.id) && o.semanal && o.revision === 5))
    assert.equal((await estado()).version, demo.version)

    // La primera obra se fija al entrar, incluso si otra pestaña crea una más reciente.
    await p.goto(base + '/?vista=evolucion')
    const idAnterior = cartera.obras[0].id
    await p.waitForURL(base + '/?vista=evolucion&obra=' + idAnterior)
    const obraSinVenta = {
      nombre: 'Obra de prueba sin venta',
      inicio: '2026-01-01',
      termino: '2026-01-31',
      contrato: 0,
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
    const nueva = await contexto.request.post(api + '/obra', {
      data: { accion: 'guardar', obra: obraSinVenta, corte: '2026-01-05' },
    })
    assert.equal(nueva.status(), 200)
    const nuevaId = (await nueva.json()).id
    await Promise.all([
      p.waitForResponse((r) => r.url() === api),
      p.evaluate(() => window.dispatchEvent(new Event('focus'))),
    ])
    const selector = p.getByLabel('Cambiar obra', { exact: true })
    await selector.locator('option[value="' + nuevaId + '"]').waitFor({ state: 'attached' })
    await boton('Evolución').click()
    assert.equal(await selector.inputValue(), String(idAnterior))
    await selector.selectOption(String(nuevaId))
    await boton('Margen').click()
    await p.getByText('El margen necesita un contrato con venta neta positiva.').waitFor()
    await boton('Entrega').click()
    assert.equal(await grafico.getAttribute('aria-valuenow'), '1')
    // Se fuerza una demora de red con un límite de espera reducido solo para este envío de prueba.
    await boton('Nuevo ensayo').click()
    let envios = 0
    await p.route(
      api + '/semanal',
      async (route) => {
        envios++
        await esperar(320)
        await route.abort('timedout')
      },
      { times: 1 }
    )
    await p.evaluate(() => {
      const original = AbortSignal.timeout
      AbortSignal.timeout = function (ms) {
        if (ms === 30000) {
          AbortSignal.timeout = original
          return original(100)
        }
        return original(ms)
      }
    })
    await boton('Crear ensayo').click()
    await boton('Cerrar y actualizar').waitFor()
    assert(await boton('Crear ensayo').isDisabled())
    assert.equal(envios, 1)
    await boton('Cerrar y actualizar').click()
    await dialogo.waitFor({ state: 'hidden' })
    await boton('Nuevo ensayo').click()
    const otro = await solicitar('semanal', 'crear', 'Crear ensayo')
    const otroId = (await otro.json()).id
    await boton('Cargar semana 1').click()
    await boton('Usar ejemplo de esta semana').click()
    await dialogo.getByText('ruta-01.example.csv').waitFor()
    const externo = await contexto.request.post(api + '/semanal', {
      data: {
        accion: 'cargar',
        id: otroId,
        revision: 1,
        semana: 1,
        csv: require('node:fs').readFileSync(archivo('ruta', 1), 'utf8'),
      },
    })
    assert.equal(externo.status(), 200)
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await dialogo.getByText(/El corte cambió en otra sesión/).waitFor()
    assert(await boton('Confirmar corte').isDisabled())
    assert(await dialogo.getByText('ruta-01.example.csv').isVisible())
    await boton('Cerrar y actualizar').click()
    await boton('Cargar semana 2').waitFor()
    await boton('Mis obras').click()
    await boton('Nueva obra').waitFor()
    await captura('cartera', 1440)
    await captura('cartera-movil', 320)
    if (!conGrail) {
      // Obra propia, sin ensayos semanales ni P165. Solo cambia el costo pendiente.
      const obra = { ...obraSinVenta, nombre: 'Taller de prueba', contrato: 2000 }
      const guardar = async (corte, anterior) => {
        const r = await contexto.request.post(api + '/obra', {
          data: { accion: 'guardar', obra, corte, ...anterior },
        })
        assert.equal(r.status(), 200)
        return (await r.json()).id
      }
      const id = await guardar(fechas[0])
      obra.partidas = [{ ...obra.partidas[0], pendiente: 1100 }]
      assert.equal(await guardar(fechas[1], { id, revision: 1 }), id)
      const cortes = await consultar(id, 2)
      assert.deepEqual(
        cortes.map((c) => c.utilidad),
        [800, 600]
      )
      assert.deepEqual(
        cortes.map((c) => c.margen),
        [40, 30]
      )
      const analisis = cortes[1].analisis
      assert.equal(analisis.alertas.length, 1)
      assert.equal(analisis.alertas[0].tipo, 'margen')
      assert.equal(analisis.alertas[0].estado, 'deterioro')
      await p.setViewportSize({ width: 1440, height: 900 })
      await p.reload()
      await p
        .locator('.ct-fila')
        .filter({ hasText: obra.nombre })
        .getByRole('button', { name: 'Ver evolución' })
        .click()
      await p.getByText('Pérdida de margen', { exact: true }).waitFor()
      const informe = await (await solicitar('investigar', 'ver', 'Investigar alerta')).json()
      assert.equal(informe.obra, id)
      assert.equal(informe.analisis, analisis.id)
      assert.equal(informe.partida, 'E01')
      assert.equal(informe.modo, 'Reglas locales')
      assert.deepEqual(informe.llamadas, [])
      assert.deepEqual(
        informe.pasos.map((paso) => paso.fecha),
        fechas.slice(0, 2)
      )
      assert.deepEqual(
        informe.pasos.map((paso) => paso.costo),
        [1000, 1200]
      )
      assert(
        informe.pasos.every((paso) => paso.unidad === 'm²' && paso.citas[0].tipo === 'programa')
      )
      await dialogo.getByText(informe.hipotesis, { exact: true }).waitFor()
      await dialogo.getByText(/Falta acta de la partida/).waitFor()
      await captura('informe-propia', 1440)
      await captura('informe-propia-movil', 390)
      await dialogo.getByText('Fuentes y ejecución', { exact: true }).click()
      for (const paso of informe.pasos) {
        await dialogo.getByText('Programa #' + paso.citas[0].evento, { exact: true }).waitFor()
      }
      await boton('Cerrar investigación').click()
      await dialogo.waitFor({ state: 'hidden' })
      console.log(
        '✓ Obra propia A1 → A2 → A3 · dos cortes, pérdida de margen y fuentes del programa'
      )
    }
    console.log('✓ Selección persistente tras refresco de cartera y margen sin venta neta')
    console.log(
      '✓ Sin reintento automático tras demora · CSV protegido al cargar desde otra sesión'
    )
    assert.deepEqual(errores, [])
    console.log('✓ Rechazo de CSV y de revisión obsoleta, teclado, móvil y aislamiento de DEMO-01')
  } finally {
    await navegador.close()
  }
}

prueba().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
