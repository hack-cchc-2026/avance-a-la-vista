// Solo para la copia local de QA, con base nueva. Nunca consulta modelos externos.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
const { chromium } = require('playwright')
const correcciones = require('./correcciones.cjs')
const url = process.env.PANEL_TEST
assert.equal(url, 'http://127.0.0.1:18898')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const gestion = url + '/api/gestion'
const agentes = gestion + '/agentes'
const eventos = gestion + '/chat/eventos'

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1280, height: 850 },
      reducedMotion: 'reduce',
    })
    const errores = []
    p.setDefaultTimeout(6500)
    p.on('pageerror', (e) => errores.push(e.message))
    await p.route('**/*', (r) => {
      const req = r.request()
      if (!req.url().startsWith(url + '/') && !req.url().startsWith('blob:')) return r.abort()
      if (req.url() === agentes || req.url() === eventos) {
        const body = req.postDataJSON()
        if (body.accion === 'chat') {
          errores.push('Proveedor no autorizado')
          return r.abort()
        }
      }
      return r.continue()
    })
    const estado = async () => (await p.request.get(gestion)).json()
    const recuperarFoco = async () => {
      const [sesion] = await Promise.all([
        p.waitForResponse((r) => r.url() === gestion),
        p.evaluate(() => {
          window.dispatchEvent(new Event('focus'))
        }),
      ])
      await sesion.finished()
      await p.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
      )
    }
    assert((await estado()).inicial, 'Requiere una base efímera sin cuentas.')
    async function post(ruta, data) {
      const r = await p.request.post(gestion + '/' + ruta, { data })
      assert.equal(r.status(), 200, 'Error en ' + ruta + ' · ' + r.status())
      return r.json()
    }
    const admin = { usuario: 'qa.obras', clave: randomUUID() }
    await post('registro', { ...admin, nombre: 'Ensayo de obra' })
    for (const nombre of ['Proyecto Norte', 'Proyecto Sur']) {
      await post('obra', {
        accion: 'guardar',
        sintetico: nombre === 'Proyecto Sur',
        obra: {
          nombre,
          inicio: '2026-04-01',
          termino: '2026-05-01',
          contrato: 1000,
          generales: 100,
          partidas: [
            {
              codigo: 'P001',
              actividad: 'Estructura',
              cantidad: 120,
              avance: 6,
              unidad: 'm²',
              real: 40,
              pendiente: 860,
              precio: 8,
              dias: 12,
              pre: [],
            },
          ],
        },
      })
    }
    const boton = (name) => p.getByRole('button', { name, exact: true })
    const clic = async (name) => ['Gemelos', 'Actas', 'Promesas'].includes(name)
      ? p.locator('.ao-tabs').getByRole('button', { name, exact: true }).click()
      : boton(name).click()
    const esperar = async (name, status = 200) => {
      const [r] = await Promise.all([p.waitForResponse(name === 'Consultar Estructura' ? eventos : agentes), clic(name)])
      assert.equal(r.status(), status, name + ' · ' + r.status())
      await p.locator('.ao[aria-busy="false"]').waitFor()
      return r.json()
    }
    const abrir = async (nombre) => {
      await p
        .locator('.ct-fila')
        .filter({ hasText: nombre })
        .getByRole('button', { name: 'Consultar a Odin Agent', exact: true })
        .click()
      await p.locator('.ao[aria-busy="false"]').waitFor()
      await p.getByRole('heading', { name: nombre, exact: true }).waitFor()
    }
    const adjuntar = async (n, fecha = '2026-04-15') => {
      await p.locator('[name=corte]').fill(fecha)
      await p.locator('[name=archivo]').setInputFiles({
        name: 'turno-' + n + '.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('P001. Terreno confirma ' + n + ' personas.'),
      })
      return esperar('Archivar y contrastar')
    }
    const ancho = async () =>
      assert(
        await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
        'Hay desborde horizontal.',
      )
    await p.goto(url)
    const tarjeta = nombre => p.locator('.ct-fila').filter({ hasText: nombre })
    assert.match(await tarjeta('Proyecto Sur').innerText(), /Datos sintéticos/)
    assert.doesNotMatch(await tarjeta('Proyecto Norte').innerText(), /Datos sintéticos/)
    const falloProxy = r => r.fulfill({
      status: 502, contentType: 'text/html', body: '<html><h1>Bad Gateway</h1></html>',
    })
    const avisoProxy = p.getByText(/El servidor no pudo confirmar la operación/)
    await p.route(gestion + '/demo', falloProxy, { times: 1 })
    await clic('Cargar datos demo')
    await avisoProxy.waitFor()
    assert.doesNotMatch(await p.locator('body').innerText(), /Unexpected token|Bad Gateway/)
    await abrir('Proyecto Norte')
    await clic('Actas')
    await adjuntar(8)
    const v = await adjuntar(12)
    const contraste = p.locator('.ao-contraste')
    await contraste.waitFor()
    assert.equal(await contraste.locator('blockquote').count(), 2)
    for (const n of [8, 12])
      assert.match(await contraste.innerText(), new RegExp('confirma ' + n + ' personas'))
    await ancho()
    await p.setViewportSize({ width: 375, height: 812 })
    await ancho()
    if (process.env.CAPTURA_18) await p.screenshot({ path: process.env.CAPTURA_18, fullPage: true })
    const distinto = await adjuntar(10, '2026-04-16')
    assert.equal(distinto.registros[0].datos.diferencias.length, 0)
    assert.equal(await contraste.count(), 1)
    await clic('Consultar')
    const ideas = p.getByRole('group', {name:'Preguntas de esta partida'}).getByRole('button')
    assert((await ideas.count()) > 0 && (await ideas.count()) <= 3)
    await ideas.first().click()
    assert.match(await p.locator('[name=pregunta]').inputValue(), /Estructura/)
    await p.locator('[name=pregunta]').fill('¿Qué contradicciones indican las actas?')
    await recuperarFoco()
    assert(await boton('Consultar Estructura').isDisabled())
    await p.getByText(/Sin proveedor de IA/).waitFor()
    assert.match(await p.locator('[name=pregunta]').inputValue(), /contradicciones/)
    p.once('dialog', (d) => d.accept())
    await clic('Gemelos')
    assert.equal(await p.locator('.ao article').count(), 4)
    await p.setViewportSize({ width: 1280, height: 850 })
    const secciones = p.getByRole('navigation', { name: 'Secciones', exact: true })
    const accesoPromesas = secciones.getByRole('button', { name: 'Promesas', exact: true })
    await secciones.waitFor()
    assert.equal(await accesoPromesas.count(), 0)
    await clic('Promesas')
    await p.locator('[name=responsable]').fill('Turno simulado')
    await p.locator('[name=meta]').fill('2026-04-13')
    await p.locator('[name=evidencia]').fill('Referencia simulada')
    const promesa = await esperar('Registrar promesa')
    assert(promesa.abierta.id)
    await accesoPromesas.waitFor()
    assert.equal(await accesoPromesas.getAttribute('aria-current'), 'page')
    await p.setViewportSize({ width: 375, height: 812 })
    await p.locator('[name=estado]').selectOption('incumplida')
    await p.locator('[name=fecha]').fill('2026-04-15')
    await p.locator('[name=evidencia]').fill('Control simulado')
    assert.equal((await esperar('Guardar verificación')).abierta, null)
    await clic('Memoria')
    await contraste.waitFor()
    await ancho()
    await clic('← Mis obras')
    await abrir('Proyecto Sur')
    assert.equal(await p.locator('.ao article').count(), 0)
    await clic('Actas')
    await p.getByText('Sin actas para Estructura.').waitFor()
    const sur = await adjuntar(6)
    assert.notEqual(sur.id, v.id)
    assert.equal(sur.registros[0].datos.diferencias.length, 0)
    assert.equal(sur.registros.filter((r) => r.tipo === 'acta').length, 1)
    await clic('Memoria')
    assert.equal(await contraste.count(), 0)
    assert.doesNotMatch(
      await p.locator('.ao').innerText(),
      /turno-(8|12)\.txt|Turno simulado|contradicciones indican/,
    )
    await post('agentes', {
      accion: 'promesa',
      id: sur.id,
      revision: sur.revision,
      partida: 'P001',
      cursor: sur.cursor,
      meta: '2026-04-14',
      responsable: 'Equipo sur',
      evidencia: 'Fuente QA',
    })
    await clic('Actas')
    await p.locator('[name=corte]').fill('2026-04-16')
    await p.locator('[name=archivo]').setInputFiles({
      name: 'otro.txt', mimeType: 'text/plain', buffer: Buffer.from('P001. Terreno confirma 7 personas.'),
    })
    await esperar('Archivar y contrastar', 409)
    await p.getByRole('alert').filter({ hasText: 'Cambió la memoria' }).waitFor()
    p.once('dialog', (d) => d.accept())
    await esperar('Actualizar')
    await clic('Promesas')
    await p.getByText(/Verificar promesa #.*Equipo sur/).waitFor()
    const borrador = 'Acta pendiente de verificación'
    const evidencia = p.locator('[name=evidencia]')
    await evidencia.fill(borrador)
    const otraSesion = (await estado()).obras.find((o) => o.id === sur.id)
    await post('obra', {
      accion: 'guardar',
      id: sur.id,
      revision: sur.revision,
      obra: { ...otraSesion, nombre: 'Proyecto Sur actualizado' },
    })
    await recuperarFoco()
    await p
      .getByRole('alert')
      .filter({ hasText: 'Otra sesión guardó una revisión nueva' })
      .waitFor()
    assert.equal(await evidencia.inputValue(), borrador)
    assert(await boton('Guardar verificación').isDisabled())
    p.once('dialog', (d) => d.dismiss())
    await clic('Recargar obra')
    assert.equal(await evidencia.inputValue(), borrador)
    p.once('dialog', (d) => d.accept())
    const actual = await esperar('Recargar obra')
    assert.equal(actual.revision, sur.revision + 1)
    await p.getByRole('heading', { name: 'Proyecto Sur actualizado' }).waitFor()
    const lector = { usuario: 'qa.lector', clave: randomUUID() }
    await post('usuario', {
      ...lector,
      nombre: 'Solo lectura',
      rol: 'lector',
      activa: true,
      obras: [v.id],
    })
    await post('salir', {})
    await post('entrar', lector)
    await p.reload()
    await p.getByRole('heading', { name: 'Mis obras', exact: true }).waitFor()
    assert.equal(await p.locator('.ct-fila').filter({ hasText: 'Proyecto Sur' }).count(), 0)
    await abrir('Proyecto Norte')
    assert.equal(await p.locator('.ao form').count(), 0)
    assert.equal(await boton('Correcciones').count(), 0)
    await clic('Actas')
    await contraste.waitFor()
    assert.equal(await p.locator('.ao form').count(), 0)
    await clic('Promesas')
    assert.equal(await p.locator('.ao form').count(), 0)
    await correcciones({ p, admin, post, abrir, esperar, clic, boton, ancho, norte: v })

    // Archivo real. Simular únicamente el proveedor y su cita, sin enviar texto a la red.
    const ctx = { id: v.id, partida: v.partida, revision: v.revision }
    const origen = await post('agentes', { ...ctx, accion: 'ver' })
    const medicion = await post('agentes', {
      ...ctx, accion: 'acta', cursor: origen.cursor, corte: '2026-04-16',
      archivo: {
        nombre: 'avance.txt',
        base64: Buffer.from('MT-25 | 2026-04-16 | Terreno\nPartida: P001\nSe registraron 38 m² instalados.').toString('base64'),
      },
    })
    assert.equal(medicion.registros[0].datos.hechos[0].campo, 'instalado')
    const actas = await post('agentes', {
      ...ctx, accion: 'acta', cursor: medicion.cursor, corte: '2026-04-16',
      archivo: {
        nombre: 'medicion.txt',
        base64: Buffer.from('D04 | 2026-04-16 | Terreno\nPartida vinculada: P001\nMedición pendiente del sector este.').toString('base64'),
      },
    })
    const acta = actas.registros[0]
    const instalada = medicion.registros[0]
    const terreno = {
      partida: 'P001',
      mediciones: [
        { indicador: 'instalado', partida: 'P001', unidad: 'm²', valor: 38, corte: '2026-04-16',
          fuente: { tipo: 'acta', evento: instalada.id, folio: 'MT-25', ref: 'F3' } },
        { indicador: 'validado', partida: 'P001', unidad: 'm²', valor: 0, corte: null,
          fuente: { tipo: 'programa' } },
      ],
      sin_respaldo: ['pagado'],
      conflictos_medicion: [{ indicador: 'declarado', unidad: 'm²', corte: '2026-04-16' }],
    }
    assert.equal(acta.consultables, 1)
    assert.equal(acta.datos.hechos.length, 0)
    const permisos = []
    await p.route(agentes, r => {
      assert.equal(r.request().postDataJSON().accion, 'ver')
      return r.fulfill({ json: { ...actas, proveedores: [{id:'sintetico', modelo:'ensayo'}] } })
    })
    await p.route(eventos, async r => {
      const datos = r.request().postDataJSON()
      assert.equal(datos.id, v.id)
      assert.equal(datos.accion, 'chat')
      assert.equal(datos.consentimiento, true)
      assert.equal(datos.proveedor, 'sintetico')
      assert.equal(datos.partida, 'P001')
      permisos.push(datos.compartir_texto)
      actas.chat = [{
        id: 18 + permisos.length, pregunta: datos.pregunta, conclusion: 'Revisa el sector este [E1]. **200000 CLP** de 5000000 CLP el 2027-02-17. Diferencia **200000** CLP y presupuesto CLP **5000000**.',
        nativo: true, revision: v.revision, cursor: actas.cursor, proveedor: 'sintetico',
        llamadas: [], referencias: datos.compartir_texto ? ['E1'] : ['E1', 'E2'],
        suficiencia: datos.compartir_texto ? [
          { id: 'O1', objetivo: 'Avance instalado', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] },
          { id: 'O2', objetivo: 'Medición por sector', estado: 'solo_cita', detalle: 'Fuente citada', referencias: ['E1'] },
        ] : [],
        pasos: datos.compartir_texto ? [
          { rol: 'consultar_terreno', referencia: 'E1', dato: JSON.stringify({ R04: terreno }) },
          { rol: 'consultar_administracion', referencia: 'E2', dato: JSON.stringify({ T06: {
            moneda: 'CLP', partida: 'P01', corte: '2026-04-15', presupuesto_clp: 5000000,
            ac_clp: 2200000, etc_clp: 3000000, eac_clp: 5200000, desvio_clp: 200000, utilidad_clp: 0,
          } }) },
        ] : [{
          rol: 'conciliar_estado_pago', referencia: 'E1',
          dato: JSON.stringify({ EP: {
            estado: 'conciliado', solicitud: 'EP-3', subcontrato: 'SC-15', corte: '2026-04-16',
            unidad: 'm²', contrato_clp: 400000, cantidad_contratada: 100, precio_unitario_clp: 4000,
            cantidad_aceptada: 40, aceptado_clp: 160000, pagado_clp: 100000, saldo_clp: 60000,
            cobro_clp: 90000, respaldado_clp: 60000, expuesto_clp: 30000,
            sin_transferencia: true,
            fuentes: { contrato: {folio:'C1'}, aceptacion_ito_firmada: {folio:'M2'}, abono: {folio:'T1'},
              criterio: {folio:'C2'}, solicitud: {folio:'S1'}, sin_transferencia: {folio:'T1'} },
          }}),
        }, {
          rol: 'conciliar_inventario', referencia: 'E2',
          dato: JSON.stringify({ INV: {
            estado: 'conciliado', partida: 'P001', corte: '2026-04-16', unidad: 'm²', nc: 'NC-10',
            saldo_inicial: 0, recibido: 120, patio: 20, incorporado: 80, merma_admisible: 2, previsto: 82,
            salida_patio: 100, exceso_inicial: 18, adicional: 8, segregado: 1, pendiente_antes_traslados: 9,
            traslado_conciliado: 6, pendiente: 3, precio_unitario_clp: 12000, exceso_inicial_clp: 216000,
            pendiente_clp: 36000, alertas: ['Diferencia abierta.'],
            guias: { 'GD-55': {cantidad:6, estado:'recibida'}, 'GD-56': {cantidad:2, estado:'sin_acuse'} },
            fuentes: { recepcion: {folio:'D1'}, patio: {folio:'D2'}, cubicacion: {folio:'D3'},
              adicional: {folio:'D4'}, segregacion: {folio:'D5'}, criterio: {folio:'D6'}, precio: {folio:'D7'},
              'salida_GD-55': {folio:'S1'}, 'acuse_GD-55': {folio:'A1'}, 'salida_GD-56': {folio:'S2'},
              recuento: {folio:'R3'} },
          }}),
        }],
        citas_actas: datos.compartir_texto ? [
          {acta: acta.id, folio: 'D04', ref: 'F3', cita: 'E1'},
          {acta: instalada.id, folio: 'MT-25', ref: 'F3', cita: 'E1'},
        ] : [],
      }]
      const resultado = {
        tipo:'resultado', cuenta_activa:datos.cuenta_activa, obra:v.id, revision:v.revision,
        cursor:actas.cursor, partida:'P001', chat:actas.chat,
      }
      return r.fulfill({ contentType:'application/x-ndjson', body:JSON.stringify(resultado)+'\n' })
    })
    await p.reload()
    await abrir('Proyecto Norte')
    await clic('Actas')
    await p.getByText('Sin hechos comparables para esta partida.').waitFor()
    const origenMedicion = p.locator('article').filter({ hasText: 'avance.txt' })
    await origenMedicion.getByText('Lectura documental (1)').click()
    await origenMedicion.getByText('MT-25, F3, P001').waitFor()
    await origenMedicion.getByText('Avance instalado (38 m²)').waitFor()
    await ancho()
    await clic('Consultar')
    const permiso = p.getByRole('checkbox', { name: /Compartir fragmentos/ })
    assert(!(await permiso.isChecked()))
    await p.locator('[name=pregunta]').fill('Consulta el acta')
    await p.route(eventos, falloProxy, { times: 1 })
    await clic('Consultar Estructura')
    await p.locator('.ao [role=alert]').filter({ hasText: /El servidor no pudo confirmar/ }).waitFor()
    assert.equal(await p.locator('[name=pregunta]').inputValue(), 'Consulta el acta')
    assert.doesNotMatch(await p.locator('.ao').innerText(), /Unexpected token|Bad Gateway/)
    assert(await boton('Consultar Estructura').isDisabled())
    await esperar('Actualizar')
    assert.equal(await p.locator('[name=pregunta]').inputValue(), 'Consulta el acta')
    await permiso.check()
    await esperar('Consultar Estructura')
    assert(!(await permiso.isChecked()))
    const mensaje = p.locator('.ch-texto:visible').filter({ hasText: 'Revisa el sector este.' }).first()
    await mensaje.waitFor()
    assert.deepEqual(await mensaje.locator('strong').allInnerTexts(), ['$200.000', '$200.000', '$5.000.000'])
    assert.match(await mensaje.innerText(), /\$200\.000 de \$5\.000\.000 el 17 feb 2027/)
    assert.doesNotMatch(await mensaje.innerText(), /\*\*|CLP/)
    const turno = p.locator('article').filter({ hasText: 'Revisa el sector este.' })
    const detalles = turno.getByRole('button', { name: 'Ver detalles', exact: true })
    await turno.getByText('Hay interpretaciones sin verificar').waitFor()
    assert.doesNotMatch(await turno.innerText(), /D04|MT-25|\[E1\]/)
    await detalles.press('Enter')
    await turno.getByText('Objetivos con respaldo (1 de 2)').waitFor()
    const citas = turno.getByRole('region', { name: 'Actas citadas' })
    const sector = citas.locator('summary').filter({ hasText: 'Folio D04' })
    const avance = citas.locator('summary').filter({ hasText: 'Folio MT-25' })
    assert.equal(await citas.getByText('Referencia E1').count(), 2)
    await sector.press('Enter')
    await citas.getByText('Medición pendiente del sector este.').waitFor()
    assert.doesNotMatch(await citas.innerText(), /38 m²/)
    await sector.press('Enter')
    await avance.press('Enter')
    await citas.getByText('Se registraron 38 m² instalados.').waitFor()
    assert.doesNotMatch(await citas.innerText(), /sector este/)
    await turno.getByText('Fuentes y ejecución').click()
    const medidas = turno.locator('.ao-terreno')
    const original = medidas.getByText('Registro original de Terreno')
    await original.click()
    assert.match(await medidas.innerText(), /"R04"/)
    await original.click()
    assert.match(await medidas.innerText(), /Acta MT-25, F3/)
    assert.match(await medidas.innerText(), /Programa/)
    assert.match(await medidas.innerText(), /Mediciones en conflicto/)
    assert.match(await medidas.innerText(), /Sin respaldo.*pagado/)
    assert.doesNotMatch(await turno.innerText(), /"R04"|consultar_terreno/)
    const costos = turno.locator('.ch-evidencia').filter({ hasText: 'Costo pendiente' })
    for (const [nombre, monto] of [
      ['Presupuesto de la partida', '$5.000.000'], ['Costo real', '$2.200.000'],
      ['Costo pendiente', '$3.000.000'], ['Costo final proyectado', '$5.200.000'],
      ['Desvío sobre el presupuesto', '+$200.000'], ['Utilidad de la obra', '$0'],
    ]) {
      assert.equal(await costos.locator('div').filter({ hasText: nombre }).locator('dd').innerText(), monto)
    }
    const registro = turno.getByText('Registro original de Administración')
    assert.doesNotMatch(await turno.innerText(), /"T06"/)
    await registro.click()
    assert.match(await turno.innerText(), /"eac_clp":5200000/)
    await registro.click()
    for (const width of [1280, 768, 320, 375]) {
      await p.setViewportSize({ width, height: 812 })
      await ancho()
      assert(await turno.evaluate(el => el.scrollWidth <= el.clientWidth))
      assert(await costos.locator('dt, dd').evaluateAll(celdas => celdas.every(celda => {
        const rango = document.createRange()
        return [...celda.textContent.matchAll(/\S+/g)].every(palabra => {
          rango.setStart(celda.firstChild, palabra.index)
          rango.setEnd(celda.firstChild, palabra.index + palabra[0].length)
          const lineas = Array.from(rango.getClientRects(), r => r.top)
          return Math.max(...lineas) - Math.min(...lineas) < 2
        })
      })), 'Etiquetas de costos e importes sin palabras partidas')
      if (process.env.CAPTURA_18) {
        const path = require('node:path')
        await turno.screenshot({ path: path.join(path.dirname(process.env.CAPTURA_18), 'citas-' + width + '.png') })
      }
    }
    await avance.press('Escape')
    assert(await detalles.evaluate(el => el === document.activeElement))
    assert.equal(await citas.count(), 0)
    await p.locator('[name=pregunta]').fill('Consulta la partida')
    await esperar('Consultar Estructura')
    assert.deepEqual(permisos, [true, false])
    await detalles.click()
    assert.equal(await citas.count(), 0)
    const pago = p.locator('.ao-pago')
    await pago.getByText('Aceptación ITO (M2)').waitFor()
    await pago.getByText(/Tesorería confirma.*no se ha transferido \(T1\)/).waitFor()
    assert.match(await pago.innerText(), /\$90\.000 − \$60\.000 = \$30\.000/)
    assert.match(await pago.innerText(), /requiere autorización humana/)
    const inventario = p.locator('.ao-inventario')
    await inventario.getByText('GD-55 · Salida S1 · Acuse A1').waitFor()
    await inventario.getByText('2 m² · Sin acuse').waitFor()
    assert.match(await inventario.innerText(), /9 − 6 = 3 m²/)
    assert.match(await inventario.innerText(), /3 × \$12\.000 = \$36\.000/)
    assert.match(await inventario.innerText(), /Diferencia abierta/)
    await ancho()
    assert.ok(await pago.evaluate((el) => el.scrollWidth <= el.clientWidth))
    if (process.env.CAPTURA_18) {
      const path = require('node:path')
      await pago.screenshot({ path: path.join(path.dirname(process.env.CAPTURA_18), 'conciliacion-pago.png') })
    }
    // Un código de partida también puede ser el identificador de un objetivo.
    actas.chat = [{ ...actas.chat[0], pregunta: 'Verificar avance de O1', parcial: 'cita_invalida',
      conclusion: 'O1 · Con respaldo [E1]\nO1 · 2026-04-16 · instalado · 38 · m² [E1]',
      suficiencia: [{ id: 'O1', objetivo: 'Avance', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] }],
      pasos: [], citas_actas: [{ acta: instalada.id, folio: 'MT-25', ref: 'F99', cita: 'E1' }],
    }]
    await p.reload()
    await abrir('Proyecto Norte')
    const anterior = p.locator('article').filter({ hasText: 'Verificar avance de O1' })
    await anterior.getByText('No se pudieron verificar todas las citas').waitFor()
    assert.match(await anterior.innerText(), /O1 · 16 abr 2026 · instalado · 38 · m²/)
    assert.doesNotMatch(await anterior.innerText(), /O1 · Con respaldo/)
    await anterior.getByRole('button', { name: 'Ver detalles' }).click()
    await anterior.getByText(/Párrafo no disponible/).waitFor()
    assert.equal(await anterior.locator('blockquote').count(), 0)
    assert.deepEqual(permisos, [true, false])
    actas.chat = [{ ...actas.chat[0], pregunta: 'Revisar objetivos del corte',
      conclusion: 'Investigación parcial. Revisa los resultados por objetivo.\nO1 · Con respaldo [E1]',
      parcial: 'tiempo', citas_actas: [],
    }]
    await p.reload()
    await abrir('Proyecto Norte')
    const parcial = p.locator('article').filter({ hasText: 'Revisar objetivos del corte' })
    await parcial.getByText(/Hay información verificada/).waitFor()
    assert.doesNotMatch(await parcial.innerText(), /No pude verificar|O1 · Con respaldo/)
    await parcial.getByRole('button', { name: 'Ver detalles' }).click()
    await parcial.getByText('Objetivos con respaldo (1 de 1)').waitFor()
    console.log('✓ Dos folios por referencia, permiso por turno y cita ausente sin sustitución')
    // El servidor puede pedir una aclaración aunque haya cubierto el plan inicial.
    const pasoParte = (referencia, PP) => ({
      rol: 'consultar_parte_personal', referencia, dato: JSON.stringify({ PP }),
    })
    actas.chat = [{
      ...actas.chat[0], pregunta: 'Compara las horas de dos semanas', parcial: 'fuentes',
      conclusion: '¿Qué segunda semana quieres consultar?', aclaracion: true, citas_actas: [],
      llamadas: [{ modelo: 'Prueba A', tokens: null }, { modelo: 'Prueba B', tokens: 0 }],
      suficiencia: [{ id: 'O1', objetivo: 'Consultar el parte', estado: 'confirmada', detalle: 'Con respaldo', referencias: ['E1'] }],
      pasos: [
        pasoParte('E1', { tipo: 'parte_personal', partida: 'P001', corte: '2026-05-26', vigencia: 'historica',
          equipo: 'Q01', horas_turno: 164, unidad: 'horas', fuentes: { parte: { folio: 'D13', evento: 17, ref: 'F4' } } }),
        pasoParte('E2', { falta: 'Sin ficha en la fecha solicitada.' }),
        pasoParte('E3', { estado: 'contradiccion' }),
      ],
    }]
    await p.reload()
    await abrir('Proyecto Norte')
    const semana = p.locator('article').filter({ hasText: 'Compara las horas de dos semanas' })
    await semana.getByRole('button', { name: 'Ver detalles' }).click()
    await semana.getByText('Objetivos del plan con respaldo (1 de 1)').waitFor()
    assert.match(await semana.innerText(), /queda parte de la consulta por verificar/)
    await semana.getByText('Fuentes y ejecución').click()
    await semana.getByText('Prueba A (Tokens sin informar)').waitFor()
    await semana.getByText('Prueba B (0 tokens)').waitFor()
    await semana.getByText('Equipo Q01').waitFor()
    assert.match(await semana.innerText(), /164 horas/)
    assert.match(await semana.innerText(), /26 may 2026/)
    assert.match(await semana.innerText(), /D13, F4/)
    assert.match(await semana.innerText(), /Sin ficha en la fecha solicitada/)
    assert.match(await semana.innerText(), /Hay más de un registro semanal/)
    assert.doesNotMatch(await semana.innerText(), /"PP"|consultar_parte_personal|Actas citadas/)
    await semana.getByText('Registro original del parte').first().press('Enter')
    assert.match(await semana.innerText(), /"horas_turno":164/)
    await ancho()
    console.log('✓ Parte semanal, falta de ficha y conflicto sin atribuir citas ni dar por cerrada la consulta')
    assert.deepEqual(errores, [])
    console.log(
      'PR 18 OK · dos obras P001 aisladas · contraste 8/12 por fecha · sin proveedor · gemelos · promesas · memoria y cursor · foco y borrador en conflicto · perfil lector · 375 y 1280 px',
    )
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
