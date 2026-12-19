import React from 'react'
import { I, Selector } from './ui'
type ResultadoPlanificacion = { validado_m2: number; plan_m2: number; saldo_m2: number }
import frenteBase from './assets/frente-base.webp'
import lateralBase from './assets/lateral-base.webp'
import superiorBase from './assets/superior-base.webp'
import frente from './assets/frente.webp'
import lateral from './assets/lateral.webp'
import superior from './assets/superior.webp'

type Vistas = { angulo: number; cambiar: (n: number) => void }
const angulos = ['Frontal', 'Lateral', 'Superior']
export function Modelo({
  angulo,
  cambiar,
  fuente,
  plan,
}: Vistas & { plan: ResultadoPlanificacion; fuente: () => void }) {
  const [conPlano, mostrarPlano] = React.useState(true)
  const [zoom, escala] = React.useState(1)
  const [pan, mover] = React.useState([0, 0])
  const drag = React.useRef<number[] | null>(null)
  function encuadrar(n: number) {
    escala(n)
    mover([0, 0])
  }
  function desplazar(x: number, y: number) {
    const limite = (zoom - 1) * 50
    mover([x, y].map((n) => Math.max(-limite, Math.min(n, limite))))
  }
  return (
    <div className="viewer">
      <div className="image-deck">
        <div
          className="modelo blueprint"
          data-magnified={zoom > 1}
          tabIndex={0}
          role="group"
          aria-label="Maqueta ilustrativa. Con zoom, usa las flechas para desplazarla."
          onPointerDown={(ev) => {
            if (zoom <= 1 || !ev.isPrimary || ev.button !== 0) return
            ev.currentTarget.setPointerCapture(ev.pointerId)
            drag.current = [ev.clientX, ev.clientY, ...pan]
          }}
          onPointerMove={(ev) => {
            if (!drag.current || !ev.currentTarget.hasPointerCapture(ev.pointerId)) return
            const [x, y, left, top] = drag.current
            desplazar(
              left + (100 * (ev.clientX - x)) / ev.currentTarget.clientWidth,
              top + (100 * (ev.clientY - y)) / ev.currentTarget.clientHeight,
            )
          }}
          onPointerUp={(ev) => {
            if (!drag.current || !ev.currentTarget.hasPointerCapture(ev.pointerId)) return
            const [x, y, left, top] = drag.current
            if (Math.hypot(ev.clientX - x, ev.clientY - y) < 5) {
              const rect = ev.currentTarget.getBoundingClientRect()
              desplazar(left + 50 - 100 * (x - rect.left) / rect.width,
                top + 50 - 100 * (y - rect.top) / rect.height)
            }
          }}
          onLostPointerCapture={() => (drag.current = null)}
          onKeyDown={(ev) => {
            const directions: Record<string, number[]> = {
              ArrowUp: [0, -8],
              ArrowDown: [0, 8],
              ArrowLeft: [-8, 0],
              ArrowRight: [8, 0],
            }
            if (zoom > 1 && directions[ev.key]) {
              ev.preventDefault()
              const [x, y] = directions[ev.key]
              desplazar(pan[0] + x, pan[1] + y)
            }
          }}
        >
          <img
            key={angulo}
            width={1400}
            height={1000}
            draggable={false}
            src={
              (conPlano ? [frente, lateral, superior] : [frenteBase, lateralBase, superiorBase])[angulo]
            }
            alt={'Estructura metálica · ' + angulos[angulo]}
            style={{ transform: 'translate(' + pan[0] + '%,' + pan[1] + '%) scale(' + zoom + ')' }}
          />
          <span className="model-tag">
            <I name="Box" size={16} />
            Modelo ilustrativo
          </span>
        </div>
        <div className="viewer-controls">
          <Selector
            labels={angulos}
            aria="Vista de la estructura"
            values={[0, 1, 2]}
            current={angulo}
            select={(n) => {
              cambiar(n)
              encuadrar(1)
            }}
          />
          <div className="zoom-box">
            <button
              className="iconBtn"
              aria-label="Alejar"
              disabled={zoom <= 1}
              onClick={() => encuadrar(zoom - 0.5)}
            >
              <I name="Minus" />
            </button>
            <output>{zoom * 100}%</output>
            <button
              className="iconBtn"
              aria-label="Acercar"
              disabled={zoom >= 3}
              onClick={() => encuadrar(zoom + 0.5)}
            >
              <I name="Plus" />
            </button>
            <button className="iconBtn" aria-label="Centrar maqueta" onClick={() => encuadrar(1)}>
              <I name="Scan" />
            </button>
          </div>
        </div>
      </div>
      <aside className="stack model-info">
        <div>
          <div className="eyebrow">Bloque D · Sector Z4</div>
          <h3>Avance validado</h3>
        </div>
        <div>
          <div className="measure-total">
            <b>{plan.validado_m2}</b>
            <span>/ {plan.plan_m2} m²</span>
          </div>
          <div className="progress micro">
            <i style={{ width: (100 * plan.validado_m2) / plan.plan_m2 + '%' }} />
          </div>
          <div className="track-caption">
            <strong>{plan.validado_m2 === 234 && plan.plan_m2 === 325 ? '72 %' : 'Validado'}</strong>
            <span>{plan.saldo_m2} m² pendientes</span>
          </div>
        </div>
        <button
          className="plane-switch"
          role="switch"
          aria-checked={conPlano}
          onClick={() => mostrarPlano((v) => !v)}
        >
          <svg width="24" height="20" viewBox="0 0 24 20" aria-hidden="true">
            <path d="M2 10 12 4 22 10 12 16Z" fill="none" stroke="var(--amber)" strokeWidth="2" />
          </svg>
          Plano de referencia <i aria-hidden="true" />
        </button>
        <p className="note">
          El contorno naranja representa el plan. La separación es ilustrativa. Con zoom, toca un
          punto para centrarlo o usa las flechas.
        </p>
        <button className="btn soft" onClick={fuente}>
          <I name="FileStack" size={16} />
          EINS-P165-104
          <I name="ChevronRight" size={16} />
        </button>
        <p className="note">Inspección del 15 abr 2030 · Datos simulados sin conexión BIM.</p>
      </aside>
    </div>
  )
}
export function Plano() {
  return (
    <svg
      className="plano"
      aria-hidden="true"
      viewBox="0 0 300 290"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.1"
      strokeLinejoin="round"
    >
      <path d="M18 81v130M150 15v130M282 81v130M150 147v130" strokeDasharray="3 5" />
      {[130, 91].map((offset) => (
        <g key={offset} transform={'translate(0 ' + offset + ')'}>
          <path
            d="M18 81 150 15 282 81 150 147Z M18 81v10l132 66 132-66V81 M150 147v10"
            fill="currentColor"
            fillOpacity=".09"
          />
          {Array.from({ length: 7 }, (_, i) => (
            <path
              key={i}
              d={
                'M' +
                (34.5 + i * 16.5) +
                ' ' +
                (72.75 - i * 8.25) +
                'l132 66 M' +
                (34.5 + i * 16.5) +
                ' ' +
                (89.25 + i * 8.25) +
                'l132 -66'
              }
              opacity=".52"
              strokeWidth=".8"
            />
          ))}
        </g>
      ))}
      <path d="M18 81 150 15 282 81 150 147Z" stroke="var(--glow)" strokeWidth="2.6" />
      <path d="M0 90 300 -60 M0 72 300 222 M0 222 300 72 M0 -60 300 90" opacity=".62" />
      {[
        [18, 81],
        [150, 15],
        [282, 81],
        [150, 147],
      ].map(([x, y]) => (
        <circle key={y + '-' + x} cx={x} cy={y} r="3" fill="var(--glow)" stroke="none" />
      ))}
    </svg>
  )
}
