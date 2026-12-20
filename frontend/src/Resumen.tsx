import { Nombre, useNombres, Frente, useFrente } from './Nombres'
import { cierreVigente } from './motor'
import React, { useState } from 'react'
import { type Panel, type Accion, type Dotacion, type Respaldo, costos } from './motor'
import { I, Modal, Selector } from './ui'
import { Memoria } from './Odin'
import { Curva, DetalleCurva } from './Curva'
import { fecha, numero, pesos, pesosConSigno, retraso, textoLocal } from './formato'
import { Cifra, ConMontos } from './Cifras'
import { respectoAlPlazo } from './Comparador'
import { mensajeController, nombreDotacion, revision, sinRefuerzo } from './propuesta'

type Props = {
  panelVisible: string | undefined
  situarChat: React.RefCallback<HTMLDivElement>
  p: Panel
  comparar?: () => void
  lector?: boolean
  ir: (v: 'Análisis' | 'Controller' | 'Partidas' | 'Importar' | 'Decisión' | 'Bitácora') => void
  revisar: (clave?: Respaldo) => void
  accion: (a: Accion) => Promise<boolean>
  ocupado: boolean
  ficha: () => void
}
function Indicadores({ p, panelVisible }: Pick<Props, 'p' | 'panelVisible'>) {
  const base = cierreVigente(p)
  const a = p.activo
  const conserva = Number.isFinite(a.conservada) && a.conservada >= 0 && a.conservada <= 100
  return (
    <section className="valor51" aria-label="Proyección del escenario activo">
      {base && (
        <p className="base-dotacion">
          <b>Cierre vigente · {base.personas} personas</b> · Utilidad {pesos(base.utilidad)} · Entrega {fecha(base.entrega, true)}
        </p>
      )}
      <div className="cifras51">
        <div>
          <span>{base ? 'Escenario por respaldar · ' + a.personas + ' personas' : 'Utilidad prevista'}</span>
          <strong className="importe51">
            <Cifra
              texto={pesos(a.utilidad)}
              escenario={a.personas}
              panel={panelVisible}
              cierre={p.version}
              respaldado={!base}
            />
          </strong>
          <p>
            Margen{' '}
            {a.margen === null ? (
              'pendiente'
            ) : (
              <b>
                <Cifra
                  texto={a.margen.toFixed(2).replace('.', ',') + ' %'}
                  escenario={a.personas}
                />
              </b>
            )}
          </p>
        </div>
        <div>
          <span>Entrega proyectada</span>
          <strong>
            <Cifra texto={fecha(a.entrega, true)} escenario={a.personas} />
          </strong>
          <p className={'plazo-kpi ' + (a.atraso ? 'atraso' : 'en-fecha')}>
            <I name={a.atraso ? 'Clock3' : 'CircleCheck'} size={16} />
            {retraso(a.atraso)}
          </p>
        </div>
      </div>
      <div className="meta51">
        {conserva && (
          <span>
            {numero(Number(a.conservada.toFixed(1)))} % de la utilidad presupuestada
          </span>
        )}
        <span>Meta contractual el {fecha(p.calculo.objetivo, true)}</span>
      </div>
    </section>
  )
}

const diaYMes = new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'long', timeZone: 'UTC' })

function notaDelCierre(p: Panel) {
  const { impacto, investigacion: caso } = p
  if (
    impacto?.utilidad !== 0 ||
    impacto.antes.id !== p.activo.id ||
    impacto.despues.id !== p.activo.id ||
    p.activo.atraso ||
    caso.fase !== 'Recopilar evidencia' ||
    !caso.tareas.length
  ) return mensajeController(p)

  const n = caso.tareas.length
  const faltan = n === 1 ? 'Falta 1 respaldo' : `Faltan ${n} respaldos`
  return {
    titulo: `${faltan} para comprometer el ${diaYMes.format(new Date(p.calculo.objetivo))}`,
    detalle: caso.tareas[0].pregunta,
    accion: 'Revisar respaldos',
  }
}

