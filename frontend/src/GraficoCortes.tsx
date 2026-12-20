import { useEffect, useId, useRef, useState } from 'react'
import { fecha, numero, pesos, retraso } from './formato'
import { valor, variacion, type Corte, type Medida } from './cortes'
import { Selector, I } from './ui'

const medidas: Medida[] = ['utilidad', 'margen', 'entrega']
const nombres = ['Utilidad prevista', 'Margen previsto', 'Entrega proyectada']
const dia = 86400000
const marca = (s: string) => Date.parse(s + 'T00:00:00Z') / dia
const dato = (c: Corte, m: Medida) => (m === 'entrega' ? marca(c.entrega) : c[m])
const eje = (v: number, m: Medida) => {
  if (m === 'entrega') return fecha(new Date(v * dia).toISOString())
  if (m === 'margen') return numero(v) + ' %'
  return Math.abs(v) >= 1e6 && v % 1000 === 0
    ? (v < 0 ? '−' : '') + '$' + numero(Math.abs(v) / 1e6) + ' M'
    : pesos(v)
}

// Posiciones gráficas y etiquetas. Los valores y las diferencias llegan calculados por el motor.
function escala(valores: number[], m: Medida) {
  const min = Math.min(...valores),
    max = Math.max(...valores)
  const salto = (max - min) / 4 || (m === 'utilidad' ? Math.max(1, Math.abs(max) * 0.05) : 1)
  const base = 10 ** Math.floor(Math.log10(salto))
  const paso = Math.max(
    m === 'margen' ? 0.01 : 1,
    ([1, 2, 2.5, 5, 10].find((n) => n * base >= salto) ?? 10) * base
  )
  const step = m === 'entrega' ? Math.ceil(paso) : paso
  const bajo = Math.floor(min / step) * step - (min === max ? step : 0)
  const cant = Math.max(2, Math.ceil((max - bajo) / step))
  return Array.from({ length: cant + 1 }, (_, i) => bajo + i * step)
}

function Trazado({
  cortes,
  m,
  pos,
  elegir,
}: {
  cortes: Corte[]
  m: Medida
  pos: number
  elegir: (i: number) => void
}) {
  const id = useId()
  const marco = useRef<HTMLDivElement>(null)
  const [ancho, medir] = useState(620)
  const [paso, apuntar] = useState<number | null>(null)
  const [foco, enfocar] = useState(false)
  useEffect(() => {
    const nodo = marco.current
    if (!nodo) return
    const ro = new ResizeObserver(([e]) => medir(Math.max(206, Math.round(e.contentRect.width))))
    ro.observe(nodo)
    return () => ro.disconnect()
  }, [])
  const i = paso ?? pos,
    actual = cortes[i]
  const n = cortes.length
  const valores = cortes.map((c) => dato(c, m))
  const planes = m === 'entrega' ? cortes.map((c) => marca(c.termino)) : []
  const validos = valores.filter((v): v is number => v !== null)
  if (!validos.length)
    return <p className="ev-faltante">El margen necesita un contrato con venta neta positiva.</p>
  const ticks = escala([...validos, ...planes], m)
  const izq = Math.min(ancho * 0.5, Math.max(52, ...ticks.map((v) => eje(v, m).length * 7.1 + 14)))
  const der = ancho - 24,
    alto = ancho < 380 ? 156 : ancho < 460 ? 192 : 230
  const x = (j: number) => (n === 1 ? (der + izq) / 2 : izq + ((der - izq) * j) / (n - 1))
  const y = (v: number) =>
    14 + (alto - 16) * (1 - (v - ticks[0]) / (ticks[ticks.length - 1] - ticks[0]))
  const coord = (j: number, v: number) => x(j) + ',' + y(v)
  const linea = valores
    .map((v, j) =>
      v === null ? '' : (j === 0 || valores[j - 1] === null ? 'M' : 'L') + coord(j, v)
    )
    .join(' ')
  const cada = Math.max(1, Math.ceil((56 * (n - 1)) / (der - izq)))
  const cercania = (px: number) => {
    const caja = marco.current!.getBoundingClientRect()
    return Math.min(
      n - 1,
      Math.max(
        0,
        Math.round(((((px - caja.left) * ancho) / caja.width - izq) * (n - 1)) / (der - izq))
      )
    )
  }
  function teclado(e: React.KeyboardEvent) {
    const destino = (
      {
        ArrowLeft: pos - 1,
        ArrowDown: pos - 1,
        ArrowRight: pos + 1,
        ArrowUp: pos + 1,
        Home: 0,
        End: n - 1,
      } as Record<string, number>
    )[e.key]
    if (destino === undefined) return
    e.preventDefault()
    apuntar(null)
    elegir(Math.max(0, Math.min(n - 1, destino)))
  }
  const info = paso !== null || foco
  return (
    <div
      ref={marco}
      className="ev-plot"
      role="slider"
      tabIndex={0}
      aria-label="Corte en el gráfico"
      aria-valuemin={1}
      aria-valuemax={n}
      aria-valuenow={pos + 1}
      aria-valuetext={fecha(cortes[pos].fecha, true) + ', ' + valor(cortes[pos], m)}
      onPointerMove={(e) => {
        if (e.pointerType !== 'touch') apuntar(cercania(e.clientX))
      }}
      onPointerLeave={() => apuntar(null)}
      onPointerCancel={() => apuntar(null)}
      onClick={(e) => {
        elegir(cercania(e.clientX))
        apuntar(null)
        enfocar(false)
      }}
      onFocus={(e) => enfocar(e.currentTarget.matches(':focus-visible'))}
      onBlur={() => enfocar(false)}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          apuntar(null)
          enfocar(false)
        } else {
          enfocar(true)
          teclado(e)
        }
      }}
    >
      <svg
        viewBox={'0 0 ' + ancho + ' ' + (alto + 39)}
        width={ancho}
        height={alto + 39}
        aria-hidden="true"
      >
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop stopColor="var(--earned-fill)" stopOpacity=".29" />
            <stop offset="1" stopColor="var(--earned-fill)" stopOpacity=".025" />
          </linearGradient>
        </defs>
        {ticks.map((v) => (
          <g key={v}>
            <line
              x1={izq}
              x2={der}
              y1={y(v)}
              y2={y(v)}
              stroke={v === 0 ? 'var(--divider)' : 'var(--edge)'}
              strokeDasharray={v === 0 ? '' : '3 4'}
            />
            <text x={izq - 11} y={y(v) + 4} textAnchor="end">
              {eje(v, m)}
            </text>
          </g>
        ))}
        {n > 1 && validos.length === n && (
          <path
            d={linea + ' L' + der + ',' + alto + ' L' + izq + ',' + alto + ' Z'}
            fill={'url(#' + id + ')'}
          />
        )}
        {planes.length > 0 && (
          <path
            d={planes.map((v, j) => (j ? 'H' + x(j) + ' V' + y(v) : 'M' + coord(0, v))).join(' ')}
            fill="none"
            stroke="var(--plan)"
            strokeDasharray="6 5"
            strokeWidth={2}
          />
        )}
        <path
          d={linea}
          fill="none"
          stroke="var(--navy)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <line
          x1={x(pos)}
          x2={x(pos)}
          y1={8}
          y2={alto + 5}
          stroke="var(--amber)"
          strokeDasharray="3 4"
          strokeWidth="1.5"
        />
        {i !== pos && (
          <line x1={x(i)} x2={x(i)} y1={8} y2={alto + 5} stroke="var(--muted)" />
        )}
        {cortes.map((c, j) => {
          const v = valores[j]
          return (
            <g key={c.revision}>
              {v !== null && (n < 30 || i === j || pos === j || j === n - 1) && (
                <circle
                  cx={x(j)}
                  cy={y(v)}
                  r={i === j && j !== pos ? 6.5 : 4.5}
                  fill="var(--surface)"
                  stroke="var(--navy)"
                  strokeWidth="2.5"
                />
              )}
              {(j === 0 || j === n - 1 || (j % cada === 0 && j + cada <= n - 1)) && (
                <text
                  x={x(j)}
                  y={alto + 28}
                  textAnchor="middle"
                  className={j === pos ? 'ev-fecha-activa' : ''}
                >
                  {fecha(c.fecha)}
                </text>
              )}
            </g>
          )
        })}
        {valores[pos] !== null && (
          <g transform={'translate(' + coord(pos, valores[pos]) + ')'}>
            <circle r="13" fill="var(--amber)" opacity=".14" />
            <circle r="6.5" fill="var(--amber)" stroke="var(--surface)" strokeWidth="2.5" />
          </g>
        )}
      </svg>
      {info && (
        <div
          className="ev-pop"
          aria-hidden
          style={{
            left: x(i) > ancho / 2 ? undefined : Math.min(ancho - 186, x(i) + 13),
            right: x(i) > ancho / 2 ? Math.min(ancho - 186, ancho - x(i) + 12) : undefined,
          }}
        >
          <strong>{fecha(actual.fecha, true)}</strong>
          <b>{valor(actual, m)}</b>
          <small>{variacion(actual, m)}</small>
        </div>
      )}
    </div>
  )
}

