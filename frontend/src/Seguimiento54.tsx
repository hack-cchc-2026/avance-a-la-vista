import { Nombre } from './Nombres'
import { type FormEvent } from 'react'
import type { Vista, Acta } from './AgentesObraDatos'
import { fecha, pesos } from './formato'

type Evento = { id: number; autor: string; fecha: string; verificada: boolean }
type Medida = { acta: number; fecha: string; avance: number; real: number }
export type Tarea = {
  decision: Evento & {
    responsable: string
    datos: {
      partida: string
      meta: number
      unidad: string
      fecha: string
      reducir: number
      costo: number
      tope: number
    }
  }
  cierre: null | (Evento & { datos: Medida & { estado: string; dias: number } })
  corregida: boolean
  actas: Medida[]
}
export type Diferencia = {
  clave: string
  actual: number
  corte: string
  estado: string
  sustituta?: number
  dato: {
    anterior: number
    ref_anterior: string
    ref: string
    campo: string
    antes: string
    valor: string
  }
  historial: (Evento & { motivo: string; destinatario?: string; respaldo?: string })[]
}
type Fuente = 'modelo' | 'frecuencia' | 'humano'
export type Validacion = {
  origen: string
  aviso: string
  comunes: number
  cierres: number
  modelo: string
  cobertura: Record<Fuente, number>
  comparacion: null | Record<
    Fuente,
    {
      brier: number
      bandas: { desde: number; casos: number; prevista: number; observada: number }[]
    }
  >
}
export function ValidacionPlazo({ v }: { v: Validacion }) {
  const titulos = {
    modelo: 'Índice',
    frecuencia: 'Frecuencia histórica',
    humano: 'Pronóstico humano',
  }
  return (
    <details className="b54-origen">
      <summary>Validación de plazo con {v.comunes} cierres comparables</summary>
      <div className="b54">
        <small>
          Estimación experimental con {v.origen}
        </small>
        <dl className="b54-montos">
          {(Object.keys(titulos) as Fuente[]).map((k) => (
            <div key={k}>
              <dt>{titulos[k]}</dt>
              <dd>
                {v.cobertura[k]} de {v.cierres}
              </dd>
            </div>
          ))}
        </dl>
        <p>{v.aviso}</p>
        {v.comparacion && (
          <>
            <small>Menor Brier indica menor error sobre los mismos cierres.</small>
            {(Object.keys(titulos) as Fuente[]).map((k) => {
              const r = v.comparacion![k]
              return (
                <details key={k}>
                  <summary>
                    {titulos[k]}, Brier{' '}
                    {r.brier.toLocaleString('es-CL', { maximumFractionDigits: 5 })}
                  </summary>
                  {r.bandas.map((b) => (
                    <p key={b.desde}>
                      {b.desde}–{b.desde + 20} %, {b.casos} casos, previsto {b.prevista} %,
                      observado {b.observada} %
                    </p>
                  ))}
                </details>
              )
            })}
          </>
        )}
      </div>
    </details>
  )
}

