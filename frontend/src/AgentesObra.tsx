import { Nombre, Nombres, SelectorPartida, useNombres } from './Nombres'
import { TextoRespuesta } from './TextoRespuesta'
import { avisoVerificacion, DetalleTurno, lectura, ObjetivosTurno, paraLectura } from './DetalleTurno'
import { FuenteTerreno, ParteSemanal } from './FuenteTerreno'
import { Evidencia } from './Evidencia'
import { Mediciones, Metas } from './MedicionesObra'
import { Hallazgos } from './Grail'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ErrorGestion, type Obra } from './carteraDatos'
import { archivo, consultar, type Acta, type Vista } from './AgentesObraDatos'
import { fecha, numero, pesos, textoLocal } from './formato'
import { motivosParciales } from './chat'
import { nombreAgente } from './secciones'
import { consultarEnVivo } from './chatPropio'
import { I } from './ui'
import './AgentesObra.css'
import { Diferencias, ControlTareas, ValidacionPlazo } from './Seguimiento54'
import { CorreccionesObra, FormatoRespuesta } from './CorreccionesObra'
import { ConciliacionPago } from './ConciliacionPago'
import { ConciliacionInventario } from './ConciliacionInventario'

const vistas = ['Consultar', 'Gemelos', 'Actas', 'Promesas', 'Memoria', 'Correcciones'] as const
type Panel = (typeof vistas)[number]
export type PanelObra = Panel
type Props = {
  inicial?: string
  panelInicial?: Panel
  alCambiarPanel?: (panel: Panel) => void
  alCambiarPartida?: (codigo: string) => void
  origen: 'Resumen ejecutivo' | 'Evolución' | 'Mis obras'
  obra: Obra
  desactualizada: boolean
  revisar: () => Promise<void>
  recargarObra: (codigo: string) => void
  lector: boolean
  volver: () => void
  ficha: () => void
  sucio: boolean
  editar: (valor: boolean) => void
}

const nombresFuente: Record<string, string> = {
  ranking_partidas: 'Partidas ordenadas',
  consultar_parte_personal: 'Parte semanal de personal',
  consultar_avance_corte: 'Avance al corte',
  comparar_despachos: 'Despachos',
  conciliar_cambios: 'Cambios de contrato',
  conciliar_retrabajo: 'Calidad y reparación',
  conciliar_estado_pago: 'Estado de pago',
  conciliar_inventario: 'Inventario',
}

function Fuente({ rol, dato }: { rol: string; dato: string }) {
  if (rol === 'ranking_partidas') {
    try {
      const datos = JSON.parse(dato)?.RANK
      if (Array.isArray(datos?.partidas)) return <Evidencia datos={datos} />
    } catch {
      // Las consultas guardadas pueden contener únicamente el texto de la fuente.
    }
  }
  if (rol === 'consultar_terreno') return <FuenteTerreno dato={dato} />
  if (rol === 'consultar_parte_personal') return <ParteSemanal dato={dato} />
  if (rol === 'consultar_administracion') {
    try {
      const datos = JSON.parse(dato)?.T06
      if (datos?.moneda === 'CLP' && typeof datos.partida === 'string') {
        return (
          <>
            <Evidencia datos={datos} />
            <details>
              <summary>Registro original de Administración<I name="ChevronDown" size={16} /></summary>
              <p>{dato}</p>
            </details>
          </>
        )
      }
    } catch {
      // Las consultas anteriores también admiten una fuente de texto.
    }
  }
  if (rol === 'buscar_grail' || rol === 'reconstruir_actas') {
    try {
      const datos = JSON.parse(dato).GRAIL
      if (Array.isArray(datos?.evidencias)) return <Hallazgos datos={datos} />
    } catch {
      // Los turnos anteriores pueden incluir solo el texto de la consulta.
    }
  }
  return <> · {textoLocal(dato)}</>
}

function Cita({ acta, referencia }: { acta: Acta; referencia: string }) {
  const fuente = acta.fragmentos[referencia]
  return (
    <blockquote>
      <small>
        #{acta.id}, {acta.nombre}, {referencia}, {fuente?.origen}
      </small>
      <p>{fuente?.texto || 'Cita no disponible'}</p>
    </blockquote>
  )
}

const estadosLectura = {
  constatado: 'Dato explícito',
  declarado: 'Declaración',
  propuesta: 'Propuesta pendiente de validación',
  incierto: 'Requiere verificación',
  historico: 'Antecedente histórico',
}
const firmas = {
  firmada: 'El documento indica firma',
  sin_firma: 'Falta firma',
  no_indicada: 'Firma sin constancia',
}

