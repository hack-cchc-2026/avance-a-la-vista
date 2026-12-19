import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ErrorGestion, type Obra } from './carteraDatos'
import { archivo, consultar, type Acta, type Registro, type Vista } from './AgentesObraDatos'
import { fecha, textoLocal } from './formato'
import { I } from './ui'
import './AgentesObra.css'

const vistas = ['Consultar', 'Gemelos', 'Actas', 'Promesas', 'Memoria'] as const
type Panel = (typeof vistas)[number]
type Props = {
  obra: Obra
  desactualizada: boolean
  revisar: () => Promise<void>
  recargarObra: () => void
  lector: boolean
  volver: () => void
  ficha: () => void
  sucio: boolean
  editar: (valor: boolean) => void
}

function Cita({ acta, referencia }: { acta: Acta; referencia: string }) {
  const fuente = acta.fragmentos[referencia]
  return (
    <blockquote>
      <small>
        #{acta.id} · {acta.nombre} · {referencia} · {fuente?.origen}
      </small>
      <p>{fuente?.texto || 'Cita no disponible'}</p>
    </blockquote>
  )
}

function Documento({ acta, registros }: { acta: Acta; registros: Registro[] }) {
  const { corte, diferencias, hechos } = acta.datos
  return (
    <>
      <b>
        {acta.nombre} · {fecha(corte, true)}
      </b>
      {diferencias.length > 0 && (
        <div className="ao-contraste">
          <strong>
            {diferencias.length === 1
              ? 'Diferencia entre dos fuentes'
              : diferencias.length + ' diferencias entre fuentes'}
          </strong>
          {diferencias.map((d, i) => {
            const anterior = registros.find((r) => r.id === d.anterior)
            return (
              <div className="ao-par" key={i}>
                {anterior?.tipo === 'acta' ? (
                  <Cita acta={anterior} referencia={d.ref_anterior} />
                ) : (
                  <p>Fuente anterior no disponible.</p>
                )}
                <Cita acta={acta} referencia={d.ref} />
              </div>
            )
          })}
          <p>Jefatura debe verificar las fuentes antes de decidir.</p>
        </div>
      )}
      {!hechos.length && <p>Sin datos explícitos comparables para esta partida.</p>}
      <details>
        <summary>
          Ver citas originales
          <I name="ChevronDown" size={16} />
        </summary>
        {Object.keys(acta.fragmentos).map((ref) => (
          <Cita acta={acta} referencia={ref} key={ref} />
        ))}
      </details>
    </>
  )
}

function Historial({ v, panel }: { v: Vista; panel: Panel }) {
  const registros = v.registros.filter(
    (r) =>
      panel === 'Memoria' ||
      (panel === 'Actas' ? r.tipo === 'acta' : r.tipo === 'promesa' || r.tipo === 'resultado'),
  )
  if (!registros.length)
    return (
      <p className="ao-nota">
        {panel === 'Actas' ? 'Sin actas' : 'Sin promesas'} para {v.partida}.
      </p>
    )
  return (
    <>
      {registros.map((r) => (
        <article key={r.id}>
          <small>
            #{r.id} · Revisión {r.revision} · {r.autor} ·{' '}
            {r.verificada ? 'GRAIL verificada' : 'Local · verificación pendiente'}
          </small>
          {r.tipo === 'acta' && <Documento acta={r} registros={v.registros} />}
          {r.tipo === 'investigacion' && (
            <>
              <b>
                Investigación #{r.datos.caso} · {r.datos.estado}
              </b>
              {r.evidencia && <p>{r.evidencia}</p>}
            </>
          )}
          {r.tipo === 'programa' && (
            <b>
              Programa · {r.datos.partidas} partidas ·{' '}
              {r.datos.entrega ? 'Entrega ' + fecha(r.datos.entrega, true) : 'Sin entrega'}
            </b>
          )}
          {r.tipo === 'promesa' && (
            <>
              <b>
                {r.responsable} · Meta {fecha(r.datos.meta, true)}
              </b>
              <p>{r.evidencia}</p>
            </>
          )}
          {r.tipo === 'resultado' && (
            <>
              <b>
                Promesa #{r.datos.promesa} · {r.datos.estado} · {fecha(r.datos.fecha, true)}
              </b>
              <p>{r.evidencia}</p>
            </>
          )}
        </article>
      ))}
    </>
  )
}