type Acciones = {
  v: Vista
  lector: boolean
  enviar: (e: FormEvent<HTMLFormElement>) => void
  editar: () => void
}
function origen(e: Evento) {
  return (
    e.autor +
    ', ' +
    e.fecha +
    ' UTC, ' +
    (e.verificada ? 'Memoria verificada' : 'Verificación pendiente')
  )
}
export function ControlTareas({ v, lector, enviar, editar }: Acciones) {
  return (
    <>
      {v.tareas.map((t) => {
        const { decision: d, cierre: c } = t
        const x = d.datos
        return (
          <section className="b54 b54-tarea" data-estado={c?.datos.estado} key={d.id}>
            <div className="ao-linea">
              <h3>
                Tarea #{d.id} en <Nombre>{x.partida}</Nombre>
              </h3>
              <strong>
                {c ? c.datos.estado : t.actas.length ? 'Validación pendiente' : 'Acta pendiente'}
              </strong>
            </div>
            <p>
              {d.responsable}. Meta de {x.meta} {x.unidad} al {fecha(x.fecha, true)}. Tope{' '}
              {pesos(x.tope)}
            </p>
            <small>Aprobó {origen(d)}</small>
            {t.corregida && <p>El acta del cierre fue sustituida. Vuelve a validar la tarea.</p>}
            {c ? (
              <>
                <p>
                  Acta #{c.datos.acta}, {fecha(c.datos.fecha, true)}, {c.datos.avance} {x.unidad}{' '}
                 , {pesos(c.datos.real)} reales
                </p>
                <small>Validó {origen(c)}</small>
              </>
            ) : !t.actas.length ? (
              <p>
                Archiva un acta de control posterior a la aprobación. Incluye «{x.partida}. Avance
                validado … {x.unidad}.» y «{x.partida}. Costo real … CLP.» con los acumulados
                observados. Resuelve las diferencias antes del cierre.
              </p>
            ) : (
              !lector && (
                <form data-accion="control" onSubmit={enviar} onChange={editar}>
                  <input type="hidden" name="decision" value={d.id} />
                  <label className="ct-campo">
                    Acta de control
                    <select name="acta" required defaultValue="">
                      <option disabled value="">
                        Seleccionar acta
                      </option>
                      {t.actas.map((a) => (
                        <option key={a.acta} value={a.acta}>
                          #{a.acta}, {fecha(a.fecha, true)}, {a.avance} {x.unidad},{' '}
                          {pesos(a.real)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <small>
                    El motor comprobará meta, plazo y costo. Se registrará el resultado.
                  </small>
                  <button className="vbtn dark">Validar y cerrar tarea</button>
                </form>
              )
            )}
          </section>
        )
      })}
    </>
  )
}
export function Diferencias({ v, lector, enviar, editar }: Acciones) {
  function cita(id: number, ref: string) {
    const acta = v.registros.find((r): r is Acta => r.tipo === 'acta' && r.id === id)
    const f = acta?.fragmentos[ref]
    return (
      <blockquote>
        <small>
          #{id}, {acta?.nombre}, {ref}, {f?.origen}
        </small>
        <p>{f?.texto || 'Fuente no disponible'}</p>
      </blockquote>
    )
  }
  function ficha(c: Diferencia) {
    const pedir = c.estado === 'pendiente',
      x = c.dato
    return (
      <section key={c.clave + c.estado} className="b54 b54-tarea" data-estado={c.estado}>
        <div className="ao-linea">
          <h3>
            {x.campo}, {x.antes} frente a {x.valor}
          </h3>
          <strong>{c.estado}</strong>
        </div>
        <small>
          {fecha(c.corte, true)}, <Nombre>{v.partida}</Nombre>
        </small>
        <div className="ao-par ao-contraste">
          {cita(x.anterior, x.ref_anterior)}
          {cita(c.actual, x.ref)}
        </div>
        {c.historial.map((r) => (
          <div key={r.id}>
            <b>{r.destinatario ? 'Solicitud para ' + r.destinatario : 'Resolución humana'}</b>
            <p>{r.motivo}</p>
            {r.respaldo && <p>Respaldo {r.respaldo}</p>}
            <small>
              #{r.id}, {origen(r)}
            </small>
          </div>
        ))}
        {c.sustituta && <p>Revisada con el documento #{c.sustituta}.</p>}
        {!lector && (pedir || c.estado === 'solicitada') && (
          <form
            onSubmit={enviar}
            onChange={editar}
            data-accion={pedir ? 'solicitud' : 'resolucion'}
          >
            <input type="hidden" name="clave" value={c.clave} />
            <label className="ct-campo">
              {pedir ? 'Responsable del respaldo' : 'Folio o referencia del respaldo'}
              <input
                required
                name={pedir ? 'destinatario' : 'respaldo'}
                minLength={pedir ? 2 : 3}
                maxLength={pedir ? 100 : 300}
              />
            </label>
            <label className="ct-campo">
              {pedir ? '¿Qué evidencia falta?' : 'Decisión y fundamento'}
              <input required name="motivo" minLength={5} maxLength={300} />
            </label>
            <small>
              {pedir
                ? 'Registro interno de obra. No envía mensajes.'
                : 'La resolución conserva ambas fuentes y no altera avance ni costos.'}
            </small>
            <button className="vbtn dark">
              {pedir ? 'Solicitar evidencia' : 'Registrar resolución'}
            </button>
          </form>
        )}
      </section>
    )
  }
  const pendientes = v.conflictos.filter((c) => ['pendiente', 'solicitada'].includes(c.estado))
  const otras = v.conflictos.filter((c) => !pendientes.includes(c))
  return (
    <>
      {pendientes.map(ficha)}
      {otras.length > 0 && (
        <details className="b54-origen">
          <summary>Historial de diferencias ({otras.length})</summary>
          {otras.map(ficha)}
        </details>
      )}
    </>
  )
}
