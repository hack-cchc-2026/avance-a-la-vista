import React, { useState } from 'react'
import { type Panel, type Accion, type Dotacion, type Respaldo, costos } from './motor'
import { I, Modal, Selector } from './ui'
import { Modelo } from './Modelo'
import { Memoria } from './Odin'
import frente from './assets/frente.webp'
import { Curva, DetalleCurva } from './Curva'
import { fecha, numero, pesos, pesosConSigno, retraso, textoLocal } from './formato'
import { Cifra, ConMontos } from './Cifras'
import { respectoAlPlazo } from './Comparador'
import { mensajeController, revision, sinRefuerzo } from './propuesta'

type Props = {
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
function Indicadores({ p }: { p: Panel }) {
  const a = p.activo
  const conserva = Number.isFinite(a.conservada) && a.conservada >= 0 && a.conservada <= 100
  return (
    <section className="valor51" aria-label="Proyección del escenario activo">
      <div className="etiqueta51">
        <I name="HardHat" size={17} />
        Escenario activo · {a.id} · {a.personas} personas
      </div>
      <div className="cifras51">
        <div>
          <span>Utilidad prevista</span>
          <strong className="importe51">
            <Cifra texto={pesos(a.utilidad)} escenario={a.personas} />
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
            <i aria-hidden="true">
              <i style={{ width: a.conservada + '%' }} />
            </i>
            {numero(Number(a.conservada.toFixed(1)))} % de utilidad presupuestada
          </span>
        )}
        <span>Meta · {fecha(p.calculo.objetivo, true)}</span>
      </div>
    </section>
  )
}

function Controller({
  p,
  ir,
  revisar,
  comparar,
  lector,
}: Pick<Props, 'p' | 'ir' | 'revisar' | 'comparar' | 'lector'>) {
  const texto = mensajeController(p)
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
  const refuerzo =
    caso.fase === 'Cambio de ruta' && p.activo.personas === 8
      ? p.escenarios.find(
          (e) => e.personas === 12 && e.impacto?.dias === 0 && e.impacto.utilidad < 0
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
    p.impacto?.despues.id === p.activo.id
      ? p.impacto
      : null
  const impacto = previa ?? cambio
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
        <I name="Scan" size={17} />
        Controller · {caso.partida ?? 'H05'} · {responsable}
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
          ? 'de utilidad con ' + alternativa.personas + ' personas'
          : cambio
            ? 'frente a ' +
              (cambio.antes.id === cambio.despues.id ? 'la carga anterior' : cambio.antes.id)
            : texto.titulo}
      </h2>
      <p>
        {alternativa && (
          <b>
            {alternativa.disponible ? 'Alternativa' : 'Por confirmar'} ·{' '}
            {fecha(alternativa.entrega, true)}
            {previa && ' · ' + respectoAlPlazo(previa.dias)}.{' '}
          </b>
        )}
        {refuerzo?.impacto && (
          <b>Con 12 personas, la utilidad bajaría {pesos(Math.abs(refuerzo.impacto.utilidad))}. </b>
        )}
        <ConMontos texto={texto.detalle} />
      </p>
      {mostrar && delta && (
        <details className="calculo51" key={p.version}>
          <summary>
            Ver desglose del impacto <I name="ChevronDown" size={16} />
          </summary>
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
            Variación proyectada por el motor al pasar de {p.activo.personas} a {mostrar.personas}{' '}
            personas · Corte {fecha(p.calculo.corte, true)} · CLP sin IVA
          </small>
        </details>
      )}
      <div className="paso51">
        {!soloComparar && !lector && (
          <button className="vbtn primary" onClick={abrir}>
            {texto.accion}
            <I name="ArrowRight" size={17} />
          </button>
        )}
        <button
          className={soloComparar || lector ? 'vbtn primary' : 'vbtn alternativa51'}
          onClick={compararAhora}
        >
          <I name="GitFork" size={17} /> Comparar escenarios
        </button>
      </div>
    </section>
  )
}

