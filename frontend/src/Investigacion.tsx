import { Nombre, useNombres, Frente, useFrente } from './Nombres'
import { cierreVigente } from './motor'
import React, { useEffect, useRef, useState } from 'react'
import {
  rolPorClave,
  type Accion,
  type Dotacion,
  type Panel,
  type Respaldo,
  type Rol,
} from './motor'
import { I, type IconName } from './ui'
import { nombreAgente } from './secciones'
import { Plano } from './Modelo'
import { OpcionesRespuesta } from './OpcionesRespuesta'
import { ConMontos } from './Cifras'
import { fecha, numero, pesos, pesosConSigno, textoLocal } from './formato'
import { requisitos } from './propuesta'
import './investigacion.css'

type Respuesta = 'si' | 'no' | 'desconocido'
type Tarea = {
  rol: Rol
  nombre: string
  clave: Respaldo | 'capacidad' | 'ruta' | 'acta'
  pregunta: string
  estado: 'pendiente' | Respuesta
}
export type Caso = {
  version: number
  ensayo: number
  partida: string | null
  alertas: string[]
  tareas: Tarea[]
  fase: string
  recomendacion: string
  escenario: string
  entrega: string
  utilidad: number
  propuesta: Dotacion | null
  comparacion?: { base: string; utilidad: number; refuerzo: number; extension: number }
  indice: { emision: number; inicial: number | null; actual: number | null; motivo: string } | null
}
type Props = {
  lector?: boolean
  p: Panel
  accion: (a: Accion) => Promise<boolean>
  ocupado: boolean
  consultar: () => void
  informe: () => void
  bitacora: () => void
  decision: () => void
  gemelo: (partida: string, rol: Rol) => void
  verPartida: (id: string) => void
  rolInicial?: Rol
}
const estados = {
  pendiente: 'Pendiente',
  desconocido: 'Por verificar',
  no: 'No',
  si: 'Confirmado',
}
const indice = (n: number | null) => (n === null ? 'Sin estimación' : numero(n) + '/100')

type Señal = { tono: 'atencion' | 'listo' | 'bloqueo'; icono: IconName; texto: string }
const fases: Record<string, Señal> = {
  'Investigar capacidad': { tono: 'atencion', icono: 'Clock3', texto: 'Confirmar dotación' },
  'Recopilar evidencia': { tono: 'atencion', icono: 'CircleAlert', texto: 'Pendiente' },
  'Para jefatura': { tono: 'listo', icono: 'CircleCheck', texto: 'Listo para revisión' },
  Seguimiento: { tono: 'atencion', icono: 'Timer', texto: 'Acta pendiente' },
  'Falta acta': { tono: 'bloqueo', icono: 'TriangleAlert', texto: 'Plazo vencido' },
  'Cambio de ruta': { tono: 'bloqueo', icono: 'GitFork', texto: 'Restricción' },
  'Sin refuerzo': { tono: 'bloqueo', icono: 'LockKeyhole', texto: 'Sin mejora de plazo' },
  Bloqueada: { tono: 'bloqueo', icono: 'LockKeyhole', texto: 'Respaldo bloqueado' },
  'Oferta vencida': { tono: 'bloqueo', icono: 'TriangleAlert', texto: 'Sin vigencia' },
  'Cambiar escenario': { tono: 'atencion', icono: 'GitFork', texto: 'Revisar alternativa' },
  Rechazada: { tono: 'bloqueo', icono: 'CircleX', texto: 'Decisión cerrada' },
}

function señalDeFase(fase: string, diferencia: number | null): Señal {
  if (fase === 'Control registrado' && diferencia !== null) {
    return {
      tono: diferencia < 0 ? 'atencion' : 'listo',
      icono: 'ClipboardCheck',
      texto: diferencia < 0 ? 'Brecha de −' + numero(-diferencia) + ' m²' : 'Meta cumplida',
    }
  }
  return fases[fase] ?? { tono: 'atencion', icono: 'Info', texto: 'Revisar' }
}

