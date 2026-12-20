import { useEffect, useState } from 'react'
import { gestionar } from './carteraDatos'
import { Consistencia } from './Consistencia'
import { nombreAgente } from './secciones'
import './configuracion-ia.css'

type Perfil = {
  habilitado: boolean
  base: string
  modelo: string
  revision: number
  personalizada: boolean
  origen: string
  configurada: boolean
  json: boolean
  limitar_tokens: boolean
}

export function ConfiguracionIA({ guardado }: { guardado: () => void }) {
  const [actual, establecer] = useState<Perfil>()
  const [base, url] = useState('')
  const [modelo, elegir] = useState('')
  const [bearer, clave] = useState('')
  const [modelos, listar] = useState<string[]>([])
  const [json, formato] = useState(true)
  const [limitar, limite] = useState(true)
  const [tarea, esperar] = useState('')
  const [aviso, informar] = useState('')
  const [error, fallo] = useState('')

  function cargar(p: Perfil) {
    establecer(p)
    url(p.base || '')
    elegir(p.modelo || '')
    clave('')
    listar([])
    formato(p.json)
    limite(p.limitar_tokens)
  }
  useEffect(() => {
    let vigente = true
    gestionar<Perfil>('ia', { accion: 'ver' })
      .then(p => { if (vigente) cargar(p) })
      .catch(() => { if (vigente) fallo('No se pudo leer la configuración.') })
    return () => { vigente = false }
  }, [])

  async function ejecutar(accion: 'modelos' | 'probar' | 'guardar' | 'restaurar') {
    if (!actual || tarea) return
    if (accion === 'restaurar' && !confirm('¿Eliminar la configuración guardada y volver a la del servidor?')) return
    esperar(accion)
    fallo('')
    informar('')
    const datos = { accion, revision: actual.revision, base: base.trim(), modelo: modelo.trim(),
      bearer, json, limitar_tokens: limitar }
    try {
      if (accion === 'modelos') {
        const r = await gestionar<{ modelos: string[] }>('ia', datos)
        listar(r.modelos)
        informar('Catálogo recibido. Selecciona un modelo de chat o escribe su identificador.')
      } else if (accion === 'probar') {
        await gestionar('ia', datos)
        informar('Prueba correcta. ' + modelo + ' respondió correctamente. La configuración activa sigue igual.')
      } else {
        const r = await gestionar<Perfil>('ia', accion === 'restaurar' ? { accion, revision: actual.revision } : datos)
        cargar(r)
        guardado()
        informar(accion === 'guardar' ? 'Configuración guardada para las próximas consultas.' : 'Configuración inicial restaurada.')
      }
    } catch (e) {
      fallo(e instanceof Error ? e.message : 'No se completó la operación.')
    } finally {
      esperar('')
    }
  }
  const misma = actual && actual.base === base.trim()
  return (
    <section className="ia-config">
      <div className="ct-titulo"><div><h1>Configuración de OdinIA</h1></div></div>
      {!actual ? <p role="status">{error || 'Consultando configuración…'}</p> : !actual.habilitado ?
        <p>Servidor en modo local. Inícialo con <code>--habilitar-proveedor</code> para conectar una API.</p> :
        <div className="ia-columnas">
          <fieldset disabled={!!tarea} onChange={() => { informar(''); fallo('') }}>
            <h2>Proveedor de IA</h2>
            <label>URL base de la API
              <input type="url" autoComplete="off" placeholder="https://api.example.com/v1" value={base}
                onChange={e => { url(e.target.value); clave(''); listar([]); elegir('') }} />
            </label>
            <label>Clave de acceso
              <input type="password" autoComplete="new-password" spellCheck={false} aria-describedby="ayuda-clave-ia" value={bearer}
                placeholder={misma && actual.configurada ? '••••••••  Conservar credencial' : 'Pega el token de la API'}
                onChange={e => { clave(e.target.value); listar([]) }} />
            </label>
            <small id="ayuda-clave-ia">{misma && actual.configurada ? 'Deja el campo vacío para conservar la clave actual.' :
              'Al cambiar de API debes introducir otra credencial. Es opcional en localhost.'}</small>
            <div className="ia-modelo">
              <label>Modelo
                <input autoComplete="off" spellCheck={false} value={modelo} placeholder="Identificador del modelo"
                  onChange={e => elegir(e.target.value)} />
              </label>
              <button type="button" className="vbtn" disabled={!base.trim()} onClick={() => ejecutar('modelos')}>
                {tarea === 'modelos' ? 'Consultando…' : 'Cargar modelos'}
              </button>
            </div>
            {modelos.length > 0 && <label>Modelos disponibles ({modelos.length})
              <select value={modelos.includes(modelo) ? modelo : ''} onChange={e => elegir(e.target.value)}>
                <option value="" disabled>Seleccionar modelo</option>
                {modelos.map(m => <option key={m} value={m}>{m}</option>)}
              </select>
            </label>}
            <details><summary>Compatibilidad con OpenAI /v1</summary>
              <label><input type="checkbox" checked={json} onChange={e => formato(e.target.checked)} /> Solicitar respuesta JSON</label>
              <label><input type="checkbox" checked={limitar} onChange={e => limite(e.target.checked)} /> Enviar límite de tokens</label>
            </details>
            <small>La prueba usa una llamada al modelo sin datos de obra. Puede generar un costo.</small>
            {error && <p role="alert">{error}</p>}
            {aviso && <p role="status">{aviso}</p>}
            <div className="ia-acciones">
              <button className="vbtn" type="button" disabled={!base.trim() || !modelo.trim()} onClick={() => ejecutar('probar')}>
                {tarea === 'probar' ? 'Probando…' : 'Probar conexión'}
              </button>
              <button className="vbtn primary" type="button" disabled={!base.trim() || !modelo.trim()} onClick={() => ejecutar('guardar')}>
                {tarea === 'guardar' ? 'Guardando…' : 'Guardar y activar'}
              </button>
            </div>
          </fieldset>
          <aside>
            <h2>Configuración actual</h2>
            <dl>
              <dt>Modelo activo</dt><dd>{actual.modelo || 'Sin definir'}</dd>
              <dt>API</dt><dd>{actual.base || 'Sin definir'}</dd>
              <dt>Clave de acceso</dt><dd>{actual.configurada ? 'Configurada (' + actual.origen + ')' : 'Sin credencial'}</dd>
              <dt>Origen del perfil</dt><dd>{actual.personalizada ? 'Perfil personalizado del servidor' : 'Configuración del servidor'}</dd>
            </dl>
            <p>El modelo se usa en {nombreAgente}, el Controller y el análisis documental. Los cambios se aplican a todos los usuarios.</p>
            {actual.personalizada && <button type="button" className="vbtn" disabled={!!tarea} onClick={() => ejecutar('restaurar')}>Restaurar perfil inicial</button>}
          </aside>
        </div>}
      <Consistencia />
    </section>
  )
}
