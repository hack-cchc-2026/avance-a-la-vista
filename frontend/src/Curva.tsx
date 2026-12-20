import React, { useCallback, useEffect, useState } from 'react'
import { fecha, pesos, pesosConSigno } from './formato'
import type { Costos } from './motor'
import { I, Selector } from './ui'

function serie(costos: Costos) {
  const datos = costos.datos
  const puntos = datos.curva_s
  const corte = puntos.findIndex((p) => p.fecha === costos.corte)
  return { datos, puntos, corte }
}
const series = [
  { label: 'Planificado', corto: 'Plan', key: 'pv_clp', sigla: 'PV', color: 'var(--plan)' },
  { label: 'Valor ganado', corto: 'Ganado', key: 'ev_clp', sigla: 'EV', color: 'var(--earned)' },
  { label: 'Costo real', corto: 'Real', key: 'ac_clp', sigla: 'AC', color: 'var(--actual)' },
] as const
const mes = new Intl.DateTimeFormat('es-CL', { month: 'short', timeZone: 'UTC' })
const monto = (valor: number | null) => (valor === null ? 'Sin dato' : pesos(valor))
const desvio = (valor: number | null) => (valor === null ? 'Sin dato' : pesosConSigno(valor))
type Punto = Costos['datos']['curva_s'][number]
const brechas = [
  { clave: 'cv_clp', sigla: 'CV', nombre: 'Desvío de costo', corto: 'Ganado − Real' },
  { clave: 'sv_clp', sigla: 'SV', nombre: 'Desvío de plazo', corto: 'Ganado − Plan' },
] as const

// Las fechas ISO posteriores al corte solo se agrupan si no hay ninguna medición.
function soloPlan(punto: Punto, corte: string) {
  return (
    punto.fecha > corte &&
    punto.ev_clp === null &&
    punto.ac_clp === null &&
    punto.cv_clp === null &&
    punto.sv_clp === null
  )
}

const seriesDeFecha = (futuro: boolean) => (futuro ? series.slice(0, 1) : series)

function Brechas({ punto }: { punto: Punto }) {
  return (
    <div className="chart-gaps">
      {brechas.map(({ clave, sigla, nombre, corto }) => {
        const v = punto[clave]
        return (
          <div key={clave}>
            <span>
              <span className="sr-only">{nombre}, </span>
              {sigla} = {corto}
            </span>
            <b className={v === null ? 'sin-dato' : v < 0 ? 'negative' : v > 0 ? 'favorable' : ''}>
              {desvio(v)}
            </b>
          </div>
        )
      })}
    </div>
  )
}

function LecturaFlotante({
  punto,
  posicion,
  futuro,
}: {
  punto: Punto
  posicion: number
  futuro: boolean
}) {
  return (
    <div
      className={'chart-tooltip' + (posicion > 50 ? ' izquierda' : '')}
      style={{ '--fecha-x': posicion + '%' } as React.CSSProperties}
      aria-hidden="true"
    >
      <div className="chart-tip-date">
        <time dateTime={punto.fecha}>{fecha(punto.fecha, true)}</time>
        <span>CLP sin IVA</span>
      </div>
      {seriesDeFecha(futuro).map((s) => (
        <div key={s.key} className="chart-tip-row">
          <span>
            <i style={{ '--line': s.color } as React.CSSProperties} />
            {s.label}
          </span>
          <b className={punto[s.key] === null ? 'sin-dato' : ''}>{monto(punto[s.key])}</b>
        </div>
      ))}
      {!futuro && <Brechas punto={punto} />}
    </div>
  )
}

