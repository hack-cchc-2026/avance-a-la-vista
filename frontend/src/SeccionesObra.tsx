import { useState, type ReactNode } from 'react'
import type { Obra } from './carteraDatos'
import { fecha, numero, pesos, pesosConSigno } from './formato'
import { HistorialFicha } from './CarteraObra'
import { LineaBase } from './ImportarCChC'
import { Navegacion } from './Navegacion'
import { PieSecciones } from './Movil'
import { vistas, nombreVista, type Seccion } from './secciones'
import { I } from './ui'
import './seccionesObra.css'

export type DetalleObra = 'Análisis' | 'Partidas' | 'Controller' | 'Bitácora' | 'Archivo'

export function seccionesObra(obra: Obra) {
  const secciones: Seccion[] = ['Resumen']
  if (obra.partidas.length) {
    secciones.push('Chat', 'Análisis', 'Partidas')
    if (obra.abiertos.length) secciones.push('Controller')
    secciones.push('Gemelos')
    if (obra.partidas_con_ofertas?.length) secciones.push('Decisión')
    if (obra.partidas_con_promesas?.length || obra.verificadas) secciones.push('Promesas')
  }
  if (obra.cchc) secciones.push('Archivo')
  if (obra.historial.length) secciones.push('Bitácora')
  return secciones
}

export function MenuObra({
  obra,
  vista,
  ir,
  ocupado,
}: {
  obra: Obra
  vista: Seccion
  ir: (seccion: Seccion) => void
  ocupado: boolean
}) {
  const [menu, abrir] = useState(false)
  const disponibles = seccionesObra(obra)
  const preferidas: Seccion[] = [
    'Resumen',
    'Chat',
    'Partidas',
    'Decisión',
    'Análisis',
    'Bitácora',
    'Archivo',
  ]
  const directas = preferidas.filter((v) => disponibles.includes(v)).slice(0, 4)
  const otras = disponibles.filter((v) => !directas.includes(v))
  return (
    <>
      <Navegacion
        vista={vista}
        ir={ir}
        disponibles={disponibles}
        cerrarMenu={menu ? () => abrir(false) : undefined}
        conCarga={false}
        bloqueado={ocupado}
      />
      <button
        className="op-menu vbtn"
        aria-haspopup="dialog"
        aria-expanded={menu}
        disabled={ocupado}
        onClick={() => abrir(true)}
      >
        <I name="PanelLeft" /> Secciones
      </button>
      <PieSecciones
        vista={vista}
        directas={directas}
        ir={ir}
        bloqueado={ocupado}
        mas={
          otras.length
            ? (elegir) => (
                <div className="otras-vistas">
                  {otras.map((v) => (
                    <button
                      key={v}
                      aria-current={v === vista ? 'page' : undefined}
                      onClick={() => elegir(() => ir(v))}
                    >
                      <I name={v === 'Chat' ? 'MessageSquareText' : vistas[v]} />
                      {nombreVista(v)}
                      <I name="ChevronRight" />
                    </button>
                  ))}
                </div>
              )
            : undefined
        }
      />
    </>
  )
}

export function EncabezadoObra({
  obra,
  titulo,
  children,
}: {
  obra: Obra
  titulo: string
  children?: ReactNode
}) {
  return (
    <header className="ct-titulo">
      <div>
        <p className="ct-meta">
          {obra.nombre} · Revisión {obra.revision}
          {obra.semanal
            ? ' · Ensayo semanal con datos simulados'
            : obra.sintetico && ' · Datos sintéticos'}
          {obra.archivada && ' · Archivada'}
        </p>
        <h1>{titulo}</h1>
      </div>
      {children}
    </header>
  )
}

