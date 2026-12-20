const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { randomUUID } = require('node:crypto')
const path = require('node:path')
const os = require('node:os')

// Solo se simula la respuesta previa del modelo en el ensayo efímero de agentes18.
// Toda la selección, autorización y revisión usa el servidor real de la prueba.
function turnoSintetico(usuario, v) {
  const carpeta = process.argv[2]
  assert.equal(process.env.ENSAYO_TEMPORAL, 'SI')
  assert.equal(path.dirname(carpeta), os.tmpdir())
  assert.match(path.basename(carpeta), /^odinia-agentes18-[a-zA-Z0-9]+$/)
  const turno = {
    pregunta: '¿Cuántas personas registró el acta del día 16?',
    conclusion: 'Terreno confirma 6 personas. El dato corresponde al turno de mañana.',
    nativo: true,
    revision: v.revision,
    cursor: v.cursor,
    proveedor: 'sintetico',
    pasos: [],
    llamadas: [],
  }
  execFileSync(process.env.PYTHON || 'python3', ['-B', '-c', `
import json, sqlite3, sys
usuario, obra, partida, turno = json.load(sys.stdin)
with sqlite3.connect("file:ensayo.sqlite3.gestion.sqlite3?mode=rw", uri=True) as db:
    uid, = db.execute("SELECT id FROM cuentas WHERE usuario=?", (usuario,)).fetchone()
    db.execute("INSERT INTO dialogos(obra,cuenta,partida,turno) VALUES(?,?,?,?)",
        (obra, uid, partida, json.dumps(turno)))
`], { cwd: carpeta, input: JSON.stringify([usuario, v.id, v.partida, turno]) })
}

module.exports = async function correcciones({ p, admin, post, abrir, esperar, clic, boton, ancho, norte }) {
  const editor = { usuario: 'qa.autor', clave: randomUUID() }
  const entrar = async (cuenta) => {
    await post('salir', {})
    await post('entrar', cuenta)
    await p.reload()
  }
  const ver = () => post('agentes', {
    accion: 'ver', id: norte.id, partida: norte.partida, revision: norte.revision,
  })
  await entrar(admin)
  await post('usuario', { ...editor, nombre: 'Autor', rol: 'editor', activa: true, obras: [norte.id] })
  await entrar(editor)
  const v = await ver()
  turnoSintetico(editor.usuario, v)
  await abrir('Proyecto Norte')
  await p.locator('.ao-formato summary').click()
  const borrador = '¿Qué sabemos del turno?'
  await p.locator('[name=pregunta]').fill(borrador)
  assert.equal((await esperar('Detallado')).preferencia.formato, 'detallado')
  assert.equal(await p.locator('[name=pregunta]').inputValue(), borrador)
  assert.equal((await esperar('Borrar preferencia')).preferencia, null)
  assert.equal((await esperar('Breve')).preferencia.formato, 'breve')
  await ancho()
  p.once('dialog', (d) => d.accept())
  const proponer = async (corte) => {
    await clic('Corregir respuesta')
    const extracto = p.locator('[name=afirmacion]')
    await extracto.fill('Frase que no pertenece al turno')
    assert(await boton('Guardar corrección privada').isDisabled())
    await clic('Restaurar texto')
    assert.match(await extracto.inputValue(), /mañana/)
    await extracto.focus()
    await extracto.press('Control+Home')
    for (let i = 0; i < 4; i++) await extracto.press('Control+Shift+ArrowRight')
    await clic('Usar selección')
    assert.match(await extracto.inputValue(), /^Terreno confirma 6 personas\.?$/)
    await p.locator('[name=motivo]').selectOption('fuente_omitida')
    const indice = v.fuentesCorreccion.findIndex((f) => f.corte === corte && f.campo === 'personal')
    assert(indice >= 0)
    await p.getByLabel('Fuente de la corrección').selectOption(String(indice))
    await p.locator('.ao-propuesta blockquote').getByText(/Terreno confirma/).waitFor()
    await ancho()
    if (process.env.CAPTURA_18 && corte === '2030-04-16')
      await p.screenshot({ path: path.join(path.dirname(process.env.CAPTURA_18), 'correccion-ag19.png'), fullPage: true })
    const resultado = await esperar('Guardar corrección privada')
    assert.equal(resultado.cursor, v.cursor)
    assert.equal(resultado.correcciones.length, 1)
    return resultado.correcciones[0]
  }
  assert.equal((await proponer('2030-04-16')).estado, 'privada')
  await entrar(admin)
  const sinAcceso = await ver()
  assert.equal(sinAcceso.correcciones.length, 0)
  assert.equal(sinAcceso.preferencia, null)
  assert.equal(sinAcceso.chat.length, 0)
  await entrar(editor)
  await abrir('Proyecto Norte')
  await p.locator('.ao article small').filter({ hasText: 'excluye esta respuesta' }).waitFor()
  await clic('Correcciones')
  p.once('dialog', (d) => d.dismiss())
  await clic('Enviar a revisión')
  assert.equal((await ver()).correcciones[0].estado, 'privada')
  p.once('dialog', (d) => d.accept())
  assert.equal((await esperar('Enviar a revisión')).correcciones[0].estado, 'en_revision')
  assert.equal(await boton('Validar corrección').count(), 0)
  await entrar(admin)
  await abrir('Proyecto Norte')
  await clic('Correcciones')
  await p.getByText('En revisión', { exact: true }).waitFor()
  assert.doesNotMatch(await p.locator('.ao-revision').innerText(), /mañana|qa\.autor/)
  await ancho()
  if (process.env.CAPTURA_18)
    await p.screenshot({ path: path.join(path.dirname(process.env.CAPTURA_18), 'revision-ag19.png'), fullPage: true })
  const revisada = (await esperar('Validar corrección')).correcciones[0]
  assert.equal(revisada.estado, 'validada')
  assert(!('turno' in revisada))
  await esperar('Revocar validación')
  await entrar(editor)
  await abrir('Proyecto Norte')
  await clic('Correcciones')
  await p.getByText('Validación revocada', { exact: true }).waitFor()
  p.once('dialog', (d) => d.accept())
  assert.equal((await esperar('Borrar corrección')).correcciones.length, 0)
  await clic('Ir a mis consultas')
  await p.setViewportSize({ width: 1280, height: 850 })
  assert.equal((await proponer('2030-04-15')).estado, 'conflicto')
  await p.getByText('Fuentes en conflicto', { exact: true }).waitFor()
  assert.equal(await boton('Enviar a revisión').count(), 0)
  await clic('Revisar actas')
  await p.locator('.ao-contraste').waitFor()
  console.log('✓ Corrección privada, preferencia por cuenta, revisión de extracto, revocación y conflicto')
}