function Informe({ p, diferencia }: { p: Panel; diferencia: number | null }) {
  const frente = useFrente()
  const caso = p.investigacion
  const nombres = useNombres()
  const { fase, partida } = caso
  const base = cierreVigente(p)
  const señal = señalDeFase(fase, diferencia)
  const alternativa =
    fase === 'Investigar capacidad'
      ? p.escenarios.find((e) => e.personas === caso.propuesta)
      : undefined
  const diferenciaUtilidad = alternativa?.impacto
    ? ' (' + pesosConSigno(alternativa.impacto.utilidad) + ')'
    : ''
  return (
    <section
      className="sheet plano-azul inv-informe"
      data-tono={señal.tono}
      aria-label="Recomendación del Controller"
    >
      <Plano />
      <div className="inv-contexto">
        <span className="inv-senal">
          <I name={señal.icono} size={18} /> {señal.texto}
        </span>
        <span className="microtitle">
          <Nombre>{partida && partida !== frente ? 'Ruta crítica en ' + partida : frente}</Nombre>
          {!alternativa && (!partida || partida === frente) && ' con ' + p.activo.personas + ' personas'}
        </span>
      </div>
      <h2 aria-live="polite" aria-atomic="true">
        {alternativa ? 'Entrega proyectada de la obra' : fase}
      </h2>
      {base && <p>Cierre vigente · {base.personas} personas · {pesos(base.utilidad)} · {fecha(base.entrega, true)}<br />
        <b>Escenario por respaldar</b> · {pesos(caso.utilidad)} · {fecha(caso.entrega, true)}</p>}
      {alternativa ? (
        <>
          <dl className="inv-plazos">
            <div>
              <dt>Con {p.activo.personas} personas (actual)</dt>
              <dd>{fecha(caso.entrega, true)}</dd>
            </div>
            <div>
              <dt>Con {alternativa.personas} personas</dt>
              <dd>{fecha(alternativa.entrega, true)}</dd>
            </div>
          </dl>
          <p>
            <ConMontos
              texto={`La utilidad pasaría de ${pesos(caso.utilidad)} a ${pesos(alternativa.utilidad)}${diferenciaUtilidad}.`}
            />
          </p>
        </>
      ) : (
        <>
          <p>{nombres(textoLocal(caso.recomendacion), [partida ?? frente])}</p>
          <dl>
            <div>
              <dt>Utilidad proyectada</dt>
              <dd>{pesos(caso.utilidad)}</dd>
            </div>
            <div>
              <dt>Entrega prevista de la obra</dt>
              <dd>{fecha(caso.entrega, true)}</dd>
            </div>
          </dl>
        </>
      )}
      {fase === 'Control registrado' && (
        <small>El acta no modifica la proyección del cierre del {fecha(p.calculo.corte)}.</small>
      )}
    </section>
  )
}

function ayudaRespuesta(acta: boolean, falta: boolean, referenciaValida: boolean) {
  if (!referenciaValida || !falta) return 'De 2 a 120 caracteres.'
  return acta ? 'Ingresa un avance válido.' : 'Elige una respuesta.'
}

function EstadoSolicitud({ estado }: Pick<Tarea, 'estado'>) {
  return (
    <span className="inv-estado" data-respuesta={estado} role="status">
      {estados[estado]}
    </span>
  )
}

