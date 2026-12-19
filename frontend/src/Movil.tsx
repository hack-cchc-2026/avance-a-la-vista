import React, { useLayoutEffect, useRef, useState } from 'react'
import type { Panel } from './motor'
import { I, Modal } from './ui'
import { EstadoServidor } from './EstadoServidor'
import { fecha } from './formato'
import { mensajeController, resultado } from './propuesta'

export const vistas = {
  Resumen: 'LayoutDashboard',
  Análisis: 'ChartNoAxesCombined',
  Controller: 'Scan',
  Gemelos: 'Box',
  Partidas: 'Layers',
  Importar: 'CloudUpload',
  Decisión: 'GitFork',
  Promesas: 'ClipboardCheck',
  Archivo: 'FolderOpen',
  Bitácora: 'History',
} as const
export type Vista = keyof typeof vistas
const principales: Vista[] = ['Resumen', 'Controller', 'Gemelos', 'Decisión']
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

export function ContextoMovil({ p, children }: { p: Panel; children: React.ReactNode }) {
  const [detalle, abrir] = useState(false)
  return (
    <>
      <button className="contexto-movil marco" aria-haspopup="dialog" onClick={() => abrir(true)}>
        <strong>{p.calculo.obra}</strong>
        <span>
          <span className="rotulo-corte">Corte </span>
          {fecha(p.calculo.corte, true)}
        </span>
        {children}
        <I name="ChevronDown" size={16} />
        <span className="sr-only">Ver detalles del cierre</span>
      </button>
      {detalle && (
        <Modal
          kind="hoja"
          title="Cierre de obra"
          sub={p.calculo.obra + ' · Datos simulados'}
          close={() => abrir(false)}
        >
          <dl className="detalle-cierre">
            <div>
              <dt>Corte</dt>
              <dd>
                {fecha(p.calculo.corte, true)} · v{p.version}
              </dd>
            </div>
            <div>
              <dt>Moneda</dt>
              <dd>CLP sin IVA</dd>
            </div>
            <div>
              <dt>Alternativa</dt>
              <dd>
                {p.activo.id} · {p.activo.personas} personas
              </dd>
            </div>
            <div>
              <dt>Plazo</dt>
              <dd>{children}</dd>
            </div>
          </dl>
          <p>Roles simulados. Solo jefatura decide.</p>
        </Modal>
      )}
    </>
  )
}

// El acceso fijo solo navega. Ninguna transición por sí sola guarda una respuesta.
function siguiente({ p, ir, verPartida, verDireccion, vista }: Props): [string, () => void] {
  const { fase, partida, tareas } = p.investigacion
  if (fase === 'Control registrado') return ['Ver bitácora', () => ir('Bitácora')]
  if (fase === 'Cambio de ruta' && partida && !tareas.length) {
    if (vista !== 'Controller') return ['Revisar ' + partida, () => ir('Controller')]
    if (p.estado.restriccion === 'no')
      return ['Ver gemelo de Dirección', () => verDireccion(partida)]
    return ['Ver partida ' + partida, () => verPartida(partida)]
  }
  if (fase === 'Para jefatura') return ['Revisar para decidir', () => ir('Decisión', 'rol-ensayo')]
  if (fase === 'Seguimiento' || fase === 'Falta acta')
    return ['Registrar acta', () => ir('Controller', 'solicitudes')]
  if (fase === 'Recopilar evidencia') return ['Revisar respaldos', () => ir('Controller')]
  if (fase === 'Cambio de ruta') return ['Revisar restricción', () => ir('Controller')]
  if (tareas.length || fase === 'Sin refuerzo')
    return [mensajeController(p).accion, () => ir('Controller')]
  return [mensajeController(p).accion, () => ir('Decisión')]
}

export function PieMovil(props: Props) {
  const { p, vista, ir, buscar, chat, conCarga } = props
  const [mas, abrir] = useState(false)
  const pie = useRef<HTMLDivElement>(null)
  const indice = principales.indexOf(vista)
  const [titulo, continuar] = siguiente(props)
  const cierre =
    vista === 'Controller' &&
    !p.investigacion.tareas.length &&
    ['Para jefatura', 'Control registrado', 'Cambio de ruta'].includes(p.investigacion.fase)
  const acceso = cierre || vista === 'Partidas' || (vista === 'Bitácora' && !p.estado.control)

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
      <div ref={pie} className="pie-movil" data-cierre={cierre || undefined}>
        {acceso && !props.lector && (
          <div className="accion-movil">
            <span>{resultado(p.activo)}</span>
            <button className="vbtn primary" onClick={continuar}>
              {titulo}
              <I name="ArrowRight" size={17} />
            </button>
          </div>
        )}
        <div role="navigation" aria-label="Secciones" className="destinos">
          <i
            aria-hidden="true"
            style={{
              transform: 'translateX(' + (indice < 0 ? principales.length : indice) * 100 + '%)',
            }}
          />
          {principales.map((v) => (
            <button key={v} aria-current={v === vista ? 'page' : undefined} onClick={() => ir(v)}>
              <I name={vistas[v]} size={19} />
              {v === 'Resumen' ? 'Hoy' : v}
            </button>
          ))}
          <button
            aria-current={indice < 0 ? 'page' : undefined}
            aria-haspopup="dialog"
            aria-expanded={mas}
            onClick={() => abrir(true)}
          >
            <I name="Ellipsis" size={20} />
            Más
          </button>
        </div>
      </div>
      {mas && (
        <Modal
          kind="hoja"
          title="Más opciones"
          sub={p.calculo.obra + ' · Datos simulados'}
          close={() => abrir(false)}
        >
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
            <button onClick={() => desdeHoja(chat)}>
              <I name="MessageSquare" />
              Chat de obra
            </button>
          </div>
          <EstadoServidor />
        </Modal>
      )}
    </>
  )
}