function Alerta({ p, ir }: Pick<Props, 'p' | 'ir'>) {
  const { alertas, fase } = p.investigacion
  if (!alertas.length) return null
  return (
    <button className="sheet aviso-hoy" onClick={() => ir('Controller')}>
      <I name="TriangleAlert" size={19} />
      <span>
        <b>
          {alertas.length === 1 ? '1 alerta' : alertas.length + ' alertas'} · {fase}
        </b>
        <span>
          <ConMontos texto={textoLocal(alertas[0])} />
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
    ? 'Acta del ' + fecha(p.estado.control.fecha) + ' · ' + numero(p.estado.control.avance) + ' m²'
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
                ? 'Completos · Pendiente de aprobación'
                : !r.proyectada
                  ? 'Falta la proyección del motor'
                  : !p.optima
                    ? 'Sugerencia pendiente del motor 0.2'
                    : !r.sugerida
                      ? 'Revisar sugerencia · ' + p.optima
                      : r.siguiente.origen + ' · ' + r.siguiente.titulo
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
            ? 'Entrega · ' + (p.investigacion.partida ?? 'H05')
            : r.pendiente
              ? 'Respaldos de ' + p.activo.id
              : 'Seguimiento de ' + p.activo.id}
        </b>
        <small>{estado}</small>
      </span>
      <I name="ChevronRight" size={19} />
    </button>
  )
}
export function Resumen({ p, situarChat, ir, accion, ocupado, ficha, revisar, comparar, lector }: Props) {
  const [modal, ver] = useState<'modelo' | 'fuentes' | null>(null)
  const [angulo, cambiar] = useState(0)
  const a = p.activo,
    m = p.partidas.find((t) => t.id === 'P165')!
  // La maqueta local representa únicamente la medición original de P165.
  const maqueta = m.avance === 234 && m.total === 325
  const destacarMaqueta = maqueta && p.investigacion.partida === m.id
  const r = revision(p)
  return (
    <>
      <div className="inicio51">
        <div className="titular51">
          <div>
            <h1>Resumen ejecutivo</h1>
            <p>
              {p.calculo.obra} <span>·</span> Corte {fecha(p.calculo.corte, true)} <span>·</span>{' '}
              CLP sin IVA
            </p>
          </div>
          <button className="analizar51" onClick={() => ir('Análisis')}>
            <I name="ChartNoAxesCombined" size={17} /> Ver curva S
          </button>
        </div>
        <div className={'proyeccion51' + (destacarMaqueta ? '' : ' sin-maqueta')}>
          <Indicadores p={p} />
          {destacarMaqueta && (
            <button
              className="maqueta51"
              aria-label="Ampliar maqueta ilustrativa P165"
              onClick={() => ver('modelo')}
            >
              <img src={frente} width={1400} height={1000} alt="" />
              <span>
                P165 · Maqueta ilustrativa <I name="Maximize2" size={15} />
              </span>
            </button>
          )}
          <div className="ancla55" ref={situarChat} />
        </div>
        <Controller p={p} ir={ir} revisar={revisar} comparar={comparar} lector={lector} />
        <Alerta p={p} ir={ir} />
        <details className="detalles51">
          <summary>
            <I name="Layers" size={20} />
            <span>
              <b>P165 · Estructura metálica</b>
              <small>Dotación y respaldos · Bloque D</small>
            </span>
            <span>{a.personas} personas</span>
            <I name="ChevronDown" size={19} />
          </summary>
          <div className="config51">
            <div className="avance51">
              <button className="linkbtn" onClick={ficha}>
                Ver partida <I name="ArrowUpRight" size={15} />
              </button>
              <b>
                {numero(m.avance)} de {numero(m.total)} {m.unidad}
              </b>
              {m.total > 0 && <progress aria-label="Avance P165" value={m.avance} max={m.total} />}
              {maqueta && !destacarMaqueta && (
                <button className="linkbtn" onClick={() => ver('modelo')} aria-haspopup="dialog">
                  Ver maqueta ilustrativa P165 <I name="Maximize2" size={16} />
                </button>
              )}
            </div>
            {!lector && (
              <div>
                <div className="juntos equipo">
                  <span>Dotación P165</span>
                  <Selector
                    aria="Dotación de P165"
                    dotacion
                    descripcion="consecuencia-dotacion"
                    values={[6, 8, 12]}
                    labels={['6', '8', '12']}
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
                  {r.motivoBloqueo || 'Cambiar la dotación reinicia los respaldos.'}
                </p>
              </div>
            )}
            <EstadoRespaldos p={p} revisar={revisar} lector={lector} />
          </div>
        </details>
        <div className="origen53">
          <span>
            Presupuesto con gastos generales <b>{pesos(p.calculo.presupuesto)}</b>
          </span>
          <button className="linkbtn" onClick={() => ver('fuentes')}>
            <I name="FileStack" size={16} /> Origen de las cifras
          </button>
        </div>
      </div>
      {modal === 'fuentes' && (
        <Modal
          title="Origen de las cifras"
          sub={'DEMO-01 · ' + fecha(p.calculo.corte, true)}
          close={() => ver(null)}
          kind="fuentes53"
        >
          <p>
            Escenario {a.id} · {a.personas} personas · CLP sin IVA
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
              <dt>Utilidad prevista</dt>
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
            El motor Python calcula la proyección con datos simulados. El ahorro real queda por
            conciliar.
          </p>
          <details>
            <summary>Archivos de cálculo</summary>
            <p>
              <b>Meta y entrega.</b> obras.example.csv, dependencias_cpm.csv y supuestos_ruta.csv.
            </p>
            <p>
              <b>Dotación P165.</b> ofertas_refuerzo.csv y supuestos_ruta.csv, reglas RC-04 y RC-05.
            </p>
            <p>
              <b>Costos.</b> cierres_directos.example.csv, costos_por_terminar.csv, gastos
              generales, ofertas_refuerzo.csv y tarifas_extension.csv.
            </p>
          </details>
          <button
            className="linkbtn"
            onClick={() => {
              ver(null)
              ir('Bitácora')
            }}
          >
            Revisar cambios del ensayo <I name="ArrowRight" size={16} />
          </button>
        </Modal>
      )}
      {modal === 'modelo' && maqueta && (
        <Modal
          kind="wide"
          title="Estructura metálica"
          sub="P165 / Maqueta ilustrativa"
          close={() => ver(null)}
        >
          <Modelo
            angulo={angulo}
            cambiar={cambiar}
            fuente={() => {
              ver(null)
              ficha()
            }}
            plan={{ validado_m2: m.avance, plan_m2: m.total, saldo_m2: m.total - m.avance }}
          />
        </Modal>
      )}
    </>
  )
}
export function Analisis({
  p,
  lector,
  consultar,
}: Pick<Props, 'p' | 'lector'> & { consultar: () => void }) {
  const [modal, ver] = useState<'curva' | null>(null)
  return (
    <>
      <div className="cabecera titular51">
        <div>
          <h1>Análisis de obra</h1>
          <p>
            {p.calculo.obra} · Corte {fecha(p.calculo.corte, true)} · CLP sin IVA
          </p>
        </div>
        {!lector && (
          <button className="vbtn" onClick={consultar}>
            <I name="MessageSquareText" />
            Preguntar en Chat IA
          </button>
        )}
      </div>
      <Curva costos={costos(p)} details={() => ver('curva')} />
      {modal === 'curva' && (
        <Modal
          kind="wide"
          title="Curva S de la obra"
          sub={'Corte / ' + fecha(p.calculo.corte, true)}
          close={() => ver(null)}
        >
          <DetalleCurva costos={costos(p)} />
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
          <p>Últimos 30 eventos de todos los ensayos · Hora UTC</p>
        </div>
        <span className="etiqueta">Versión {p.version}</span>
      </div>
      <Memoria p={p} />
      <div className={p.historial.length ? 'sheet bitacora' : 'sheet bitacora sin-eventos'}>
        {!p.historial.length ? (
          <div className="empty">
            <I name="History" size={27} />
            <h2>Aún no hay cambios</h2>
            <p>
              Prueba otra dotación en P165. Aquí verás el cambio de escenario, los respaldos y las
              decisiones que registres.
            </p>
            <button className="vbtn" onClick={ir}>
              Ir al resumen <I name="ArrowRight" size={16} />
            </button>
          </div>
        ) : (
          p.historial.map((e) => (
            <article key={e.version}>
              <span className="etiqueta">v{e.version}</span>
              <div>
                <h2>{e.operacion}</h2>
                <p>
                  <ConMontos texto={e.detalle} />
                </p>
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
              <time>
                {fecha(e.fecha, true)} · {e.fecha.slice(11, 19)} UTC
              </time>
            </article>
          ))
        )}
      </div>
    </>
  )
}