function Controller({
  p,
  ir,
  revisar,
  comparar,
  lector,
}: Pick<Props, 'p' | 'ir' | 'revisar' | 'comparar' | 'lector'>) {
  const nombres = useNombres()
  const texto = notaDelCierre(p)
  const r = revision(p)
  const caso = p.investigacion
  const tarea = caso.tareas.find((t) => t.estado === 'no') ?? caso.tareas[0]
  const responsable =
    p.estado.decision?.responsable ||
    tarea?.nombre ||
    (p.vencida
      ? 'Administración'
      : p.estado.restriccion === 'no'
        ? 'Dirección de obra'
        : 'Jefatura')
  const alternativa = p.escenarios.find((e) => e.personas === caso.propuesta)
  const previa = alternativa?.impacto
  const menor = Math.min(...p.calculo.dotaciones)
  const mayor = Math.max(...p.calculo.dotaciones)
  const refuerzo =
    caso.fase === 'Cambio de ruta' && p.activo.personas > menor && p.activo.personas < mayor
      ? p.escenarios.find(
          (e) => e.personas === mayor && e.impacto?.dias === 0 && e.impacto.utilidad < 0
        )
      : undefined
  const mostrar = refuerzo ?? (alternativa?.id !== p.activo.id ? alternativa : undefined)
  const delta = mostrar?.impacto
  const cambio =
    !alternativa &&
    r.habilitada &&
    r.sugerida &&
    !r.cantidad &&
    caso.fase !== 'Bloqueada' &&
    p.impacto?.despues.id === p.activo.id &&
    p.impacto.utilidad !== 0
      ? p.impacto
      : null
  const impacto = previa ?? cambio
  const capacidad = caso.fase === 'Investigar capacidad' && !!alternativa && !!previa && !!tarea
  // El resultado de reforzar se revisa al preguntar o en Decisión. El resumen no lo anticipa.
  if (capacidad) return null
  const partida = caso.partida ?? 'H05'
  const compararAhora = comparar ?? (() => ir('Decisión'))
  const soloComparar = texto.accion.startsWith('Comparar')
  function abrir() {
    if (caso.tareas.length || p.estado.control || sinRefuerzo(p)) ir('Controller')
    else if (!r.pendiente || p.vencida || r.completa) revisar()
    else ir('Decisión')
  }
  return (
    <section className="siguiente51" aria-label="Nota del Controller">
      <div className="etiqueta51">
        {capacidad
          ? `Pasar de ${p.activo.personas} a ${alternativa.personas} personas en ${nombres(partida)}`
          : responsable}
      </div>
      <h2>
        {impacto && (
          <strong className={impacto.utilidad < 0 ? 'costo-extra' : ''}>
            <Cifra
              texto={pesosConSigno(impacto.utilidad)}
              escenario={p.activo.personas}
            />{' '}
          </strong>
        )}
        {previa && alternativa
          ? capacidad
            ? 'de utilidad'
            : 'de utilidad con ' + alternativa.personas + ' personas'
          : cambio
            ? 'frente a ' +
              (cambio.antes.id === cambio.despues.id ? 'la carga anterior' : nombreDotacion(p, cambio.antes.id))
            : nombres(texto.titulo)}
      </h2>
      <p>
        {capacidad && (
          <>
            La entrega se proyecta para el <b>{fecha(alternativa.entrega, true)}</b>
            {previa.dias ? ', ' + respectoAlPlazo(previa.dias).toLowerCase() : ''}.
            Falta confirmar la cuadrilla y los frentes disponibles.
          </>
        )}
        {!capacidad && alternativa && (
          <b>
            {alternativa.disponible ? 'Entrega estimada el ' : 'Entrega por confirmar para el '}
            {fecha(alternativa.entrega, true)}
            {previa && ', ' + respectoAlPlazo(previa.dias).toLowerCase()}.{' '}
          </b>
        )}
        {refuerzo?.impacto && (
          <b>Con {mayor} personas, la utilidad bajaría {pesos(Math.abs(refuerzo.impacto.utilidad))}. </b>
        )}
        {!capacidad && <ConMontos texto={nombres(texto.detalle, texto.titulo.includes(partida) ? [partida] : [])} />}
      </p>
      {mostrar && delta && (
        <details className="calculo51" key={p.version}>
          <summary>
            Ver desglose del impacto <I name="ChevronDown" size={16} />
          </summary>
          {capacidad && <p><Nombre>{tarea.pregunta}</Nombre></p>}
          <dl>
            <div>
              <dt>Refuerzo</dt>
              <dd>{pesosConSigno(delta.refuerzo)}</dd>
            </div>
            <div>
              <dt>Gastos de extensión</dt>
              <dd>{pesosConSigno(delta.extension)}</dd>
            </div>
            <div>
              <dt>Cambio en utilidad</dt>
              <dd>{pesosConSigno(delta.utilidad)}</dd>
            </div>
          </dl>
          <small>
            Variación proyectada al pasar de {p.activo.personas} a {mostrar.personas}{' '}
            personas, en CLP sin IVA al {fecha(p.calculo.corte, true)}.
          </small>
        </details>
      )}
      <div className="paso51">
        {!soloComparar && !lector && (
          <button className="vbtn primary" onClick={abrir}>
            {texto.accion}
          </button>
        )}
        <button
          className={soloComparar || lector ? 'vbtn primary' : 'vbtn alternativa51'}
          onClick={compararAhora}
        >
          Comparar escenarios
        </button>
      </div>
    </section>
  )
}

