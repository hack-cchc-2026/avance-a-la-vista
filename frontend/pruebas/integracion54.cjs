const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')
const { acceso } = require('./sesion.cjs')
const base = process.env.PANEL_TEST
assert.equal(base, 'http://127.0.0.1:18902')
assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
const api = base + '/api/gestion'
async function probar() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const contexto = await browser.newContext({
      colorScheme: process.env.PANEL_TEMA,
      locale: 'es-CL',
      viewport: { width: 1360, height: 850 },
      reducedMotion: 'reduce',
    })
    const p = await contexto.newPage()
    p.setDefaultTimeout(8500)
    const errores = []
    p.on('pageerror', (e) => errores.push(e.message))
    await p.route('**/*', (r) => {
      const url = r.request().url()
      if (!url.startsWith(base + '/') || url.includes('/chat/eventos')) {
        errores.push('Salida no permitida')
        return r.abort()
      }
      return r.continue()
    })
    const btn = (name) => p.getByRole('button', { name, exact: true })
    const clic = (name) => btn(name).click()
    const campo = (k) => p.locator('[name="' + k + '"]')
    const foto = async (nombre, width = 1360) => {
      await p.setViewportSize({ width, height: width === 390 ? 844 : 850 })
      await p.evaluate(() => document.fonts.ready)
      assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), nombre)
      await p.screenshot({
        path: path.join(process.env.GUIA, '54-' + nombre + '.png'),
        fullPage: true,
      })
    }
    const post = async (ruta, data) => {
      const r = await contexto.request.post(api + '/' + ruta, { data })
      assert.equal(r.status(), 200, ruta)
      return r.json()
    }
    const envio = async (nombre, ruta = 'agentes') => {
      const [r] = await Promise.all([p.waitForResponse(api + '/' + ruta), clic(nombre)])
      const datos = await r.json()
      assert.equal(r.status(), 200, nombre + ' ' + (datos.error || ''))
      if (ruta === 'agentes') await p.locator('.ao[aria-busy=false]').waitFor()
      return datos
    }
    const cartera = async () => (await (await contexto.request.get(api)).json()).obras
    const semana = async (id, escenario, n) =>
      post('semanal', {
        id,
        accion: 'cargar',
        revision: n,
        semana: n,
        csv: fs.readFileSync(
          path.resolve(
            __dirname,
            '../../pruebas/cortes-semanales/' + escenario + '-0' + n + '.example.csv'
          ),
          'utf8'
        ),
      })
    const acta = async (texto, fecha, n) => {
      await campo('corte').fill(fecha)
      await campo('archivo').setInputFiles({
        name: 'acta-' + n + '.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from(texto),
      })
      return envio('Archivar y contrastar')
    }
    await p.goto(base)
    await p.locator('.ct-vidrio img').first().waitFor()
    assert.equal(await p.locator('.ct-vidrio canvas').count(), 0)
    await p.addInitScript(() => {
      const getContext = HTMLCanvasElement.prototype.getContext
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type === 'webgl2' ? null : getContext.call(this, type, ...args)
      }
    })
    await p.emulateMedia({ reducedMotion: 'no-preference' })
    await p.reload()
    await p.locator('.ct-sello > div > img').waitFor()
    assert.equal(await p.locator('.ct-vidrio canvas').count(), 0)
    await p.emulateMedia({ reducedMotion: 'reduce' })
    await acceso(contexto, base)
    await p.goto(base + '/demo')
    await clic('Abrir Odin Agent')
    await p
      .getByRole('textbox', { name: 'Mensaje para Odin Agent' })
      .fill('¿Cuál es la utilidad proyectada?')
    assert(await p.getByRole('button', { name: 'Enviar', exact: true }).isDisabled())
    await p.getByText('Un administrador debe configurar la IA para habilitar Odin Agent.').waitFor()
    assert.equal(await p.locator('.b54-respuesta').count(), 0)
    console.log('✓ A6 · Sin proveedor no se genera un turno de chat')
    await p.goto(base)
    await clic('Importar CChC')
    await foto('plantillas', 390)
    for (const [k, nombre] of [['presupuesto', 'Descargar plantilla de presupuesto'], ['programa', 'Descargar ejemplo de carta Gantt']]) {
      const [descarga] = await Promise.all([
        p.waitForEvent('download'), p.getByRole('link', { name: nombre }).click(),
      ])
      assert.match(descarga.suggestedFilename(), /\.xlsx$/)
      await campo(k).setInputFiles(await descarga.path())
    }
    await envio('Ver vista previa', 'cchc')
    await p.getByRole('heading', {name: 'Centro vecinal', exact: true}).first().waitFor()
    assert.equal((await cartera()).length, 0)
    await clic('Cambiar archivos')
    await p.setViewportSize({ width: 1360, height: 850 })
    const [bueno, malo] = JSON.parse(
      execFileSync(
        process.env.PYTHON || 'python3',
        [
          '-B',
          '-c',
          'import test_cchc as t,json;print(json.dumps([t.archivos(), t.archivos(nombre="Otra")]))',
        ],
        { cwd: path.resolve(__dirname, '../../mvp'), encoding: 'utf8' }
      )
    )
    const cargar = (k, x) =>
      campo(k).setInputFiles({
        name: k + '.xlsx',
        mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        buffer: Buffer.from(x[k], 'base64'),
      })
    await cargar('presupuesto', bueno)
    await cargar('programa', malo)
    await clic('Ver vista previa')
    await p.getByRole('alert').filter({ hasText: 'obras distintas' }).waitFor()
    assert.equal((await cartera()).length, 0)
    await cargar('programa', bueno)
    await envio('Ver vista previa', 'cchc')
    await p.getByText('+1 UF', { exact: true }).waitFor()
    assert.equal((await cartera()).length, 0)
    await foto('conciliacion')
    await foto('conciliacion-movil', 390)
    await envio('Confirmar importación', 'cchc')
    await clic('Abrir obra')
    await clic('Editar ficha')
    await p.getByText(/Línea base CChC/).click()
    const [obra] = await cartera()
    assert.equal(obra.cchc.tareas.length, 2)
    assert.equal(await campo('desfase').nth(1).inputValue(), String(obra.partidas[1].desfase))
    await envio('Calcular impacto', 'calcular')
    await envio('Guardar obra', 'obra')
    const [guardada] = await cartera()
    assert.deepEqual(guardada.cchc, obra.cchc)
    assert.deepEqual(guardada.partidas, obra.partidas)
    console.log('✓ B1 · Dos archivos, bloqueo, conciliación, confirmación y desfases')
    const { id } = await post('semanal', { accion: 'crear', escenario: 'ruta' })
    for (const n of [1, 2]) await semana(id, 'ruta', n)
    await p.goto(base)
    await p
      .locator('.ct-fila[aria-labelledby="obra-' + id + '"]')
      .getByRole('button', { name: 'Ver evolución' })
      .click()
    await clic('Comparar alternativas')
    await p.locator('#iv-dias').fill('7')
    await p.locator('#iv-clp').fill('8019000')
    const r = await envio('Simular impacto', 'simular')
    assert.deepEqual([r.dias, r.utilidad, r.nuevas], [-5, -300000, ['EST']])
    await p.locator('summary').filter({ hasText: 'Autorizar intervención' }).click()
    await campo('responsable').fill('Control simulado')
    await campo('meta').fill('45')
    await campo('fecha').fill('2026-01-27')
    await clic('Aprobar y crear tarea')
    assert.equal((await post('ejecutivo', {})).obras.find((o) => o.id === id).tareas.length, 0)
    await campo('aprobar').check()
    await foto('aprobacion', 390)
    const { tarea } = await envio('Aprobar y crear tarea', 'decision')
    await clic('Revisar tarea')
    await p.locator('.ao-tabs').getByRole('button', { name: 'Actas', exact: true }).click()
    await p.getByText('Tarea #' + tarea + ' en Instalación eléctrica', { exact: true }).waitFor()
    const registro = await acta(
      'ELE. Avance validado 46 un.\nELE. Costo real 5888000 CLP.',
      '2026-01-27',
      1
    )
    await campo('acta').selectOption(String(registro.tareas[0].actas[0].acta))
    const cierre = await envio('Validar y cerrar tarea')
    assert.equal(cierre.tareas[0].cierre.datos.estado, 'cumplida')
    console.log('✓ B3 · Decisión explícita, control por acta y cierre')
    for (const n of [8, 12])
      await acta('ELE. Terreno confirma ' + n + ' personas.', '2026-01-28', n)
    await campo('destinatario').fill('Terreno')
    await campo('motivo').fill('Confirmar asistencia del turno')
    await foto('fuentes', 390)
    assert.equal((await envio('Solicitar evidencia')).conflictos[0].estado, 'solicitada')
    await campo('respaldo').fill('Folio de ensayo 34')
    await campo('motivo').fill('Ocho firmas de ingreso')
    assert.equal((await envio('Registrar resolución')).conflictos[0].estado, 'resuelta')
    await p.getByText('Historial de diferencias (1)').click()
    await foto('resolucion')
    console.log('✓ B2 · Actas 8 y 12, solicitud interna y resolución con respaldo')
    const otra = (await post('semanal', { accion: 'crear', escenario: 'recuperacion' })).id
    const promesas = async () => {
      await p.goto(base)
      await p
        .locator('.ct-fila[aria-labelledby="obra-' + otra + '"]')
        .getByRole('button', { name: 'Consultar a Odin Agent', exact: true })
        .click()
      await p.getByRole('combobox', { name: 'Partida', exact: true }).selectOption('EST')
      await p.locator('.ao-tabs').getByRole('button', { name: 'Promesas', exact: true }).click()
    }
    await semana(otra, 'recuperacion', 1)
    await promesas()
    await campo('responsable').fill('Jefatura')
    await campo('meta').fill('2026-02-03')
    await campo('humano_plazo').fill('0')
    await campo('evidencia').fill('Solicitud de ensayo 41')
    await campo('especialidad').selectOption('Estructuras')
    await campo('previo').fill('0.45')
    await campo('objetivo').fill('0.5')
    await campo('material').fill('Placas · 80 unidades')
    await campo('necesidad').fill('2026-01-19')
    const emision = await envio('Registrar promesa')
    assert.equal(emision.abierta.humano_plazo, 0)
    await semana(otra, 'recuperacion', 2)
    await promesas()
    await campo('produccion').fill('25')
    await campo('horas').fill('60')
    await p.locator('form[data-accion=productividad] input[name=evidencia]').fill('Parte 02')
    assert.equal((await envio('Verificar rendimiento')).registros[0].datos.estado, 'bajo meta')
    for (const [hito, dia] of [['despacho',15], ['recepcion_parcial',17], ['disponible',20]]) {
      await campo('hito').selectOption(hito)
      await campo('fecha_hito').fill('2026-01-' + dia)
      await campo('folio').fill('Acta ' + dia)
      if (dia === 20) await campo('total').check()
      const v = await envio('Registrar hito')
      assert.equal(v.indice.abastecimiento[0].cumple, dia === 20 ? false : null)
    }
    await p.getByText('Disponible con atraso de 1 día', {exact:true}).waitFor()
    await foto('abastecimiento',390)
    console.log('✓ B6 y B7 · rendimiento, despacho, recepción parcial y disponibilidad tardía')
    for (const n of [3, 4]) await semana(otra, 'recuperacion', n)
    await promesas()
    await campo('estado').selectOption('cumplida')
    await campo('fecha').fill('2026-02-03')
    await p.locator('form:not([data-accion]) input[name=evidencia]').fill('Acta de plazo')
    const resultado = await envio('Guardar verificación')
    assert.equal(resultado.indice.validacion.cobertura.humano, 1)
    assert.equal(resultado.indice.costo.verificadas, 0)
    await campo('real').fill('20650000')
    await p.locator('form[data-accion=costo_final] input[name=evidencia]').fill('Folio simulado')
    const costo = await envio('Verificar costo final')
    assert.equal(costo.registros[0].datos.desvio, 650000)
    assert.equal(costo.indice.costo.verificadas, 1)
    console.log('✓ B4 y B5 · 0 % humano, promesa cumplida y costo final sobre presupuesto')
    assert.deepEqual(errores, [])
  } finally {
    await browser.close()
  }
}
probar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