function Solicitud({
  t,
  p,
  partida,
  accion,
  ocupado,
  gemelo,
  abierta,
}: Pick<Props, 'p' | 'accion' | 'ocupado' | 'gemelo'> & {
  t: Tarea
  partida: string
  abierta: boolean
}) {
  const [respuesta, elegir] = useState<Respuesta | ''>('')
  const [referencia, editar] = useState('')
  const [avance, medir] = useState('')
  const { clave } = t
  const acta = clave === 'acta'
  const capacidad = clave === 'capacidad'
  const frente = p.partidas.find((f) => f.id === partida)
  const propuesta = p.investigacion.propuesta
  const referenciaValida = Array.from(referencia.trim()).length >= 2
  const avanceValido =
    avance !== '' &&
    Number.isInteger(Number(avance)) &&
    frente &&
    Number(avance) >= frente.avance &&
    Number(avance) <= frente.total
  const falta = acta ? !avanceValido : !respuesta
  const completo = !falta && referenciaValida
  const ayuda = 'inv-ayuda-' + clave
  const pregunta = 'inv-pregunta-' + clave

  function enviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (ocupado || !completo) return
    const datos = { gemelo: t.rol, partida, referencia: referencia.trim() }
    if (clave === 'acta') {
      void accion({ accion: 'investigar', ...datos, clave, avance: Number(avance) })
    } else if (respuesta) {
      if (clave === 'capacidad' || clave === 'ruta')
        void accion({ accion: 'investigar', ...datos, clave, respuesta })
      else void accion({ accion: 'responder_gemelo', ...datos, clave, respuesta })
    }
  }

  const formulario = (
    <form onSubmit={enviar} aria-label={t.nombre} autoComplete="off">
      <p id={pregunta}><Nombre>{textoLocal(t.pregunta)}</Nombre></p>
      {acta ? (
        <label>
          Avance acumulado (m²)
          <input
            type="number"
            name="avance"
            min={frente?.avance}
            max={frente?.total}
            step={1}
            required
            aria-describedby={pregunta + ' ' + ayuda}
            disabled={ocupado}
            value={avance}
            onChange={(e) => medir(e.target.value)}
          />
          {frente && (
            <small>
              Entre {numero(frente.avance)} y {numero(frente.total)} m² enteros.
            </small>
          )}
        </label>
      ) : (
        <fieldset disabled={ocupado} aria-labelledby={pregunta}>
          <OpcionesRespuesta
            valor={respuesta}
            elegir={elegir}
            descripcion={capacidad && propuesta ? 'inv-consecuencia' : undefined}
          />
        </fieldset>
      )}
      {capacidad && propuesta && (
        <div className="inv-nota" id="inv-consecuencia">
          <I name="Info" size={17} />
          Guardar «Sí» registra un escenario por respaldar de {p.activo.personas} a{' '}
          {propuesta} personas. Indica el folio, acta o archivo. Sin identificación quedará como «Declarada sin documento».
        </div>
      )}
      <label>
        {acta ? 'Referencia del acta' : 'Referencia o motivo'}
        <input
          name="referencia"
          required
          minLength={2}
          maxLength={120}
          aria-describedby={ayuda}
          disabled={ocupado}
          value={referencia}
          onChange={(e) => editar(e.target.value)}
        />
      </label>
      <small className="inv-ayuda" id={ayuda} aria-live="polite">
        {ayudaRespuesta(acta, falta, referenciaValida)}
      </small>
      {p.investigacion.tareas.length > 1 && (
        <small className="aviso-borrador" id={'borradores-' + clave}>
          Guardar descarta los borradores de los otros roles.
        </small>
      )}
      <div className="juntos">
        <button type="button" className="linkbtn" onClick={() => gemelo(partida, t.rol)}>
          Ver gemelo
        </button>
        <button
          type="submit"
          className="vbtn primary"
          disabled={ocupado || !completo}
          aria-describedby={
            p.investigacion.tareas.length > 1 ? ayuda + ' borradores-' + clave : ayuda
          }
        >
          {acta
            ? 'Registrar acta'
            : capacidad && respuesta === 'si'
              ? 'Confirmar y simular ' + propuesta + ' personas'
              : 'Guardar respuesta'}
        </button>
      </div>
    </form>
  )
  if (p.investigacion.tareas.length === 1) {
    return <div className="inv-solicitud">{formulario}</div>
  }
  return (
    <details className="inv-solicitud" name="solicitudes" open={abierta}>
      <summary>
        <strong>{t.nombre}</strong>
        <EstadoSolicitud estado={t.estado} />
        <I name="ChevronDown" />
      </summary>
      {formulario}
    </details>
  )
}