// Interpolación visual entre los cierres. Solo hay valores interactivos en fechas informadas.
function tramo(xs: number[], py: number[]) {
  const delta = py.slice(1).map((y, i) => (y - py[i]) / (xs[i + 1] - xs[i]))
  const slope = py.map((_, i) =>
    i === 0
      ? delta[0]
      : i === py.length - 1
        ? delta[i - 1]
        : delta[i] * delta[i - 1] <= 0
          ? 0
          : 2 / (1 / delta[i] + 1 / delta[i - 1]),
  )
  return py.reduce((d, y, i) => {
    if (!i) return 'M' + xs[i] + ' ' + y
    const dx = (xs[i] - xs[i - 1]) / 3
    return (
      d +
      ' C' +
      (xs[i - 1] + dx) +
      ' ' +
      (py[i - 1] + slope[i - 1] * dx) +
      ' ' +
      (xs[i] - dx) +
      ' ' +
      (y - slope[i] * dx) +
      ' ' +
      xs[i] +
      ' ' +
      y
    )
  }, '')
}

// Una medición ausente deja una interrupción, sin desplazar las fechas posteriores.
function trazo(xs: number[], vals: (number | null)[], altura: (v: number) => number) {
  const segmentos: string[] = []
  let alturas: number[] = []
  vals.forEach((valor, i) => {
    if (valor !== null) alturas.push(altura(valor))
    if (alturas.length && (valor === null || i === vals.length - 1)) {
      const fin = valor === null ? i : i + 1
      segmentos.push(tramo(xs.slice(fin - alturas.length, fin), alturas))
      alturas = []
    }
  })
  return segmentos.join(' ')
}