function Lectura({ acta }: { acta: Acta }) {
  if (!acta.lectura?.length) return null
  return (
    <details>
      <summary>
        Lectura documental ({acta.lectura.length})
        <I name="ChevronDown" size={16} />
      </summary>
      {acta.lectura.map((r, i) => (
        <div key={i}>
          <small>{[r.folio, r.ref, r.partida, r.sector].filter(Boolean).join(', ')}</small>
          {r.valor !== undefined && (
            <b>{r.concepto} ({r.unidad === 'fecha' ? fecha(String(r.valor), true)
              : r.valor.toLocaleString('es-CL') + ' ' + r.unidad})</b>
          )}
          <small>
            {estadosLectura[r.estado]}. {firmas[r.firma]}
            {r.sector && '. Solo este sector'}
            {r.vigencia === 'sustituida' && '. Versión sustituida'}
            {r.vigencia === 'anulada' && '. Acta anulada'}
          </small>
        </div>
      ))}
    </details>
  )
}

function Documento({ acta }: { acta: Acta }) {
  const { corte, diferencias, hechos } = acta.datos
  return (
    <>
      <b>
        {acta.nombre}, {fecha(corte, true)}
      </b>
      {diferencias.length > 0 && (
        <small>
          {diferencias.length === 1
            ? 'Se detectó una diferencia al archivar.'
            : diferencias.length + ' diferencias al archivar.'}{' '}
          Consulta el estado en Actas.
        </small>
      )}
      {!hechos.length && !acta.lectura?.some((r) => r.concepto && !r.sector && r.vigencia === 'vigente') && (
        <p>Sin hechos comparables para esta partida.</p>
      )}
      <Lectura acta={acta} />
      {acta.consultables ? (
        <small>
          {acta.consultables === 1 ? '1 fragmento apto' : acta.consultables + ' fragmentos aptos'} para
          buscar con tu permiso{acta.verificada ? '.' : ' cuando GRAIL verifique el registro.'}
        </small>
      ) : (
        <small>Sin fragmentos aptos para compartir en una consulta.</small>
      )}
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
      (panel === 'Actas'
        ? r.tipo === 'acta' || r.tipo === 'anulacion'
        : r.tipo === 'promesa' ||
          r.tipo === 'resultado' ||
          r.tipo === 'costo_final' ||
          r.tipo === 'suministro' || r.tipo === 'productividad')
  )
  if (!registros.length)
    return (
      <p className="ao-nota">
        {panel === 'Actas' ? 'Sin actas' : 'Sin promesas'} para <Nombre>{v.partida}</Nombre>.
      </p>
    )
  return (
    <>
      {registros.map((r) => (
        <article key={r.id}>
          <small>
            #{r.id}, revisión {r.revision}, {r.autor},{' '}
            {r.verificada ? 'Memoria verificada' : 'Verificación pendiente'}
          </small>
          {r.tipo === 'acta' && v.reemplazos[r.id] && (
            <b>
              {v.registros.some((x) => x.id === v.reemplazos[r.id] && x.tipo === 'anulacion')
                ? 'Acta anulada por'
                : 'Versión anterior sustituida por'} #{v.reemplazos[r.id]}
            </b>
          )}
          {r.tipo === 'anulacion' && (
            <b>Acta #{r.datos.sustituye} anulada el {r.datos.corte}</b>
          )}
          {r.tipo === 'acta' && r.datos.sustituye && (
            <small>Sustituye al documento #{r.datos.sustituye}</small>
          )}
          {(r.tipo === 'decision' ||
            r.tipo === 'control' ||
            r.tipo === 'solicitud' ||
            r.tipo === 'resolucion') && (
            <b>
              {
                {
                  decision: 'Decisión',
                  control: 'Control de tarea',
                  solicitud: 'Solicitud de evidencia',
                  resolucion: 'Resolución humana',
                }[r.tipo]
              }{' '}
              {r.datos.estado} {r.motivo}
            </b>
          )}
          {r.tipo === 'acta' && <Documento acta={r} />}
          {r.tipo === 'investigacion' && (
            <>
              <b>
                Investigación #{r.datos.caso}, {r.datos.estado}
              </b>
              {r.evidencia && <p>{r.evidencia}</p>}
            </>
          )}
          {r.tipo === 'programa' && (
            <b>
              Programa con {r.datos.partidas} partidas,{' '}
              {r.datos.entrega ? 'Entrega ' + fecha(r.datos.entrega, true) : 'Sin entrega'}
            </b>
          )}
          {r.tipo === 'promesa' && (
            <>
              <b>
                {r.responsable}. Meta {fecha(r.datos.meta, true)}
              </b>
              <p>{r.evidencia}</p>
              {r.datos.costo && (
                <p>
                  Presupuesto {pesos(r.datos.costo.presupuesto)}. Proyección{' '}
                  {pesos(r.datos.costo.previsto)}. Cumplimiento estimado al emitir{' '}
                  {r.datos.costo.indice == null ? 'sin estimación' : r.datos.costo.indice + ' %'}
                </p>
              )}
              {r.humano_plazo != null && (
                <small>Pronóstico humano al emitir, {r.humano_plazo} %</small>
              )}
            </>
          )}
          {r.tipo === 'suministro' && <p>Promesa #{r.datos.promesa}, {r.datos.estado}, {r.datos.fecha}, {r.evidencia}</p>}
          {r.tipo === 'productividad' && (
            <>
              <b>
                Productividad de la promesa #{r.datos.promesa}, {r.datos.estado}
              </b>
              <p>
                {r.datos.real.toLocaleString('es-CL', { maximumFractionDigits: 4 })}{' '}
                {r.datos.unidad}/HH. Meta {r.datos.meta}, {fecha(r.datos.corte, true)}
              </p>
            </>
          )}
          {r.tipo === 'costo_final' && (
            <>
              <b>
                Costo final de la promesa #{r.datos.promesa}, {r.datos.estado}
              </b>
              <p>
                {pesos(r.datos.real)}. Diferencia {pesos(r.datos.desvio)},{' '}
                {fecha(r.datos.corte, true)}
              </p>
              <small>{r.evidencia}</small>
            </>
          )}
          {r.tipo === 'resultado' && (
            <>
              <b>
                Promesa #{r.datos.promesa}, {r.datos.estado}, {fecha(r.datos.fecha, true)}
              </b>
              <p>{r.evidencia}</p>
            </>
          )}
        </article>
      ))}
    </>
  )
}

type TurnoObra = Vista['chat'][number]

function estadoConsulta(turno?: TurnoObra) {
  if (!turno) return { advertencia: 'Sin respuesta disponible.' }
  const aviso = avisoVerificacion(turno)
  if (aviso) return { advertencia: aviso }
  if (turno.aclaracion) return { advertencia: 'Se necesita una aclaración.' }
  if (turno.parcial) return { advertencia: 'Respuesta parcial. Revisa los detalles.' }
  return 'Consulta completada.'
}

function ActasCitadas({ v, turno }: { v: Vista; turno: TurnoObra }) {
  if (!turno.citas_actas?.length) return null
  return (
    <section className="ao-citas" aria-label="Actas citadas">
      <strong>Actas citadas</strong>
      {turno.citas_actas.map(c => {
        // Una herramienta puede citar el mismo número de fragmento en dos actas distintas.
        const acta = v.registros.find((r): r is Acta => r.tipo === 'acta' && r.id === c.acta)
        const clave = [c.cita, c.acta, c.ref].join('-')
        const titulo = c.folio ? 'Folio ' + c.folio : 'Acta #' + c.acta
        if (!acta?.fragmentos[c.ref]?.texto) {
          return <p key={clave}>{titulo}, {c.ref}. Párrafo no disponible.</p>
        }
        return (
          <details key={clave}>
            <summary>
              <span>{titulo} <small>Párrafo {c.ref}, {fecha(acta.datos.corte, true)}</small>
                {v.reemplazos[c.acta] && <span className="ao-vencida">Acta fuera de vigencia</span>}
              </span>
              <small>Referencia {c.cita}</small>
              <I name="ChevronDown" size={16} />
            </summary>
            <Cita acta={acta} referencia={c.ref} />
          </details>
        )
      })}
    </section>
  )
}

function resumenTurno(turno: Vista['chat'][number]) {
  const r = paraLectura(turno.conclusion, turno)
  return lectura(r.texto, !!r.parcial, r.suficiencia?.some(m => m.estado === 'confirmada'))
}

function Dialogo({ v, corregir }: { v: Vista; corregir?: (turno: number) => void }) {
  return (
    <>
      {[...v.chat].reverse().map((t) => (
        <article key={t.id}>
          {(v.cursor !== t.cursor || v.revision !== t.revision) && <small>Antecedentes anteriores</small>}
          <h3><Nombre>{t.pregunta}</Nombre></h3>
          <TextoRespuesta texto={resumenTurno(t)} />
          {v.correcciones.some((c) => c.propia && c.turno === t.id &&
            c.estado !== 'rechazada' && c.estado !== 'revocada') && (
            <small>Tu corrección excluye esta respuesta del contexto de próximas consultas.</small>
          )}
          {t.siguiente && <p><b>Siguiente paso</b> {t.siguiente}</p>}
          <DetalleTurno turno={t}>
            <small>
              {t.proveedor === 'reglas' ? 'Reglas locales' : 'Consulta asistida'}, revisión {t.revision},
              Memoria #{t.cursor}
            </small>
            {t.parcial && t.parcial !== 'cita_invalida' && <p><b>Investigación parcial, {motivosParciales[t.parcial]}</b></p>}
            {t.nativo && /\[E\d+\]/.test(t.conclusion) && <TextoRespuesta texto={t.conclusion} />}
            <ActasCitadas v={v} turno={t} />
            <ObjetivosTurno turno={t} />
            {t.pasos.map((x, j) => {
              if (!x.referencia || !t.referencias?.includes(x.referencia)) return null
              if (x.rol === 'conciliar_estado_pago')
                return <ConciliacionPago key={j} dato={x.dato} referencia={x.referencia} />
              if (x.rol === 'conciliar_inventario')
                return <ConciliacionInventario key={j} dato={x.dato} referencia={x.referencia} />
              return null
            })}
            <details>
              <summary>
                Fuentes y ejecución
                <I name="ChevronDown" size={16} />
              </summary>
              {t.pasos.map((x, j) => (
                <div key={j} style={{ overflowWrap: 'anywhere' }}>
                  <b>{x.referencia && '[' + x.referencia + '] '}{nombresFuente[x.rol] ?? v.roles[x.rol.replace(/^consultar_/, '')] ?? x.rol}</b>
                  <Fuente rol={x.rol} dato={x.dato} />
                </div>
              ))}
              {t.llamadas.map((x, k) => (
                <p key={k}>
                  {x.modelo || 'Consulta asistida'} ({x.tokens == null ? 'Tokens sin informar' : numero(x.tokens) + ' tokens'})
                </p>
              ))}
            </details>
          </DetalleTurno>
          {corregir && t.nativo && t.revision === v.revision && (
            <button className="linkbtn ao-corregir" onClick={() => corregir(t.id)}>
              <I name="PencilLine" size={16} /> Corregir respuesta
            </button>
          )}
        </article>
      ))}
    </>
  )
}

function Pregunta({ v, texto, cambiar }: { v: Vista; texto: string; cambiar: (texto: string) => void }) {
  const nombres = useNombres()
  const campo = useRef<HTMLInputElement>(null)
  const modelo = v.proveedores[0]
  return (
    <>
      <div className="ideas-obra55" role="group" aria-label="Preguntas de esta partida">
        {v.sugerencias.map(q => (
          <button key={q} type="button" onClick={() => {
            cambiar(nombres(q))
            campo.current?.focus()
          }}>
            <I name="ArrowUpRight" size={16} /><Nombre>{textoLocal(q)}</Nombre>
          </button>
        ))}
        {!v.sugerencias.length && <small>Agrega avance, costos o fechas para obtener sugerencias.</small>}
      </div>
      <label className="ct-campo">
        Pregunta a {nombreAgente}
        <input type="hidden" name="preguntaOriginal" value={v.sugerencias.find(q => nombres(q) === texto) ?? texto} />
        <input
          name="pregunta"
          ref={campo}
          required
          minLength={2}
          maxLength={500}
          aria-describedby="ao-privacidad"
          placeholder="¿Qué pone en riesgo el plazo?"
          value={texto} onChange={e => cambiar(e.target.value)}
        />
      </label>
      {modelo && v.registros.some(
        r => r.tipo === 'acta' && r.consultables > 0 && !v.reemplazos[r.id]
      ) && (
        <label className="ao-texto">
          <input type="checkbox" name="compartir_texto" />
          <span>Compartir fragmentos de las actas de <Nombre>{v.partida}</Nombre> con el modelo solo en esta consulta.</span>
        </label>
      )}
      {modelo ? (
        <small id="ao-privacidad">
          Al consultar, autorizas el envío de tu pregunta, datos de obra y hasta cuatro turnos previos
          a {modelo.modelo || 'la IA configurada'}.{modelo.externo !== false && ' La consulta externa puede tener un costo.'}
        </small>
      ) : (
        <p id="ao-privacidad" role="status">Sin proveedor de IA. Puedes revisar los gemelos y la memoria.</p>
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
          ? 'Verificar promesa #' + a.id + ', ' + a.responsable + ', ' + fecha(a.datos.meta, true)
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
      {!a && v.corte && (
        <label className="ct-campo">
          Probabilidad de cumplir el plazo (%)
          <input
            name="humano_plazo"
            type="number"
            min="0"
            max="100"
            step="1"
            placeholder="0 a 100 (opcional)"
          />
          <small>
            Tu estimación quedará fija al emitir la promesa, antes de consultar el índice.
          </small>
        </label>
      )}
      {!a && v.corte && <Metas v={v} />}
      {a?.datos.decision && (
        <label className="ct-campo">
          ¿Se ejecutó la medida aprobada?
          <select required name="ejecutada" defaultValue="">
            <option value="" disabled>
              Elige
            </option>
            <option value="si">Sí</option>
            <option value="no">No</option>
          </select>
        </label>
      )}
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
  inicial,
  panelInicial = 'Consultar',
  alCambiarPanel,
  alCambiarPartida,
  origen,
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
  const [codigo, seleccionar] = useState(
    () => obra.partidas.find((p) => p.codigo === inicial)?.codigo ?? obra.partidas[0]?.codigo
  )
  const [panel, cambiar] = useState<Panel>(panelInicial)
  const [pregunta, escribir] = useState('')
  const [progreso, avanzar] = useState('')
  const envio = useRef<HTMLDivElement>(null)
  const consultando = !!progreso
  const [turno, proponer] = useState<number>()
  const [v, mostrar] = useState<Vista>()
  const [error, alertar] = useState('')
  const [aviso, notificar] = useState<string | { advertencia: string }>('')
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
  useEffect(() => {
    if (desactualizada && progreso) cancelar()
  }, [desactualizada, progreso])
  useEffect(() => {
    // Al enviar con Enter en móvil, la pregunta puede quedar justo sobre la barra inferior.
    if (consultando) envio.current?.scrollIntoView({ block: 'nearest' })
  }, [consultando])

  function cancelar() {
    enviando.current?.abort()
    enviando.current = null
    esperar(false)
    avanzar('')
    bloquear(true)
    notificar({ advertencia: 'Dejaste de recibir la respuesta. Actualiza para comprobar si se guardó.' })
  }

  function navegar(destino: Panel, otra = codigo, recargar = false, propuesta?: number) {
    const conservar = recargar && panel === 'Consultar' && otra === codigo && !!pregunta
    if (sucio && !conservar && !window.confirm('¿Descartar el borrador sin guardar?')) return
    if (!conservar) {
      editar(false)
      escribir('')
    }
    cambiar(destino)
    if (destino !== panel) alCambiarPanel?.(destino)
    if (otra !== codigo) alCambiarPartida?.(otra)
    proponer(propuesta)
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
    const boton = (e.nativeEvent as SubmitEvent).submitter
    const datos = new FormData(e.currentTarget, boton)
    const permiso = e.currentTarget.elements.namedItem('compartir_texto')
    if (permiso instanceof HTMLInputElement) permiso.checked = false
    const accion =
      boton?.dataset.accion ||
      e.currentTarget.dataset.accion ||
      (panel === 'Consultar'
        ? 'chat'
        : panel === 'Actas'
          ? 'acta'
          : v.abierta
            ? 'resultado'
            : 'promesa')
    if (accion === 'chat' && (!v.proveedores.length || pregunta.trim().length < 2)) return
    const peticion = new AbortController()
    enviando.current = peticion
    esperar(true)
    alertar('')
    notificar('')
    try {
      if (accion === 'chat') {
        avanzar('Iniciando la consulta')
        const original = String(datos.get('preguntaOriginal') ?? pregunta).trim()
        const respuesta = await consultarEnVivo(
          v, original, datos.has('compartir_texto'), peticion.signal, avanzar
        )
        if (peticion.signal.aborted) return
        mostrar(respuesta)
        editar(false)
        escribir('')
        notificar(estadoConsulta(respuesta.chat.at(-1)))
        return
      }
      const campos: Record<string, unknown> = Object.fromEntries(datos)
      if (accion === 'preferencia') campos.formato = datos.get('formato') || null
      if (accion === 'corregir') {
        campos.turno = Number(datos.get('turno'))
        campos.acta = Number(datos.get('acta'))
        campos.afirmacion = String(datos.get('afirmacion')).trim()
      }
      if (datos.has('correccion')) campos.correccion = Number(datos.get('correccion'))
      if (datos.get('humano_plazo')) campos.humano_plazo = Number(datos.get('humano_plazo'))
      else delete campos.humano_plazo
      if (datos.has('ejecutada')) campos.ejecutada = datos.get('ejecutada') === 'si'
      if (accion === 'promesa' && campos.especialidad)
        campos.productividad = {tipo: campos.especialidad, previo: campos.previo, meta: campos.objetivo}
      if (accion === 'promesa' && (campos.material || campos.necesidad || campos.pedido_confirmado))
        campos.abastecimiento = {material: campos.material, necesidad: campos.necesidad, pedido_confirmado: datos.has('pedido_confirmado')}
      if (accion === 'suministro') campos.total = datos.has('total')
      if (accion === 'productividad') campos.produccion = Number(campos.produccion)
      if (accion === 'costo_final') campos.real = Number(datos.get('real'))
      if (accion === 'control') {
        campos.decision = Number(datos.get('decision'))
        campos.acta = Number(datos.get('acta'))
      }
      const cuerpo = accion === 'acta'
        ? {
            sustituye: Number(datos.get('sustituye')) || undefined,
            corte: datos.get('corte'),
            archivo: await archivo(datos.get('archivo') as File),
          }
        : {
            ...campos,
            promesa:
              accion === 'costo_final'
                ? v.costo_pendiente?.id
                : accion === 'suministro' || accion === 'productividad'
                  ? Number(campos.promesa)
                : accion === 'resultado'
                  ? v.abierta?.id
                  : undefined,
          }
      const respuesta = await consultar(
        obra,
        codigo,
        accion,
        { ...cuerpo, cursor: v.cursor },
        peticion.signal
      )
      if (peticion.signal.aborted) return
      mostrar(respuesta)
      if (accion === 'preferencia') {
        // La pregunta en curso sigue siendo un borrador aunque se cambie su formato.
        notificar(respuesta.preferencia ? 'Preferencia guardada.' : 'Preferencia borrada.')
        return
      }
      if (accion === 'corregir') proponer(undefined)
      if (accion === 'promesa' || accion === 'resultado') void revisar()
      const acta = accion === 'acta' ? respuesta.registros.find((r): r is Acta => r.tipo === 'acta') : undefined
      editar(false)
      contar((n) => n + 1)
      notificar(
        accion === 'corregir'
          ? 'Corrección privada guardada.'
          : acta
            ? 'Acta archivada. El programa sigue igual.' +
              (acta.datos.hechos.length ? '' : ' Sin hechos comparables.') +
              (acta.consultables ? '' : ' Sin fragmentos aptos para compartir.')
            : 'Registro guardado.'
      )
    } catch (e) {
      if (peticion.signal.aborted) return
      if (e instanceof ErrorGestion && e.codigo === 409) {
        bloquear(true)
        void revisar()
      } else if (e instanceof TypeError || (e instanceof Error && e.name === 'TimeoutError') ||
          (accion === 'chat' && (!(e instanceof ErrorGestion) || e.codigo >= 500))) {
        // Tras un corte, el servidor puede haber guardado el turno aunque falte su confirmación.
        bloquear(true)
      }
      alertar(
        e instanceof Error && e.name === 'TimeoutError'
          ? 'La consulta superó el tiempo de espera. Actualiza antes de volver a consultar.'
          : e instanceof Error && !(e instanceof TypeError)
          ? e.message
          : 'Sin conexión. Actualiza antes de repetir la operación.'
      )
    } finally {
      if (!peticion.signal.aborted) {
        enviando.current = null
        avanzar('')
        esperar(false)
      }
    }
  }
  if (!partida)
    return (
      <button className="vbtn" onClick={volver}>
        Volver a {origen}
      </button>
    )
  const principal = v?.alertas[0]
  const inactivo = cargando || conflicto || desactualizada
  const enConsulta = !!v && panel === 'Consultar' && !lector && !desactualizada
  const actualizarVista = (
    <button type="button" className="linkbtn" disabled={cargando || desactualizada}
      onClick={() => navegar(panel, codigo, true)}>
      Actualizar
    </button>
  )
  return (
    <Nombres partidas={obra.partidas}>
    <section className="ao" aria-busy={progreso ? undefined : cargando}>
      <div className="ao-linea">
        <button className="linkbtn" onClick={volver}>
          ← {origen}
        </button>
        <button className="linkbtn" onClick={ficha}>
          Abrir ficha de obra
        </button>
      </div>
      <div className="ao-linea">
        <div>
          <small>
            {nombreAgente}{obra.sintetico && ' (Datos sintéticos)'}
            {lector ? ' (solo lectura)' : ''}
          </small>
          <h1>{obra.nombre}</h1>
        </div>
        <label className="ct-campo">
          Partida
          <SelectorPartida
            ids={obra.partidas.map(p => p.codigo)}
            valor={codigo}
            bloqueado={cargando || desactualizada}
            elegir={id => navegar(panel, id)}
          />
        </label>
      </div>
      <div className="ao-hoja">
        {desactualizada ? (
          <p role="alert" className="ct-error">
            Otra sesión guardó una revisión nueva.{' '}
            {sucio && 'Copia tu borrador antes de recargar. '}
            <button className="linkbtn" disabled={cargando} onClick={() => recargarObra(codigo)}>
              Recargar obra
            </button>
          </p>
        ) : (
          !enConsulta && error && (
            <p role="alert" className="ct-error">
              {error}
            </p>
          )
        )}
        {!enConsulta && (
          <small role="status" className={typeof aviso === 'string' ? undefined : 'ao-parcial'}>
            {typeof aviso === 'string' ? aviso : aviso.advertencia}
          </small>
        )}
        {cargando && !progreso && <p role="status">{v ? 'Procesando…' : 'Consultando la partida…'}</p>}
        {v && (
          <fieldset disabled={inactivo}>
            <div className="ao-tabs" role="group" aria-label="Secciones del Controller">
              {vistas.filter((t) => t !== 'Correcciones' || !lector).map((t) => (
                <button
                  key={t}
                  aria-pressed={panel === t}
                  onClick={() => {
                    if (panel !== t) navegar(t)
                  }}
                >
                  {t}
                  {t === 'Correcciones' && v.correcciones.length > 0 && (
                    <span className="ao-cuenta" aria-hidden="true">{v.correcciones.length}</span>
                  )}
                </button>
              ))}
            </div>
            <h2 className="sr-only">{panel} · Partida {codigo}</h2>
            {panel === 'Consultar' && v.tareas.length > 0 && (
              <button className="linkbtn" onClick={() => navegar('Actas')}>
                Ver tareas y actas de control ({v.tareas.length})
              </button>
            )}
            {panel === 'Memoria' && (
              <Diferencias v={v} enviar={enviar} editar={() => editar(true)} lector />
            )}
            {panel === 'Actas' && (
              <>
                <ControlTareas v={v} enviar={enviar} editar={() => editar(true)} lector={lector} />
                <Diferencias v={v} enviar={enviar} editar={() => editar(true)} lector={lector} />
              </>
            )}
            {panel === 'Promesas' && <Mediciones v={v} lector={lector} enviar={enviar} editar={() => editar(true)} />}
            {panel === 'Promesas' && v.costo_pendiente && (
              <section className="b54 b54-tarea">
                <h3>Verificación financiera de la promesa #{v.costo_pendiente.id}</h3>
                <small>
                  Confiabilidad de costo experimental, {v.costo_pendiente.datos.costo?.aviso}
                </small>
                {!lector &&
                v.corte &&
                v.costo_pendiente.datos.corte &&
                v.corte > v.costo_pendiente.datos.corte &&
                partida.avance === partida.cantidad &&
                partida.pendiente === 0 ? (
                  <form
                    key={v.costo_pendiente.id}
                    onSubmit={enviar}
                    onChange={() => editar(true)}
                    data-accion="costo_final"
                  >
                    <p>
                      Costo real en ficha al {fecha(v.corte, true)}, {pesos(partida.real)}
                    </p>
                    <label className="ct-campo">
                      Total del comprobante (CLP)
                      <input type="number" name="real" min={0} required />
                    </label>
                    <label className="ct-campo">
                      Folio del costo final
                      <input name="evidencia" minLength={3} maxLength={300} required />
                    </label>
                    <button className="vbtn dark">Verificar costo final</button>
                  </form>
                ) : (
                  <p>Se requiere un corte posterior a la promesa, avance completo y saldo cero.</p>
                )}
              </section>
            )}
            {panel === 'Promesas' && v.indice.validacion && (
              <ValidacionPlazo v={v.indice.validacion} />
            )}
            {panel === 'Consultar' && (
              <>
                <p className="ao-alcance">
                  {lector ? 'Revisa las alertas de la obra.' : 'Pregunta por costos, avance y plazos de toda la obra.'}{' '}
                  El historial, las actas y las promesas corresponden a {codigo}.
                </p>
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
                            <b>{v.roles[a.rol]}</b> {textoLocal(a.detalle)} {a.paso}
                          </p>
                        ))}
                      </details>
                    )}
                  </aside>
                ) : (
                  <p className="ao-nota">Sin alertas para <Nombre>{codigo}</Nombre> en esta revisión.</p>
                )}
                {!lector && <FormatoRespuesta v={v} enviar={enviar} />}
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
                  {v.indice.cumplidas} de {v.indice.verificadas} promesas verificadas
                  cumplidas en esta obra
                </b>
                {v.indice.emision?.indice != null && (
                  <p>
                    Estimación experimental al emitir la promesa,{' '}
                    {v.indice.emision.indice.toLocaleString('es-CL')}/100
                  </p>
                )}
                <small>{v.indice.emision?.aviso ?? v.indice.aviso}</small>
              </article>
            )}
            {!lector && ['Actas', 'Promesas'].includes(panel) && (
              <form key={panel + guardados} onSubmit={enviar} onChange={() => editar(true)}>
                {panel === 'Actas' && (
                  <>
                    {v.registros.some(
                      (r) =>
                        r.tipo === 'acta' && !v.reemplazos[r.id] && r.datos.dotacion_plan == null
                    ) && (
                      <label className="ct-campo">
                        Versión del documento
                        <select name="sustituye">
                          <option value="">Nuevo documento independiente</option>
                          {v.registros.map((r) =>
                            r.tipo === 'acta' &&
                            !v.reemplazos[r.id] &&
                            r.datos.dotacion_plan == null ? (
                              <option key={r.id} value={r.id}>
                                Sustituir #{r.id}, {r.nombre}, {r.datos.corte}
                              </option>
                            ) : null
                          )}
                        </select>
                      </label>
                    )}
                    <div className="ao-par">
                      <label className="ct-campo">
                        Fecha del acta
                        <input name="corte" type="date" required />
                      </label>
                      <label className="ct-campo">
                        Documento (TXT, DOCX o PDF)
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
            {panel === 'Correcciones' ? (
              !lector && (
                <CorreccionesObra
                  v={v}
                  unidad={partida.unidad}
                  turno={turno}
                  enviar={enviar}
                  editar={() => editar(true)}
                  volver={() => navegar('Consultar')}
                  actas={() => navegar('Actas')}
                />
              )
            ) : (
              panel !== 'Gemelos' && panel !== 'Consultar' && <Historial v={v} panel={panel} />
            )}
          </fieldset>
        )}
        {v && panel === 'Consultar' && (
          <>
            {!lector && (
              <form onSubmit={enviar} data-accion="chat">
                <fieldset disabled={inactivo} className="ao-compositor">
                  <Pregunta v={v} texto={pregunta} cambiar={(texto) => {
                    escribir(texto)
                    editar(!!texto)
                  }} />
                </fieldset>
                <div className="ao-envio" ref={envio}>
                  <button className="vbtn primary" disabled={inactivo || pregunta.trim().length < 2 || !v.proveedores.length}>
                    Consultar <Nombre>{v.partida}</Nombre>
                  </button>
                  {progreso && (
                    <button type="button" className="vbtn" onClick={cancelar}>Cancelar consulta</button>
                  )}
                  {enConsulta && conflicto && actualizarVista}
                  <span role="status" aria-atomic="true" className={typeof aviso === 'string' ? undefined : 'ao-parcial'}>
                    {enConsulta && (progreso || (typeof aviso === 'string' ? aviso : aviso.advertencia))}
                  </span>
                  {enConsulta && error && <p role="alert" className="ct-error">{error}</p>}
                </div>
              </form>
            )}
            <Dialogo
              v={v}
              corregir={lector || inactivo ? undefined : (id) => navegar('Correcciones', codigo, false, id)}
            />
          </>
        )}
        <div className="ao-linea">
          <small>
            {v &&
              'Memoria #' +
                v.cursor +
                ', ' +
                (v.pendientes ? 'Verificación pendiente (' + v.pendientes + ')' : 'Memoria verificada')}
          </small>
          {!(enConsulta && conflicto) && actualizarVista}
        </div>
      </div>
    </section>
    </Nombres>
  )
}
