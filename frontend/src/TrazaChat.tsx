import React from 'react'
import { I } from './ui'
import {
  avisoChat,
  sinDiagnostico,
  type Comparativa,
  type Evento,
  type Datos,
  type Turno,
} from './chat'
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
}
const firma = (clave: string) => clave + ' · ' + (herramientas[clave] ?? 'Fuente')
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
      <div className="comparar55">
        <table aria-label="Proyección por dotación">
          <thead>
            <tr>
              <th scope="col">Dotación</th>
              <th scope="col">Entrega</th>
              <th scope="col">Utilidad{extra != null && <span>Con alza</span>}</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.personas}>
                <th scope="row">
                  {f.personas} personas
                  {f.personas === base && <span>Actual</span>}
                  {!f.disponible && <span className="pendiente55">Por confirmar</span>}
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
                  <b>{pesos(f.utilidad - (extra ?? 0))}</b>
                  {f.personas !== base && (
                    <span className={f.neto > 0 ? 'favorable55' : f.neto < 0 ? 'pendiente55' : ''}>
                      {cambio(f.neto)}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="referencia55">Neto frente a {base} personas · CLP sin IVA</div>
      </div>
      <details className="cuentas55">
        <summary>
          Costos, margen y desglose del neto <I name="ChevronDown" size={16} />
        </summary>
        <div className="ch-equipos">
          {filas.map((f) => (
            <div key={f.personas}>
              <b>
                {f.personas} personas{f.personas === base ? ' · Actual' : ''}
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
                  <b>{cambio(f.neto)}</b>
                  <small>
                    Extensión evitada {pesos(f.extension_evitada)} · Refuerzo adicional{' '}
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

function Evidencia({ datos }: { datos: Datos }) {
  return (
    <dl className="ch-evidencia">
      {Object.entries(datos).map(([k, v]) => (
        <div key={k}>
          <dt>{k.replaceAll('_', ' ')}</dt>
          <dd>{valor(k, v)}</dd>
        </div>
      ))}
    </dl>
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
    case 'contraste':
      return (
        'Comparación con GRAIL · ' +
        e.cantidad +
        (e.cantidad === 1 ? ' diferencia' : ' diferencias')
      )
    case 'consulta':
      return 'Consultando fuentes · Ronda ' + e.ronda
    case 'proveedor':
    case 'respuesta':
      return 'Respuesta recibida'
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
          OdinIA <span>Reglas locales</span>
          <small>v{t.version}</small>
        </div>
        {t.version !== version && (
          <p className="ao-nota">Cierre anterior · vuelve a consultar para actualizar.</p>
        )}
        {vivo && <p role="status">Consultando el motor…</p>}
        {t.error && <p role="alert">{avisoChat(t.error)}</p>}
        {t.bloques?.map((b, i) => (
          <div key={i} className="b54-respuesta">
            <Comparar tabla={b.comparativa} texto={b.texto} />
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
        <small>
          v{t.version}
          {t.version !== version ? ' · Cierre anterior' : ''}
          {r
            ? ' · ' +
              consultas +
              (consultas === 1 ? ' llamada' : ' llamadas') +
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
            {avisoChat(t.error)} {t.documento && 'Revisa el adjunto antes de volver a enviar.'}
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
          <Comparar tabla={r.comparativa} texto={r.texto} />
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
            El motor comprueba cifras. La interpretación requiere revisión humana.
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
          {o && (
            <Evidencia datos={{ Estimación: pesos(o.deepseek ?? o.neto), Motor: pesos(o.motor) }} />
          )}
          {r.pasos.map((p, i) => (
            <div key={i}>
              <b>
                Ronda {p.ronda} · {p.solicitud.partida}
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
        </details>
      )}
    </article>
  )
}