// Interacción inspirada en Metric Card (Kokonut) e Interactive Line Chart (Pace UI).
export function Curva({ details, costos }: { details: (consulta: string) => void; costos: Costos }) {
  const { datos, puntos: programa, corte } = serie(costos)
  // Al cambiar de fecha se vuelven a montar algunos puntos, pero la entrada es de la vista.
  const [entrada, setEntrada] = useState(true)
  const terminarEntrada = useCallback(() => setEntrada(false), [])
  useEffect(() => {
    if (!entrada) return
    const reducir = matchMedia('(prefers-reduced-motion: reduce)')
    if (reducir.matches) return terminarEntrada()
    reducir.addEventListener('change', terminarEntrada)
    return () => reducir.removeEventListener('change', terminarEntrada)
  }, [entrada, terminarEntrada])
  const [hastaCorte, acotar] = useState(false)
  const puntos = hastaCorte && corte >= 0 ? programa.slice(0, corte + 1) : programa
  const dias = puntos.map((p) => Date.parse(p.fecha))
  const lapso = dias[dias.length - 1] - dias[0]
  const xs = dias.map((d) => (lapso ? (100 * (d - dias[0])) / lapso : 0))
  // Solo cambia la escala del eje. Ninguna serie ni brecha se recalcula en el navegador.
  const maximo = Math.max(0, ...puntos.flatMap((p) => series.map((s) => p[s.key] ?? 0)))
  const paso = Math.max(1, Math.ceil(maximo / 1_000_000_000)) * 250
  const divisiones = Math.max(3, Math.ceil(maximo / (paso * 1_000_000)))
  const marks = Array.from({ length: divisiones + 1 }, (_, n) => (divisiones - n) * paso)
  const altura = (v: number) => 100 - (100 * v) / (marks[0] * 1_000_000)
  const rutas = series.map((s) =>
    trazo(
      xs,
      puntos.map((p) => p[s.key]),
      altura,
    ),
  )
  const [seleccion, seleccionar] = useState<number | null>(null)
  const [exploracion, explorar] = useState<number | null>(null)
  const [inspeccion, inspeccionar] = useState(false)
  const abierta = inspeccion || exploracion !== null
  const [anuncio, anunciar] = useState('')
  const [show, setShow] = useState([true, true, true])
  const [destacada, destacar] = useState<number | null>(null)
  const opacidad = (n: number) =>
    destacada === null || destacada === n || !show[destacada] ? 1 : 0.14
  const i = Math.min(puntos.length - 1, exploracion ?? seleccion ?? corte)
  const punto = puntos[i]
  const toggle = (index: number) => setShow((s) => s.map((v, n) => (index === n ? !v : v)))
  const lectura = (indice: number) => {
    const valor = puntos[indice]
    if (soloPlan(valor, costos.corte)) {
      return [fecha(valor.fecha, true), 'Planificado ' + monto(valor.pv_clp), 'Sin cierre'].join(', ')
    }
    return [
      fecha(valor.fecha, true),
      ...series.map((s) => s.label + ' ' + monto(valor[s.key])),
      ...brechas.map((b) => b.nombre + ' ' + desvio(valor[b.clave])),
    ].join(', ')
  }
  const indiceEn = (e: React.PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    const pct = (100 * (e.clientX - box.left)) / box.width
    return xs.reduce((idx, x, k) => (Math.abs(x - pct) < Math.abs(xs[idx] - pct) ? k : idx), 0)
  }
  // El ratón previsualiza. Un clic, un toque o el teclado fijan la fecha en la banda.
  function elegir(indice: number, desdeBoton = false) {
    const siguiente = Math.min(puntos.length - 1, Math.max(0, indice))
    explorar(null)
    inspeccionar(true)
    seleccionar(siguiente)
    anunciar(desdeBoton ? lectura(siguiente) : '')
  }
  useEffect(() => {
    if (!abierta && (seleccion === null || seleccion === corte)) return
    function restablecer(e: KeyboardEvent) {
      if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector('dialog[open]')) return
      inspeccionar(false)
      seleccionar(null)
      explorar(null)
      anunciar('')
    }
    document.addEventListener('keydown', restablecer)
    return () => document.removeEventListener('keydown', restablecer)
  }, [abierta, corte, seleccion])
  if (corte < 0) {
    return (
      <section className="surface chart curva-analisis">
        <h2>Curva S de la obra</h2>
        <p>Sin medición para el corte del {fecha(costos.corte, true)}.</p>
      </section>
    )
  }
  const futuro = soloPlan(punto, costos.corte)
  function verDatos() {
    // Al abrir el diálogo conservamos la fecha fijada, sin tomar el paso del ratón por la curva.
    explorar(null)
    inspeccionar(false)
    details(puntos[seleccion ?? corte]?.fecha ?? costos.corte)
  }
  return (
    <section
      className="surface chart curva-analisis"
      data-entrada={entrada}
      onFocusCapture={terminarEntrada}
      onPointerDownCapture={terminarEntrada}
      onClickCapture={terminarEntrada}
    >
      <div className="curva-encabezado">
        <h2>
          Curva S de la obra <span className="scope">{datos.partidas_conciliadas} partidas</span>
        </h2>
        <Selector
          aria="Rango del gráfico"
          labels={['Programa completo', 'Hasta el corte']}
          values={[0, 1]}
          current={Number(hastaCorte)}
          select={(modo) => {
            acotar(modo === 1)
            if (modo === 1 && seleccion !== null && seleccion > corte) seleccionar(null)
            explorar(null)
            inspeccionar(false)
            anunciar('')
          }}
        />
        <button onClick={verDatos} className="linkbtn" aria-haspopup="dialog">
          <I name="Table2" size={16} />
          Ver datos
        </button>
      </div>
      <div className="chart-info">
        <span>
          Millones de CLP{' '}
          <span className="chart-hint">
            del {fecha(puntos[0].fecha)} al {fecha(puntos[puntos.length - 1].fecha, true)}
          </span>
        </span>
        <div
          className="legend"
          role="group"
          aria-label="Series visibles en el gráfico"
          onPointerEnter={terminarEntrada}
        >
          {series.map((s, n) => (
            <button
              type="button"
              key={s.key}
              style={{ '--line': s.color } as React.CSSProperties}
              onClick={() => {
                destacar(null)
                if (!show[n] || show.filter(Boolean).length > 1) toggle(n)
              }}
              onPointerEnter={(e) => {
                if (e.pointerType === 'mouse') destacar(n)
              }}
              onPointerLeave={() => destacar(null)}
              onFocus={(e) => {
                if (e.currentTarget.matches(':focus-visible')) destacar(n)
              }}
              onBlur={() => destacar(null)}
              aria-disabled={show[n] && show.filter(Boolean).length === 1}
              aria-pressed={show[n]}
              aria-label={s.label}
            >
              <i />
              <span className="nombre-serie">{s.label}</span>
              <span className="nombre-breve">{s.corto}</span>
            </button>
          ))}
        </div>
      </div>
      <span id="curva-teclado" className="sr-only">
        Usa las flechas para recorrer las fechas, Inicio y Fin para ir a los extremos y Escape para
        volver al corte.
      </span>
      <div
        className="graph"
        role="slider"
        aria-label="Consultar valores de la curva por fecha"
        aria-describedby="curva-teclado"
        aria-valuemin={1}
        aria-valuemax={puntos.length}
        aria-valuenow={i + 1}
        aria-valuetext={lectura(i)}
        tabIndex={0}
        onFocus={(e) => {
          if (e.currentTarget.matches(':focus-visible')) inspeccionar(true)
        }}
        onBlur={() => inspeccionar(false)}
        onPointerEnter={(e) => {
          terminarEntrada()
          if (e.pointerType === 'mouse') explorar(indiceEn(e))
        }}
        onPointerMove={(e) => {
          if (!e.isPrimary) return
          if (e.pointerType === 'mouse' && e.buttons === 1) elegir(indiceEn(e))
          else explorar(indiceEn(e))
        }}
        onPointerDown={(e) => {
          if (!e.isPrimary || e.button !== 0) return
          e.currentTarget.setPointerCapture(e.pointerId)
          if (e.pointerType === 'mouse') elegir(indiceEn(e))
          else explorar(indiceEn(e))
        }}
        onPointerUp={(e) => {
          // Con tacto o lápiz, el navegador puede cancelar el gesto para desplazar la página.
          if (e.isPrimary && e.button === 0 && e.pointerType !== 'mouse') elegir(indiceEn(e))
        }}
        onPointerLeave={(e) => {
          explorar(null)
          if (e.pointerType === 'mouse') inspeccionar(false)
        }}
        onPointerCancel={() => {
          inspeccionar(false)
          explorar(null)
        }}
        onKeyDown={(e) => {
          const k: Record<string, number> = {
            ArrowLeft: i - 1,
            ArrowRight: i + 1,
            ArrowUp: i + 1,
            ArrowDown: i - 1,
            Home: 0,
            End: puntos.length - 1,
          }
          if (typeof k[e.key] === 'number') {
            e.preventDefault()
            elegir(k[e.key])
          }
        }}
      >
        {marks.map((m, n) => (
          <div className="guide" key={n} style={{ top: (n * 100) / divisiones + '%' }}>
            <span>{m.toLocaleString('es-CL')}</span>
          </div>
        ))}
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
          onAnimationEnd={terminarEntrada}
        >
          {show[0] && puntos.length > 1 && (
            <path d={rutas[0] + ' L100 100 L0 100Z'} fill="var(--wash)" opacity={opacidad(0)} />
          )}
          {/* El guion del costo empieza entre dos puntos del plan cuando las líneas coinciden. */}
          {[1, 2, 0].map(
            (n) =>
              show[n] && (
                <path
                  d={rutas[n]}
                  key={n}
                  opacity={opacidad(n)}
                  stroke={series[n].color}
                  strokeWidth={n === 1 ? 3.5 : 2.5}
                  fill="none"
                  strokeDasharray={n === 0 ? '0.5 13.5' : n === 2 ? '4.5 9.5' : undefined}
                  strokeDashoffset={n === 2 ? -5 : undefined}
                  strokeLinecap="round"
                  vectorEffect="non-scaling-stroke"
                />
              ),
          )}
        </svg>
        {show[2] &&
          puntos.map(
            (p, j) =>
              p.ac_clp !== null &&
              j !== i && (
                <i
                  className="point sample"
                  key={p.fecha}
                  aria-hidden="true"
                  style={{ left: xs[j] + '%', top: altura(p.ac_clp) + '%', opacity: opacidad(2) }}
                />
              ),
          )}
        <div
          aria-hidden="true"
          className={'marker' + (xs[corte] === 100 ? ' extremo' : '')}
          style={{ left: xs[corte] + '%' }}
        >
          <span>Corte del {fecha(costos.corte)}</span>
        </div>
        {(i !== corte || abierta) && (
          <div aria-hidden="true" className="chart-cursor" style={{ left: xs[i] + '%' }} />
        )}
        {puntos.map(
          (p, j) =>
            (j !== corte || hastaCorte) && (
              <span key={j} className="axis" style={{ left: xs[j] + '%' }}>
                {mes.format(new Date(p.fecha)).replace('.', '')}
              </span>
            ),
        )}
        {series.map(
          (s, n) =>
            show[n] &&
            punto[s.key] !== null && (
              <i
                key={n}
                aria-hidden="true"
                className={n === 2 ? 'point sample selected' : n === 1 ? 'point ganado' : 'point plan'}
                style={{
                  left: xs[i] + '%',
                  top: altura(punto[s.key]!) + '%',
                  opacity: opacidad(n),
                  background: n === 2 ? undefined : s.color,
                }}
              />
            ),
        )}
        {abierta && <LecturaFlotante punto={punto} posicion={xs[i]} futuro={futuro} />}
      </div>
      <div
        className={'chart-readout' + (abierta ? ' inspeccion' : '')}
        onBlur={(e) => {
          if (!(e.relatedTarget instanceof Element && e.relatedTarget.matches('.graph')))
            inspeccionar(false)
        }}
      >
        <div className="chart-calendar" role="group" aria-label="Cambiar fecha del gráfico">
          <button
            type="button"
            aria-label="Fecha anterior"
            aria-disabled={i === 0}
            onClick={() => i > 0 && elegir(i - 1, true)}
          >
            <I name="ChevronLeft" size={17} />
          </button>
          <button
            type="button"
            aria-label={(i === corte ? 'Corte del ' : 'Consulta ') + fecha(punto.fecha, true) + '. Volver al corte'}
            title="Volver al corte"
            onClick={() => elegir(corte, true)}
          >
            {i !== corte && <span className="chart-consulta">Consulta</span>}
            <time dateTime={punto.fecha}>{fecha(punto.fecha, true)}</time>
          </button>
          <button
            type="button"
            aria-label="Fecha siguiente"
            aria-disabled={i === puntos.length - 1}
            onClick={() => i < puntos.length - 1 && elegir(i + 1, true)}
          >
            <I name="ChevronRight" size={17} />
          </button>
        </div>
        <dl>
          {seriesDeFecha(futuro).map((s) => (
            <div key={s.key}>
              <dt>
                <span aria-hidden="true">{s.corto}</span>
                <span className="sr-only">{s.label}</span>
              </dt>
              <dd>{monto(punto[s.key])}</dd>
            </div>
          ))}
          {futuro && (
            <div>
              <dt>Estado</dt>
              <dd className="sin-dato">Sin cierre</dd>
            </div>
          )}
        </dl>
        {!futuro && <Brechas punto={punto} />}
        <span role="status" className="sr-only">
          {anuncio}
        </span>
      </div>
      <div
        className="chart-foot"
        role="group"
        aria-label={'Indicadores de toda la obra al ' + fecha(costos.corte, true)}
      >
        <span className="cut-key" aria-hidden="true">
          Indicadores al {fecha(costos.corte)}
        </span>
        <button onClick={verDatos} aria-haspopup="dialog">
          <span>
            Desvío de costo <small>CV</small>
          </span>
          <strong className={datos.obra.cv_clp !== null && datos.obra.cv_clp < 0 ? 'negative' : ''}>
            {datos.obra.cv_clp === null ? 'Sin dato' : pesos(datos.obra.cv_clp)}
          </strong>
        </button>
        <button onClick={verDatos} aria-haspopup="dialog">
          <span>
            Índice de plazo <small>SPI</small>
          </span>
          <strong>{datos.spi?.toFixed(3).replace('.', ',') ?? 'Sin dato'}</strong>
        </button>
        <button onClick={verDatos} aria-haspopup="dialog">
          <span>
            Índice de costo <small>CPI</small>
          </span>
          <strong>{datos.cpi?.toFixed(3).replace('.', ',') ?? 'Sin dato'}</strong>
        </button>
      </div>
    </section>
  )
}

