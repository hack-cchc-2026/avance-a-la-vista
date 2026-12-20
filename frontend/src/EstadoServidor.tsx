import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { fetchPanel } from './sesion'
import { I } from './ui'
import './estado-servidor.css'

export type Servicios = {
  recuperando?: boolean
  modelo?: string
  flash: boolean
  grail: boolean
  commit: string
  estado: 'cargando' | 'listo' | 'error'
}

const inicial: Servicios = { flash: false, grail: false, commit: '', estado: 'cargando' }
const oyentes = new Set<() => void>()
let datos = inicial
let consulta: AbortController | null = null
let intervalo: number

// El panel y el chat comparten una sola consulta, sin sondeos a proveedores externos.
async function actualizar() {
  if (document.hidden || consulta || !oyentes.size) return
  const actual = new AbortController()
  consulta = actual
  const limite = window.setTimeout(() => actual.abort(), 8000)
  let siguiente: Servicios
  try {
    const respuesta = await fetchPanel('/api/version', {
      cache: 'no-store',
      redirect: 'error',
      signal: actual.signal,
    })
    if (!respuesta.ok) throw Error('Estado del servidor no disponible')
    const { commit, flash, grail, modelo, grail_estado } = await respuesta.json()
    if (
      typeof commit !== 'string' ||
      (commit !== '' && !/^(?:[0-9a-f]{40}|[0-9a-f]{64})$/i.test(commit)) ||
      typeof flash !== 'boolean' ||
      typeof grail !== 'boolean'
    )
      throw Error('Respuesta de versión incompleta')
    siguiente = { commit, flash, grail, recuperando: grail_estado === 'recuperando', modelo: typeof modelo === 'string' ? modelo : '', estado: 'listo' }
  } catch {
    // Conserva el identificador conocido y evita ofrecer servicios sin confirmación.
    siguiente = { ...inicial, commit: datos.commit, estado: 'error' }
  } finally {
    window.clearTimeout(limite)
  }
  if (actual !== consulta) return
  consulta = null
  if (
    datos.commit === siguiente.commit &&
    datos.modelo === siguiente.modelo &&
    datos.flash === siguiente.flash &&
    datos.recuperando === siguiente.recuperando &&
    datos.grail === siguiente.grail &&
    datos.estado === siguiente.estado
  )
    return
  datos = siguiente
  oyentes.forEach((notificar) => notificar())
}

function suscribir(notificar: () => void) {
  oyentes.add(notificar)
  if (oyentes.size === 1) {
    void actualizar()
    intervalo = window.setInterval(actualizar, 60000)
    window.addEventListener('focus', actualizar)
    window.addEventListener('online', actualizar)
    document.addEventListener('visibilitychange', actualizar)
  }
  return () => {
    oyentes.delete(notificar)
    if (oyentes.size) return
    window.clearInterval(intervalo)
    window.removeEventListener('focus', actualizar)
    window.removeEventListener('online', actualizar)
    document.removeEventListener('visibilitychange', actualizar)
    consulta?.abort()
    consulta = null
    datos = inicial
  }
}

export async function cambioDeVersion(anterior: string) {
  if (!anterior) return false
  // Un sondeo iniciado antes del corte podría devolver todavía el commit anterior.
  if (datos.commit && datos.commit !== anterior) return true
  const control = new AbortController()
  const limite = window.setTimeout(() => control.abort(), 3000)
  try {
    const r = await fetchPanel('/api/version', { cache: 'no-store', redirect: 'error', signal: control.signal })
    if (!r.ok) return false
    const { commit } = await r.json()
    return typeof commit === 'string' && /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/i.test(commit) && commit !== anterior
  } catch {
    return false
  } finally {
    clearTimeout(limite)
  }
}

const leer = () => datos
const sinSuscripcion = () => () => {}

export { actualizar as actualizarEstadoServidor }

export function useEstadoServidor(activo = true) {
  return useSyncExternalStore(activo ? suscribir : sinSuscripcion, leer)
}

function CopiarVersion({ commit }: { commit: string }) {
  const [aviso, informar] = useState('')
  async function copiar() {
    try {
      await navigator.clipboard.writeText(commit)
      informar('Identificador copiado')
    } catch {
      informar('No se pudo copiar. Selecciona el identificador y cópialo manualmente.')
    }
  }
  return (
    <>
      <code>{commit}</code>
      <div className="srv-copia">
        <button type="button" className="vbtn" onClick={copiar}>
          Copiar identificador
        </button>
        <span role="status">{aviso}</span>
      </div>
    </>
  )
}

function DetalleServidor({ servicios, cerrar }: { servicios: Servicios; cerrar: () => void }) {
  const { estado, commit, grail, flash, recuperando } = servicios
  const detalle = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    detalle.current?.showModal()
  }, [])
  return (
    <dialog
      className="srv-detalle"
      ref={detalle}
      aria-label="Estado del sistema"
      onClose={cerrar}
      onCancel={(e) => e.stopPropagation()}
      onClick={(e) => {
        if (e.target === e.currentTarget) e.currentTarget.close()
      }}
    >
      <div>
        <header>
          <h2>Estado del sistema</h2>
          <button
            type="button"
            className="iconBtn"
            aria-label="Cerrar"
            onClick={() => detalle.current?.close()}
          >
            <I name="X" size={20} />
          </button>
        </header>
        <div aria-live="polite">
          {estado === 'listo' ? (
            <>
              <dl>
                <div>
                  <dt>GRAIL</dt>
                  <dd>{recuperando ? 'Reiniciando' : grail ? 'Activo' : 'Inactivo'}</dd>
                </div>
                <div>
                  <dt>Servicio externo</dt>
                  <dd>{flash ? 'Configurado' : 'Inactivo'}</dd>
                </div>
              </dl>
              <p>
                {grail && !recuperando && 'GRAIL verifica los respaldos al investigar. '}
                Consultar el estado no envía información a la IA.
              </p>
            </>
          ) : estado === 'error' ? (
            <p className="srv-error">
              Estado sin confirmar. No se pudo consultar el servidor. Revisa la conexión.
            </p>
          ) : (
            <p>Consultando servicios…</p>
          )}
          {(commit || estado === 'listo') && (
            <h3>{estado === 'error' ? 'Última versión conocida' : 'Versión del servidor'}</h3>
          )}
          {estado === 'listo' && !commit && <p>Identificador no disponible</p>}
        </div>
        {commit && <CopiarVersion key={commit} commit={commit} />}
      </div>
    </dialog>
  )
}

export function VersionServidor() {
  const servicios = useEstadoServidor()
  const [abierto, abrir] = useState(false)
  const error = servicios.estado === 'error'
  const etiqueta = error ? 'Estado sin confirmar' : 'Estado del sistema'
  return (
    <>
      <button
        className="srv-id"
        type="button"
        title={etiqueta}
        aria-label={etiqueta}
        aria-haspopup="dialog"
        data-estado={servicios.estado}
        onClick={() => abrir(true)}
      >
        <I name={error ? 'TriangleAlert' : 'Info'} />
        <span role="status">{etiqueta}</span>
      </button>
      {abierto &&
        createPortal(
          <DetalleServidor servicios={servicios} cerrar={() => abrir(false)} />,
          document.body
        )}
    </>
  )
}

export function EstadoServidor() {
  return (
    <div className="estado52">
      <VersionServidor />
    </div>
  )
}
