import { Nombre, useNombres } from './Nombres'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { type Obra, ErrorGestion, gestionar } from './carteraDatos'
import { fecha, numero, pesos, pesosConSigno, retraso, textoLocal } from './formato'
import { respectoAlPlazo } from './Comparador'
import { I, Modal } from './ui'
import { Plano } from './Modelo'
import './intervencion.css'
import type { Tarea } from './Seguimiento54'

type Principal = {
  partida: string
  actividad: string
  motivo: string
  detalle: string
  paso: string
  verificar: string[]
  fuente: number
  caso: number | null
  gemelos: Record<string, string>
  grail: boolean
  alternativa: { pendiente: number; maximo: number; saldo: boolean; holgura: number }
}
type Cambio = { venta: number; costo: number; utilidad: number; dias: number }
type Plan = { entrega: string; utilidad: number; atraso: number }
type Medicion = Plan & { termino: string; contrato: number; costo: number }
type Informe = Plan & {
  id: number
  revision: number
  tareas: (Tarea & { partida: string })[]
  principal: Principal | null
  tendencia: { fecha: string; desde?: string; revision: number } | null
  impacto: (Cambio & { antes: Medicion; despues: Medicion }) | null
}
type Resultado = Cambio & {
  id: number
  revision: number
  partida: string
  fuente: number
  reducir: number
  pendiente: number
  proyeccion: number
  atraso: number
  entrega: string
  nuevas: string[]
  unidad: string
  avance: number
  cantidad: number
  desde: string
  tope: number
}
type Props = {
  obra: Obra
  admin: boolean
  cuenta: number
  recargar: () => void
  investigar: (o: Obra, partida: string) => void
}

const dias = (n: number) => (n === 1 ? '1 día' : numero(n) + ' días')

function Historia({ informe }: { informe: Informe }) {
  const { tendencia: t, impacto: x, revision } = informe
  return (
    <>
      {t?.desde && x && (
        <details className="iv-cambio">
          <summary>
            <span>
              <I name="History" size={16} /> Del {fecha(t.desde)} al {fecha(t.fecha, true)}
            </span>
            <span>
              {pesosConSigno(x.utilidad)} de utilidad ({respectoAlPlazo(x.dias)}){' '}
              <I name="ChevronDown" size={16} />
            </span>
          </summary>
          <table>
            <caption className="sr-only">Evolución confirmada entre los dos últimos cortes</caption>
            <thead>
              <tr>
                <th>Indicador</th>
                <th>{fecha(t.desde)}</th>
                <th>{fecha(t.fecha)}</th>
                <th>Cambio</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ['Venta', 'contrato', x.venta],
                  ['Costo', 'costo', x.costo],
                  ['Utilidad', 'utilidad', x.utilidad],
                ] as const
              ).map(([titulo, k, d]) => (
                <tr key={k}>
                  <th scope="row">{titulo}</th>
                  <td>{pesos(x.antes[k])}</td>
                  <td>{pesos(x.despues[k])}</td>
                  <td>{pesosConSigno(d)}</td>
                </tr>
              ))}
              <tr>
                <th scope="row">Entrega</th>
                <td>{fecha(x.antes.entrega, true)}</td>
                <td>{fecha(x.despues.entrega, true)}</td>
                <td>{respectoAlPlazo(x.dias)}</td>
              </tr>
            </tbody>
          </table>
        </details>
      )}
      {x && x.antes.termino !== x.despues.termino && (
        <p className="iv-nota">
          La meta contractual pasó del {fecha(x.antes.termino, true)} al{' '}
          {fecha(x.despues.termino, true)}. Revisa las fechas de entrega para evaluar la
          recuperación.
        </p>
      )}
      {t && revision !== t.revision && (
        <p className="iv-nota">
          Hay cambios posteriores al corte del {fecha(t.fecha, true)}. El plan vigente proyecta{' '}
          {pesos(informe.utilidad)} de utilidad y entrega el {fecha(informe.entrega, true)}.
        </p>
      )}
    </>
  )
}