function Cierre({
  p,
  accion,
  ocupado,
  gemelo,
  verPartida,
  bitacora,
  diferencia,
}: Pick<Props, 'p' | 'accion' | 'ocupado' | 'gemelo' | 'verPartida' | 'bitacora'> & {
  diferencia: number | null
}) {
  const frente = useFrente()
  const { fase, partida, propuesta } = p.investigacion
  const { control, decision } = p.estado
  if (fase === 'Para jefatura') {
    return (
      <ul className="inv-respaldos">
        {requisitos.map(({ clave, origen }) => (
          <li key={clave}>
            <button onClick={() => gemelo(frente, rolPorClave[clave])}>
              <I name="CircleCheck" size={19} />
              <span>
                <strong>{origen}</strong>
                <small>{p.condiciones[clave]}</small>
              </span>
              <span className="sr-only">Confirmado. Ver gemelo</span>
            </button>
          </li>
        ))}
      </ul>
    )
  }
  if (fase === 'Control registrado' && control) {
    return (
      <div className="inv-cierre">
        <dl className="inv-cifras">
          <div>
            <dt>Acta</dt>
            <dd>{fecha(control.fecha, true)}</dd>
          </div>
          <div>
            <dt>Responsable</dt>
            <dd>{decision?.responsable ?? 'Sin dato'}</dd>
          </div>
          <div>
            <dt>Avance medido</dt>
            <dd>{numero(control.avance)} m²</dd>
          </div>
          <div>
            <dt>Meta aprobada</dt>
            <dd>{decision?.meta == null ? 'Sin dato' : numero(decision.meta) + ' m²'}</dd>
          </div>
          <div
            className="inv-brecha"
            data-deficit={diferencia === null ? undefined : diferencia < 0}
          >
            <dt>Diferencia</dt>
            <dd>
              {diferencia === null ? 'Sin dato' : numero(diferencia).replace('-', '−') + ' m²'}
            </dd>
          </div>
        </dl>
        <button className="vbtn primary" onClick={bitacora}>
          Ver bitácora <I name="ArrowRight" size={16} />
        </button>
      </div>
    )
  }
  if (fase === 'Cambio de ruta' && partida) {
    const frente = p.partidas.find((f) => f.id === partida)
    const respuesta = p.estado.restriccion
    const liberacion = respuesta === 'si' || respuesta === 'no' ? respuesta : undefined
    const bloqueo = liberacion === 'no'
    return (
      <div className="inv-cierre">
        <dl className="inv-cifras">
          <div>
            <dt>Liberación según Terreno</dt>
            <dd className="inv-estado" data-respuesta={liberacion}>
              {bloqueo ? 'No' : liberacion === 'si' ? 'Sí' : 'Sin dato'}
            </dd>
          </div>
          <div>
            <dt>Días restantes</dt>
            <dd>{frente?.dias_restantes ?? 'Sin dato'}</dd>
          </div>
          <div>
            <dt>Holgura en días</dt>
            <dd>{frente?.holgura ?? 'Sin dato'}</dd>
          </div>
        </dl>
        <div className="juntos">
          <button
            className={bloqueo ? 'linkbtn' : 'vbtn primary'}
            onClick={() => verPartida(partida)}
          >
            Ver partida <Nombre>{partida}</Nombre>
          </button>
          <button
            className={bloqueo ? 'vbtn primary' : 'linkbtn'}
            onClick={() => gemelo(partida, 'direccion')}
          >
            Ver gemelo de Dirección
          </button>
        </div>
      </div>
    )
  }
  return (
    <div className="inv-cierre">
      {fase === 'Cambiar escenario' && propuesta ? (
        <button
          className="vbtn primary"
          disabled={ocupado}
          onClick={() => void accion({ accion: 'dotacion', personas: propuesta })}
        >
          Simular {propuesta} personas
        </button>
      ) : fase === 'Oferta vencida' && partida ? (
        <button className="vbtn primary" onClick={() => gemelo(partida, 'administracion')}>
          Ver gemelo de Administración
        </button>
      ) : fase === 'Sin refuerzo' && partida ? (
        <button className="vbtn primary" onClick={() => verPartida(partida)}>
          Ver partida <Nombre>{partida}</Nombre>
        </button>
      ) : (
        <button className="vbtn primary" onClick={bitacora}>
          Ver bitácora <I name="ArrowRight" size={16} />
        </button>
      )}
    </div>
  )
}

