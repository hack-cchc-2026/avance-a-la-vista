import React from 'react'
import { DetalleTurno, lectura } from './DetalleTurno'
import { Hallazgos } from './Grail'
import { I } from './ui'
import { ConMontos } from './Cifras'
import {
  avisoChat,
  motivosParciales,
  sinDiagnostico,
  type ResultadoChat,
  type Comparativa,
  type Evento,
  type Datos,
  type Turno,
} from './chat'
import { fecha, numero, pesos, pesosConSigno, textoLocal } from './formato'
import simbolo from './assets/simbolo.svg'

const herramientas: Record<string, string> = {
  DOC: 'Documento',
  C01: 'Costos',
  P02: 'Dirección',
  R04: 'Terreno',
  B03: 'Bodega',
  T06: 'Administración',
  S05: 'Simulador',
  GRAIL: 'Memoria',
  I07: 'Confiabilidad',
  ACTAS: 'Contradicciones documentales',
  PROMESAS: 'Promesas',
}
const firma = (clave: string) => (Object.hasOwn(herramientas, clave) ? herramientas[clave] : 'Fuente') + ' (' + clave + ')'
const segundos = (ms: number) => numero(ms / 1000) + ' s'
function valor(k: string, v: unknown) {
  if (v === null || v === undefined) return 'Sin dato'
  if (typeof v === 'boolean') return v ? 'Sí' : 'No'
  if (typeof v === 'number')
    return [
      'utilidad',
      'extension',
      'costo',
      'extension_evitada',
      'refuerzo_adicional',
      'variacion_clp',
    ].includes(k)
      ? pesos(v)
      : numero(v)
  return typeof v === 'string' ? textoLocal(v) : JSON.stringify(v)
}
type FilaDotacion = Pick<Comparativa['filas'][number], 'personas' | 'entrega' | 'atraso'> & {
  disponible?: boolean
  utilidad: number | null
  neto: number | null
}