function Dialogo({ v }: { v: Vista }) {
  return (
    <>
      {[...v.chat].reverse().map((t, i) => (
        <article key={v.chat.length - i}>
          <small>
            {t.proveedor === 'reglas' ? 'Reglas locales' : t.proveedor} · Revisión {t.revision} ·
            Memoria #{t.cursor}
            {(v.cursor !== t.cursor || v.revision !== t.revision) && ' · Antecedentes anteriores'}
          </small>
          <h3>{t.pregunta}</h3>
          <p>{textoLocal(t.conclusion)}</p>
          <p>
            <b>Siguiente paso</b> · {t.siguiente}
          </p>
          <details>
            <summary>
              Fuentes y ejecución
              <I name="ChevronDown" size={16} />
            </summary>
            {t.pasos.map((x) => (
              <p key={x.rol}>
                <b>{v.roles[x.rol]}</b> · {textoLocal(x.dato)}
              </p>
            ))}
            {t.llamadas.map((x, k) => (
              <p key={k}>
                {x.modelo} · {x.tokens} tokens
              </p>
            ))}
          </details>
        </article>
      ))}
    </>
  )
}

function Pregunta({ v, enviando }: { v: Vista; enviando: boolean }) {
  const [modelo, elegir] = useState('reglas')
  const [permiso, autorizar] = useState(false)
  useEffect(() => {
    if (enviando) autorizar(false)
  }, [enviando])
  return (
    <>
      <label className="ct-campo">
        Pregunta al Controller
        <input
          name="pregunta"
          required
          minLength={2}
          maxLength={500}
          placeholder="¿Qué pone en riesgo el plazo?"
          onChange={() => autorizar(false)}
        />
      </label>
      <div className="ao-linea">
        {v.proveedores.length ? (
          <label className="ct-campo">
            Fuente de la consulta
            <select
              name="proveedor"
              value={modelo}
              onChange={(e) => {
                autorizar(false)
                elegir(e.target.value)
              }}
            >
              <option value="reglas">Reglas locales</option>
              {v.proveedores.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.modelo}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <small>Reglas locales · Sin envío a proveedores</small>
        )}
        <button className="vbtn primary" disabled={modelo !== 'reglas' && !permiso}>
          Consultar {v.partida}
        </button>
      </div>
      {modelo !== 'reglas' && (
        <label className="ct-check">
          <input
            name="consentimiento"
            type="checkbox"
            checked={permiso}
            required
            onChange={(e) => autorizar(e.target.checked)}
          />
          Autorizo enviar al proveedor elegido esta pregunta, los indicadores, las evidencias de los
          gemelos, las alertas y los resúmenes de memoria pertinentes. Hasta dos llamadas con costo.
          Solo datos simulados.
        </label>
      )}
    </>
  )
}

function Promesas({ v, partida }: { v: Vista; partida: Obra['partidas'][number] }) {
  const a = v.abierta
  return (
    <>
      <h3>
        {a
          ? 'Verificar promesa #' + a.id + ' · ' + a.responsable + ' · ' + fecha(a.datos.meta, true)
          : 'Nueva promesa de término'}
      </h3>
      <div className="ao-par">
        {a ? (
          <label className="ct-campo">
            Resultado
            <select name="estado" defaultValue="" required>
              <option value="" disabled>
                Elige el resultado
              </option>
              <option value="cumplida" disabled={partida.avance !== partida.cantidad}>
                Cumplida
              </option>
              <option value="incumplida">Incumplida</option>
            </select>
          </label>
        ) : (
          <label className="ct-campo">
            Responsable
            <input name="responsable" required minLength={2} maxLength={100} />
          </label>
        )}
        <label className="ct-campo">
          {a ? 'Fecha de verificación' : 'Fecha meta'}
          <input
            name={a ? 'fecha' : 'meta'}
            type="date"
            required
            min={a?.datos.inicio || partida.inicio}
          />
        </label>
      </div>
      {a && <small>Para cumplir se exige avance completo y aceptación dentro del plazo.</small>}
      <label className="ct-campo">
        Referencia de evidencia
        <input name="evidencia" required minLength={3} maxLength={300} />
      </label>
      <button className="vbtn primary">{a ? 'Guardar verificación' : 'Registrar promesa'}</button>
    </>
  )
}