export function GraficoCortes({
  cortes,
  pos,
  elegir,
}: {
  cortes: Corte[]
  pos: number
  elegir: (i: number) => void
}) {
  const [modo, cambiar] = useState(0)
  const m = medidas[modo]
  const actual = cortes[pos]
  const previa = cortes[pos - 1]
  const delta = actual.cambio
  const cambio = m === 'entrega' ? delta?.dias : delta?.[m]
  const color = !cambio ? '' : (m === 'entrega' ? cambio > 0 : cambio < 0) ? 'ev-baja' : 'ev-sube'
  return (
    <section className="ev-grafico" aria-label="Historial de proyecciones">
      <div className="ev-barra-grafico">
        <Selector
          labels={['Utilidad', 'Margen', 'Entrega']}
          values={[0, 1, 2]}
          current={modo}
          select={cambiar}
          aria="Indicador histórico"
        />
        <div className="ev-flechas">
          <button disabled={!pos} aria-label="Corte anterior" onClick={() => elegir(pos - 1)}>
            <I name="ChevronLeft" />
          </button>
          <span>{fecha(actual.fecha, true)}</span>
          <button
            disabled={pos === cortes.length - 1}
            aria-label="Corte siguiente"
            onClick={() => elegir(pos + 1)}
          >
            <I name="ChevronRight" />
          </button>
        </div>
      </div>
      <div className="ev-valor" aria-live="polite">
        <p>{nombres[modo]}</p>
        <div>
          <strong>{valor(actual, m)}</strong>
          {previa && (
            <span className={'ev-delta ' + color}>
              {variacion(actual, m)}
              <small> vs. {fecha(previa.fecha)}</small>
            </span>
          )}
        </div>
      </div>
      <Trazado key={modo} cortes={cortes} pos={pos} m={m} elegir={elegir} />
      <div className="ev-leyenda">
        <span>Proyección por corte</span>
        {m === 'entrega' ? (
          <span>Meta al {fecha(actual.termino, true)}</span>
        ) : (
          <span className="ev-punto">Selección</span>
        )}
        <span>
          {m === 'utilidad'
            ? 'CLP sin IVA'
            : m === 'margen'
              ? '% sobre venta'
              : retraso(actual.atraso)}
        </span>
      </div>
    </section>
  )
}
