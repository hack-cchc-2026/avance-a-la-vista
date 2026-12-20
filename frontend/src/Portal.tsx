import { useEffect, useRef, useState, useCallback, type ReactNode } from 'react'
import { Cartera, type Sesion } from './Cartera'
import { identificar, cuentaId } from './sesion'
import type { Cuenta } from './carteraDatos'
import { solicitarApi } from './motor'
import { I, Modal } from './ui'
import { VersionServidor } from './EstadoServidor'
import logo from './assets/simbolo.svg'

export type Acceso = { cuenta: Cuenta; salir: () => void }
export type FichaDemo = { nombre: string; ubicacion: string; responsable: string; revision: number }

function notificar() {
  if (typeof BroadcastChannel === 'undefined') return
  const c = new BroadcastChannel('odinia-acceso')
  c.postMessage('revisar')
  c.close()
}

export function Portal({ panel }: { panel: (props: Acceso) => ReactNode }) {
  const [sesion, guardar] = useState<Sesion>()
  const [error, fallo] = useState('')
  const solicitud = useRef(0)
  const recargar = useCallback(async () => {
    const orden = ++solicitud.current
    try {
      const s = await solicitarApi<Sesion>('/api/gestion')
      if (orden !== solicitud.current) return
      const id = s.yo?.id ?? 0
      if (cuentaId() !== id) {
        identificar(id)
        notificar()
      }
      guardar(s)
      fallo('')
    } catch (e) {
      if (orden === solicitud.current)
        fallo(e instanceof Error ? e.message : 'No se pudo consultar la sesión.')
    }
  }, [])
  useEffect(() => {
    void recargar()
    const canal =
      typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel('odinia-acceso')
    if (canal) canal.onmessage = recargar
    window.addEventListener('odinia-sesion', recargar)
    window.addEventListener('focus', recargar)
    window.addEventListener('pageshow', recargar)
    const reloj = window.setInterval(recargar, 60000)
    return () => {
      solicitud.current++
      canal?.close()
      window.removeEventListener('odinia-sesion', recargar)
      window.removeEventListener('focus', recargar)
      window.removeEventListener('pageshow', recargar)
      window.clearInterval(reloj)
    }
  }, [recargar])
  async function salir() {
    try {
      await solicitarApi('/api/gestion/salir', {})
      identificar(0)
      notificar()
      location.replace('/')
    } catch {
      fallo('No se pudo confirmar el cierre de sesión. Comprueba la conexión local.')
    }
  }
  if (!sesion)
    return (
      <main className="marco conexion">
        <img src={logo} alt="" width={54} />
        <h1>OdinIA</h1>
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="vbtn primary" onClick={recargar}>
              Volver a conectar
            </button>
          </>
        ) : (
          <p role="status">Cargando obras…</p>
        )}
      </main>
    )
  return (
    <>
      {location.pathname === '/demo' && sesion.yo && sesion.demo ? (
        panel({ cuenta: sesion.yo, salir })
      ) : (
        <Cartera
          key={sesion.yo ? sesion.yo.id + ':' + sesion.yo.rol : 'entrada'}
          sesion={sesion}
          recargar={recargar}
          abrirDemo={() => location.assign('/demo')}
          salir={salir}
        />
      )}
      {error && <Bloqueo mensaje={error} reconectar={recargar} />}
    </>
  )
}

function Bloqueo({ mensaje, reconectar }: { mensaje: string; reconectar: () => Promise<void> }) {
  const modal = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const nodo = modal.current!
    nodo.showModal()
    return () => nodo.close()
  }, [])
  return (
    <dialog
      ref={modal}
      onCancel={(e) => e.preventDefault()}
      className="v5-bloqueo"
      aria-labelledby="v5-sin-red"
    >
      <h2 id="v5-sin-red">Verifica tu sesión</h2>
      <p role="alert">{mensaje}</p>
      <button className="vbtn primary" onClick={reconectar}>
        Volver a conectar
      </button>
    </dialog>
  )
}

