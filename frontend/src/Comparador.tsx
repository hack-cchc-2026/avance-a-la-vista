import type { Escenario, Panel } from './motor'
import { fecha, pesos, pesosConSigno, retraso } from './formato'
import { I } from './ui'
import './comparador.css'

export type Consulta = {
  panel: Panel
  vista: Escenario
  ver: (escenario: Escenario) => void
}

export const respectoAlPlazo = (dias: number) =>
  dias === 0
    ? 'Misma fecha'
    : Math.abs(dias) +
      (Math.abs(dias) === 1 ? ' día' : ' días') +
      (dias < 0 ? ' antes' : ' después')

export function Comparador({ panel, vista, ver }: Consulta) {
  const { activo, escenarios, optima } = panel
  const cambio = vista.id !== activo.id && vista.impacto
  return (
    <>
      <div className="dc-flex cp-head">
        <h2 id="titulo-comparador">Utilidad proyectada al cierre</h2>
        <span className="dc-note">Meta · {fecha(panel.calculo.objetivo, true)}</span>
      </div>
      <p className="dc-note cp-note">Consulta una ruta sin cambiar la dotación ni los respaldos.</p>
      <div className="cp-options" role="group" aria-label="Comparar escenarios de P165">
        {escenarios.map((e) => {
          const actual = e.id === activo.id
          const abierta = e.id === vista.id
          const ganancia = e.impacto?.utilidad
          return (
            <button
              key={e.id}
              type="button"
              aria-pressed={abierta}
              aria-controls="ruta-consultada"
              onClick={() => ver(e)}
              className="cp-option"
            >
              <span className="cp-title">
                <b>{e.personas} personas</b>
                <span className="cp-code">{e.id}</span>
              </span>
              <span
                className={'cp-state ' + (actual ? 'cp-active' : !e.disponible ? 'cp-wait' : '')}
              >
                {actual ? 'Activa' : e.disponible ? 'Disponible' : 'Por confirmar'}
              </span>
              <strong className="cp-money">{pesos(e.utilidad)}</strong>
              <span
                className={
                  'cp-net ' + (!actual && ganancia ? (ganancia > 0 ? 'cp-plus' : 'cp-minus') : '')
                }
              >
                {actual
                  ? 'Referencia'
                  : ganancia == null
                    ? 'Sin comparativa'
                    : pesosConSigno(ganancia) + ' frente a ' + activo.id}
              </span>
              <span className="cp-meta">
                <span>
                  Entrega{' '}
                  <b>
                    {fecha(e.entrega, e.entrega.slice(0, 4) !== panel.calculo.objetivo.slice(0, 4))}
                  </b>
                </span>
                <span className={e.atraso ? 'cp-minus' : 'cp-plus'}>{retraso(e.atraso)}</span>
                <span>
                  Refuerzo <b>{pesos(e.refuerzo)}</b>
                </span>
                <span>
                  Extensión <b>{pesos(e.extension)}</b>
                </span>
              </span>
              <span className="cp-view">
                {abierta ? 'Ruta visible' : 'Ver ruta'}{' '}
                <I name={abierta ? 'Check' : 'Route'} size={16} />
              </span>
            </button>
          )
        })}
      </div>
      <div className="cp-readout" role="status">
        <span>
          <b>
            {vista.id} · {vista.personas} personas
          </b>{' '}
          · Costo final <bdi className="numero">{pesos(vista.costo)}</bdi>
          {vista.margen != null && (
            <> · Margen <bdi className="numero">{vista.margen.toFixed(2).replace('.', ',')} %</bdi></>
          )}
        </span>
        {cambio && (
          <div className="cp-efecto" data-costo={cambio.utilidad < 0}>
            <I name={cambio.dias === 0 ? 'Route' : 'GitFork'} size={20} />
            <div>
              <b>
                De {activo.personas} a {vista.personas} personas ·{' '}
                <bdi className="numero">{pesosConSigno(cambio.utilidad)}</bdi> de utilidad ·{' '}
                {respectoAlPlazo(cambio.dias).toLowerCase()}
              </b>
              <span className="cp-costes">
                <span>Refuerzo <bdi className="numero">{pesosConSigno(cambio.refuerzo)}</bdi></span>
                <span>Extensión <bdi className="numero">{pesosConSigno(cambio.extension)}</bdi></span>
              </span>
              {cambio.dias === 0 &&
                panel.investigacion.fase === 'Cambio de ruta' &&
                panel.investigacion.partida && (
                  <span>
                    {panel.investigacion.partida} fija la entrega. Reforzar P165 no recupera días.
                  </span>
                )}
            </div>
          </div>
        )}
        {vista.id === optima && (
          <span className="cp-plus">Menor costo entre las dotaciones disponibles.</span>
        )}
      </div>
    </>
  )
}
