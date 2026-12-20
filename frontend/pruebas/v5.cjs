// Recorrido de admisión, obra, decisión, actas y lector. Exige base local nueva, sin proveedor.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const { randomUUID } = require('node:crypto')
const { legible } = require('./legibilidad.cjs')
const url = process.env.PANEL_TEST
if (!/^http:\/\/127\.0\.0\.1:18\d{3}$/.test(url) || process.env.ENSAYO_TEMPORAL !== 'SI')
  throw new Error('Se requiere una base de pruebas en un puerto 18xxx.')
async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  const p = await browser.newPage({
    colorScheme: process.env.PANEL_TEMA,
    viewport: { width: 1440, height: 925 },
    locale: 'es-CL',
    reducedMotion: 'reduce',
  })
  const errores = []
  const guardados = []
  p.setDefaultTimeout(7500)
  p.on('pageerror', (e) => errores.push(e.message))
  p.on('request', (r) => {
    if (r.url() === url + '/api/gestion/obra' && r.method() === 'POST')
      guardados.push(r.postDataJSON())
    if (r.url().includes('/api/chat/eventos') || r.url().includes('/api/chat/extraer'))
      errores.push('Invocación inesperada')
  })
  await p.route('**/*', (r) => {
    if (
      r
        .request()
        .url()
        .startsWith(url + '/') ||
      r.request().url().startsWith('blob:')
    )
      return r.continue()
    errores.push('Petición externa')
    return r.abort()
  })
  const query = (s) => p.locator(s)
  const btn = (name) => p.getByRole('button', { name, exact: true })
  const clic = (n) => btn(n).click()
  const texto = (t) => p.getByText(t, { exact: true }).first().waitFor()
  const campos = async (valores) => {
    for (const [k, v] of Object.entries(valores)) await query('[name=' + k + ']').fill(v)
  }
  const peticion = async (ruta, n) => {
    const [r] = await Promise.all([
      p.waitForResponse((r) => r.url() === url + '/api/' + ruta && r.request().method() === 'POST'),
      clic(n),
    ])
    assert.equal(r.status(), 200, ruta + ' · ' + r.status())
    return r.json()
  }
  const get = async (ruta) => (await p.request.get(url + '/api/' + ruta)).json()
  const cortes = async ({ id, revision }) => {
    const r = await p.request.post(url + '/api/gestion/evolucion', { data: { id, revision } })
    assert.equal(r.status(), 200)
    return (await r.json()).cortes
  }
  const original = () => get('estado')
  const ajustar = async (width) => {
    await p.setViewportSize({ width, height: width < 500 ? 844 : 925 })
    await p.evaluate(async () => {
      await document.fonts.ready
      await new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(f)))
    })
    const ancho = await p.evaluate(() => document.documentElement.scrollWidth)
    assert.equal(
      ancho,
      width,
      (await p.locator('h1').first().innerText()) + ' · ' + ancho + ' vs ' + width
    )
  }
  const comprobarControles = async (ancho, cantidad) => {
    const cajas = await query('.ct-ingreso :is(input, button):visible').evaluateAll((controles) =>
      controles.map((el) => {
        const { left, right, top, bottom } = el.getBoundingClientRect()
        // El botón de visibilidad puede ocupar el relleno derecho, nunca la zona de escritura.
        const reserva = el.name === 'clave' ? parseFloat(getComputedStyle(el).paddingRight) : 0
        const nombre = el.name || el.getAttribute('aria-label') || el.textContent
        return { nombre, left, right, top, bottom, reserva }
      })
    )
    assert.equal(cajas.length, cantidad, 'Controles de acceso a ' + ancho + ' px')
    for (const [i, a] of cajas.entries()) {
      assert(
        a.left >= 0 && a.right <= ancho && a.right - a.reserva > a.left,
        a.nombre + ' fuera de la pantalla o sin espacio a ' + ancho + ' px'
      )
      for (const b of cajas.slice(i + 1)) {
        assert(
          a.bottom <= b.top ||
            b.bottom <= a.top ||
            a.right - a.reserva <= b.left ||
            b.right - b.reserva <= a.left,
          a.nombre + ' se cruza con ' + b.nombre + ' a ' + ancho + ' px'
        )
      }
    }
  }
  const comprobarClave = async () => {
    const clave = query('.ct-ingreso [name=clave]')
    const mostrar = btn('Mostrar contraseña').and(query(':focus'))
    assert.equal(await clave.getAttribute('type'), 'password')
    await clave.press('Tab')
    await mostrar.waitFor()
    await p.keyboard.press('Enter')
    await btn('Ocultar contraseña').and(query(':focus')).waitFor()
    assert.equal(await clave.getAttribute('type'), 'text')
    await p.keyboard.press('Space')
    await mostrar.waitFor()
    assert.equal(await clave.getAttribute('type'), 'password')
  }
  const captura = async (nombre, anchos = [320, 390, 768, 1080, 1280, 1440]) => {
    for (const w of anchos) {
      await ajustar(w)
      if (nombre === '01-Ingreso') await comprobarControles(w, 5)
      if (nombre === '01-Sesion') await comprobarControles(w, 4)
      if (nombre === '05-GRAIL') {
        const margen = await btn('Adjuntar en Odin Agent').evaluate((boton) =>
          boton.querySelector('svg').getBoundingClientRect().left - boton.getBoundingClientRect().left
        )
        assert(margen >= 8, 'El icono de adjuntar queda pegado al borde a ' + w + ' px')
      }
      if (nombre === '05-GRAIL-actualizado' || w === 390 || w === 1440)
        await p.screenshot({
          path: (process.env.EVIDENCIA_PANEL || '../.local/pruebas') + '/' + nombre + '-' + w + '.png',
          fullPage: true,
          animations: 'disabled',
          style:
            '.flotante:not(.error){display:none!important}#root{position:relative}.pie-movil{position:absolute!important}',
        })
    }
  }
  const admin = { nombre: 'Dirección de obra', usuario: 'direccion.demo', clave: randomUUID() }
  const lector = { nombre: 'Revisión local', usuario: 'lectura.demo', clave: randomUUID() }
  try {
    assert((await get('gestion')).inicial)
    await p.goto(url)
    await texto('Crear administrador')
    await captura('01-Ingreso')
    await p.locator('.ct-vidrio').waitFor()
    await clic('Crear cuenta y entrar')
    await query('[name=nombre][aria-invalid=true]:focus').waitFor()
    const secreto = query('[name=clave]')
    await secreto.pressSequentially('ejemplo', { delay: 24 })
    assert.equal(await secreto.inputValue(), 'ejemplo')
    assert.equal(await query('[name=nombre]').inputValue(), '')
    assert.equal(await query('[name=usuario]').inputValue(), '')
    await campos({ ...admin, usuario: 'direccion demo' })
    await comprobarClave()
    let usuarioEnviado = null
    await p.route(
      url + '/api/gestion/registro',
      (ruta) => {
        usuarioEnviado = ruta.request().postDataJSON().usuario
        return ruta.fulfill({ status: 503, body: '' })
      },
      { times: 1 }
    )
    await clic('Crear cuenta y entrar')
    await query('.ct-ingreso [name=usuario][aria-invalid=true]:focus').waitFor()
    assert.equal(usuarioEnviado, null, 'El usuario con espacios se envió al servidor')
    await campos({ usuario: admin.usuario })
    await clic('Crear cuenta y entrar')
    const aviso = query('.ct-ingreso [role=alert]:focus')
    await aviso.waitFor()
    assert.equal(usuarioEnviado, admin.usuario)
    const mensaje = (await aviso.innerText()).trim()
    assert.match(mensaje, /servidor|servicio|conexión|respuesta|no se pudo|int[eé]nt|vuelve a/i)
    assert.doesNotMatch(
      mensaje,
      /unexpected|failed|syntaxerror|json|response|fetch|unavailable|server error|networkerror/i
    )
    await campos(admin)
    await peticion('gestion/registro', 'Crear cuenta y entrar')
    await btn('Nueva obra').waitFor()
    console.log('✓ Acceso adaptable, contraseña por teclado, validación local y reintento tras 503 vacío')
    await captura('02-Cartera')
    await clic('Nueva obra')
    await campos({
      nombre: 'Centro deportivo · Simulación',
      inicio: '2026-04-01',
      termino: '2026-05-15',
      contrato: '6800000',
      generales: '100000',
    })
    const fechaCorte = p.getByLabel('Fecha de corte', { exact: true })
    assert.equal(await fechaCorte.inputValue(), '')
    await fechaCorte.fill('2026-04-15')
    await clic('Guardar obra')
    await texto('Agrega una partida o quita la fecha de corte.')
    assert.equal(guardados.length, 0)
    await clic('Agregar partida')
    assert.equal(await query('[name=codigo]').inputValue(), 'P01')
    await texto('Precio $0. Esta partida no suma al presupuesto.')
    const avisoPrecio = query('.ct-aviso-precio')
    await legible(avisoPrecio)
    assert.equal(await avisoPrecio.evaluate(n => getComputedStyle(n).fontWeight), '600')
    const errorCampo = async (nombre, mensaje) => {
      await clic('Guardar obra')
      const campo = query('[name=' + nombre + ']:focus')
      assert.equal(await campo.getAttribute('aria-invalid'), 'true')
      assert.equal(await campo.getAttribute('aria-describedby'), 'error-ficha')
      const alerta = query('#error-ficha')
      assert.match(await alerta.innerText(), mensaje)
      await legible(alerta)
      assert.equal(
        await campo.evaluate(n => getComputedStyle(n).borderTopColor),
        await alerta.evaluate(n => getComputedStyle(n).color),
        'El borde debe identificar el campo que corresponde al mensaje de error'
      )
      assert.equal(guardados.length, 0)
    }
    await campos({ actividad: 'Prueba', termino: '2026-03-31' })
    await errorCampo('termino', /anterior al inicio/)
    await campos({ termino: '2026-05-15', avance: '2' })
    await errorCampo('avance', /supera la cantidad/)
    await campos({ avance: '0', pre: 'P99' })
    await query('.ct-partida summary').click()
    await errorCampo('pre', /inexistente/)
    await campos({ pre: 'P01' })
    await errorCampo('pre', /ciclo/)
    await campos({ pre: '' })
    await campos({
      codigo: 'E01',
      actividad: 'Fundaciones',
      cantidad: '10',
      precio: '200000',
      avance: '5',
      dias: '6',
      real: '900000',
      pendiente: '1000000',
    })
    const partida = p.locator('.ct-partida')
    for (const [nombre, valor] of [
      ['Costo unitario presupuestado (CLP)', '200000'],
      ['Costo real acumulado (CLP)', '900000'],
      ['Costo estimado por completar (CLP)', '1000000'],
    ]) {
      assert.equal(await partida.getByRole('spinbutton', { name: nombre, exact: true }).inputValue(), valor)
    }
    await fechaCorte.fill('2026-03-31')
    await clic('Guardar obra')
    await texto('El corte debe ser igual o posterior al inicio de la obra.')
    assert.equal(guardados.length, 0)
    await fechaCorte.fill('2026-04-15')
    const calculo = await peticion('gestion/calcular', 'Calcular impacto')
    await texto('Vista previa')
    assert.equal((await get('gestion')).obras.length, 0)
    await captura('03-Obra')
    await peticion('gestion/obra', 'Guardar obra')
    await btn('Abrir obra').waitFor()
    assert.equal((await get('gestion')).obras[0].partidas[0].fin, calculo.partidas[0].fin)
    assert.equal(guardados.length, 1)
    assert.equal(guardados[0].corte, '2026-04-15')
    assert(!('corte' in guardados[0].obra))
    const primera = (await get('gestion')).obras[0]
    const serie = await cortes(primera)
    assert.deepEqual(
      serie.map((c) => c.fecha),
      ['2026-04-15']
    )
    assert.equal(serie[0].utilidad, calculo.utilidad)
    await clic('Abrir obra')
    await clic('Editar ficha')
    await query('[name=corte][min="2026-04-16"]').waitFor()
    assert.equal(await fechaCorte.inputValue(), '')
    await query('.ct-partida summary').click()
    await campos({ pendiente: '1100000' })
    for (const corte of ['2026-04-14', '2026-04-15']) {
      await fechaCorte.fill(corte)
      await clic('Guardar obra')
      assert.equal(await fechaCorte.getAttribute('aria-invalid'), 'true')
      assert.equal(await query('[name=pendiente]').inputValue(), '1100000')
      assert.equal(guardados.length, 1)
      // La API también rechaza la fecha si se omite la validación del formulario.
      const rechazo = await p.request.post(url + '/api/gestion/obra', {
        data: { ...guardados[0], id: primera.id, revision: primera.revision, corte },
      })
      assert.equal(rechazo.status(), 422)
      assert.match((await rechazo.json()).error, /posterior al último corte/)
    }
    assert.equal((await get('gestion')).obras[0].revision, primera.revision)
    await clic('Quitar fecha de corte')
    const segunda = await peticion('gestion/calcular', 'Calcular impacto')
    await fechaCorte.fill('2026-04-22')
    await texto('Vista previa')
    assert.equal((await cortes(primera)).length, 1)
    await peticion('gestion/obra', 'Guardar obra')
    await btn('Abrir obra').waitFor()
    const actual = (await get('gestion')).obras[0]
    const historial = await cortes(actual)
    assert.equal(actual.id, primera.id)
    assert.equal(actual.revision, primera.revision + 1)
    assert.deepEqual(
      historial.map((c) => c.fecha),
      ['2026-04-15', '2026-04-22']
    )
    assert.equal(historial[0].utilidad, calculo.utilidad)
    assert.equal(historial[1].utilidad, segunda.utilidad)
    assert.equal(historial[1].cambio.utilidad, -100000)
    assert(
      historial[1].analisis.alertas.some((a) => a.tipo === 'margen' && a.estado === 'deterioro')
    )
    await clic('Abrir obra')
    await clic('Editar ficha')
    await query('[name=corte][min="2026-04-23"]').waitFor()
    await campos({ ubicacion: 'Sector de ensayo' })
    await peticion('gestion/obra', 'Guardar obra')
    await btn('Abrir obra').waitFor()
    assert.equal(guardados.length, 3)
    assert(!('corte' in guardados[2]))
    assert.equal((await cortes((await get('gestion')).obras[0])).length, 2)
    console.log(
      '✓ Dos cortes manuales, fecha inválida sin escritura, caída de margen y edición sin corte'
    )
    assert.equal((await get('gestion')).demo, false)
    await clic('Cargar datos demo')
    await texto('Resumen ejecutivo')
    let base = await original()
    assert.equal(base.calculo.utilidad, 43926426)
    assert.equal(base.calculo.entrega, '2026-09-04')
    assert.equal(base.calculo.partidas.length, 200)
    await p.getByRole('button',{ name: /^Configurar obra, / }).click()
    await p.getByLabel('Nombre de la obra').fill('Centro de servicios · Norte')
    await p.route('**/api/gestion', (r) => r.abort(), { times: 1 })
    await p.evaluate(() => window.dispatchEvent(new Event('focus')))
    await clic('Volver a conectar')
    await query('.v5-bloqueo').waitFor({ state: 'detached' })
    assert.equal(
      await p.getByLabel('Nombre de la obra').inputValue(),
      'Centro de servicios · Norte'
    )
    await peticion('ficha', 'Guardar ficha')
    await p.reload()
    await p.locator('.espacio51').getByText('Centro de servicios · Norte', { exact: true }).first().waitFor()
    await captura(
      '04-Hoy',
      [
        320, 360, 390, 768, 960, 1079, 1080, 1120, 1270, 1299, 1300, 1366, 1440, 1480, 1611, 1920,
        1440,
      ]
    )
    console.log(
      '✓ Administrador, cartera, vista previa sin persistencia, guardado de obra, demo de 200 partidas y ficha conservada tras desconexión'
    )
    await clic('Decisión')
    const alternativa = (n) => query('.cp-option').filter({ hasText: n + ' personas' })
    await alternativa(6).click()
    assert.match(await alternativa(6).innerText(), /880\.000/)
    await alternativa(12).click()
    assert.match(await alternativa(12).innerText(), /44\.726\.426/)
    await query('#ruta-consultada').getByText(/Pavimento de terciado estructural/).first().waitFor()
    await captura('05-Comparacion')
    const sinCambios = await original()
    assert.equal(sinCambios.version, base.version)
    assert.equal(sinCambios.calculo.personas, 8)
    assert.deepEqual(sinCambios.estado.checks, base.estado.checks)
    assert.equal(await query('[data-frente=paralela]').count(), 2)
    const prueba = await peticion('accion', 'Simular con 12 personas')
    assert.equal(prueba.calculo.entrega, '2026-08-31')
    assert.equal(prueba.calculo.utilidad, 44726426)
    await clic('Nuevo ensayo')
    base = await peticion('accion', 'Restaurar base')
    await texto('Resumen ejecutivo')
    assert.equal(base.calculo.personas, 8)
    console.log(
      '✓ A2 proyecta 31 de agosto y $44.726.426 en un ensayo nuevo. Dos frentes críticos en paralelo visibles.'
    )
    await clic('Archivo')
    await btn('Adjuntar en Odin Agent').waitFor()
    const explorador = p.getByRole('region', { name: 'Explorar GRAIL' })
    if (process.env.GRAIL !== 'SI') {
      const inactiva = explorador.getByRole('status').filter({ hasText: /Memoria documental desactivada/ })
      await inactiva.waitFor()
      await p.route('**/api/version', (r) => r.fulfill({ status: 503, json: {} }), { times: 1 })
      await p.evaluate(() => window.dispatchEvent(new Event('online')))
      await explorador.getByText(/No se pudo verificar el estado de GRAIL/).waitFor()
      await clic('Actualizar')
      await inactiva.waitFor()
    }
    await explorador.getByRole('combobox', { name: 'Partida', exact: true }).selectOption('P040')
    await explorador.getByText(/Fuentes de origen/).click()
    await explorador.getByText('Programación original', { exact: true }).waitFor()
    await explorador.getByRole('button', { name: 'Consultar evidencias' }).click()
    await explorador.locator('.gr-hallazgos').waitFor()
    if (process.env.GRAIL !== 'SI') await explorador.locator('.gr-hallazgos').getByText('Memoria documental desactivada').waitFor()
    await captura('05-GRAIL')
    // Conservar partida y versión al avanzar o volver por páginas de distinto tamaño.
    const consultas = []
    let lectura = 'a'.repeat(64)
    const rutaGrail = '**/api/archivo/grail?*'
    await p.route(rutaGrail, (r) => {
      const q = new URL(r.request().url()).searchParams
      assert.equal(q.get('entidad'), 'P040')
      const desde = Number(q.get('desde'))
      const previa = q.get('lectura')
      consultas.push([desde, previa])
      const reiniciada = previa !== null && previa !== lectura
      const resultado = desde === 0 || reiniciada
        ? { estado: 'verificada', parcial: true, truncamiento: 'filas', siguiente: 5,
            evidencias: Array.from({ length: 5 }, (_, i) => ({
              tipo: 'acta', version: lectura.startsWith('b') && i === 0 ? 3 : 2, fuente: 'acta-' + i,
            })) }
        : { estado: 'parcial', truncamiento: 'caracteres', siguiente: 6, pendientes: 1,
            vigencia: 'historica', version_consultada: 3, ultima_version_verificada: 2,
            evidencias: [{ tipo: 'acta', version: 2, fuente: 'acta-5' }] }
      return r.fulfill({ json: { version: Number(q.get('version')), ensayo: Number(q.get('ensayo')),
        resultado, lectura, reiniciada } })
    })
    await explorador.getByRole('button', { name: 'Consultar evidencias' }).click()
    const pagina = explorador.locator('.gr-hallazgos')
    await pagina.getByText('5 resultados').waitFor()
    await pagina.getByText(/Límite de filas/).waitFor()
    assert.doesNotMatch(await pagina.innerText(), /pendiente|sincronización/i)
    const anterior = explorador.getByRole('button', { name: 'Anterior' })
    const siguiente = explorador.getByRole('button', { name: 'Siguiente' })
    const detalles = pagina.locator('details[open]')
    await pagina.locator('summary').first().click()
    assert.equal(await detalles.count(), 1)
    await siguiente.click()
    await pagina.getByText(/Límite de caracteres/).waitFor()
    assert.equal(await detalles.count(), 0)
    await pagina.getByText(/Cierre consultado 3 · Último cierre verificado 2/).waitFor()
    await pagina.getByText('1 evento pendiente').waitFor()
    await captura('05-GRAIL-paginacion', [320, 390, 768, 1280])
    await anterior.click()
    await pagina.getByText('5 resultados').waitFor()
    assert.deepEqual(consultas, [[0, null], [5, lectura], [0, lectura]])
    // El cierre sigue vigente, pero GRAIL acaba de verificar un evento.
    const anteriorLectura = lectura
    lectura = 'b'.repeat(64)
    await pagina.locator('summary').first().click()
    await siguiente.focus()
    await p.keyboard.press('Enter')
    const avisoLectura = explorador.getByText(/Las evidencias cambiaron/)
    await avisoLectura.waitFor()
    assert(await avisoLectura.evaluate(el => el === document.activeElement))
    await pagina.getByText('acta (cierre 3)', { exact: true }).waitFor()
    await explorador.getByText('Página 1', { exact: true }).waitFor()
    assert(await anterior.isDisabled())
    assert.equal(await detalles.count(), 0)
    assert.deepEqual(consultas.at(-1), [5, anteriorLectura])
    await captura('05-GRAIL-actualizado', [320, 390, 768, 1440])
    await siguiente.click()
    await pagina.getByText(/Límite de caracteres/).waitFor()
    assert.deepEqual(consultas.at(-1), [5, lectura])
    assert.equal(await avisoLectura.count(), 0)
    await explorador.getByRole('button', { name: 'Consultar evidencias' }).click()
    await pagina.getByText('5 resultados').waitFor()
    assert.deepEqual(consultas.at(-1), [0, null])
    // Una actualización durante la lectura se rechaza sin dejar evidencias obsoletas.
    const conflicto = 'Las evidencias cambiaron durante la búsqueda. Vuelve a consultar.'
    await p.route(rutaGrail, r => r.fulfill({ status: 409, json: { error: conflicto } }), { times: 1 })
    await siguiente.click()
    await explorador.getByText(conflicto, { exact: true }).waitFor()
    assert.equal(await pagina.count(), 0)
    assert.equal(await siguiente.count(), 0)
    await explorador.getByRole('button', { name: 'Consultar evidencias' }).click()
    await pagina.getByText('5 resultados').waitFor()
    assert.deepEqual(consultas.at(-1), [0, null])
    // Una página de otro cierre invalida también las evidencias anteriores.
    await p.route(rutaGrail, r => {
      const q = new URL(r.request().url()).searchParams
      return r.fulfill({ json: { version: Number(q.get('version')) + 1, ensayo: Number(q.get('ensayo')), resultado: {} } })
    }, { times: 1 })
    await explorador.getByRole('button', { name: 'Siguiente' }).click()
    await explorador.getByRole('alert').filter({ hasText: /Actualiza el archivo/ }).waitFor()
    assert.equal(await pagina.count(), 0)
    assert.equal(await explorador.getByRole('navigation', { name: 'Páginas de evidencias' }).count(), 0)
    await p.unroute(rutaGrail)
    for (let i = 1; i <= 2; i++) {
      await clic('Adjuntar en Odin Agent')
      await query('#archivo-chat').setInputFiles('../mvp/demo-documental/acta-' + i + '.txt')
      await clic('Revisar acta')
      assert.equal(await p.getByLabel('Fecha de referencia').inputValue(), '2026-04-15')
      if (i === 2) {
        await texto('Posibles contradicciones (2)')
        await captura('06-Lectura')
      }
      await clic('Archivar evidencia')
      await peticion('accion', 'Confirmar archivo')
      await texto('Memoria documental')
      await query('.ad-doc')
        .nth(i - 1)
        .waitFor()
    }
    const despues = await original()
    assert.equal(despues.calculo.utilidad, base.calculo.utilidad)
    assert.equal(despues.calculo.entrega, base.calculo.entrega)
    assert.equal(despues.calculo.personas, 8)
    assert.equal(despues.version, base.version + 2)
    const grail = process.env.GRAIL === 'SI'
    const contrastes = query('[data-contraste=P165]')
    await contrastes.nth(1).waitFor()
    assert.equal(await contrastes.count(), 2)
    if (grail) await query('[data-contraste=P165]:enabled').nth(1).waitFor({ timeout: 55000 })
    const { documentos } = await get('archivo')
    assert.equal(documentos.length, 2)
    assert(documentos.every((d) => d.verificado === grail))
    await captura('07-Archivo')
    await clic('Bitácora')
    await query('.bitacora article').filter({ hasText: '2 diferencias' }).first().waitFor()
    await clic('Archivo')
    if (grail) {
      await contrastes.first().click()
      await p.waitForFunction(() =>
        document.querySelector('.ch-pie textarea')?.value.includes('Pavimento de terciado estructural')
      )
      console.log(
        '✓ Dos actas con dos diferencias, GRAIL verificada, pregunta precargada sin envío'
      )
    } else {
      await contrastes.nth(1).waitFor()
      assert.equal(await query('[data-contraste=P165]:disabled').count(), 2)
      await clic('Adjuntar en Odin Agent')
      console.log('✓ Dos actas con dos diferencias en SQLite, verificación GRAIL pendiente')
    }
    await query('#archivo-chat').setInputFiles('../mvp/demo/ejemplos/04_ruta.xlsx')
    await clic('Revisar en Importar')
    await btn('Aplicar al cierre').waitFor()
    assert.equal((await original()).version, despues.version)
    const cierre = await peticion('aplicar', 'Aplicar al cierre')
    assert.equal(cierre.calculo.entrega, '2026-09-16')
    assert.equal(cierre.calculo.utilidad, 38526426)
    const doce = cierre.calculo.escenarios.find((e) => e.personas === 12)
    assert.equal(doce.impacto.utilidad, -1000000)
    assert.equal(doce.entrega, '2026-09-16')
    assert(doce.criticas.includes('P040'))
    await clic('Decisión')
    await alternativa(12).click()
    assert.match(await alternativa(12).innerText(), /1\.000\.000/)
    await query('.cp-efecto')
      .getByText(/La entrega depende de Espejos y cristales de servicios comunes/)
      .waitFor()
    assert.equal(await btn('Simular con 12 personas').count(), 0)
    await captura('08-P040')
    assert.equal((await original()).version, cierre.version)
    console.log(
      '✓ Archivo 04 desde el chat local, confirmación en Importar, P040 crítica y -$1.000.000 sin adelanto al consultar 12'
    )
    await clic('Cuenta de usuario')
    await p.getByRole('link', { name: 'Mis obras', exact: true }).click()
    await clic('Usuarios')
    await clic('Nuevo usuario')
    await campos(lector)
    await query('select[name=rol]').selectOption('lector')
    await query('[name=obras][value="0"]').check()
    await peticion('gestion/usuario', 'Guardar usuario')
    await texto('Revisión local')
    await clic('Salir')
    await texto('Iniciar sesión')
    await captura('01-Sesion')
    await campos({ usuario: lector.usuario, clave: randomUUID() })
    await clic('Entrar')
    await query('.ct-ingreso [role=alert]:focus').waitFor()
    await texto('Credenciales inválidas.')
    await campos({ usuario: lector.usuario, clave: lector.clave })
    await comprobarClave()
    await clic('Entrar')
    await btn('Abrir demo').waitFor()
    assert.equal(await btn('Nueva obra').count(), 0)
    assert.equal(await btn('Abrir obra').count(), 0)
    await clic('Abrir demo')
    await texto('Resumen ejecutivo')
    assert(!(await btn('Nuevo ensayo').isVisible()))
    await clic('Decisión')
    await alternativa(12).click()
    assert(!(await btn('Jefatura').isVisible()))
    await clic('Archivo')
    await query('.ad-doc').first().waitFor()
    assert.equal(await btn('Adjuntar en Odin Agent').count(), 0)
    assert.equal(
      (
        await p.request.post(url + '/api/accion', {
          data: { accion: 'dotacion', personas: 12, version: cierre.version },
        })
      ).status(),
      403
    )
    assert.equal((await original()).version, cierre.version)
    await clic('Cuenta de usuario')
    await clic('Cerrar sesión')
    await texto('Iniciar sesión')
    await captura('01-Sesion')
    assert.equal((await p.request.get(url + '/api/estado')).status(), 401)
    assert.deepEqual(errores, [])
    console.log(
      '✓ Cambios de cuenta, permisos de lectura, restricción de obra, escritura denegada por el servidor y fin de sesión'
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