const columnas = [
  ...series.map((s) => ({ clave: s.key, nombre: s.label, sigla: s.sigla, formato: monto })),
  ...brechas.map((b) => ({ ...b, formato: desvio })),
]

export function DetalleCurva({ costos, consulta }: { costos: Costos; consulta: string }) {
  const { datos, puntos, corte } = serie(costos)
  // Solo se combinan las celdas vacías del tramo final. Cada fecha conserva su plan.
  let inicioPlan = puntos.length
  while (inicioPlan > 0 && soloPlan(puntos[inicioPlan - 1], costos.corte)) inicioPlan--
  return (
    <div className="stack chart-detalle">
      <p>
        {consulta !== costos.corte && (
          <strong>Consulta del <time dateTime={consulta}>{fecha(consulta, true)}</time>. </strong>
        )}
        Costos directos acumulados en CLP sin IVA para {datos.partidas_conciliadas} partidas conciliadas.
      </p>
      <table role="table" aria-label="Costos y desvíos por fecha">
        <thead role="rowgroup">
          <tr role="row">
            <th scope="col" role="columnheader">Fecha</th>
            {columnas.map((c) => (
              <th key={c.clave} scope="col" role="columnheader">
                {c.nombre} ({c.sigla})
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {puntos.map((p, i) => (
            <tr
              key={p.fecha}
              role="row"
              aria-current={p.fecha === consulta ? 'true' : undefined}
              className={i === corte ? 'chosen' : i >= inicioPlan ? 'chart-pendiente' : ''}
            >
              <th scope="row" role="rowheader">
                <time dateTime={p.fecha}>{fecha(p.fecha, true)}</time>
                {i === corte ? (
                  <small>Corte oficial</small>
                ) : p.fecha === consulta && <small className="chart-consulta">Consulta</small>}
              </th>
              {(i < inicioPlan ? columnas : columnas.slice(0, 1)).map((c) => (
                <td role="cell" key={c.clave}>
                  <span className="chart-etiqueta" aria-hidden="true">{c.nombre}</span>
                  <span className="chart-valor">{c.formato(p[c.clave])}</span>
                </td>
              ))}
              {i === inicioPlan && (
                <td role="cell" rowSpan={puntos.length - inicioPlan} colSpan={columnas.length - 1}>
                  Sin cierre
                  <span className="chart-etiqueta" aria-hidden="true">Planificado</span>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      <h3>Obra al {fecha(costos.corte, true)}</h3>
      <dl className="pairs">
        {[
          [
            'Desvío de plazo (EV − PV)',
            datos.obra.sv_clp === null ? 'Sin dato' : pesos(datos.obra.sv_clp),
          ],
          [
            'Desvío de costo (EV − AC)',
            datos.obra.cv_clp === null ? 'Sin dato' : pesos(datos.obra.cv_clp),
          ],
          ['Índice de plazo (EV / PV)', datos.spi?.toFixed(3).replace('.', ',') ?? 'Sin dato'],
          ['Índice de costo (EV / AC)', datos.cpi?.toFixed(3).replace('.', ',') ?? 'Sin dato'],
        ].map(([a, b]) => (
          <div key={a}>
            <dt>{a}</dt>
            <dd>{b}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