function Analisis({ obra }: { obra: Obra }) {
  const real = obra.partidas.reduce((s, p) => s + p.real, 0)
  const pendiente = obra.partidas.reduce((s, p) => s + p.pendiente, 0)
  const costos = obra.partidas
    .map((p) => ({
      ...p,
      presupuesto: p.cantidad * p.precio,
      diferencia: p.real + p.pendiente - p.cantidad * p.precio,
    }))
    .sort((a, b) => b.diferencia - a.diferencia)
  return (
    <>
      <dl className="op-totales">
        <div>
          <dt>Costo real directo</dt>
          <dd>{pesos(real)}</dd>
        </div>
        <div>
          <dt>Pendiente directo</dt>
          <dd>{pesos(pendiente)}</dd>
        </div>
        <div>
          <dt>Gastos generales</dt>
          <dd>{pesos(obra.generales)}</dd>
        </div>
        <div>
          <dt>Costo proyectado</dt>
          <dd>{pesos(obra.costo)}</dd>
        </div>
      </dl>
      <section className="op-lista" aria-labelledby="costos-obra">
        <h2 id="costos-obra">Costo directo por partida</h2>
        <p>
          Ordenado por diferencia entre la proyección y el presupuesto. Un valor positivo indica
          sobrecosto.
        </p>
        <ul>
          {costos.map((p) => (
            <li key={p.codigo}>
              <div>
                <b>
                  {p.codigo} · {p.actividad}
                </b>
                <small>Presupuesto {pesos(p.presupuesto)}</small>
              </div>
              <div>
                Proyección {pesos(p.real + p.pendiente)}
                <small>
                  Real {pesos(p.real)} · Pendiente {pesos(p.pendiente)}
                </small>
              </div>
              <strong className={p.diferencia > 0 ? 'ct-atraso' : ''}>
                {pesosConSigno(p.diferencia)}
              </strong>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

type Props = {
  obra: Obra
  seccion: DetalleObra
  lector: boolean
  consultar: (codigo: string) => void
  ofertas: (codigo: string) => void
  ficha: () => void
  evolucion: () => void
}

export function SeccionesObra({
  obra,
  seccion,
  lector,
  consultar,
  ofertas,
  ficha,
  evolucion,
}: Props) {
  const [filtro, filtrar] = useState('')
  const control = seccion === 'Controller'
  const partidas = obra.partidas.filter(
    (p) =>
      (!control || obra.abiertos.includes(p.codigo)) &&
      (p.codigo + ' ' + p.actividad)
        .toLocaleLowerCase('es')
        .includes(filtro.trim().toLocaleLowerCase('es'))
  )
  const titulos = { Controller: 'Alertas abiertas', Archivo: 'Línea base CChC' }
  return (
    <div className="op">
      <EncabezadoObra
        obra={obra}
        titulo={seccion === 'Archivo' || control ? titulos[seccion] : seccion}
      >
        {seccion === 'Partidas' && (
          <button className="vbtn" onClick={ficha}>
            <I name="CalendarDays" /> Abrir programación
          </button>
        )}
        {seccion === 'Análisis' && !obra.archivada && (
          <button className="vbtn" onClick={evolucion}>
            <I name="ChartNoAxesCombined" /> Ver evolución
          </button>
        )}
      </EncabezadoObra>
      {seccion === 'Bitácora' && <HistorialFicha obra={obra} />}
      {seccion === 'Análisis' && <Analisis obra={obra} />}
      {seccion === 'Archivo' && obra.cchc && <LineaBase datos={obra.cchc} />}
      {(control || seccion === 'Partidas') && (
        <div className="op-lista">
          <div className="ct-juntos">
            <p>
              {control
                ? 'Consulta la evidencia de cada partida en el Controller.'
                : 'Revisa el programa y contrasta las ofertas con el costo pendiente de cada partida.'}
            </p>
            <label className="ct-campo">
              Buscar partida
              <input
                type="search"
                value={filtro}
                onChange={(e) => filtrar(e.target.value)}
                placeholder="Código o actividad"
              />
            </label>
          </div>
          {!partidas.length && (
            <p role="status">{filtro ? 'No hay coincidencias.' : 'Sin partidas que mostrar.'}</p>
          )}
          <ul>
            {partidas.map((p) => {
              const tiene = obra.partidas_con_ofertas?.includes(p.codigo)
              const admite = !lector && !obra.semanal && !obra.archivada && p.avance < p.cantidad
              return (
                <li key={p.codigo}>
                  <div>
                    <b>
                      {p.codigo} · {p.actividad}
                    </b>
                    <small>
                      {numero(p.avance)} de {numero(p.cantidad)} {p.unidad} · Fin el{' '}
                      {fecha(p.fin, true)}
                    </small>
                  </div>
                  <div>
                    Pendiente {pesos(p.pendiente)}
                    <small>
                      {p.avance === p.cantidad
                        ? 'Terminada'
                        : p.holgura
                          ? 'Holgura de ' + p.holgura + (p.holgura === 1 ? ' día' : ' días')
                          : 'Ruta crítica'}
                    </small>
                  </div>
                  <div className="ct-acciones">
                    <button className="linkbtn" onClick={() => consultar(p.codigo)}>
                      Consultar<span className="sr-only"> {p.codigo}</span>
                    </button>
                    {(tiene || admite) && !control && (
                      <button className="vbtn" onClick={() => ofertas(p.codigo)}>
                        {tiene ? 'Comparar ofertas' : 'Registrar oferta'}
                        <span className="sr-only"> {p.codigo}</span>
                      </button>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </div>
  )
}
