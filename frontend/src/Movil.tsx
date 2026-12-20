import { Nombre, Frente } from './Nombres'
import React, { useLayoutEffect, useRef, useState } from 'react'
import type { Panel } from './motor'
import { I, Modal } from './ui'
import { EstadoServidor } from './EstadoServidor'
import { fecha } from './formato'
import { resultado } from './propuesta'

import { vistas, nombreVista, type Vista, type Seccion } from './secciones'
export { vistas, type Vista } from './secciones'

const principales: (Vista | 'Chat')[] = ['Resumen', 'Chat', 'Controller', 'Decisión']
const otras = (Object.keys(vistas) as Vista[]).filter((v) => !principales.includes(v))

type Props = {
  p: Panel
  vista: Vista
  ir: (v: Vista, destino?: string) => void
  buscar: () => void
  chat: () => void
  conCarga: boolean
  lector?: boolean
  verPartida: (id: string) => void
  verDireccion: (id: string) => void
}

export function ContextoMovil({
  p,
  obra,
  mostrarPlazo,
  children,
}: {
  p: Panel
  obra: string
  mostrarPlazo: boolean
  children: React.ReactNode
}) {
  const [detalle, abrir] = useState(false)
  return (
    <>
      <button className="contexto-movil marco" aria-haspopup="dialog" onClick={() => abrir(true)}>
        <strong title={obra}>{obra}</strong>
        {mostrarPlazo && children}
        <I name="ChevronDown" size={16} />
        <span className="sr-only">Ver detalles del cierre</span>
      </button>
      {detalle && (
        <Modal kind="hoja" title="Cierre de obra" sub={obra} close={() => abrir(false)}>
          <dl className="detalle-cierre">
            <div>
              <dt>Corte</dt>
              <dd>{fecha(p.calculo.corte, true)}</dd>
            </div>
            <div>
              <dt>Moneda</dt>
              <dd>CLP sin IVA</dd>
            </div>
            <div>
              <dt>Dotación</dt>
              <dd>
                {p.activo.personas} personas en <Frente />
              </dd>
            </div>
            <div>
              <dt>Plazo</dt>
              <dd>{children}</dd>
            </div>
          </dl>
        </Modal>
      )}
    </>
  )
}

// El acceso fijo solo navega. Ninguna transición por sí sola guarda una respuesta.
function siguiente({ p, ir, verPartida, verDireccion, vista }: Props): [string, () => void] | null {
  const { fase, partida, tareas } = p.investigacion
  if (vista !== 'Controller' || tareas.length) return null
  if (fase === 'Control registrado') return ['Ver bitácora', () => ir('Bitácora')]
  if (fase === 'Para jefatura') return ['Revisar para decidir', () => ir('Decisión', 'rol-ensayo')]
  if (fase === 'Cambio de ruta' && partida) {
    if (p.estado.restriccion === 'no')
      return ['Ver gemelo de Dirección', () => verDireccion(partida)]
    return ['Ver partida ' + partida, () => verPartida(partida)]
  }
  return null
}

export function PieMovil(props: Props) {
  const { p, vista, ir, buscar, chat, conCarga } = props
  return (
    <PieSecciones
      vista={vista}
      directas={principales}
      ir={(v) => (v === 'Chat' ? chat() : ir(v))}
      acceso={props.lector ? null : siguiente(props)}
      resumen={resultado(p.activo)}
      mas={(desdeHoja) => (
        <>
          <div className="otras-vistas">
            {otras.map((v) => (
              <button
                key={v}
                aria-current={v === vista ? 'page' : undefined}
                onClick={() => desdeHoja(() => ir(v))}
              >
                <I name={vistas[v]} />
                {v}
                {v === 'Importar' && conCarga && <small>Carga pendiente</small>}
                <I name="ChevronRight" />
              </button>
            ))}
            <button onClick={() => desdeHoja(buscar)}>
              <I name="Search" />
              Buscar
            </button>
          </div>
          <EstadoServidor />
        </>
      )}
    />
  )
}

export function PieSecciones({
  vista,
  directas,
  ir,
  acceso,
  resumen,
  mas: opciones,
  bloqueado,
}: {
  vista: Seccion
  directas: Seccion[]
  ir: (v: Seccion) => void
  resumen?: string
  acceso?: [string, () => void] | null
  mas?: (elegir: (accion: () => void) => void) => React.ReactNode
  bloqueado?: boolean
}) {
  const [mas, abrir] = useState(false)
  const pie = useRef<HTMLDivElement>(null)
  const indice = directas.indexOf(vista)
  const columnas = directas.length + (opciones ? 1 : 0)

  useLayoutEffect(() => {
    const barra = pie.current!
    const raiz = document.documentElement
    const espacio = new ResizeObserver(() => {
      raiz.style.setProperty('--reserva-pie', barra.offsetHeight + 'px')
    })
    espacio.observe(barra)
    const visor = window.visualViewport
    const teclado = () => {
      const recortado = visor && visor.height * visor.scale < window.innerHeight - 100
      barra.toggleAttribute('data-teclado', !!recortado)
    }
    teclado()
    visor?.addEventListener('resize', teclado)
    return () => {
      espacio.disconnect()
      raiz.style.removeProperty('--reserva-pie')
      visor?.removeEventListener('resize', teclado)
    }
  }, [])

  function desdeHoja(accion: () => void) {
    abrir(false)
    accion()
  }

  return (
    <>
      <div ref={pie} className="pie-movil" data-cierre={acceso ? true : undefined}>
        {acceso && (
          <div className="accion-movil">
            <span>{resumen}</span>
            <button className="vbtn primary" onClick={acceso[1]}>
              <Nombre>{acceso[0]}</Nombre>
            </button>
          </div>
        )}
        <div
          role="navigation"
          aria-label="Secciones"
          className="destinos"
          style={{ gridTemplateColumns: `repeat(${columnas}, minmax(0, 1fr))` }}
        >
          <i
            aria-hidden="true"
            style={{
              width: 100 / columnas + '%',
              visibility: indice < 0 && !opciones ? 'hidden' : undefined,
              transform: 'translateX(' + (indice < 0 ? directas.length : indice) * 100 + '%)',
            }}
          />
          {directas.map((v) => (
            <button
              key={v}
              aria-current={v === vista ? 'page' : undefined}
              disabled={bloqueado}
              onClick={() => ir(v)}
            >
              <I name={v === 'Chat' ? 'MessageSquareText' : vistas[v]} size={19} />
              {nombreVista(v)}
            </button>
          ))}
          {opciones && (
            <button
              disabled={bloqueado}
              aria-current={indice < 0 ? 'page' : undefined}
              aria-haspopup="dialog"
              aria-expanded={mas}
              onClick={() => abrir(true)}
            >
              <I name="Ellipsis" size={20} />
              Más
            </button>
          )}
        </div>
      </div>
      {mas && opciones && (
        <Modal kind="hoja" title="Más opciones" close={() => abrir(false)}>
          {opciones(desdeHoja)}
        </Modal>
      )}
    </>
  )
}