function Comparacion({ plan, a, r }: { plan: Informe; a: Principal; r?: Resultado }) {
  const efecto = useRef<HTMLElement>(null)
  useEffect(() => {
    if (r && window.matchMedia('(max-width: 720px)').matches) {
      efecto.current?.closest('dialog')?.scrollTo({ top: 0 })
      efecto.current?.focus({ preventScroll: true })
    }
  }, [r])
  const nombres = useNombres()
  const filas = [
    ['Entrega', fecha(plan.entrega, true), r && fecha(r.entrega, true)],
    ['Plazo', retraso(plan.atraso), r && retraso(r.atraso)],
    ['Costo pendiente', pesos(a.alternativa.pendiente), r && pesos(r.pendiente)],
    ['Utilidad de obra', pesos(plan.utilidad), r && pesos(r.proyeccion)],
  ]
  return (
    <section ref={efecto} tabIndex={-1} className="iv-comparacion" aria-label="Efecto en la obra">
      <div aria-live="polite" aria-atomic="true">
        <div className="iv-impacto">
          <div>
            <span>{r ? 'Cambio de entrega' : 'Entrega vigente'}</span>
            <strong>{r ? respectoAlPlazo(r.dias) : fecha(plan.entrega, true)}</strong>
          </div>
          <div>
            <span>{r ? 'Cambio en utilidad' : 'Utilidad vigente'}</span>
            <strong className={r && r.utilidad < 0 ? 'iv-menos' : ''}>
              {r ? pesosConSigno(r.utilidad) : pesos(plan.utilidad)}
            </strong>
          </div>
        </div>
        {r && (
          <div className="iv-lectura">
            <I name="GitFork" size={18} />
            <p>
              {r.reducir > 0 && r.dias === 0
                ? 'Acortar esta partida no adelanta la entrega.'
                : r.dias < 0 && r.reducir > Math.abs(r.dias)
                  ? 'Recortar ' +
                    dias(r.reducir) +
                    ' en ' +
                    nombres(r.partida) +
                    ' adelantaría la obra solo ' +
                    dias(Math.abs(r.dias)) +
                    '.'
                  : 'Se recalcularon las dependencias de la obra.'}
              {!!r.nuevas.length && (
                <>
                  {' '}
                  <b>
                    {nombres(r.nuevas.join(', '))} {r.nuevas.length === 1 ? 'queda' : 'quedan'} sin holgura.
                  </b>
                </>
              )}
            </p>
          </div>
        )}
      </div>
      <table>
        <caption className="sr-only">Comparación de la intervención y el plan vigente</caption>
        <thead>
          <tr>
            <th scope="col">Indicador</th>
            <th scope="col">Plan vigente</th>
            <th scope="col">Simulación</th>
          </tr>
        </thead>
        <tbody>
          {filas.map(([titulo, vigente, nuevo]) => (
            <tr key={titulo}>
              <th scope="row">{titulo}</th>
              <td>{vigente}</td>
              <td>{nuevo ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="iv-limite">
        Se mantienen la venta, los gastos generales, los costos reales y las demás partidas. El
        cálculo excluye beneficios indirectos por adelantar la entrega.
      </p>
    </section>
  )
}

function Autorizar({
  r,
  caso,
  abrir,
  bloquear,
  desactualizar,
}: {
  r: Resultado
  caso: number | null
  abrir: () => void
  bloquear: (v: boolean) => void
  desactualizar: () => void
}) {
  const [error, avisar] = useState('')
  const [guardando, esperar] = useState(false)
  const [tarea, confirmar] = useState<number>()
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (guardando || tarea) return
    const f = new FormData(e.currentTarget)
    esperar(true)
    bloquear(true)
    avisar('')
    try {
      const { id, revision, fuente, partida, reducir, pendiente } = r
      const respuesta = await gestionar<{ tarea: number }>('decision', {
        id,
        revision,
        fuente,
        caso,
        partida,
        reducir,
        pendiente,
        meta: Number(f.get('meta')),
        fecha: f.get('fecha'),
        responsable: f.get('responsable'),
        aprobar: f.has('aprobar'),
      })
      confirmar(respuesta.tarea)
    } catch (e) {
      if (e instanceof ErrorGestion && [401, 403, 409].includes(e.codigo)) return desactualizar()
      avisar(
        e instanceof ErrorGestion
          ? e.message
          : 'No se pudo verificar la aprobación. Revisa las tareas antes de reintentar.'
      )
      bloquear(false)
    } finally {
      esperar(false)
    }
  }
  if (tarea)
    return (
      <div className="b54-tarea" role="status">
        <b>Tarea #{tarea} creada. Falta el acta.</b>{' '}
        <button className="vbtn dark" onClick={abrir}>
          Revisar tarea
        </button>
      </div>
    )
  return (
    <details className="b54-origen b54-aprobar">
      <summary>
        Autorizar intervención en <Nombre>{r.partida}</Nombre> con tope de {pesos(r.tope)}
      </summary>
      <form onSubmit={enviar}>
        <fieldset className="b54" disabled={guardando}>
          <p>
            Variación de costo {pesosConSigno(r.costo)}. Avance actual de {r.avance} de {r.cantidad}{' '}
            {r.unidad}
          </p>
          <label className="ct-campo">
            Responsable del control
            <input name="responsable" required minLength={2} maxLength={100} />
          </label>
          <div className="b54-par">
            <label className="ct-campo">
              Meta acumulada ({r.unidad})
              <input
                type="number"
                name="meta"
                min={r.avance + 1}
                max={r.cantidad}
                defaultValue={r.cantidad}
                required
              />
            </label>
            <label className="ct-campo">
              Fecha de control
              <input type="date" name="fecha" min={r.desde} required />
            </label>
          </div>
          <label className="ct-check">
            <input type="checkbox" name="aprobar" required />
            Apruebo la alternativa y su costo. Se creará una tarea sin modificar la ficha de obra.
          </label>
          {error && (
            <p className="ct-error" role="alert">
              {error}
            </p>
          )}
          <button className="vbtn primary">
            {guardando ? 'Registrando…' : 'Aprobar y crear tarea'}
          </button>
        </fieldset>
      </form>
    </details>
  )
}

function Simulador({
  plan,
  a,
  desactualizar,
  admin,
  abrir,
  alAutorizar,
}: {
  admin: boolean
  abrir: () => void
  alAutorizar: () => void
  plan: Informe
  a: Principal
  desactualizar: () => void
}) {
  const { pendiente: inicial, maximo, holgura } = a.alternativa
  const [bloqueado, bloquear] = useState(false)
  const [reduccion, reducir] = useState('0')
  const [costo, ajustar] = useState(numero(inicial))
  const [editando, editar] = useState(false)
  const [resultado, mostrar] = useState<Resultado>()
  const [error, fallo] = useState('')
  const [ocupado, esperar] = useState(false)
  const turno = useRef(0)
  const importe = costo.trim().replace(/^\$\s*/, '')
  const entero = /^(?:\d+|\d{1,3}(?:\.\d{3})+)$/.test(importe)
  const pendiente = entero ? Number(importe.replaceAll('.', '')) : NaN
  const n = Number(reduccion)
  const valido =
    reduccion !== '' &&
    Number.isInteger(n) &&
    n >= 0 &&
    n <= maximo &&
    entero &&
    Number.isSafeInteger(pendiente) &&
    pendiente <= 1e12
  function limpiar() {
    turno.current++
    esperar(false)
    fallo('')
    mostrar(undefined)
  }
  useEffect(
    () => () => {
      turno.current++
    },
    []
  )
  async function simular(e: FormEvent) {
    e.preventDefault()
    if (!valido || ocupado || (n === 0 && pendiente === inicial)) return
    limpiar()
    esperar(true)
    const id = turno.current
    const datos = {
      id: plan.id,
      revision: plan.revision,
      partida: a.partida,
      fuente: a.fuente,
      caso: a.caso,
      reducir: n,
      pendiente,
    }
    try {
      const r = await gestionar<Resultado>('simular', datos)
      if (turno.current !== id) return
      if (
        r.id !== plan.id ||
        r.revision !== plan.revision ||
        r.fuente !== a.fuente ||
        r.partida !== a.partida ||
        r.reducir !== n ||
        r.pendiente !== pendiente
      )
        return desactualizar()
      mostrar(r)
    } catch (e) {
      if (turno.current !== id) return
      if (e instanceof ErrorGestion && [401, 403, 409].includes(e.codigo)) return desactualizar()
      fallo(
        e instanceof ErrorGestion ? e.message : 'No se pudo simular el cambio. Vuelve a intentar.'
      )
    } finally {
      if (id === turno.current) esperar(false)
    }
  }
  return (
    <>
      {' '}
      <fieldset disabled={bloqueado} className="iv-dos" style={{ minWidth: 0 }}>
        {resultado && (
          <div className="iv-recap">
            <span>
              Recorte de {dias(resultado.reducir)}
              <b>{pesos(resultado.pendiente)} pendientes</b>
            </span>
            <button
              className="vbtn"
              onClick={() => {
                limpiar()
                requestAnimationFrame(() => document.getElementById('iv-dias')?.focus())
              }}
            >
              <I name="PencilLine" size={15} />
              Editar supuestos
            </button>
          </div>
        )}
        <form onSubmit={simular}>
          <h3>Supuestos de <Nombre>{a.partida}</Nombre></h3>
          <small>{dias(holgura)} de holgura</small>
          <label htmlFor="iv-dias">Días a recortar</label>
          <div className="iv-reducir">
            <button
              type="button"
              aria-label="Restar un día"
              disabled={n <= 0}
              onClick={() => {
                limpiar()
                reducir(String(n - 1))
              }}
            >
              <I name="Minus" />
            </button>
            <input
              id="iv-dias"
              type="number"
              inputMode="numeric"
              min={0}
              max={maximo}
              required
              readOnly={!maximo}
              value={reduccion}
              onChange={(e) => {
                limpiar()
                reducir(e.target.value)
              }}
              aria-describedby="iv-limite"
            />
            <button
              type="button"
              aria-label="Sumar un día"
              disabled={n >= maximo}
              onClick={() => {
                limpiar()
                reducir(String(n + 1))
              }}
            >
              <I name="Plus" />
            </button>
          </div>
          <small id="iv-limite">
            {maximo
              ? 'Hasta ' + dias(maximo)
              : 'Solo puedes modificar el costo.'}
          </small>
          <label htmlFor="iv-clp">Nuevo costo pendiente total</label>
          <div className="iv-monto">
            <span>$</span>
            <input
              id="iv-clp"
              type="text"
              inputMode="numeric"
              required
              value={costo}
              onFocus={() => editar(true)}
              onBlur={() => {
                editar(false)
                if (Number.isSafeInteger(pendiente)) ajustar(numero(pendiente))
              }}
              onChange={(e) => {
                limpiar()
                ajustar(e.target.value)
              }}
              aria-describedby="iv-base"
            />
            <span>CLP</span>
          </div>
          <small id="iv-base">
            {editando && valido ? pesos(pendiente) : 'Saldo total'} con refuerzo incluido
          </small>
          <button
            className="vbtn primary"
            disabled={ocupado || !valido || (!n && pendiente === inicial)}
          >
            {ocupado ? 'Calculando…' : 'Simular impacto'}{' '}
            <I name={ocupado ? 'LoaderCircle' : 'ArrowRight'} size={17} />
          </button>
          {error && <p role="alert">{error}</p>}
          {!valido && (
            <p role="alert">
              Usa días enteros de 0 a {maximo} y un saldo de $0 a $1.000.000.000.000.
            </p>
          )}
        </form>
        <Comparacion plan={plan} a={a} r={resultado} />
      </fieldset>
      {resultado && admin && (
        <Autorizar
          r={resultado}
          caso={a.caso}
          abrir={abrir}
          bloquear={(b) => {
            bloquear(b)
            if (b) alAutorizar()
          }}
          desactualizar={desactualizar}
        />
      )}
    </>
  )
}

export function Intervencion({ obra, cuenta, recargar, investigar, admin }: Props) {
  const [plan, guardar] = useState<Informe>()
  const [estado, cambiar] = useState<'cargando' | 'listo' | 'error' | 'obsoleto'>('cargando')
  const [abierto, abrir] = useState(false)
  const [revisar, marcar] = useState(false)
  const { id, revision } = obra
  // Omitir pregunta evita crear un turno en el historial del Controller.
  useEffect(() => {
    let vigente = true
    gestionar<{ obras: Informe[]; cuenta: number }>('ejecutivo', { sintetico: obra.sintetico })
      .then((datos) => {
        if (!vigente) return
        const elegido = datos.obras.find((o) => o.id === id)
        if (datos.cuenta !== cuenta || elegido?.revision !== revision) return cambiar('obsoleto')
        guardar(elegido)
        cambiar('listo')
      })
      .catch(() => {
        if (vigente) cambiar('error')
      })
    return () => {
      vigente = false
    }
  }, [id, revision, cuenta, obra.sintetico])
  if (estado === 'cargando')
    return (
      <p className="iv-estado" role="status">
        Consultando el plan vigente…
      </p>
    )
  if (estado !== 'listo' || !plan)
    return (
      <div className="iv-estado" role="alert">
        {estado === 'obsoleto'
          ? 'La obra o sus antecedentes cambiaron. Actualiza el plan antes de simular.'
          : 'No se pudo comprobar el plan vigente.'}
        <button className="vbtn" onClick={recargar}>
          Actualizar plan
        </button>
      </div>
    )
  const a = plan.principal
  if (
    !a &&
    !plan.tareas.length &&
    !plan.impacto &&
    (!plan.tendencia || plan.tendencia.revision === revision)
  )
    return null
  return (
    <section className="iv" data-revision={plan.revision} aria-label="Intervención del Controller">
      {plan.tareas.map((t) => (
        <div className="b54-fila" key={t.decision.id}>
          <div>
            <b>
              Tarea #{t.decision.id} en <Nombre>{t.partida}</Nombre>.{' '}
              {t.cierre
                ? t.cierre.datos.estado
                : t.actas.length
                  ? 'Validación pendiente'
                  : 'Acta pendiente'}
            </b>
            <p>
              {t.decision.responsable}, meta de {t.decision.datos.meta} {t.decision.datos.unidad} al{' '}
              {fecha(t.decision.datos.fecha, true)}. Tope de {pesos(t.decision.datos.tope)}.
            </p>
          </div>
          <button className="vbtn" onClick={() => investigar(obra, t.partida)}>
            Revisar tarea
          </button>
        </div>
      ))}
      {a && (
        <div className="iv-entrada">
          <Plano />
          <div>
            <span>{a.motivo}</span>
            <h2>{a.actividad} ({a.partida})</h2>
            <p><Nombre>{textoLocal(a.paso)}</Nombre></p>
          </div>
          <button className="vbtn" onClick={() => abrir(true)}>
            {a.alternativa.saldo ? 'Comparar alternativas' : 'Revisar partida'}{' '}
            <I name="ArrowRight" size={17} />
          </button>
        </div>
      )}
      <Historia informe={plan} />
      {abierto && a && (
        <Modal
          title={a.actividad + ' (' + a.partida + ')'}
          sub={admin ? 'Simulación y aprobación' : 'Simulación de solo lectura'}
          close={() => {
            abrir(false)
            if (revisar) recargar()
          }}
          kind="iv-modal"
        >
          <p className="iv-paso">
            <Nombre>{textoLocal(a.detalle)}</Nombre> <b><Nombre>{textoLocal(a.paso)}</Nombre></b>
          </p>
          {a.alternativa.saldo ? (
            plan.tareas.some((t) => t.partida === a.partida && !t.cierre) ? (
              <p>Hay una tarea abierta. Revisa su acta antes de aprobar otra intervención.</p>
            ) : (
              <Simulador
                alAutorizar={() => marcar(true)}
                admin={admin}
                abrir={() => investigar(obra, a.partida)}
                plan={plan}
                a={a}
                desactualizar={() => cambiar('obsoleto')}
              />
            )
          ) : (
            <p>Partida terminada. Verifica el costo real y el acta de recepción.</p>
          )}
          <details className="iv-respaldo">
            <summary>
              Evidencia de la entrada #{a.fuente}
              {a.caso ? ' (caso #' + a.caso + ')' : ''} <I name="ChevronDown" size={16} />
            </summary>
            <p>
              Verificación de la entrada principal en la memoria de obra{' '}
              {a.grail ? 'completada' : 'pendiente'} (revisión {plan.revision}).
            </p>
            {a.verificar.map((t) => (
              <p key={t}><Nombre>{textoLocal(t)}</Nombre></p>
            ))}
            {Object.entries(a.gemelos).map(([rol, dato]) => (
              <p key={rol}>
                <b>{rol}</b> <Nombre>{textoLocal(dato)}</Nombre>
              </p>
            ))}
          </details>
          <footer>
            <p>La simulación no modifica el programa ni autoriza gastos.</p>
            <button className="vbtn" onClick={() => investigar(obra, a.partida)}>
              Investigar <Nombre>{a.partida}</Nombre> <I name="ArrowUpRight" size={16} />
            </button>
          </footer>
        </Modal>
      )}
    </section>
  )
}