function TablaDotaciones({ base, filas, alza }: {
  base: number
  filas: FilaDotacion[]
  alza: string | null
}) {
  return (
    <div className="comparar55">
      <table aria-label="Proyección por dotación">
        <thead>
          <tr>
            <th scope="col">Dotación</th>
            <th scope="col">Entrega</th>
            <th scope="col">Utilidad{alza && <span>Con alza</span>}</th>
          </tr>
        </thead>
        <tbody>
          {filas.map((f) => (
            <tr key={f.personas}>
              <th scope="row">
                {f.personas} personas
                {f.personas === base && <span>Actual</span>}
                {f.disponible === false && <span className="pendiente55">Por confirmar</span>}
              </th>
              <td>
                {fecha(f.entrega, true)}
                <span className={f.atraso ? 'pendiente55' : 'favorable55'}>
                  {f.atraso
                    ? f.atraso + (f.atraso === 1 ? ' día tarde' : ' días tarde')
                    : 'En plazo'}
                </span>
              </td>
              <td>
                {f.utilidad === null ? <span>Sin cotización</span> : <b>{pesos(f.utilidad)}</b>}
                {f.personas !== base && f.neto !== null && (
                  <span className={f.neto > 0 ? 'favorable55' : f.neto < 0 ? 'pendiente55' : ''}>
                    {pesosConSigno(f.neto)}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="referencia55">Neto frente a {base} personas en CLP sin IVA{alza !== null && <>. {alza || 'Sin alza de materiales'}</>}</div>
    </div>
  )
}

type Simulacion = FilaDotacion & {
  base_personas: number
  alcance: 'obra' | 'P165'
  alza_materiales_pct: number
}

function esSimulacion(s: Datos): s is Datos & Simulacion {
  if (!s) return false
  const cotizada = Number.isSafeInteger(s.utilidad) && Number.isSafeInteger(s.neto) &&
    typeof s.disponible === 'boolean'
  const sinOferta = s.cotizacion_disponible === false && s.utilidad === null && s.neto === null
  return (cotizada || sinOferta) && [s.personas, s.base_personas, s.atraso].every(Number.isSafeInteger) &&
    typeof s.entrega === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s.entrega) &&
    s.moneda === 'CLP' &&
    (s.alcance === 'obra' || s.alcance === 'P165') && Number.isFinite(s.alza_materiales_pct) &&
    s.alza_aplicada !== false
}

// Solo las simulaciones citadas en la respuesta final. Ningún paso descartado del agente.
function escenariosCitados(r: ResultadoChat) {
  const filas = r.pasos
    .filter(p => p.solicitud.herramienta === 'simular_dotacion' &&
      p.solicitud.referencia && r.texto.includes('[' + p.solicitud.referencia + ']'))
    .map(p => p.datos.S05)
  if (filas.some(f => f?.alza_aplicada === false)) {
    return { aviso: 'El alza de materiales quedó sin aplicar. Revisa los costos rectificados antes de usar estos importes.' }
  }
  if (filas.length < 2 || !filas.every(esSimulacion)) return null
  const { base_personas: base, alcance, alza_materiales_pct: tasa } = filas[0]
  if (filas.some(f => f.alza_materiales_pct !== tasa || (tasa > 0 && f.alcance !== alcance))) {
    return { aviso: 'Los escenarios usan supuestos distintos para los materiales. Pide el mismo porcentaje y alcance para comparar.' }
  }
  // En un informe parcial la cita puede explicar qué faltó confirmar.
  if (r.parcial || new Set(filas.map(f => f.personas)).size !== filas.length ||
      filas.some(f => f.base_personas !== base || f.alcance !== alcance))
    return null
  const alza = tasa ? 'Materiales ' + (alcance === 'obra' ? 'de la obra' : 'de P165') + ' +' + String(tasa).replace('.', ',') + ' %' : ''
  return { tabla: { base, filas, alza } }
}

function Comparar({ tabla, texto }: { tabla?: Comparativa; texto: string }) {
  // Las respuestas anteriores y los cierres sin tabla conservan el texto del motor.
  if (
    !tabla ||
    !Array.isArray(tabla.filas) ||
    !tabla.filas.length ||
    !Array.isArray(tabla.encabezado) ||
    !Array.isArray(tabla.riesgos) ||
    ![...tabla.encabezado, ...tabla.riesgos].every((s) => typeof s === 'string') ||
    !Number.isSafeInteger(tabla.base) ||
    (tabla.extra != null && !Number.isSafeInteger(tabla.extra)) ||
    !tabla.filas.every(
      (f) =>
        f &&
        typeof f.entrega === 'string' &&
        typeof f.disponible === 'boolean' &&
        [
          f.costo,
          f.utilidad,
          f.neto,
          f.atraso,
          f.personas,
          f.extension_evitada,
          f.refuerzo_adicional,
        ].every(Number.isSafeInteger)
    )
  )
    return <p className="ch-texto">{textoLocal(sinDiagnostico(texto))}</p>
  const { encabezado, base, extra, filas, riesgos } = tabla
  return (
    <section className="ch-comparativa" aria-label="Comparación de dotaciones">
      <strong>{textoLocal(encabezado[0] || texto)}</strong>
      {encabezado.slice(1).map((s, i) => (
        <p key={i}>{textoLocal(s)}</p>
      ))}
      <TablaDotaciones
        base={base}
        filas={filas.map(f => ({ ...f, utilidad: f.utilidad - (extra ?? 0) }))}
        alza={extra != null ? 'Con alza' : null}
      />
      {tabla.parciales?.map(f => (
        <p key={f.personas}>Simulación con {f.personas} personas para el {fecha(f.entrega, true)} ({f.atraso} {f.atraso === 1 ? 'día' : 'días'} de atraso). La extensión costaría {pesos(f.extension)}. Utilidad pendiente de cotización.</p>
      ))}
      <details className="cuentas55">
        <summary>
          Costos, margen y desglose del neto <I name="ChevronDown" size={16} />
        </summary>
        <div className="ch-equipos">
          {filas.map((f) => (
            <div key={f.personas}>
              <b>
                {f.personas} personas{f.personas === base ? ' (actual)' : ''}
              </b>
              <span>{extra != null ? 'Utilidad sin alza' : 'Utilidad'}</span>
              <strong>{pesos(f.utilidad)}</strong>
              <small>Costo {pesos(f.costo)}</small>
              {f.costo + f.utilidad !== 0 && (
                <small>
                  Margen{' '}
                  {((100 * f.utilidad) / (f.costo + f.utilidad)).toFixed(2).replace('.', ',')} %
                </small>
              )}
              {extra != null && (
                <>
                  <span>Utilidad con alza</span>
                  <b>{pesos(f.utilidad - extra)}</b>
                  <small>Costo {pesos(f.costo + extra)}</small>
                </>
              )}
              {f.personas !== base && (
                <>
                  <span>Neto frente a {base}</span>
                  <b>{pesosConSigno(f.neto)}</b>
                  <small>
                    Extensión evitada {pesos(f.extension_evitada)}, refuerzo adicional{' '}
                    {pesos(f.refuerzo_adicional)}
                  </small>
                </>
              )}
              {!f.disponible && <small>Requiere confirmar personal</small>}
            </div>
          ))}
        </div>
      </details>
      {riesgos.length > 0 && (
        <ul className="riesgos55">
          {riesgos.map((s, i) => (
            <li key={i}>{textoLocal(s)}</li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Evidencia({ datos, nivel = 0 }: { datos: Datos; nivel?: number }) {
  return (
    <dl className="ch-evidencia">
      {Object.entries(datos).map(([k, v]) => (
        <div key={k}>
          <dt>{k.replaceAll('_', ' ')}</dt>
          <dd>{nivel < 3 && v && typeof v === 'object' ? (
            <details>
              <summary>{Array.isArray(v) ? `${v.length} elementos` : 'Ver datos'}</summary>
              <Evidencia datos={v as Datos} nivel={nivel + 1} />
            </details>
          ) : valor(k, v)}</dd>
        </div>
      ))}
    </dl>
  )
}
// Solo en la presentación. El registro, las citas documentales y las fuentes quedan intactos.
function textoDeObra(texto: string) {
  const enteroCLP = /(?<![\w.,$+−-])(?:CLP[ \u00a0]+([+−-]?\d{1,15})|([+−-]?\d{1,15})[ \u00a0]+CLP|([+−-]?\$\d{1,15}))(?!\w|[.,]\d)/g
  const local = texto.replace(/\balza_materiales(?:_pct)?\s*=\s*/g, 'alza de materiales del ').replace(enteroCLP, (_, prefijo, sufijo, pesosBrutos) => {
    const valor = prefijo ?? sufijo ?? pesosBrutos
    const monto = Number(valor.replace('$', '').replace('−', '-'))
    return valor.startsWith('+') ? pesosConSigno(monto) : pesos(monto)
  })
  return textoLocal(local)
}

function TextoRespuesta({ texto, contenido }: { texto: string; contenido: (parte: string) => React.ReactNode }) {
  return (
    <p className="ch-texto">
      {texto.split(/(\*\*[^*\n]+\*\*)/g).map((parte, i) => i % 2
        ? <strong key={i}>{contenido(parte.slice(2, -2))}</strong>
        : <React.Fragment key={i}>{contenido(parte)}</React.Fragment>
      )}
    </p>
  )
}

function textoConMontos(r: ResultadoChat, texto: string) {
  return r.fuentes.includes('DOC') ? texto : <ConMontos texto={textoDeObra(texto)} />
}

function Respuesta({ r }: { r: ResultadoChat }) {
  const aviso = escenariosCitados(r)?.aviso
  return (
    <>
      {aviso && <p className="ch-error" role="alert">{aviso}</p>}
      <TextoRespuesta texto={lectura(r.texto, !!r.parcial, r.suficiencia?.some(m => m.estado === 'confirmada'))} contenido={parte => textoConMontos(r, parte)} />
      {!!r.discrepancias?.length && <p>Hay diferencias entre el documento y la obra. Revisa los detalles antes de decidir.</p>}
    </>
  )
}

function Sintesis({ r, eventos }: { r: ResultadoChat; eventos: Evento[] }) {
  const [activa, elegir] = React.useState<string>()
  const citada = (ref: string) => r.texto.includes('[' + ref + ']')
  const paso = activa && (citada(activa) || r.suficiencia?.some(m => m.referencias.includes(activa))) &&
    r.pasos.find(p => p.solicitud.referencia === activa)
  const sinContraste = r.suficiencia?.some(m => m.estado === 'solo_cita')
  const limite = r.parcial && motivosParciales[r.parcial]
  const comparacion = escenariosCitados(r)
  const correcciones = eventos.filter(e => e.tipo === 'correccion').length
  const panel = React.useId()
  const detalle = React.useRef<HTMLElement>(null)
  const volver = React.useRef<HTMLButtonElement | null>(null)
  React.useEffect(() => {
    if (activa) detalle.current?.focus()
  }, [activa])
  function cerrar() {
    elegir(undefined)
    volver.current?.focus()
  }
  function contenido(texto: string) {
    return texto.split(/(\[E\d+\])/g).map((parte, i) => {
      const ref = parte.slice(1, -1)
      if (i % 2 === 0 || !r.pasos.some(p => p.solicitud.referencia === ref))
        return <React.Fragment key={i}>{textoConMontos(r, parte)}</React.Fragment>
      return <button key={i} type="button" className="ch-referencia"
        aria-label={'Consultar evidencia ' + ref} aria-expanded={activa === ref}
        aria-controls={activa === ref ? panel : undefined}
        onClick={e => { volver.current = e.currentTarget; elegir(activa === ref ? undefined : ref) }}>
        {parte}
      </button>
    })
  }
  return (
    <>
      {/\[E\d+\]/.test(r.texto) ? <>
        <strong>Respuesta con referencias</strong>
        <TextoRespuesta texto={r.texto} contenido={contenido} />
      </> : null}
      {paso && activa && (
        <section className="ch-detalle" ref={detalle} id={panel} tabIndex={-1}
          aria-label={'Evidencia ' + activa}
          onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); cerrar() } }}>
          <button type="button" className="linkbtn" onClick={cerrar}>Volver a la respuesta</button>
          <strong>[{activa}] {paso.solicitud.herramienta?.replaceAll('_', ' ')} (ronda {paso.ronda})</strong>
          {!!paso.hechos?.length && <section aria-label="Hechos vinculados a la respuesta">
            <b>Hechos vinculados a la respuesta</b>
            {paso.hechos.map((hecho, i) => (
              <details key={i}>
                <summary>
                  {[hecho.partida, hecho.material,
                    typeof hecho.indicador === 'string' ? hecho.indicador.replaceAll('_', ' ') : hecho.origen,
                    hecho.valor, hecho.unidad]
                    .filter(v => (typeof v === 'string' && v.trim()) || typeof v === 'number')
                    .join(' ') || 'Ver evidencia'}
                  {hecho.corte ? ' (' + hecho.corte + ')' : ''}
                </summary>
                <Evidencia datos={hecho} />
              </details>
            ))}
          </section>}
          {paso.solicitud.argumentos && Object.keys(paso.solicitud.argumentos).length > 0 && <>
            <b>Parámetros de consulta</b>
            <Evidencia datos={paso.solicitud.argumentos} />
          </>}
          {Object.entries(paso.datos).map(([k, datos]) => (
            <div key={k}>
              <b>{firma(k)}{k === 'S05' && ' (cálculo simulado)'}</b>
              {typeof datos.supuestos === 'string' && <p><strong>Supuestos</strong> {datos.supuestos}</p>}
              {k === 'GRAIL' && Array.isArray(datos.evidencias)
                ? <Hallazgos datos={datos} /> : <Evidencia datos={datos} />}
            </div>
          ))}
        </section>
      )}
      {!sinContraste && comparacion?.tabla && <TablaDotaciones {...comparacion.tabla} />}
      {!!r.suficiencia?.length && (
        <details className="ch-objetivos" open={!!r.parcial || sinContraste}>
          <summary>Objetivos con respaldo ({r.suficiencia.filter(m => m.estado === 'confirmada').length} de {r.suficiencia.length})</summary>
          {r.suficiencia.map(m => (
            <p key={m.id}><strong>[{m.id}] {m.objetivo}</strong><br />
              {m.detalle}{m.referencias.map(ref => (
                <React.Fragment key={ref}> {citada(ref) ? '[' + ref + ']' : contenido('[' + ref + ']')}</React.Fragment>
              ))}</p>
          ))}
        </details>
      )}
      <div className="ch-balance">
        {limite ? (
          <span>Investigación parcial{limite.startsWith('límite') ? ' por ' : ', '}{limite}</span>
        ) : r.aclaracion ? (
          <span>Aclaración solicitada</span>
        ) : sinContraste ? (
          <span>Hay interpretaciones sin verificar</span>
        ) : !comparacion?.aviso && <span>Cifras y referencias comprobadas</span>}
        <span>{r.pasos.length} {r.pasos.length === 1 ? 'paso registrado' : 'pasos registrados'}</span>
        {!!r.cobertura?.length && <span>Se evaluaron {r.cobertura.join(', ')} personas</span>}
        {correcciones > 0 && <span>{correcciones} {correcciones === 1 ? 'corrección' : 'correcciones'}</span>}
      </div>
    </>
  )
}
function titulo(e: Evento): string {
  switch (e.tipo) {
    case 'cierre':
      return 'Cierre ' + e.version + ' del ensayo ' + e.ensayo
    case 'documento':
      return (
        (e.clase === 'texto' ? 'Lectura de acta' : 'Planilla sin aplicar') +
        ' (' +
        e.fragmentos +
        ' ref.)'
      )
    case 'relectura':
      return 'Relectura de evidencia ' + e.referencia + (e.pagina ? ', página ' + e.pagina : '')
    case 'cobertura':
      return 'Simular con ' + e.escenarios?.join(', ') + ' personas'
    case 'contraste':
      return (
        e.cantidad + (e.cantidad === 1 ? ' diferencia' : ' diferencias') + ' con la memoria de obra'
      )
    case 'consulta':
      return 'Consultando fuentes en la ronda ' + e.ronda
    case 'proveedor':
    case 'respuesta':
      return 'Respuesta recibida'
    case 'plan':
      if (e.partida === 'buscar_grail') return 'Buscar antecedentes en GRAIL'
      return 'Selección para ' + e.partida + (e.herramientas?.length ? ' (' + e.herramientas.join(', ') + ')' : '')
    case 'herramienta':
      if (e.codigo === 'GRAIL') return 'Consulta de memoria (GRAIL)'
      return firma(e.codigo ?? '') + (e.partida ? ' para ' + e.partida : '')
    case 'bloqueo':
      if (e.datos?.reintentable === true) return 'Reintentando la lectura de GRAIL'
      return typeof e.datos?.causa === 'string' ? e.datos.causa : 'Se revisan las alternativas'
    case 'suficiencia':
      return 'Revisión de objetivos pendientes en la ronda ' + e.ronda
    case 'verificacion':
      return 'Comprobación de cifras y fuentes'
    case 'correccion':
      return 'Respuesta descartada. Se pidió una corrección.'
    case 'fin':
      return 'Comprobación terminada'
    default:
      return 'Consulta'
  }
}
function ConsultaGrail({ evento, respuesta }: { evento: Evento; respuesta?: ResultadoChat }) {
  const solicitud = evento.referencia && respuesta?.pasos.find(
    p => p.solicitud.referencia === evento.referencia && p.solicitud.herramienta === 'buscar_grail'
  )?.solicitud
  return <>
    {solicitud && <>
      <b>[{evento.referencia}] {respuesta?.texto.includes('[' + evento.referencia + ']')
        ? 'Citada en la respuesta' : 'Consultada sin cita directa'}</b>
      {solicitud.argumentos && Object.keys(solicitud.argumentos).length
        ? <Evidencia datos={solicitud.argumentos} /> : <p>Antecedentes recientes, sin filtros.</p>}
    </>}
    <Hallazgos datos={evento.datos ?? {}} />
  </>
}

function Cronologia({ eventos, viva, respuesta }: { eventos: Evento[]; viva: boolean; respuesta?: ResultadoChat }) {
  return (
    <details className="ch-traza" open={viva}>
      <summary>
        <I name="ListChecks" size={17} />
        {viva ? 'Ejecución en vivo' : 'Cronología de la ejecución'}{' '}
        <I name="ChevronDown" size={16} />
      </summary>
      <ol>
        {eventos.map((e, i) => (
          <li key={i}>
            {e.datos ? (
              <details>
                <summary>
                  {titulo(e)} <I name="ChevronDown" size={15} />
                </summary>
                {e.codigo === 'GRAIL' && Array.isArray(e.datos.evidencias)
                  ? <ConsultaGrail evento={e} respuesta={respuesta} /> : <Evidencia datos={e.datos} />}
              </details>
            ) : (
              <span>{titulo(e)}</span>
            )}
            <time>+{segundos(e.ms)}</time>
          </li>
        ))}
      </ol>
    </details>
  )
}
export function Intercambio({
  t,
  version,
  vivo = false,
  repetir,
  abrirArchivo,
}: {
  t: Turno
  version: number
  vivo?: boolean
  repetir?: (s: string) => void
  abrirArchivo?: () => void
}) {
  if (t.local)
    return (
      <article className="ch-turno">
        <div className="ch-yo">{t.pregunta}</div>
        <div className="ch-firma">
          <img src={simbolo} alt="" />
          OdinIA <span>Cálculo local sin IA</span>
        </div>
        {t.version !== version && (
          <p className="ao-nota">Cierre anterior. Vuelve a consultar para actualizar.</p>
        )}
        {vivo && <p role="status">Consultando el motor…</p>}
        {t.error && <p role="alert">{avisoChat(t.error)}</p>}
        {t.bloques?.map((b, i) => (
          <div key={i} className="b54-respuesta">
            <Comparar tabla={b.comparativa} texto={b.texto} />
            <small><strong>Fuente</strong> {b.fuente}</small>
          </div>
        ))}
        {repetir && (
          <button className="linkbtn" onClick={() => repetir(t.pregunta)}>
            Editar pregunta
          </button>
        )}
      </article>
    )
  const r = t.respuesta,
    consultas = r?.consultas ?? r?.llamadas.length ?? 0,
    o = r?.operacion,
    imp = t.impacto
  const sim = r?.pasos.map((p) => p.datos.S05).find((d) => d && d.personas !== d.equipo_base)
  return (
    <article className="ch-turno">
      <div className="ch-yo">
        {t.documento && (
          <small>
            <I name="Paperclip" size={14} />
            {t.documento}
          </small>
        )}
        {t.pregunta}
      </div>
      <div className="ch-firma">
        <img src={simbolo} alt="" />
        OdinIA <span>{r?.respaldo_local ? 'Cálculo local' : 'Consulta con IA'}</span>
        {t.version !== version && <small>Cierre anterior</small>}
      </div>
      {vivo && (
        <div className="ch-progreso" role="status">
          <i />
          {t.eventos.length
            ? titulo(t.eventos[t.eventos.length - 1])
            : 'Conectando con el Controller…'}
        </div>
      )}
      {t.error && (
        <div role="alert" className="ch-error">
          <I name="CircleAlert" />
          <span>
            {avisoChat(t.error)} {t.documento && 'Revisa el adjunto antes de volver a enviar.'}
          </span>
          {repetir && (
            <button type="button" onClick={() => repetir(t.pregunta)}>
              Reintentar
            </button>
          )}
        </div>
      )}
      {!r && t.eventos.length > 0 && <Cronologia viva={vivo} eventos={t.eventos} />}
      {r && <>
        {r.nativo ? <Respuesta r={r} /> : <Comparar tabla={r.comparativa} texto={r.texto} />}
        <DetalleTurno>
          {imp && (
            <div className="ch-neto" data-negativo={imp.utilidad < 0}>
              <div>
                <span>Impacto de la planilla</span>
                <b>{pesosConSigno(imp.utilidad)}</b>
              </div>
              <div>
                <span>Entrega proyectada</span>
                <strong>
                  {fecha(imp.antes.entrega)} → {fecha(imp.despues.entrega, true)}
                </strong>
              </div>
              <small>
                <I name="FileSpreadsheet" size={15} />
                Simulación sin aplicar al consultar
              </small>
            </div>
          )}
          {o && (
            <div className="ch-neto" data-negativo={o.motor < 0}>
              <div>
                <span>Beneficio neto {imp ? 'sobre la vista previa' : 'proyectado'}</span>
                <b>{pesosConSigno(o.motor)}</b>
              </div>
              {sim && (
                <div>
                  <span>
                    {String(sim.equipo_base)} → {String(sim.personas)} personas
                  </span>
                  <strong>
                    {fecha(String(sim.entrega_base))} → {fecha(String(sim.entrega), true)}
                  </strong>
                </div>
              )}
              <small>
                <I name="ShieldCheck" size={16} />
                Cálculo coincidente con el motor
              </small>
              <div className="ch-desglose">
                Extensión evitada {pesos(o.extension)}, refuerzo adicional {pesos(o.refuerzo)}
              </div>
            </div>
          )}
          {r.nativo && <Sintesis r={r} eventos={t.eventos} />}
          {!!r.discrepancias?.length && (
            <section className="ch-discrepancias" aria-label="Discrepancias documentales">
              <h3>
                <I name="TriangleAlert" /> Discrepancias documentales
              </h3>
              {r.discrepancias.map((d, i) => (
                <p key={i}>{textoLocal(d)}</p>
              ))}
              <small>Revisa las fuentes con jefatura antes de decidir.</small>
              {abrirArchivo && (
                <button className="linkbtn" onClick={abrirArchivo}>
                  Ver fuentes originales <I name="ArrowRight" size={16} />
                </button>
              )}
            </section>
          )}
          {r.citas?.map((c) => (
            <blockquote key={c.id}>
              <strong>
                [{c.id}] {c.origen}
              </strong>
              {c.texto}
            </blockquote>
          ))}
          <div className="ch-fuentes">
            {r.fuentes.map((k, i) => (
              <span key={i}>{firma(k)}</span>
            ))}
          </div>
          <small className="ch-criterio">
            {r.nativo ? 'Revisa la interpretación antes de decidir. Las referencias abren los datos consultados.' :
              'El motor comprueba cifras. La interpretación requiere revisión humana.'}
            {r.guardado === false && ' Este turno no se guardó en la memoria del servidor.'}
          </small>
          {t.eventos.length > 0 && <Cronologia viva={false} eventos={t.eventos} respuesta={r} />}
          <details className="ch-traza">
            <summary>
              <I name="FileText" size={16} />
              Ver ejecución y fuentes
              <I name="ChevronDown" size={16} />
            </summary>
            <p>
              Cierre {t.version} ({consultas} {consultas === 1 ? 'llamada' : 'llamadas'} en {segundos(r.ms)})
            </p>
            {o && (
              <Evidencia datos={{ Estimación: pesos(o.deepseek ?? o.neto), Motor: pesos(o.motor) }} />
            )}
            {r.pasos.map((p, i) => (
              <div key={i}>
                <b>
                  {typeof p.solicitud.referencia === 'string' && '[' + p.solicitud.referencia + '] '}
                  Ronda {p.ronda} ({p.solicitud.herramienta?.replaceAll('_', ' ') || p.solicitud.partida})
                </b>
                {Object.entries(p.datos).map(([k, d]) => (
                  <details key={k}>
                    <summary>
                      {firma(k)}
                      <I name="ChevronDown" size={15} />
                    </summary>
                    {k === 'GRAIL' && Array.isArray(d.evidencias) ? <Hallazgos datos={d} /> : <Evidencia datos={d} />}
                  </details>
                ))}
              </div>
            ))}
            {r.nativo && r.llamadas.length > 0 && <details>
              <summary>Registro de llamadas</summary>
              {r.llamadas.map((l,i) => <p key={i}>{l.modelo} ({l.tokens == null ? 'Tokens sin informar' : numero(l.tokens) + ' tokens'})</p>)}
            </details>}
          </details>
        </DetalleTurno>
      </>}
    </article>
  )
}