// Las alertas llegan como texto, sin severidad. Mantenemos el mensaje completo del motor.
function tipoAlerta(texto: string): { clase: string; nombre: string; icono: IconName } {
  if (texto.startsWith('Terreno debe '))
    return { clase: 'tarea', nombre: 'Tarea', icono: 'ClipboardCheck' }
  if (texto.startsWith('Pronóstico previo '))
    return { clase: 'dato', nombre: 'Control', icono: 'Info' }
  return { clase: 'riesgo', nombre: 'Riesgo', icono: 'TriangleAlert' }
}

function Alertas({ alertas }: Pick<Caso, 'alertas'>) {
  return (
    <section className="inv-alertas">
      <h2>Alertas de obra</h2>
      {alertas.length ? (
        <ul>
          {alertas.map((texto, i) => {
            const tipo = tipoAlerta(texto)
            return (
              <li key={i}>
                <strong data-tipo={tipo.clase}>
                  <I name={tipo.icono} size={17} /> {tipo.nombre}
                </strong>
                <span><Nombre>{textoLocal(texto)}</Nombre></span>
              </li>
            )
          })}
        </ul>
      ) : (
        <p>Sin alertas en este cierre.</p>
      )}
    </section>
  )
}

function Antecedentes({ p, conAlertas }: { p: Panel; conAlertas: boolean }) {
  const { alertas, comparacion: delta, indice: revision } = p.investigacion
  const base = delta && p.escenarios.find((e) => e.id === delta.base)
  const referencia = base ? base.personas + ' personas' : delta?.base
  return (
    <div className="inv-antecedentes">
      {delta && (
        <section className="sheet inv-cambio">
          <div className="juntos">
            <h2>Utilidad frente a {referencia}</h2>
            <strong className="numero" data-signo={Math.sign(delta.utilidad)}>
              {pesosConSigno(delta.utilidad)}
            </strong>
          </div>
          <dl className="inv-cifras">
            <div>
              <dt>Refuerzo con {p.activo.personas} personas</dt>
              <dd>{pesos(p.activo.refuerzo)}</dd>
            </div>
            {base && (
              <div>
                <dt>Refuerzo con {referencia}</dt>
                <dd>{pesos(base.refuerzo)}</dd>
              </div>
            )}
            <div>
              <dt>Refuerzo adicional</dt>
              <dd>{pesos(delta.refuerzo)}</dd>
            </div>
            <div>
              <dt>Extensión evitada</dt>
              <dd>{pesos(delta.extension)}</dd>
            </div>
          </dl>
          <small>Estimación pendiente de conciliación.</small>
        </section>
      )}
      {conAlertas && <Alertas alertas={alertas} />}
      {revision && (
        <section className="inv-indice">
          <h2>Índice de plazo simulado para <Frente /></h2>
          <dl className="inv-cifras">
            <div>
              <dt>Al emitir la promesa (cierre {revision.emision})</dt>
              <dd>{indice(revision.inicial)}</dd>
            </div>
            <div>
              <dt>Revisión</dt>
              <dd>{indice(revision.actual)}</dd>
            </div>
          </dl>
          <small>{revision.motivo}</small>
        </section>
      )}
    </div>
  )
}