export function CuentaMenu({ cuenta, salir, configurar }: Acceso & { configurar: () => void }) {
  const [abierto, abrir] = useState(false)
  const nodo = useRef<HTMLDivElement>(null)
  const boton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!abierto) return
    // El diálogo de estado se monta en document.body y sigue perteneciendo a este menú.
    const enEstado = (e: Event) =>
      e.target instanceof Element && e.target.closest('.srv-detalle')
    const fuera = (e: Event) => {
      if (!enEstado(e) && !nodo.current?.contains(e.target as Node)) abrir(false)
    }
    const cerrar = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !enEstado(e)) {
        abrir(false)
        boton.current?.focus()
      }
    }
    document.addEventListener('pointerdown', fuera)
    document.addEventListener('focusin', fuera)
    document.addEventListener('keydown', cerrar)
    return () => {
      document.removeEventListener('pointerdown', fuera)
      document.removeEventListener('focusin', fuera)
      document.removeEventListener('keydown', cerrar)
    }
  }, [abierto])
  return (
    <div ref={nodo} className="v5-cuenta">
      <button
        ref={boton}
        aria-label="Cuenta de usuario"
        aria-expanded={abierto}
        aria-controls={abierto ? 'menu-cuenta' : undefined}
        onClick={() => abrir(!abierto)}
      >
        <span>
          {cuenta.nombre
            .trim()
            .split(/\s+/)
            .map((x) => x[0])
            .slice(0, 2)
            .join('')
            .toUpperCase()}
        </span>
      </button>
      {abierto && (
        <div className="v5-menu" id="menu-cuenta">
          <strong>{cuenta.nombre}</strong>
          <small>{cuenta.rol}</small>
          {cuenta.rol === 'administrador' && (
            <a href="/?vista=configuracion">
              <I name="Settings2" />
              Configuración de OdinIA
            </a>
          )}
          <a href="/?vista=evolucion">
            <I name="ChartNoAxesCombined" />
            Evolución de obras
          </a>
          <a href="/">
            <I name="Building2" />
            Mis obras
          </a>
          <button
            onClick={() => {
              abrir(false)
              boton.current?.focus()
              configurar()
            }}
          >
            <I name="Settings2" />
            Configurar obra
          </button>
          <VersionServidor />
          <button onClick={salir}>
            <I name="LogOut" />
            Cerrar sesión
          </button>
        </div>
      )}
    </div>
  )
}

type Config = {
  ficha: FichaDemo
  lector: boolean
  cerrar: () => void
  guardar: (f: FichaDemo) => void
  partidas: () => void
}
export function FichaObra({ ficha, lector, cerrar, guardar, partidas }: Config) {
  const [borrador, editar] = useState(ficha)
  const [ocupado, esperar] = useState(false)
  const [error, fallo] = useState('')
  async function enviar(recargar: boolean) {
    if (ocupado || lector) return
    esperar(true)
    fallo('')
    try {
      const f = await solicitarApi<FichaDemo>('/api/ficha', recargar ? undefined : borrador)
      if (recargar) editar(f)
      else guardar(f)
    } catch (e) {
      fallo(e instanceof Error ? e.message : 'No se pudo acceder a la ficha.')
    } finally {
      esperar(false)
    }
  }
  return (
    <Modal
      title="Configurar obra"
      sub="DEMO-01"
      close={() => !ocupado && cerrar()}
    >
      <form
        className="v5-ficha"
        onSubmit={(e) => {
          e.preventDefault()
          void enviar(false)
        }}
      >
        {lector ? (
          <p>Datos simulados en modo de solo lectura</p>
        ) : (
          <p>Usa solo datos simulados. Los cambios conservan los plazos y la utilidad del ensayo.</p>
        )}
        {(['nombre', 'ubicacion', 'responsable'] as const).map((k) => (
          <label key={k}>
            {{ nombre: 'Nombre de la obra', ubicacion: 'Ubicación', responsable: 'Responsable' }[k]}
            <input
              value={borrador[k]}
              readOnly={lector}
              disabled={ocupado}
              required={k === 'nombre'}
              maxLength={100}
              minLength={k === 'nombre' ? 2 : 0}
              onChange={(e) => editar({ ...borrador, [k]: e.target.value })}
            />
          </label>
        ))}
        {error && (
          <div role="alert">
            {error}{' '}
            <button type="button" className="linkbtn" onClick={() => enviar(true)}>
              Recargar ficha
            </button>
          </div>
        )}
        <div className="v5-ficha-pie">
          <button
            className="linkbtn"
            type="button"
            onClick={partidas}
            disabled={ocupado || JSON.stringify(ficha) !== JSON.stringify(borrador)}
          >
            <I name="Layers" />
            Ver partidas
          </button>
          <button type="button" className="vbtn" disabled={ocupado} onClick={cerrar}>
            {lector ? 'Cerrar' : 'Cancelar'}
          </button>
          {!lector && (
            <button
              className="vbtn primary"
              disabled={ocupado || borrador.nombre.trim().length < 2}
            >
              Guardar ficha
            </button>
          )}
        </div>
      </form>
    </Modal>
  )
}
