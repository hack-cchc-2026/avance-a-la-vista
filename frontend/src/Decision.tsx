import { Nombre, useNombres, Frente, useFrente } from './Nombres'
import React, { useEffect, useRef, useState } from 'react'
import { I, Modal, Selector } from './ui'
import { fecha, numero, pesos, retraso } from './formato'
import { ConMontos } from './Cifras'
import { Comparador, respectoAlPlazo, type Consulta } from './Comparador'
import { Gantt } from './Gantt'
import { nombreDotacion, requisitos, revision, sinRefuerzo } from './propuesta'
import {
  rolPorClave,
  solicitarApi,
  type Accion,
  type Dotacion,
  type Panel,
  type Rol,
} from './motor'

type Props = {
  panel: Panel
  accion: (a: Accion) => Promise<boolean>
  ocupado: boolean
  gemelo: (rol: Rol) => void
  controller: () => void
  lector?: boolean
  verPartida?: (id: string) => void
}
type Resolucion = 'aprobar' | 'rechazar'
type Firma = { tipo: Resolucion; version: number; propuesta: string }

const estadoRespuesta = {
  pendiente: 'Pendiente',
  si: 'Confirmado',
  no: 'Bloqueado',
  desconocido: 'Por verificar',
}

const moneda = (v: number | null) =>
  v === null ? 'Sin dato' : <bdi className="numero">{pesos(v)}</bdi>
const recepcion = (v: string | null) => (v ? fecha(v, true) : 'Sin dato')

function Impacto({ panel }: { panel: Panel }) {
  const { activo, impacto, escenarios } = panel
  if (!impacto) return null
  const { antes, despues, utilidad, dias } = impacto
  const origen = escenarios.find((e) => e.id === antes.id)
  const titulo =
    antes.id === despues.id
      ? 'Última carga con ' + nombreDotacion(panel, despues.id)
      : origen
        ? 'De ' + origen.personas + ' a ' + activo.personas + ' personas'
        : antes.id + ' → ' + despues.id
  const plazo = respectoAlPlazo(dias)
  return (
    <div>
      <h3>{titulo}</h3>
      <p>
        <strong className={'numero ' + (utilidad < 0 ? 'dc-caution' : '')}>
          {utilidad > 0 ? '+' : ''}
          {pesos(utilidad)}
        </strong>{' '}
        de utilidad ({plazo})
      </p>
      {impacto.antes.id !== impacto.despues.id && (
        <div className="costes-refuerzo">
          <span>
            Refuerzo{' '}
            <b className="numero">
              {impacto.refuerzo > 0 ? '+' : ''}
              {pesos(impacto.refuerzo)}
            </b>
          </span>
          <span>
            Extensión{' '}
            <b className="numero">
              {impacto.extension > 0 ? '+' : ''}
              {pesos(impacto.extension)}
            </b>
          </span>
        </div>
      )}
    </div>
  )
}

type Tension = {
  version: number
  horas: number
  escenarios: Pick<Panel['activo'], 'id' | 'entrega' | 'utilidad'>[]
}