export function AgentesObra({
  obra,
  desactualizada,
  revisar,
  recargarObra,
  lector,
  volver,
  ficha,
  sucio,
  editar,
}: Props) {
  const { id, revision } = obra
  const [codigo, seleccionar] = useState(obra.partidas[0]?.codigo)
  const [panel, cambiar] = useState<Panel>('Consultar')
  const [v, mostrar] = useState<Vista>()
  const [error, alertar] = useState('')
  const [aviso, notificar] = useState('')
  const [cargando, esperar] = useState(true)
  const [conflicto, bloquear] = useState(false)
  const [guardados, contar] = useState(0)
  const enviando = useRef<AbortController | null>(null)
  const [secuencia, actualizar] = useState(0)
  const partida = obra.partidas.find((p) => p.codigo === codigo)
  useEffect(() => {
    if (!codigo) return
    const control = new AbortController()
    consultar({ id, revision }, codigo, 'ver', {}, control.signal)
      .then((datos) => {
        if (!control.signal.aborted) mostrar(datos)
      })
      .catch((e) => {
        if (control.signal.aborted) return
        alertar(e.message)
        if (e instanceof ErrorGestion && e.codigo === 409) void revisar()
      })
      .finally(() => {
        if (!control.signal.aborted) esperar(false)
      })
    return () => {
      control.abort()
      enviando.current?.abort()
      enviando.current = null
    }
  }, [id, revision, codigo, secuencia, revisar])
  function navegar(destino: Panel, otra = codigo, recargar = false) {
    if (sucio && !window.confirm('¿Descartar el borrador sin guardar?')) return
    editar(false)
    cambiar(destino)
    notificar('')
    alertar('')
    if (otra !== codigo || recargar) {
      mostrar(undefined)
      esperar(true)
      bloquear(false)
      seleccionar(otra)
      actualizar((n) => n + 1)
    }
  }
  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!v || lector || cargando || conflicto || desactualizada || enviando.current) return
    const datos = new FormData(e.currentTarget)
    const accion =
      panel === 'Consultar'
        ? 'chat'
        : panel === 'Actas'
          ? 'acta'
          : v.abierta
            ? 'resultado'
            : 'promesa'
    const proveedor = String(datos.get('proveedor') || 'reglas')
    const consentimiento = proveedor !== 'reglas' && datos.has('consentimiento')
    if (proveedor !== 'reglas' && !consentimiento) return
    const peticion = new AbortController()
    enviando.current = peticion
    esperar(true)
    alertar('')
    notificar('')
    try {
      const cuerpo =
        accion === 'chat'
          ? { pregunta: datos.get('pregunta'), proveedor, consentimiento }
          : accion === 'acta'
            ? { corte: datos.get('corte'), archivo: await archivo(datos.get('archivo') as File) }
            : { ...Object.fromEntries(datos), promesa: v.abierta?.id }
      const respuesta = await consultar(
        obra,
        codigo,
        accion,
        { ...cuerpo, cursor: v.cursor },
        peticion.signal,
      )
      if (peticion.signal.aborted) return
      mostrar(respuesta)
      editar(false)
      contar((n) => n + 1)
      notificar(
        accion === 'acta'
          ? 'Acta archivada. El programa sigue igual.'
          : accion === 'chat'
            ? 'Consulta completada.'
            : 'Registro guardado.',
      )
    } catch (e) {
      if (peticion.signal.aborted) return
      if (e instanceof ErrorGestion && e.codigo === 409) {
        bloquear(true)
        void revisar()
      } else if (e instanceof TypeError) bloquear(true)
      alertar(
        e instanceof Error && !(e instanceof TypeError)
          ? e.message
          : 'Sin conexión. Actualiza antes de repetir la operación.',
      )
    } finally {
      if (!peticion.signal.aborted) {
        enviando.current = null
        esperar(false)
      }
    }
  }
  if (!partida)
    return (
      <button className="vbtn" onClick={volver}>
        Volver a Mis obras
      </button>
    )
  const principal = v?.alertas[0]
  return (
    <section className="ao" aria-busy={cargando}>
      <div className="ao-linea">
        <button className="linkbtn" onClick={volver}>
          ← Mis obras
        </button>
        <button className="linkbtn" onClick={ficha}>
          Abrir ficha de obra
        </button>
      </div>
      <div className="ao-linea">
        <div>
          <small>
            Controller · Revisión {obra.revision}
            {lector ? ' · Solo lectura' : ''}
          </small>
          <h1>{obra.nombre}</h1>
        </div>
        <label className="ct-campo">
          Partida
          <select
            disabled={cargando || desactualizada}
            value={codigo}
            onChange={(e) => navegar('Consultar', e.target.value)}
          >
            {obra.partidas.map((p) => (
              <option key={p.codigo} value={p.codigo}>
                {p.codigo} · {p.actividad}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="ao-hoja">
        {desactualizada ? (
          <p role="alert" className="ct-error">
            Otra sesión guardó una revisión nueva.{' '}
            {sucio && 'Copia tu borrador antes de recargar. '}
            <button className="linkbtn" disabled={cargando} onClick={recargarObra}>
              Recargar obra
            </button>
          </p>
        ) : (
          error && (
            <p role="alert" className="ct-error">
              {error}
            </p>
          )
        )}
        {aviso && <small role="status">{aviso}</small>}
        {cargando && <p role="status">{v ? 'Procesando…' : 'Consultando la partida…'}</p>}
        {v && (
          <fieldset disabled={cargando || conflicto || desactualizada}>
            <div className="ao-tabs" role="group" aria-label="Secciones del Controller">
              {vistas.map((t) => (
                <button
                  key={t}
                  aria-pressed={panel === t}
                  onClick={() => {
                    if (panel !== t) navegar(t)
                  }}
                >
                  {t}
                </button>
              ))}
            </div>
            {panel === 'Consultar' && (
              <>
                {principal ? (
                  <aside>
                    <small>Revisar con {v.roles[principal.rol]}</small>
                    <h3>{textoLocal(principal.detalle)}</h3>
                    <p>{principal.paso}</p>
                    {v.alertas.length > 1 && (
                      <details>
                        <summary>
                          Otras alertas ({v.alertas.length - 1})<I name="ChevronDown" size={16} />
                        </summary>
                        {v.alertas.slice(1).map((a, i) => (
                          <p key={i}>
                            <b>{v.roles[a.rol]}</b> · {textoLocal(a.detalle)} {a.paso}
                          </p>
                        ))}
                      </details>
                    )}
                  </aside>
                ) : (
                  <p className="ao-nota">Sin alertas para {codigo} en esta revisión.</p>
                )}
              </>
            )}
            {panel === 'Gemelos' &&
              Object.entries(v.gemelos)
                .filter(([rol]) => rol !== 'memoria')
                .map(([rol, dato]) => (
                  <article key={rol}>
                    <h3>{v.roles[rol]}</h3>
                    <p>{textoLocal(dato)}</p>
                  </article>
                ))}
            {panel === 'Promesas' && (
              <article>
                <b>
                  Plazo · {v.indice.cumplidas} de {v.indice.verificadas} promesas verificadas
                  cumplidas en esta obra
                </b>
                {v.indice.emision?.indice != null && (
                  <p>
                    Estimación experimental al emitir la promesa ·{' '}
                    {v.indice.emision.indice.toLocaleString('es-CL')}/100
                  </p>
                )}
                <small>{v.indice.emision?.aviso ?? v.indice.aviso}</small>
              </article>
            )}
            {!lector && ['Consultar', 'Actas', 'Promesas'].includes(panel) && (
              <form key={panel + guardados} onSubmit={enviar} onChange={() => editar(true)}>
                {panel === 'Consultar' && <Pregunta v={v} enviando={cargando} />}
                {panel === 'Actas' && (
                  <>
                    <div className="ao-par">
                      <label className="ct-campo">
                        Fecha del acta
                        <input name="corte" type="date" required />
                      </label>
                      <label className="ct-campo">
                        Documento · TXT, DOCX o PDF
                        <input name="archivo" type="file" required accept=".txt,.docx,.pdf" />
                      </label>
                    </div>
                    <small>
                      Hasta 2 MB. Todos los usuarios de la obra verán el acta. Se comparan datos
                      explícitos de la misma fecha, como «{codigo}. Terreno confirma 8 personas.»
                    </small>
                    <button className="vbtn primary">Archivar y contrastar</button>
                  </>
                )}
                {panel === 'Promesas' &&
                  (v.abierta || partida.avance < partida.cantidad ? (
                    <Promesas v={v} partida={partida} />
                  ) : (
                    <p>Partida terminada.</p>
                  ))}
              </form>
            )}
            {panel === 'Consultar' ? (
              <Dialogo v={v} />
            ) : (
              panel !== 'Gemelos' && <Historial v={v} panel={panel} />
            )}
          </fieldset>
        )}
        <div className="ao-linea">
          <small>
            {v &&
              'Memoria #' +
                v.cursor +
                ' · ' +
                (v.pendientes ? 'GRAIL pendiente (' + v.pendientes + ')' : 'GRAIL verificada')}
          </small>
          <button
            className="linkbtn"
            disabled={cargando || desactualizada}
            onClick={() => navegar(panel, codigo, true)}
          >
            Actualizar
          </button>
        </div>
      </div>
    </section>
  )
}