export function Investigacion(props: Props) {
  const { p, accion, ocupado, consultar, decision, gemelo, rolInicial } = props
  const caso = p.investigacion
  const { partida, tareas, fase } = caso
  const frente = p.partidas.find((f) => f.id === partida)
  const lista = fase === 'Para jefatura'
  const pendientes = tareas.length > 0 && !!partida
  const unica = tareas.length === 1 ? tareas[0] : undefined
  const alertasEnCierre = !pendientes && !!caso.comparacion
  const titulo = pendientes
    ? unica?.nombre ?? 'Respaldos pendientes (' + tareas.length + ')'
    : lista
      ? 'Respaldos confirmados'
      : fase === 'Control registrado'
        ? 'Acta de avance'
        : fase === 'Cambio de ruta'
          ? 'Restricción de obra'
          : 'Revisión de la medida'
  const meta = p.estado.decision?.meta
  const diferencia = meta != null && p.estado.control ? p.estado.control.avance - meta : null
  const solicitudes = useRef<HTMLHeadingElement>(null)
  const [versionInicial] = useState(caso.version)
  const version = useRef(caso.version)
  const abierta =
    (versionInicial === caso.version && tareas.find((t) => t.rol === rolInicial)) ||
    tareas.find((t) => t.estado === 'no') ||
    tareas[0]

  useEffect(() => {
    // El formulario se reemplaza con cada versión. Conserva el recorrido de teclado.
    if (version.current !== caso.version && document.activeElement === document.body)
      solicitudes.current?.focus()
    version.current = caso.version
  }, [caso.version])

  return (
    <div className="investigacion">
      <div className="cabecera ejecutivo">
        <h1>Controller de obra</h1>
        <div className="acciones-controller">
          <button
            className="linkbtn"
            disabled={props.lector}
            onClick={consultar}
            aria-label={`Preguntar a ${nombreAgente}`}
          >
            <I name="MessageSquareText" size={16} />
            <span>Preguntar<span className="inv-extra"> a {nombreAgente}</span></span>
          </button>
          <button
            className="vbtn"
            disabled={props.lector}
            aria-label="Ver informe para jefatura"
            aria-haspopup="dialog"
            onClick={props.informe}
          >
            <I name="FileChartColumn" size={16} />
            <span>Ver informe<span className="inv-extra"> para jefatura</span></span>
          </button>
        </div>
      </div>
      <div className="inv-grid">
        <Informe p={p} diferencia={diferencia} />
        <div className="inv-panel">
          <section className="sheet inv-tareas" aria-labelledby="solicitudes">
            <header>
              <div className="juntos">
                <h2 id="solicitudes" ref={solicitudes} tabIndex={-1}>
                  {titulo}
                </h2>
                {pendientes && unica && <EstadoSolicitud estado={unica.estado} />}
                {lista && (
                  <span className="etiqueta verde" role="status">
                    <I name="CircleCheck" size={15} />
                    {requisitos.filter(({ clave }) => p.respaldos[clave]).length} de{' '}
                    {requisitos.length}
                  </span>
                )}
              </div>
              {frente && (
                <p>
                  <Nombre>{frente.id}</Nombre>
                </p>
              )}
            </header>
            {pendientes ? (
              tareas.map((t) => (
                <Solicitud
                  key={caso.version + '-' + t.clave}
                  t={t}
                  p={p}
                  partida={partida}
                  ocupado={ocupado}
                  accion={accion}
                  gemelo={gemelo}
                  abierta={t === abierta}
                />
              ))
            ) : (
              <Cierre {...props} diferencia={diferencia} />
            )}
            <footer className="juntos">
              <button className={lista ? 'vbtn primary' : 'linkbtn'} onClick={decision}>
                {lista ? 'Revisar para decidir' : 'Ver decisión'}
              </button>
            </footer>
          </section>
          {alertasEnCierre && <Alertas alertas={caso.alertas} />}
        </div>
        <Antecedentes p={p} conAlertas={!alertasEnCierre} />
      </div>
    </div>
  )
}
