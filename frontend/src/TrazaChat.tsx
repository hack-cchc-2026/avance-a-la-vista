import { mensajePublico } from './formato'
import React from 'react'
import { I } from './ui'
import { type Comparativa, type Evento, type Datos, type Turno, type ResultadoChat } from './chat'
import { fecha, numero, pesos, textoLocal } from './formato'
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
}
const firma = (clave: string) => clave + ' · ' + (Object.hasOwn(herramientas, clave) ? herramientas[clave] : 'Fuente')
const segundos = (ms: number) => numero(ms / 1000) + ' s'
const cambio = (valor: number) => (valor > 0 ? '+' : '') + pesos(valor)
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
function Comparar({ tabla, texto }: { tabla?: Comparativa; texto: string }) {
  // Los hilos anteriores y las exportaciones conservan una alternativa en texto.
  if (!tabla || !Array.isArray(tabla.filas) || !Array.isArray(tabla.encabezado) ||
      !Array.isArray(tabla.riesgos) || !tabla.filas.every(f => f && typeof f.entrega === 'string' &&
        [f.costo,f.utilidad,f.neto,f.atraso,f.personas,f.extension_evitada,f.refuerzo_adicional].every(Number.isSafeInteger)) ||
      ![...tabla.encabezado, ...tabla.riesgos].every(x => typeof x === 'string'))
    return <p className="ch-texto">{textoLocal(texto)}</p>
  const extra = tabla.extra
  const parciales = Array.isArray(tabla.parciales) ? tabla.parciales.filter(f =>
    f && typeof f.entrega === 'string' && [f.dias, f.extension, f.atraso, f.personas].every(Number.isSafeInteger)
  ) : []
  return (
    <section className="ch-comparativa" aria-label="Comparación de dotaciones">
      <strong>{textoLocal(tabla.encabezado[0] || texto)}</strong>
      {tabla.encabezado.slice(1).map((s, i) => <p key={i}>{textoLocal(s)}</p>)}
      <div className="ch-equipos">
        {tabla.filas.map(f => (
          <div key={f.personas}>
            <b>{f.personas} personas{f.personas === tabla.base ? ' · Actual' : ''}</b>
            <small>{fecha(f.entrega, true)} · {f.atraso ? f.atraso + ' días de atraso' : 'En plazo'}</small>
            <span>Utilidad</span><strong>{pesos(f.utilidad)}</strong>
            <small>Costo {pesos(f.costo)}</small>
            <small>Margen {(100 * f.utilidad / (f.costo + f.utilidad)).toFixed(2).replace('.', ',')} %</small>
            {extra != null && <><span>Utilidad con alza</span><b>{pesos(f.utilidad - extra)}</b>
              <small>Costo {pesos(f.costo + extra)}</small></>}
            {f.personas !== tabla.base && <>
              <span>Neto frente a {tabla.base}</span><b>{cambio(f.neto)}</b>
              <small>Extensión evitada {pesos(f.extension_evitada)} · Refuerzo adicional {pesos(f.refuerzo_adicional)}</small>
            </>}
            {!f.disponible && <small>Requiere confirmar personal</small>}
          </div>
        ))}
        {parciales.map(f => (
          <div key={f.personas}>
            <b>{f.personas} personas · Simulación</b>
            <small>{fecha(f.entrega, true)} · {f.atraso ? f.atraso + ' días de atraso' : 'En plazo'}</small>
            <span>Costo por extensión</span><strong>{pesos(f.extension)}</strong>
            <small>Duración restante de P165 · {f.dias} días</small>
            <span>Utilidad</span><b>Pendiente de cotización</b>
            <small>Faltan la movilización y la prima del refuerzo.</small>
          </div>
        ))}
      </div>
      {tabla.riesgos.map((s, i) => <p key={i}>{textoLocal(s)}</p>)}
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
function Sintesis({ r, eventos }: { r: ResultadoChat; eventos: Evento[] }) {
  const [activa, elegir] = React.useState<string>()
  const paso = r.pasos.find(p => p.solicitud.referencia === activa)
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
  return (
    <>
      <p className="ch-texto">{r.texto.split(/(\[E\d+\]|\*\*[^*\n]+\*\*)/g).map((parte, i) => {
        if (parte.startsWith('**') && parte.endsWith('**')) return <strong key={i}>{parte.slice(2,-2)}</strong>
        const ref = parte.slice(1, -1)
        if (!/^\[E\d+\]$/.test(parte) || !r.pasos.some(p => p.solicitud.referencia === ref))
          return parte
        return <button key={i} type="button" className="ch-referencia"
          aria-label={'Consultar evidencia ' + ref} aria-expanded={activa === ref}
          aria-controls={activa === ref ? panel : undefined}
          onClick={e => { volver.current = e.currentTarget; elegir(activa === ref ? undefined : ref) }}>
          {parte}
        </button>
      })}</p>
      {paso && activa && (
        <section className="ch-detalle" ref={detalle} id={panel} tabIndex={-1}
          aria-label={'Evidencia ' + activa}
          onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); cerrar() } }}>
          <button type="button" className="linkbtn" onClick={cerrar}>Volver a la respuesta</button>
          <strong>{activa} · {paso.solicitud.herramienta?.replaceAll('_', ' ')} · Ronda {paso.ronda}</strong>
          {paso.solicitud.argumentos && Object.keys(paso.solicitud.argumentos).length > 0 && <>
            <b>Parámetros de consulta</b>
            <Evidencia datos={paso.solicitud.argumentos} />
          </>}
          {Object.entries(paso.datos).map(([k, datos]) => (
            <div key={k}>
              <b>{firma(k)} · {k === 'S05' ? 'Cálculo simulado' : k === 'GRAIL' ? 'Antecedentes registrados' : 'Datos consultados'}</b>
              {typeof datos.supuestos === 'string' && <p>Supuestos · {datos.supuestos}</p>}
              <Evidencia datos={datos} />
            </div>
          ))}
        </section>
      )}
      <div className="ch-balance">
        <span>{r.aclaracion ? 'Aclaración solicitada' : 'Cifras y referencias comprobadas'}</span>
        <span>{r.pasos.length} {r.pasos.length === 1 ? 'acción' : 'acciones'}</span>
        {!!r.cobertura?.length && <span>Dotaciones evaluadas · {r.cobertura.join(', ')} personas</span>}
        {correcciones > 0 && <span>{correcciones} {correcciones === 1 ? 'corrección' : 'correcciones'}</span>}
      </div>
    </>
  )
}
function titulo(e: Evento): string {
  switch (e.tipo) {
    case 'cierre':
      return 'Cierre v' + e.version + ' · Ensayo ' + e.ensayo
    case 'documento':
      return (
        (e.clase === 'texto' ? 'Lectura de acta' : 'Planilla sin aplicar') +
        ' · ' +
        e.fragmentos +
        ' ref.'
      )
    case 'cobertura':
      return 'Dotaciones solicitadas · ' + e.escenarios?.join(', ') + ' personas'
    case 'contraste':
      return (
        'Comparación con GRAIL · ' +
        e.cantidad +
        (e.cantidad === 1 ? ' diferencia' : ' diferencias')
      )
    case 'consulta':
      return 'Consulta al servicio externo · Ronda ' + e.ronda
    case 'proveedor':
      return 'El servicio respondió' + (e.tokens ? ' · ' + numero(e.tokens) + ' tokens' : '')
    case 'plan':
      return 'Selección para ' + e.partida + ' · ' + e.herramientas?.join(', ')
    case 'herramienta':
      return firma(e.codigo ?? '') + ' · ' + e.partida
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
function Cronologia({ eventos, viva }: { eventos: Evento[]; viva: boolean }) {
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
                <Evidencia datos={e.datos} />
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
          OdinIA <span>Motor local · Sin IA</span>
          <small>v{t.version}</small>
        </div>
        {t.version !== version && (
          <p className="ao-nota">Cierre anterior · vuelve a consultar para actualizar.</p>
        )}
        {vivo && <p role="status">Consultando el motor…</p>}
        {t.error && <p role="alert">{mensajePublico(t.error)}</p>}
        {t.bloques?.map((b, i) => (
          <div key={i} className="b54-respuesta">
            {b.comparativa ? <Comparar tabla={b.comparativa} texto={b.texto} /> : <p>{b.texto}</p>}
            <small>Fuente · {b.fuente}</small>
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
    o = r?.operacion,
    imp = t.impacto
  const sim = r?.pasos.flatMap((p) => (p.datos.S05 && p.datos.S05.personas !== p.datos.S05.equipo_base ? [p.datos.S05] : []))[0]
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
        OdinIA <span>{r?.respaldo_local ? 'Cálculo local' : r?.llamadas.at(-1)?.modelo || 'Consulta asistida'}</span>
        <small>
          v{t.version}
          {t.version !== version ? ' · Cierre anterior' : ''}
          {r
            ? ' · ' +
              r.llamadas.length +
              (r.llamadas.length === 1 ? ' llamada' : ' llamadas') +
              ' · ' +
              segundos(r.ms)
            : ''}
        </small>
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
            {mensajePublico(t.error)} {t.documento && 'Revisa el adjunto antes de volver a enviar.'}
          </span>
          {repetir && (
            <button type="button" onClick={() => repetir(t.pregunta)}>
              Reintentar
            </button>
          )}
        </div>
      )}
      {r && (
        <>
          {imp && (
            <div className="ch-neto" data-negativo={imp.utilidad < 0}>
              <div>
                <span>Impacto de la planilla</span>
                <b>{cambio(imp.utilidad)}</b>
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
                <b>{cambio(o.motor)}</b>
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
                Extensión evitada {pesos(o.extension)} · Refuerzo adicional {pesos(o.refuerzo)}
              </div>
            </div>
          )}
          {r.nativo ? <Sintesis r={r} eventos={t.eventos} /> : <Comparar tabla={r.comparativa} texto={r.texto} />}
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
                {c.id} · {c.origen}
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
        </>
      )}
      {t.eventos.length > 0 && <Cronologia viva={vivo} eventos={t.eventos} />}
      {r && (
        <details className="ch-traza">
          <summary>
            <I name="FileText" size={16} />
            Ver ejecución y fuentes
            <I name="ChevronDown" size={16} />
          </summary>
          {o && <Evidencia datos={{ Asistencia: pesos(o.deepseek), Motor: pesos(o.motor) }} />}
          {r.pasos.map((p, i) => (
            <div key={i}>
              <b>
                {typeof p.solicitud.referencia === 'string' && '[' + p.solicitud.referencia + '] '}
                Ronda {p.ronda} · {p.solicitud.herramienta?.replaceAll('_', ' ') || p.solicitud.partida}
              </b>
              {Object.entries(p.datos).map(([k, d]) => (
                <details key={k}>
                  <summary>
                    {firma(k)}
                    <I name="ChevronDown" size={15} />
                  </summary>
                  <Evidencia datos={d} />
                </details>
              ))}
            </div>
          ))}
          {!r.nativo && !r.respaldo_local && <details>
            <summary>
              Salida estructurada del servicio externo
              <I name="ChevronDown" size={15} />
            </summary>
            <pre>{JSON.stringify(r.salida_modelo, null, 2)}</pre>
          </details>}
          <details>
            <summary>
              Registro de llamadas
              <I name="ChevronDown" size={15} />
            </summary>
            {r.llamadas.map((l, i) => (
              <p key={i}>
                {l.modelo} ·{' '}
                {l.tokens == null ? 'Tokens sin informar' : numero(l.tokens) + ' tokens'}
              </p>
            ))}
          </details>
        </details>
      )}
    </article>
  )
}
