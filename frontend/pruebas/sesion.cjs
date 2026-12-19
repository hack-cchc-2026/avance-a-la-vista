// Solo para servidores con base efímera de QA. Nunca crea una cuenta en la demo.
const assert = require('node:assert/strict')
const { randomUUID } = require('node:crypto')
async function acceso(contexto, url) {
  if (!/^http:\/\/127\.0\.0\.1:18\d{3}$/.test(url) || process.env.ENSAYO_TEMPORAL !== 'SI')
    throw Error('Se requiere un puerto de prueba')
  const api = contexto.request
  const base = url + '/api/gestion'
  const r = await api.get(base)
  const datos = await r.json()
  assert(datos.inicial || datos.yo, 'Se requiere una base temporal nueva.')
  if (datos.inicial) {
    const cred = { usuario: 'qa.v5', nombre: 'Ensayo funcional', clave: randomUUID() }
    assert.equal((await api.post(base + '/registro', { data: cred })).status(), 200)
    assert.equal((await api.post(base + '/demo', { data: {} })).status(), 200)
  }
  assert((await (await api.get(base)).json()).demo)
}
module.exports = { acceso }