function Alerta({ p, ir }: Pick<Props, 'p' | 'ir'>) {
  const nombres = useNombres()
  const { alertas } = p.investigacion
  if (!alertas.length) return null
  return (
    <button className="sheet aviso-hoy" onClick={() => ir('Controller')}>
      <I name="TriangleAlert" size={19} />
      <span>
        <b>
          {alertas.length === 1 ? '1 alerta' : alertas.length + ' alertas'}
        </b>
        <span>
          <ConMontos texto={nombres(textoLocal(alertas[0]))} />
        </span>
      </span>
      <I name="ChevronRight" size={18} />
      <span className="sr-only">Revisar alertas con el Controller</span>
    </button>
  )
}
function EstadoRespaldos({ p, revisar, lector }: Pick<Props, 'p' | 'revisar' | 'lector'>) {
  const r = revision(p)
  const destino =
    !lector && r.pendiente && !p.vencida && r.proyectada && r.sugerida
      ? r.siguiente?.clave
      : undefined
  const otroFrente = sinRefuerzo(p)
  const estado = p.estado.control
    ? 'Acta del ' + fecha(p.estado.control.fecha) + ' con ' + numero(p.estado.control.avance) + ' m²'
    : otroFrente
      ? 'Revisar la ruta crítica'
      : p.sinActa
        ? 'Falta el acta de avance'
        : p.activo.dias === 0 && r.pendiente
          ? 'Partida terminada'
          : !r.pendiente
            ? p.decision === 'aprobada'
              ? p.estado.decision?.responsable
                ? 'Tarea asignada a ' + p.estado.decision.responsable
                : 'Acción aprobada'
              : 'Rechazo registrado'
            : p.vencida
              ? 'Oferta vencida'
              : r.completa
                ? 'Pendiente de aprobación'
                : !r.proyectada
                  ? 'Proyección pendiente'
                  : !p.optima
                    ? 'Sugerencia pendiente'
                    : !r.sugerida
                      ? 'Revisar la opción de ' + nombreDotacion(p, p.optima)
                      : r.siguiente.titulo + ' (' + r.siguiente.origen + ')'
  return (
    <button className="estado-respaldos" onClick={() => revisar(destino)}>
      <span className={r.completa ? 'conteo listo' : 'conteo'}>
        {otroFrente ? (
          <I name="GitFork" />
        ) : (
          <>
            {r.completa && <I name="CircleCheck" size={17} />}
            {r.cantidad} / 4
          </>
        )}
      </span>
      <span>
        <b>
          {otroFrente
            ? p.investigacion.partida ? <>Entrega de <Nombre>{p.investigacion.partida}</Nombre></> : <Nombre>H05</Nombre>
            : r.pendiente
              ? 'Respaldos de la propuesta'
              : 'Seguimiento de la propuesta'}
        </b>
        <small>{estado}</small>
      </span>
      <I name="ChevronRight" size={19} />
    </button>
  )
}
export function Resumen({
  p,
  panelVisible,
  situarChat,
  ir,
  accion,
  ocupado,
  ficha,
  revisar,
  comparar,
  lector,
}: Props) {
  const frente = useFrente()
  const [fuentes, verFuentes] = useState(false)
  const a = p.activo
  const nombres = useNombres()
  const m = p.partidas.find((t) => t.id === frente)!
  const plan = p.calculo.partidas.find((t) => t.id === m.id)?.plan
  const r = revision(p)
  return (
    <>
      <div className="inicio51">
        <div className="titular51">
          <h1>Resumen ejecutivo</h1>
          <button className="analizar51" onClick={() => ir('Análisis')}>
            <I name="ChartNoAxesCombined" size={17} /> Ver curva S
          </button>
        </div>
        <div className="proyeccion51">
          <Indicadores p={p} panelVisible={panelVisible} />
        </div>
        <Controller p={p} ir={ir} revisar={revisar} comparar={comparar} lector={lector} />
        <div className="ancla55" ref={situarChat} />
        <Alerta p={p} ir={ir} />
        <details className="detalles51">
          <summary>
            <span><b>Cuadrilla y respaldos · {m.actividad}</b></span>
            <span className="dotacion-actual">{a.personas} personas</span>
            <I name="ChevronDown" size={19} />
          </summary>
          <div className="config51">
            <div className="avance51">
              <small>{nombres(frente)}</small>
              <button className="linkbtn" onClick={ficha}>
                Ver partida <I name="ArrowUpRight" size={15} />
              </button>
              <b>
                {numero(m.avance)} de {numero(m.total)} {m.unidad}
              </b>
              {m.total > 0 && (
                <div className="avance-escala">
                  <progress aria-label={nombres('Avance ' + frente)} value={m.avance} max={m.total} />
                  {plan != null && plan >= 0 && plan <= m.total && (
                    <i aria-hidden="true" style={{ left: (100 * plan) / m.total + '%' }} />
                  )}
                </div>
              )}
              {plan != null && Number.isFinite(plan) && (
                <span className="avance-plan">
                  {plan === m.avance
                    ? 'Avance según el plan'
                    : numero(Math.abs(m.avance - plan)) + ' ' + m.unidad +
                      (m.avance < plan ? ' por debajo del plan' : ' sobre el plan')}
                  {' al '}{fecha(p.calculo.corte)}
                  {plan !== m.total && ' (' + numero(plan) + ' ' + m.unidad + ' previstos)'}
                </span>
              )}
            </div>
            {!lector && (
              <div>
                <div className="juntos equipo">
                  <span>Dotación</span>
                  <Selector
                    aria={nombres('Dotación de ' + frente)}
                    dotacion
                    descripcion="consecuencia-dotacion"
                    values={p.calculo.dotaciones}
                    labels={p.calculo.dotaciones.map(String)}
                    current={a.personas}
                    select={(n) =>
                      n !== a.personas &&
                      void accion({ accion: 'dotacion', personas: n as Dotacion })
                    }
                    disabled={!r.habilitada}
                    busy={ocupado}
                  />
                </div>
                <p className="advertencia" id="consecuencia-dotacion">
                  <I name={r.motivoBloqueo ? 'LockKeyhole' : 'Info'} size={15} />
                  {nombres(r.motivoBloqueo, [frente]) || 'Cambiar la dotación reinicia los respaldos.'}
                </p>
              </div>
            )}
            <EstadoRespaldos p={p} revisar={revisar} lector={lector} />
          </div>
        </details>
        <div className="origen53">
          <span>
            Presupuesto con gastos generales <b>{pesos(p.calculo.presupuesto)}</b> · Datos simulados
          </span>
          <button className="linkbtn" onClick={() => verFuentes(true)}>
            <I name="FileStack" size={16} /> Origen de las cifras
          </button>
        </div>
      </div>
      {fuentes && (
        <Modal
          title="Origen de las cifras"
          sub={'Corte al ' + fecha(p.calculo.corte, true)}
          close={() => verFuentes(false)}
          kind="fuentes53"
        >
          <p>
            {p.calculo.obra} con {a.personas} personas en <Frente />. Montos en CLP sin IVA.
          </p>
          <dl>
            <div>
              <dt>Venta</dt>
              <dd>{pesos(p.calculo.venta)}</dd>
            </div>
            <div>
              <dt>Presupuesto con gastos generales</dt>
              <dd>{pesos(p.calculo.presupuesto)}</dd>
            </div>
            <div>
              <dt>Utilidad inicial</dt>
              <dd>{pesos(p.calculo.utilidad_inicial)}</dd>
            </div>
            <div>
              <dt>Costo proyectado</dt>
              <dd>{pesos(a.costo)}</dd>
            </div>
            <div>
              <dt>{cierreVigente(p) ? 'Utilidad del escenario por respaldar' : 'Utilidad prevista'}</dt>
              <dd>{pesos(a.utilidad)}</dd>
            </div>
            <div>
              <dt>Índice de utilidad conservada</dt>
              <dd>
                {Number.isFinite(a.conservada)
                  ? numero(Number(a.conservada.toFixed(1))) + ' / 100'
                  : 'Sin base'}
              </dd>
            </div>
          </dl>
          <p>
            Datos simulados del ensayo {p.estado.ronda}, cierre {p.version}. El ahorro real queda por conciliar.
          </p>
          <details>
            <summary>Archivos de cálculo</summary>
            <p>
              <b>Meta y entrega.</b> obras.example.csv, dependencias_cpm.csv y supuestos_ruta.csv.
            </p>
            <p>
              <b>Dotación de <Frente />.</b> ofertas_refuerzo.csv y supuestos_ruta.csv, reglas RC-04 y RC-05.
            </p>
            <p>
              <b>Costos.</b> cierres_directos.example.csv, costos_por_terminar.csv, gastos
              generales, ofertas_refuerzo.csv y tarifas_extension.csv.
            </p>
          </details>
          <button
            className="linkbtn"
            onClick={() => {
              verFuentes(false)
              ir('Bitácora')
            }}
          >
            Revisar cambios del ensayo <I name="ArrowRight" size={16} />
          </button>
        </Modal>
      )}
    </>
  )
}
export function Analisis({ p }: Pick<Props, 'p'>) {
  const [consulta, consultar] = useState<string | null>(null)
  const detalle = costos(p)
  return (
    <>
      <div className="cabecera titular51">
        <div>
          <h1>Análisis de obra</h1>
          <p>
            Corte al {fecha(p.calculo.corte, true)}, en CLP sin IVA
          </p>
        </div>
      </div>
      <Curva costos={detalle} details={consultar} />
      {consulta && (
        <Modal
          kind="wide"
          title="Curva S de la obra"
          sub={'Corte oficial del ' + fecha(detalle.corte, true)}
          close={() => consultar(null)}
        >
          <DetalleCurva costos={detalle} consulta={consulta} />
        </Modal>
      )}
    </>
  )
}
export function Bitacora({ p, ir }: { p: Panel; ir: () => void }) {
  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Bitácora</h1>
          {p.historial.length >= 30 ? (
            <p>Últimos 30 eventos de todos los ensayos</p>
          ) : p.estado.ronda > 1 && p.historial.length > 0 ? (
            <p>Historial de todos los ensayos</p>
          ) : null}
        </div>
      </div>
      <Memoria p={p} />
      <div className={p.historial.length ? 'sheet bitacora' : 'sheet bitacora sin-eventos'}>
        {!p.historial.length ? (
          <div className="empty">
            <I name="History" size={27} />
            <h2>Aún no hay cambios</h2>
            <button className="vbtn" onClick={ir}>
              Ir a Hoy
            </button>
          </div>
        ) : (
          p.historial.map((e) => (
            <article key={e.version}>
              <div>
                <h2>{e.operacion}</h2>
                {e.detalle && <p><ConMontos texto={e.detalle} /></p>}
                {!!e.filas.length && (
                  <details open={e.version === p.version}>
                    <summary>
                      Archivos y diferencias <I name="ChevronDown" size={16} />
                    </summary>
                    {e.filas.map((f, j) => (
                      <p key={j}>
                        <ConMontos texto={f} />
                      </p>
                    ))}
                  </details>
                )}
              </div>
              <div className="registro-cierre">
                Cierre {e.version}
                <time dateTime={e.fecha}>{fecha(e.fecha, true)}, {e.fecha.slice(11, 19)} UTC</time>
              </div>
            </article>
          ))
        )}
      </div>
    </>
  )
}