function PruebaRendimiento({
  panel,
  version,
  cerrar,
}: {
  panel: Panel
  version: number
  cerrar: () => void
}) {
  const [lectura, mostrar] = useState<Tension | null>(null)
  const [fallo, avisar] = useState('')
  useEffect(() => {
    let vigente = true
    solicitarApi<Tension>('/api/tension')
      .then((r) => {
        if (vigente) mostrar(r)
      })
      .catch((error) => {
        if (vigente)
          avisar(
            error instanceof Error ? error.message : 'No fue posible consultar el rendimiento.',
          )
      })
    return () => {
      vigente = false
    }
  }, [])
  const distinta = version !== panel.version || (lectura && lectura.version !== version)
  return (
    <Modal
      title="¿Se mantiene la entrega?"
      sub="Prueba de rendimiento"
      close={cerrar}
    >
      <div className="dc-flow">
        {distinta ? (
          <p className="dc-alert" role="alert">
            Cambió el cierre. Actualiza el panel y vuelve a probar.
          </p>
        ) : fallo ? (
          <p className="dc-alert" role="alert">
            {fallo}
          </p>
        ) : lectura ? (
          <>
            <p>
              Entrega y utilidad con el rendimiento de la propuesta y con {numero(lectura.horas)}{' '}
              horas por m² en <Frente />.
            </p>
            <table className="dc-tension">
              <thead>
                <tr>
                  <th>Personas</th>
                  <th>{numero(panel.estado.horas)} h/m²</th>
                  <th>{numero(lectura.horas)} h/m²</th>
                </tr>
              </thead>
              <tbody>
                {panel.escenarios.map((e) => {
                  const prueba = lectura.escenarios.find((alternativa) => alternativa.id === e.id)
                  return (
                    <tr key={e.id} className={panel.activo.id === e.id ? 'dc-selected' : ''}>
                      <th scope="row">{e.personas}</th>
                      <td>
                        {recepcion(e.entrega)}
                        <br />
                        {moneda(e.utilidad)}
                      </td>
                      <td>
                        {prueba ? (
                          <>
                            {recepcion(prueba.entrega)}
                            <br />
                            {moneda(prueba.utilidad)}
                          </>
                        ) : (
                          'Sin datos'
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="dc-note">
              Prueba de solo lectura. Se mantienen la dotación, el cierre y los respaldos de{' '}
              {panel.activo.personas} personas.
            </p>
          </>
        ) : (
          <p role="status">Consultando escenarios…</p>
        )}
        <button className="vbtn dark" onClick={cerrar}>
          Volver a escenarios
        </button>
      </div>
    </Modal>
  )
}

function Escenarios({ panel, vista, ver }: Consulta) {
  const [tension, probar] = useState<number | null>(null)
  function enfocar(id: string, block: ScrollLogicalPosition) {
    const destino = document.getElementById(id)
    destino?.focus({ preventScroll: true })
    destino?.scrollIntoView({ block })
  }
  return (
    <section
      id="comparador"
      tabIndex={-1}
      aria-labelledby="titulo-comparador"
      className="sheet dc-card cp-card"
    >
      <Comparador panel={panel} vista={vista} ver={ver} />
      <div className="dc-comparison">
        {panel.impacto && vista.id === panel.activo.id ? (
          <Impacto panel={panel} />
        ) : (
          <button
            className="linkbtn"
            type="button"
            onClick={() => enfocar('ruta-consultada', 'center')}
          >
            <I name="ArrowDown" size={16} /> Ver ruta con {vista.personas} personas
          </button>
        )}
        <button
          className="linkbtn dc-salto"
          type="button"
          onClick={() => enfocar('propuesta-actual', 'start')}
        >
          <I name="ArrowDown" size={16} />
          {panel.decision === 'pendiente' ? 'Ver propuesta' : 'Ver decisión'}
        </button>
        <button className="vbtn" onClick={() => probar(panel.version)}>
          <I name="FlaskConical" size={17} />
          Probar 8,5 h/m²
        </button>
      </div>
      {tension !== null && (
        <PruebaRendimiento panel={panel} version={tension} cerrar={() => probar(null)} />
      )}
    </section>
  )
}

function Ruta({ panel, vista, ver, verPartida }: Consulta & Pick<Props, 'verPartida'>) {
  const frente = useFrente()
  const { calculo, activo } = panel
  const { revision, obs, promesa } = calculo
  const avanceCorregido = calculo.partidas.find((p) => p.id === frente)?.fuentes?.avance
  return (
    <section className="sheet dc-card gt-card">
      <Gantt panel={panel} vista={vista} ver={ver} verPartida={verPartida} />
      <div className="dc-promise">
        <div className="dc-flex">
          <h3>
            {vista.id === activo.id
              ? 'Entrega comprometida'
              : 'Compromiso vigente con ' + activo.personas + ' personas'} para el {fecha(calculo.objetivo, true)}
          </h3>
          <span className={'etiqueta ' + (promesa === 'Respaldada' ? 'verde' : 'naranja')}>
            {promesa}
          </span>
        </div>
        {sinRefuerzo(panel) ? (
          <p>
            Entrega prevista para el {recepcion(activo.entrega)} ({retraso(activo.atraso)})
          </p>
        ) : activo.dias > 0 ? (
          <p>
            Meta a tres turnos <b className="numero">{numero(activo.meta)} m²</b>.
            {revision !== null && obs !== null ? (
              <>
                {' '}
                Al ritmo observado <b className="numero">{numero(revision)} m²</b> ({numero(obs)}{' '}
                h/m²).
              </>
            ) : (
              ' Rendimiento sin medir.'
            )}
          </p>
        ) : (
          <p><Frente /> ya está terminada.</p>
        )}
        {avanceCorregido && !sinRefuerzo(panel) && (
          <p>
            El avance de <Frente /> cambió. Concilia las horas y el inventario de placa con la nueva
            medición.
          </p>
        )}
      </div>
    </section>
  )
}

function Seguimiento({ panel, accion, ocupado, controller, lector }: Omit<Props, 'gemelo'>) {
  const aprobada = panel.decision === 'aprobada'
  const { decision: registro, control } = panel.estado
  return (
    <div className="dc-flow" role="status">
      <h2 className="dc-resolved">
        <span className="dc-symbol">
          <I name={aprobada ? 'ClipboardCheck' : 'CircleX'} size={21} />
        </span>
        {aprobada ? 'Propuesta aprobada' : 'Propuesta rechazada'}
      </h2>
      {panel.repetida && panel.recibo?.id_decision === registro?.id_decision && (
        <div className="dc-alert dc-ready">
          <I name="CircleCheck" size={17} />
          <p>Recibo recuperado. Se conservó la decisión original.</p>
        </div>
      )}
      <p className="dc-motive">
        <ConMontos texto={panel.motivo} />
      </p>
      <span className="dc-note">
        {registro?.rol && 'Decisión de ' + registro.rol + '. '}Motivo en bitácora
      </span>
      {aprobada ? (
        <>
          <div className="dc-review">
            <h3>{control ? 'Acta registrada' : 'Tarea asignada'}</h3>
            <p>{registro?.responsable ?? 'Responsable por confirmar'}</p>
            {control ? (
              <p>
                Avance de {numero(control.avance)} m² al{' '}
                <time dateTime={control.fecha}>{fecha(control.fecha, true)}</time>
              </p>
            ) : (
              <p>
                Verificar el acta de avance
                {registro?.revision && (
                  <>
                    {' '}
                    el {fecha(registro.revision)} a las {registro.revision.slice(11, 16)}
                  </>
                )}
                .
              </p>
            )}
            {registro?.meta !== undefined && <b>Meta acumulada de {numero(registro.meta)} m²</b>}
            {registro?.tarea_id && (
              <div className="dc-receipt">
                Tarea <span className="numero">{registro.tarea_id}</span>
              </div>
            )}
          </div>
          {!control && panel.sinActa && (
            <div className="dc-alert" role="alert">
              <I name="Bell" />
              <div>
                <h3>Falta el acta</h3>
                <p>Solicitar la medición en terreno. Ahorro por conciliar.</p>
              </div>
            </div>
          )}
          <button className="vbtn dark" disabled={ocupado} onClick={controller}>
            {control || lector ? 'Ver seguimiento' : 'Registrar acta'}
            <I name="ArrowRight" size={16} />
          </button>
          {!lector && !control && !panel.sinActa && (
            <button
              disabled={ocupado}
              className="vbtn"
              onClick={() => accion({ accion: 'sin_acta' })}
            >
              <I name="Clock3" />
              Avanzar sin acta
            </button>
          )}
        </>
      ) : (
        <p>El rechazo cierra la propuesta sin generar una tarea.</p>
      )}
      {!lector && <p className="dc-note">Inicia un nuevo ensayo para probar otra decisión.</p>}
    </div>
  )
}

function Respaldos({
  panel,
  accion,
  ocupado,
  gemelo,
  controller,
  lector,
  vista,
  ver,
}: Props & Consulta) {
  const [jefatura, ponerRol] = useState(false)
  const [firma, solicitar] = useState<Firma | null>(null)
  const [borrador, escribir] = useState<(Firma & { texto: string }) | null>(null)
  const enviando = useRef(false)
  const motivo =
    borrador && borrador.tipo === firma?.tipo && borrador.propuesta === firma.propuesta
      ? borrador.texto
      : ''
  const [fallo, indicarFallo] = useState(false)
  const { activo, optima, vencida, investigacion } = panel
  const { cantidad: confirmados, completa, habilitada } = revision(panel)
  const aprobando = firma?.tipo === 'aprobar'
  const sinEfecto = sinRefuerzo(panel)
  const frente = panel.calculo.frente
  function bloqueoAprobacion() {
    if (!panel.propuesta_id) return 'Falta la referencia de la propuesta. Actualiza el cierre.'
    if (sinEfecto) return investigacion.recomendacion
    if (vencida) return 'La oferta venció. Jefatura puede rechazarla o iniciar un nuevo ensayo.'
    if (!activo.dias) return frente + ' está terminada. No procede aprobar un refuerzo.'
    if (!optima) return 'Falta verificar la dotación de menor costo.'
    if (optima !== activo.id)
      return (
        'La alternativa de menor costo disponible es de ' +
        nombreDotacion(panel, optima) +
        '. Revisa la dotación antes de aprobar.'
      )
    if (!completa)
      return jefatura
        ? 'Vuelve a Revisión para completar los respaldos.'
        : investigacion.fase === 'Bloqueada'
          ? investigacion.recomendacion
          : 'Abre cada gemelo para registrar o cambiar su respuesta.'
    return jefatura ? '' : 'Cuatro respaldos listos. Cambia a Jefatura para decidir.'
  }
  const impedimento = useNombres()(bloqueoAprobacion())
  const cerrada = panel.decision !== 'pendiente'
  const consultando = vista.id !== activo.id
  const propuesta = cerrada ? panel.estado.decision?.propuesta_id : panel.propuesta_id
  const permiso = !!propuesta && !cerrada && jefatura && !ocupado && !lector && !consultando
  const vigente = firma?.version === panel.version && firma.propuesta === propuesta
  const firmable =
    permiso &&
    (!aprobando || !impedimento) &&
    vigente &&
    motivo.trim().length >= 5 &&
    motivo.length <= 300
  function pedir(tipo: Resolucion) {
    indicarFallo(false)
    solicitar({ tipo, version: panel.version, propuesta: panel.propuesta_id })
  }
  async function resolver(e: React.FormEvent) {
    e.preventDefault()
    if (!firma || !firmable || enviando.current) return
    enviando.current = true
    try {
      const ok = await accion({ accion: firma.tipo, motivo: motivo.trim(), rol: 'jefatura' })
      if (ok) {
        solicitar(null)
        escribir(null)
      } else indicarFallo(true)
    } finally {
      enviando.current = false
    }
  }
  return (
    <aside
      id="propuesta-actual"
      tabIndex={-1}
      className="sheet dc-side"
      aria-label="Control de la propuesta"
    >
      <div className="dc-top">
        <span>
          {cerrada ? 'Decisión registrada' : sinEfecto ? investigacion.fase : 'Propuesta activa'}
        </span>
        {sinEfecto ? (
          <>
            <h2>
              {investigacion.partida ? <>Revisar <Nombre>{investigacion.partida}</Nombre></> : 'Revisar programa'}
            </h2>
            {optima && <p>Menor costo con {nombreDotacion(panel, optima)}</p>}
            <p>Entrega prevista para el {recepcion(activo.entrega)}</p>
          </>
        ) : (
          <>
            <h2>{activo.personas} personas en <Frente /></h2>
            {!cerrada && optima !== activo.id && (
              <p>{optima ? 'Menor costo con ' + nombreDotacion(panel, optima) : 'Sugerencia pendiente'}</p>
            )}
          </>
        )}
      </div>
      <div className="dc-content">
        {panel.decision !== 'pendiente' ? (
          <Seguimiento
            panel={panel}
            accion={accion}
            ocupado={ocupado}
            controller={controller}
            lector={lector}
          />
        ) : (
          <>
            {lector ? (
              <p className="dc-note dc-role" id="rol-ensayo" tabIndex={-1}>
                Perfil de solo lectura
              </p>
            ) : (
              <div className="dc-flex dc-role" id="rol-ensayo" tabIndex={-1}>
                <b>Rol simulado</b>
                <Selector
                  labels={['Revisión', 'Jefatura']}
                  values={[0, 1]}
                  current={Number(jefatura)}
                  aria="Rol simulado"
                  select={(n) => ponerRol(Boolean(n))}
                  disabled={cerrada}
                  busy={ocupado}
                />
              </div>
            )}
            {!sinEfecto && (
              <>
                <div className="dc-flex">
                  <h2>{jefatura ? 'Respaldos (solo lectura)' : 'Respaldos por rol'}</h2>
                  <b className="dc-count" aria-live="polite">
                    {confirmados} de 4
                  </b>
                </div>
                <ul className="dc-list">
                  {requisitos.map(({ clave, origen }) => {
                    const rol = rolPorClave[clave]
                    const reporte = panel.estado.reportes?.[rol]
                    const respuesta =
                      reporte?.respuesta ?? (panel.respaldos[clave] ? 'si' : 'pendiente')
                    const nombre = rol === 'administracion' ? 'Administración' : origen
                    const lectura = lector || consultando || jefatura || vencida || !activo.dias
                    return (
                      <li key={clave}>
                        <button
                          id={'respaldo-' + clave}
                          type="button"
                          disabled={lectura || ocupado}
                          onClick={() => gemelo(rol)}
                        >
                          {!lectura && (
                            <span className="sr-only">
                              Abrir gemelo para {reporte ? 'cambiar' : 'registrar'} respuesta
                              de{' '}
                            </span>
                          )}
                          <span>
                            <b>{nombre}</b>
                            {clave === 'material' && !panel.respaldos.material ? (
                              <small className="dc-proof">
                                Falta comprobante de recepción o reposición de placa
                              </small>
                            ) : (
                              <small>{panel.condiciones[clave]}</small>
                            )}
                          </span>
                          <span className={'dc-answer dc-answer-' + respuesta}>
                            {estadoRespuesta[respuesta]}
                          </span>
                          {!lectura && <I name="ChevronRight" size={16} />}
                        </button>
                      </li>
                    )
                  })}
                </ul>
              </>
            )}
            {consultando ? (
              <div className="dc-flow">
                <p className="dc-note">
                  Estás consultando la ruta con {vista.personas} personas. Los respaldos y la decisión
                  corresponden a la dotación de {activo.personas}.
                </p>
                {!lector && habilitada && (
                  <button
                    className="vbtn primary"
                    disabled={ocupado}
                    onClick={() => accion({ accion: 'dotacion', personas: vista.personas })}
                  >
                    Simular con {vista.personas} personas <I name="ArrowRight" size={16} />
                  </button>
                )}
                {sinEfecto && (
                  <button className="vbtn dark" disabled={ocupado} onClick={controller}>
                    Ir al Controller <I name="ArrowRight" size={16} />
                  </button>
                )}
                <button
                  className="vbtn"
                  onClick={() => {
                    ver(activo)
                    document.getElementById('propuesta-actual')?.focus()
                  }}
                >
                  Volver a la dotación activa
                </button>
              </div>
            ) : (
              !lector && (
                <>
                  <div className={'dc-alert' + (!impedimento ? ' dc-ready' : '')} role="status">
                    <I name={impedimento ? 'LockKeyhole' : 'CircleCheck'} size={17} />
                    <p>{impedimento || 'Lista para aprobar con motivo.'}</p>
                  </div>
                  <div className="dc-actions">
                    {sinEfecto ? (
                      <button className="vbtn dark" disabled={ocupado} onClick={controller}>
                        Ir al Controller
                        <I name="ArrowRight" size={16} />
                      </button>
                    ) : (
                      <button
                        className="vbtn primary"
                        disabled={!permiso || !!impedimento}
                        onClick={() => pedir('aprobar')}
                      >
                        Aprobar {activo.personas} personas
                        <I name="ArrowRight" size={16} />
                      </button>
                    )}
                    <button className="vbtn" disabled={!permiso} onClick={() => pedir('rechazar')}>
                      Rechazar
                    </button>
                  </div>
                </>
              )
            )}
            {!sinEfecto && (
              <div className="dc-offer">
                <span>
                  <I name="Clock3" size={15} />
                  {vencida ? 'Oferta vencida' : 'Oferta vigente'}
                </span>
                {!lector && !consultando && !vencida && (
                  <button disabled={ocupado} onClick={() => accion({ accion: 'vencer' })}>
                    Simular vencimiento
                  </button>
                )}
              </div>
            )}
          </>
        )}
      </div>
      {!lector && firma && (
        <Modal
          title={aprobando ? 'Aprobar propuesta' : 'Rechazar propuesta'}
          sub={'Propuesta ' + firma.propuesta + ' para jefatura'}
          close={() => !ocupado && solicitar(null)}
        >
          <form className="dc-flow" onSubmit={resolver}>
            {!vigente ? (
              <div role="alert" className="dc-alert">
                <I name="Info" />
                <p>La propuesta cambió. Vuelve a revisar el escenario y sus respaldos.</p>
              </div>
            ) : (
              <div className="dc-review">
                <h3>{activo.personas} personas en <Frente /></h3>
                <p>
                  Entrega prevista para el {recepcion(activo.entrega)} con {moneda(activo.utilidad)}{' '}
                  de utilidad.
                </p>
                <p>
                  {aprobando
                    ? 'Se creará una tarea para verificar el avance en terreno.'
                    : 'Se cerrará la propuesta sin crear una tarea.'}
                </p>
                {aprobando && <b>Meta acumulada de {numero(activo.meta)} m²</b>}
                {aprobando && activo.atraso > 0 && (
                  <p className="dc-caution">
                    La medida deja {retraso(activo.atraso)} respecto al{' '}
                    {fecha(panel.calculo.objetivo)}.
                  </p>
                )}
              </div>
            )}
            <label className="dc-flow">
              <b>Motivo de la decisión</b>
              <textarea
                value={motivo}
                onChange={(e) => {
                  escribir({ ...firma, texto: e.target.value })
                  indicarFallo(false)
                }}
                minLength={5}
                maxLength={300}
                required
                rows={4}
                disabled={ocupado || !vigente}
                placeholder="Indica la evidencia o restricción que respalda tu decisión."
              />
              <span className="dc-note">{motivo.length} de 300 caracteres (mínimo 5)</span>
            </label>
            {fallo && vigente && (
              <p role="alert" className="dc-caution">
                Puedes reintentar con el mismo motivo. Si ya se registró, recuperarás el recibo
                original sin duplicar la decisión.
              </p>
            )}
            <div className="dc-actions">
              <button
                className={'vbtn ' + (aprobando ? 'primary' : 'dc-reject')}
                disabled={!firmable}
                type="submit"
              >
                {ocupado
                  ? 'Registrando…'
                  : fallo && vigente
                    ? 'Reintentar decisión'
                    : aprobando
                      ? 'Confirmar aprobación'
                      : 'Confirmar rechazo'}
              </button>
              <button
                className="vbtn"
                type="button"
                disabled={ocupado}
                onClick={() => solicitar(null)}
              >
                Cancelar
              </button>
            </div>
          </form>
        </Modal>
      )}
    </aside>
  )
}

export function Decision(props: Props) {
  const frente = useFrente()
  const { panel, accion, ocupado, lector, verPartida } = props
  const [consulta, consultar] = useState<{ id: string; version: number } | null>(null)
  const vista =
    panel.escenarios.find((e) => consulta?.version === panel.version && e.id === consulta.id) ??
    panel.activo
  const ver: Consulta['ver'] = (e) => consultar({ id: e.id, version: panel.version })
  const { habilitada, motivoBloqueo } = revision(panel)
  const nombres = useNombres()
  const personas = panel.activo.personas
  return (
    <div className="dc-flow dc-page">
      <div className="dc-flex dc-title">
        <div>
          <h1>Decisión de dotación</h1>
          <p>
            <Frente />
          </p>
        </div>
        {lector ? (
          <span className="etiqueta">{personas} personas (solo lectura)</span>
        ) : (
          <div className="dc-team">
            <div>
              <b>Dotación activa</b>
              <p id="dc-consecuencia" className="dc-note">
                {sinRefuerzo(panel)
                  ? 'La dotación no cambia la entrega'
                  : nombres(motivoBloqueo) || 'Cambiarla reinicia los respaldos'}
              </p>
            </div>
            <Selector
              dotacion
              descripcion="dc-consecuencia"
              values={panel.calculo.dotaciones}
              labels={panel.calculo.dotaciones.map(String)}
              aria={nombres('Dotación activa en ' + frente)}
              current={personas}
              disabled={!habilitada}
              busy={ocupado}
              select={(n) =>
                n !== personas && accion({ accion: 'dotacion', personas: n as Dotacion })
              }
            />
          </div>
        )}
      </div>
      <div className="dc-grid">
        <div className="dc-flow dc-left">
          <Escenarios panel={panel} vista={vista} ver={ver} />
          <Ruta panel={panel} vista={vista} ver={ver} verPartida={verPartida} />
        </div>
        <Respaldos {...props} vista={vista} ver={ver} />
      </div>
    </div>
  )
}
