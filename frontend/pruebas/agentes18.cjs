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

async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const p = await browser.newPage({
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
      if (req.url() === agentes) {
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
          inicio: '2030-04-01',
          termino: '2030-05-01',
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
    const clic = async (name) => boton(name).click()
    const esperar = async (name, status = 200) => {
      const [r] = await Promise.all([p.waitForResponse((r) => r.url() === agentes), clic(name)])
      assert.equal(r.status(), status, name + ' · ' + r.status())
      await p.locator('.ao[aria-busy="false"]').waitFor()
      return r.json()
    }
    const abrir = async (nombre) => {
      await p
        .locator('.ct-fila')
        .filter({ hasText: nombre })
        .getByRole('button', { name: 'Controller', exact: true })
        .click()
      await p.locator('.ao[aria-busy="false"]').waitFor()
      await p.getByRole('heading', { name: nombre, exact: true }).waitFor()
    }
    const adjuntar = async (n, fecha = '2030-04-15') => {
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
    const distinto = await adjuntar(10, '2030-04-16')
    assert.equal(distinto.registros[0].datos.diferencias.length, 0)
    assert.equal(await contraste.count(), 1)
    await clic('Consultar')
    const ideas = p.getByRole('group', {name:'Preguntas de esta partida'}).getByRole('button')
    assert((await ideas.count()) > 0 && (await ideas.count()) <= 3)
    await ideas.first().click()
    assert.match(await p.locator('[name=pregunta]').inputValue(), /P001/)
    await p.locator('[name=pregunta]').fill('¿Qué contradicciones indican las actas?')
    await recuperarFoco()
    assert(await boton('Consultar P001').isDisabled())
    await p.getByText(/Sin proveedor de IA/).waitFor()
    assert.match(await p.locator('[name=pregunta]').inputValue(), /contradicciones/)
    p.once('dialog', (d) => d.accept())
    await clic('Gemelos')
    assert.equal(await p.locator('.ao article').count(), 4)
    await clic('Promesas')
    await p.locator('[name=responsable]').fill('Turno simulado')
    await p.locator('[name=meta]').fill('2030-04-13')
    await p.locator('[name=evidencia]').fill('Referencia simulada')
    const promesa = await esperar('Registrar promesa')
    assert(promesa.abierta.id)
    await p.locator('[name=estado]').selectOption('incumplida')
    await p.locator('[name=fecha]').fill('2030-04-15')
    await p.locator('[name=evidencia]').fill('Control simulado')
    assert.equal((await esperar('Guardar verificación')).abierta, null)
    await clic('Memoria')
    await contraste.waitFor()
    await ancho()
    await clic('← Mis obras')
    await abrir('Proyecto Sur')
    assert.equal(await p.locator('.ao article').count(), 0)
    await clic('Actas')
    await p.getByText('Sin actas para P001.').waitFor()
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
      meta: '2030-04-14',
      responsable: 'Equipo sur',
      evidencia: 'Fuente QA',
    })
    await clic('Actas')
    await p.locator('[name=corte]').fill('2030-04-16')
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
      ...ctx, accion: 'acta', cursor: origen.cursor, corte: '2030-04-16',
      archivo: {
        nombre: 'avance.txt',
        base64: Buffer.from('MT-25 | 2030-04-16 | Terreno\nPartida: P001\nSe registraron 38 m² instalados.').toString('base64'),
      },
    })
    assert.equal(medicion.registros[0].datos.hechos[0].campo, 'instalado')
    const actas = await post('agentes', {
      ...ctx, accion: 'acta', cursor: medicion.cursor, corte: '2030-04-16',
      archivo: {
        nombre: 'medicion.txt',
        base64: Buffer.from('D04 | 2030-04-16 | Terreno\nPartida vinculada: P001\nMedición pendiente del sector este.').toString('base64'),
      },
    })
    const acta = actas.registros[0]
    assert.equal(acta.consultables, 1)
    assert.equal(acta.datos.hechos.length, 0)
    const permisos = []
    await p.route(agentes, async r => {
      const datos = r.request().postDataJSON()
      assert.equal(datos.id, v.id)
      if (datos.accion === 'chat') {
        permisos.push(datos.compartir_texto)
        actas.chat = [{
          id: 19, pregunta: datos.pregunta, conclusion: 'Revisa el sector este [E1].',
          nativo: true, revision: v.revision, cursor: actas.cursor, proveedor: 'sintetico',
          llamadas: [], referencias: datos.compartir_texto ? ['E1'] : ['E1', 'E2'],
          pasos: datos.compartir_texto ? [] : [{
            rol: 'conciliar_estado_pago', referencia: 'E1',
            dato: JSON.stringify({ EP: {
              estado: 'conciliado', solicitud: 'EP-3', subcontrato: 'SC-15', corte: '2030-04-16',
              unidad: 'm²', contrato_clp: 400000, cantidad_contratada: 100, precio_unitario_clp: 4000,
              cantidad_aceptada: 40, aceptado_clp: 160000, pagado_clp: 100000, saldo_clp: 60000,
              cobro_clp: 90000, respaldado_clp: 60000, expuesto_clp: 30000,
              fuentes: { contrato: {folio:'C1'}, aceptacion_ito_firmada: {folio:'M2'}, abono: {folio:'T1'},
                criterio: {folio:'C2'}, solicitud: {folio:'S1'} },
            }}),
          }, {
            rol: 'conciliar_inventario', referencia: 'E2',
            dato: JSON.stringify({ INV: {
              estado: 'conciliado', partida: 'P001', corte: '2030-04-16', unidad: 'm²', nc: 'NC-10',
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
          citas_actas: datos.compartir_texto ? [{acta: acta.id, folio: 'D04', ref: 'F3', cita: 'E1'}] : [],
        }]
      } else assert.equal(datos.accion, 'ver')
      return r.fulfill({ json: { ...actas, proveedores: [{id:'sintetico', modelo:'ensayo'}] } })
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
    await p.route(agentes, falloProxy, { times: 1 })
    await clic('Consultar P001')
    await p.locator('.ao [role=alert]').filter({ hasText: /El servidor no pudo confirmar/ }).waitFor()
    assert.equal(await p.locator('[name=pregunta]').inputValue(), 'Consulta el acta')
    assert.doesNotMatch(await p.locator('.ao').innerText(), /Unexpected token|Bad Gateway/)
    await permiso.check()
    await esperar('Consultar P001')
    assert(!(await permiso.isChecked()))
    await p.getByText('Revisa el sector este.', { exact: true }).waitFor()
    await p.getByRole('button', { name: 'Ver detalles', exact: true }).click()
    await p.locator('summary').filter({ hasText: '[E1] Ver D04, F3' }).click()
    await p.getByText('Medición pendiente del sector este.').waitFor()
    await p.setViewportSize({ width: 375, height: 812 })
    await ancho()
    await p.locator('[name=pregunta]').fill('Consulta la partida')
    await esperar('Consultar P001')
    assert.deepEqual(permisos, [true, false])
    const pago = p.locator('.ao-pago')
    await pago.getByText('Aceptación ITO (M2)').waitFor()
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
    console.log('✓ Acta sin hechos, permiso de un turno y cita navegable')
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
