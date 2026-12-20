import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { I, Modal } from './ui'
import { grupos, nombreVista, vistas, type Seccion as Vista } from './secciones'
import logo from './assets/simbolo.svg'

export function Navegacion({
  vista,
  ir,
  conCarga,
  nuevo,
  bloqueado,
  cerrarMenu,
  disponibles,
}: {
  vista: Vista
  ir: (v: Vista) => void
  conCarga: boolean
  nuevo?: () => void
  bloqueado: boolean
  cerrarMenu?: () => void
  disponibles?: readonly Vista[]
}) {
  const [ayuda, mostrar] = useState<{ nombre: string; x: number; y: number } | null>(null)
  const secciones = useRef<HTMLElement>(null)
  const enDialogo = !!cerrarMenu
  const destinosVisibles = grupos
    .map(([nombre, lista]) => ({
      nombre,
      vistas: disponibles ? lista.filter((v) => disponibles.includes(v)) : lista,
    }))
    .filter((grupo) => grupo.vistas.length)
  const ultimo = destinosVisibles.at(-1)?.vistas.at(-1)
  useEffect(() => {
    const nav = secciones.current
    const ultima = nav?.lastElementChild?.lastElementChild
    if (enDialogo || !nav || !ultima) return
    const visibilidad = new IntersectionObserver(
      ([entrada]) => nav.toggleAttribute('data-mas-abajo', entrada.intersectionRatio < 1),
      { root: nav, threshold: 1 }
    )
    visibilidad.observe(ultima)
    return () => visibilidad.disconnect()
  }, [enDialogo, ultimo])
  const visible = !!ayuda
  useEffect(() => {
    if (!visible) return
    const ocultar = () => mostrar(null)
    const escapar = (e: KeyboardEvent) => {
      if (e.key === 'Escape') ocultar()
    }
    document.addEventListener('keydown', escapar)
    window.addEventListener('resize', ocultar)
    return () => {
      document.removeEventListener('keydown', escapar)
      window.removeEventListener('resize', ocultar)
    }
  }, [visible])
  function indicar(boton: HTMLElement | null) {
    const nombre = boton?.getAttribute('aria-label')
    if (!boton || !nombre || boton.querySelector('span')?.getClientRects().length) {
      mostrar(null)
      return
    }
    const caja = boton.getBoundingClientRect()
    const y = caja.top + caja.height / 2
    const area = boton.closest('nav')?.getBoundingClientRect()
    mostrar(area && (y < area.top || y > area.bottom) ? null : { nombre, x: caja.right, y })
  }
  const destinos = (
    <>
      <nav aria-label="Secciones" ref={secciones}>
        {destinosVisibles.map(({ nombre: grupo, vistas: items }) => (
          <div key={grupo} className="grupo51" role="group" aria-label={grupo}>
            <span className="nombre51">{grupo}</span>
            {items.map((v) => {
              const nombre = nombreVista(v)
              return (
                <button
                  key={v}
                  disabled={!!disponibles && bloqueado}
                  aria-label={nombre}
                  aria-describedby={
                    v === 'Importar' && conCarga ? 'importacion-pendiente' : undefined
                  }
                  aria-current={vista === v ? 'page' : undefined}
                  onClick={() => {
                    cerrarMenu?.()
                    ir(v)
                  }}
                >
                  <I name={v === 'Chat' ? 'MessageSquareText' : vistas[v]} size={18} />
                  <span>{nombre}</span>
                  {v === 'Importar' && conCarga && <i aria-hidden="true" />}
                </button>
              )
            })}
          </div>
        ))}
      </nav>
      {conCarga && (
        <span className="sr-only" id="importacion-pendiente">
          Carga en borrador
        </span>
      )}
      {!disponibles && (
        <div className="pie51">
          {nuevo && (
            <button
              aria-label="Nuevo ensayo"
              disabled={bloqueado}
              onClick={() => {
                cerrarMenu?.()
                nuevo()
              }}
            >
              <I name="RotateCcw" size={18} />
              <span>Nuevo ensayo</span>
            </button>
          )}
          <a href="/?vista=evolucion" aria-label="Evolución de obras">
            <I name="ChartNoAxesCombined" size={18} />
            <span>Evolución</span>
          </a>
          <a href="/" aria-label="Volver a mis obras">
            <I name="Building2" size={18} />
            <span>Mis obras</span>
          </a>
        </div>
      )}
    </>
  )
  if (cerrarMenu)
    return (
      <Modal title="Secciones" kind="menu-riel51" close={cerrarMenu}>
        {destinos}
      </Modal>
    )
  return (
    <aside
      className="rail51"
      onFocus={(e) => {
        if (e.target.matches(':focus-visible')) indicar(e.target)
      }}
      onBlur={() => mostrar(null)}
      onPointerOver={(e) => {
        if (e.pointerType === 'touch' || !(e.target instanceof Element)) return
        if (e.target.closest('.ayuda-riel51')) return
        const boton = e.target.closest<HTMLElement>('button, a')
        if (e.relatedTarget instanceof Node && boton?.contains(e.relatedTarget)) return
        indicar(boton)
      }}
      onPointerLeave={() => mostrar(null)}
      onScrollCapture={(e) =>
        indicar(e.currentTarget.querySelector('button:focus-visible, a:focus-visible'))
      }
      onClick={() => mostrar(null)}
    >
      <button
        className="marca51"
        disabled={!!disponibles && bloqueado}
        aria-label="OdinIA, volver al resumen"
        onClick={() => ir('Resumen')}
      >
        <img src={logo} alt="" />
        <span>OdinIA</span>
      </button>
      {destinos}
      {/* Fuera del contenedor desplazable para no recortar la etiqueta. */}
      {ayuda &&
        createPortal(
          <div className="ayuda-riel51" aria-hidden="true" style={{ left: ayuda.x, top: ayuda.y }}>
            <span>{ayuda.nombre}</span>
          </div>,
          document.body
        )}
    </aside>
  )
}
