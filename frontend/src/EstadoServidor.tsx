import { useRef, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { fetchPanel } from './sesion'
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

const leer = () => datos
const sinSuscripcion = () => () => {}

export function useEstadoServidor(activo = true) {
  return useSyncExternalStore(activo ? suscribir : sinSuscripcion, leer)
}

export function VersionServidor() {
  const { estado, commit } = useEstadoServidor()
  const detalle = useRef<HTMLDialogElement>(null)
  if (!commit)
    return (
      <span className="srv-id" title="El servidor no informa una revisión de Git.">
        <span>Servidor</span>
        <code>{estado === 'listo' ? 'Sin SHA' : '—'}</code>
      </span>
    )
  return (
    <>
      <button
        className="srv-id"
        type="button"
        title={commit}
        aria-haspopup="dialog"
        onClick={() => detalle.current?.showModal()}
      >
        <span>{estado === 'error' ? 'Último servidor' : 'Servidor'}</span>
        <code>{commit.slice(0, 8)}</code>
      </button>
      {createPortal(
        <dialog className="srv-detalle" ref={detalle} aria-label="Versión del servidor">
          <form method="dialog">
            <h2>Versión del servidor</h2>
            <p>
              {estado === 'error'
                ? 'Última revisión conocida. No se pudo actualizar la conexión.'
                : 'Revisión de Git que informó el servidor al iniciar.'}
            </p>
            <code>{commit}</code>
            <button className="vbtn dark" type="submit">
              Cerrar
            </button>
          </form>
        </dialog>,
        document.body
      )}
    </>
  )
}

export function EstadoServidor() {
  const { estado, grail, flash, recuperando } = useEstadoServidor()
  return (
    <div className="estado52" role="status" aria-label="Estado del servidor">
      <div className="estado52-interior">
        {estado === 'listo' ? (
          <>
            <span
              className="estado52-servicio"
              data-activo={grail}
              title="La verificación de los respaldos se comprueba en cada investigación."
            >
              GRAIL {recuperando ? 'reiniciando' : grail ? 'activo' : 'inactivo'}
            </span>
            <span
              className="estado52-servicio"
              data-activo={flash}
              title="La configuración se verifica en el servidor sin contactar con el servicio externo."
            >
              Servicio externo {flash ? 'configurado' : 'inactivo'}
            </span>
          </>
        ) : (
          <span className="estado52-servicio" data-activo={false}>
            {estado === 'error' ? 'Estado sin confirmar' : 'Consultando servicios…'}
          </span>
        )}
        <VersionServidor />
      </div>
    </div>
  )
}
