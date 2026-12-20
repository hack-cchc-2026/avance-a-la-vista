import { filtroChat } from './resguardoChat'
import { mensajePublico } from './formato'
import { fetchPanel } from './sesion'
import type { Impacto } from './carga'
import type { Fragmentos } from './EvidenciaDocumental'

export type Datos = Record<string, unknown>
export type Evento = {
  tipo: string
  ms: number
  datos?: Datos
  referencia?: string
  pagina?: number
  codigo?: string
  partida?: string
  herramientas?: string[]
  ronda?: number
  tokens?: number
  version?: number
  ensayo?: number
  fragmentos?: number
  clase?: string
  cantidad?: number
  escenarios?: number[]
}
export type Comparativa = {
  parciales?: { personas: number; entrega: string; atraso: number; extension: number; dias: number }[]
  encabezado: string[]
  riesgos: string[]
  extra: number | null
  base: number
  filas: {
    personas: number
    entrega: string
    atraso: number
    costo: number
    utilidad: number
    disponible: boolean
    neto: number
    extension_evitada: number
    refuerzo_adicional: number
  }[]
}
type Cita = { id: string; origen: string; texto: string }
type Originales = { tipo: 'texto' | 'planilla'; fragmentos: Fragmentos }
type Objetivo = { id: string; objetivo: string; detalle: string; estado: string; referencias: string[] }
export const motivosParciales = {
  tiempo: 'límite de tiempo',
  acciones: 'límite de acciones',
  rondas: 'límite de rondas',
  fuentes: 'queda parte de la consulta por verificar',
  proveedor: 'servicio interrumpido',
  partida_ausente: 'la partida no existe en esta obra',
  plan_invalido: 'falta precisar la consulta',
  herramienta_rechazada: 'falta corregir los datos de la consulta',
  cita_invalida: 'no se pudieron verificar todas las citas',
} as const
export type ResultadoChat = {
  suficiencia?: Objetivo[]
  parcial?: keyof typeof motivosParciales
  nativo?: boolean
  cobertura?: number[]
  guardado?: boolean
  aclaracion?: boolean
  comparativa?: Comparativa
  tipo: 'resultado'
  respaldo_local?: boolean
  version: number
  ensayo: number
  ms: number
  texto: string
  fuentes: string[]
  referencias?: string[]
  discrepancias?: string[]
  citas?: Cita[]
  operacion?:
    | ({ extension: number; refuerzo: number; motor: number } & (
        { deepseek: number; neto?: never } | { neto: number; deepseek?: never }
      ))
    | null
  llamadas: { modelo: string; tokens: number | null; id: string | null }[]
  pasos: { ronda: number; hechos?: Datos[]; solicitud: { partida: string; referencia?: string; herramienta?: string; argumentos?: Datos }; datos: Record<string, Datos> }[]
  consultas?: number
}
export type Turno = {
  local?: boolean
  bloques?: { texto: string; fuente: string; comparativa?: Comparativa }[]
  pregunta: string
  version: number
  eventos: Evento[]
  respuesta?: ResultadoChat
  error?: string
  documento?: string
  impacto?: Impacto
}
export type Hilo = { id: string; ensayo: number; turnos: Turno[]; actualizado: number }

// Un registro por conversación evita sobrescribir otros hilos abiertos en otra pestaña.
export const prefijoChat = (cuenta: number, ensayo: number) =>
  `p165.chat.v5.${cuenta}.demo.${ensayo}.`
export const claveHilo = (cuenta: number, h: Hilo) => prefijoChat(cuenta, h.ensayo) + h.id
const datosValidos = (v: unknown): v is Datos =>
  v !== null && typeof v === 'object' && !Array.isArray(v)
function pasoValido(e: Evento) {
  return (
    !!e &&
    typeof e.tipo === 'string' &&
    Number.isFinite(e.ms) &&
    (e.tipo !== 'relectura' || (typeof e.referencia === 'string' && /^E[1-9]\d*$/.test(e.referencia) &&
      Number.isSafeInteger(e.pagina) && Number(e.pagina) >= 1)) &&
    (e.tipo !== 'cobertura' || (Array.isArray(e.escenarios) && e.escenarios.every(Number.isSafeInteger))) &&
    (e.tipo !== 'contraste' || (Number.isSafeInteger(e.cantidad) && Number(e.cantidad) >= 0)) &&
    (e.tipo !== 'plan' ||
      (Array.isArray(e.herramientas) && e.herramientas.every((h) => typeof h === 'string'))) &&
    (e.tipo !== 'herramienta' || (typeof e.codigo === 'string' && datosValidos(e.datos))) &&
    (e.datos === undefined || datosValidos(e.datos)) &&
    (e.tokens == null || Number.isFinite(e.tokens))
  )
}
// El historial anterior guardaba diferencias incluso al pedir una aclaración sin citar el acta.
export function filtroHistorial(clave: string, valor: unknown) {
  if (clave === 'respuesta' && datosValidos(valor) && Array.isArray(valor.fuentes) &&
      !valor.fuentes.includes('DOC')) delete valor.discrepancias
  return filtroChat(clave, valor)
}
export function leerHilos(cuenta: number, ensayo: number) {
  const hilos: Hilo[] = []
  let advertencia = ''
  try {
    for (const clave of Object.keys(localStorage)) {
      if (!clave.startsWith(prefijoChat(cuenta, ensayo))) continue
      try {
        const h: Hilo = JSON.parse(localStorage.getItem(clave) ?? 'null', filtroHistorial)
        if (
          h.ensayo !== ensayo ||
          typeof h.id !== 'string' ||
          !Number.isFinite(h.actualizado) ||
          clave !== claveHilo(cuenta, h) ||
          !Array.isArray(h.turnos) ||
          !h.turnos.length ||
          !h.turnos.every(
            (t) =>
              typeof t.pregunta === 'string' &&
              (t.bloques === undefined ||
                (t.local === true &&
                  Array.isArray(t.bloques) &&
                  t.bloques.every(
                    (b: { texto: string; fuente: string }) =>
                      typeof b.texto === 'string' && typeof b.fuente === 'string'
                  ))) &&
              Array.isArray(t.eventos) &&
              t.eventos.every(pasoValido) &&
              Number.isInteger(t.version) &&
              (t.documento === undefined || typeof t.documento === 'string') &&
              (t.error === undefined || typeof t.error === 'string') &&
              (t.impacto === undefined ||
                (Number.isSafeInteger(t.impacto.utilidad) &&
                  typeof t.impacto.antes?.entrega === 'string' &&
                  typeof t.impacto.despues?.entrega === 'string')) &&
              (t.respuesta === undefined ||
                (datosValidos(t.respuesta) && valido(t.respuesta, t.version, ensayo, 'historial')))
          )
        )
          throw new Error()
        hilos.push(h)
      } catch {
        advertencia = 'Hay conversaciones que este navegador no pudo recuperar.'
      }
    }
  } catch {
    advertencia = 'El historial solo estará disponible en esta pestaña.'
  }
  return { hilos: hilos.sort((a, b) => b.actualizado - a.actualizado), advertencia }
}
const fallo = 'No se pudo verificar la respuesta. Revisa el cierre y vuelve a intentar.'
export function sinDiagnostico(texto: string) {
  return /\bollama\b/i.test(texto) ? fallo : mensajePublico(texto)
}
export const actualizacionChat = 'OdinIA se actualizó. Vuelve a enviar la pregunta.'
export const corteChat = 'La conexión terminó sin una respuesta verificada.'
const avisos = [
  actualizacionChat,
  'La consulta superó el tiempo de espera.',
  'El cierre cambió. Vuelve a consultar.',
  corteChat,
  'La respuesta pertenece a otro cierre.',
  'El cierre cambió o la vista previa venció. Vuelve a consultar.',
  'La respuesta no supera la comprobación de cifras y fuentes.',
]
export const avisoChat = (mensaje: string) => (avisos.includes(mensaje) ? mensaje : fallo)

// Los registros anteriores pueden contener diagnósticos. Proyectar solo evidencia de obra.
function evidencia({
  tipo,
  ms,
  datos,
  codigo,
  referencia,
  pagina,
  partida,
  herramientas,
  ronda,
  version,
  ensayo,
  fragmentos,
  clase,
  cantidad,
  escenarios,
}: Evento): Evento {
  if (tipo === 'relectura') return { tipo, ms, referencia, pagina }
  return {
    escenarios,
    tipo: tipo === 'proveedor' ? 'respuesta' : tipo,
    ms,
    datos,
    codigo,
    referencia,
    partida,
    herramientas,
    ronda,
    version,
    ensayo,
    fragmentos,
    clase,
    cantidad,
  }
}
function resultadoVisible(r: ResultadoChat): ResultadoChat {
  const citas = r.citas?.map(({ id, origen, texto }) => ({ id, origen, texto }))
  const { tipo, version, ensayo, ms, fuentes, discrepancias } = r
  if (r.nativo) {
    const { cobertura, guardado, aclaracion, texto } = r
    return {
      tipo, version, ensayo, ms, fuentes, cobertura, guardado, aclaracion, texto,
      nativo: true,
      parcial: r.parcial,
      suficiencia: r.suficiencia?.map(({ id, objetivo, detalle, estado, referencias }) =>
        ({ id, objetivo, detalle, estado, referencias })),
      citas,
      discrepancias: fuentes.includes('DOC') ? discrepancias : undefined,
      consultas: r.consultas ?? r.llamadas.length,
      pasos: r.pasos.map(({ ronda, hechos, solicitud, datos }) => {
        const { partida, referencia, herramienta, argumentos } = solicitud
        return { ronda, hechos, solicitud: { partida, referencia, herramienta, argumentos }, datos }
      }),
      llamadas: r.llamadas.map(({ modelo, tokens }) => ({ modelo, tokens, id: null })),
    }
  }
  const o = r.operacion
  return {
    tipo,
    version,
    ensayo,
    ms,
    fuentes,
    comparativa: r.comparativa,
    respaldo_local: r.respaldo_local,
    operacion: o && {
      extension: o.extension,
      refuerzo: o.refuerzo,
      neto: o.deepseek ?? o.neto,
      motor: o.motor,
    },
    citas,
    discrepancias,
    texto: sinDiagnostico(r.texto),
    consultas: r.consultas ?? r.llamadas.length,
    llamadas: [],
    pasos: r.pasos.map(({ ronda, solicitud, datos }) => ({
      ronda,
      solicitud: { partida: solicitud.partida },
      datos,
    })),
  }
}
export function exportarHilo(hilo: Hilo) {
  const datosPublicos = {
    ensayo: hilo.ensayo,
    turnos: hilo.turnos.map(
      ({ version, pregunta, documento, impacto, bloques, local, error, eventos, respuesta }) => {
        const turno = {
          version,
          pregunta,
          documento,
          impacto,
          bloques,
          local,
          error: error && avisoChat(error),
          eventos: eventos.map(evidencia),
        }
        if (!respuesta) return turno
        const { llamadas, ...datos } = resultadoVisible(respuesta)
        return { ...turno, respuesta: datos }
      }
    ),
  }
  return JSON.parse(JSON.stringify(datosPublicos, filtroChat))
}
export class CambioCierre extends Error {}
function referenciasValidas(r: ResultadoChat) {
  const citas = new Set([...r.texto.matchAll(/\[(E\d+)\]/g)].map(m => m[1]))
  if (r.aclaracion === true) {
    // Un plan parcial puede pedir precisión, sin atribuir evidencia a esa pregunta.
    return !citas.size && !r.fuentes.length && (!r.parcial
      ? !r.suficiencia?.length
      : !r.pasos.length && !r.suficiencia?.some(m => m.referencias.length || m.estado === 'confirmada'))
  }
  // Los parciales pueden traer referencias solo en el balance de objetivos.
  for (const meta of r.suficiencia ?? []) {
    if (meta.estado === 'confirmada' && !meta.referencias.length) return false
    for (const ref of meta.referencias) {
      if (!r.parcial && !citas.has(ref)) return false
      citas.add(ref)
    }
  }
  if (r.referencias !== undefined && (!Array.isArray(r.referencias) ||
      r.referencias.length !== citas.size || new Set(r.referencias).size !== citas.size ||
      !r.referencias.every(ref => citas.has(ref)))) return false
  if (!citas.size) return !!r.parcial && !r.fuentes.length
  // Cada referencia debe identificar un único paso del turno y su fuente.
  const vistas = new Set<string>()
  const fuentes = new Set<string>()
  for (const { solicitud, datos } of r.pasos) {
    const ref = solicitud.referencia
    if (!ref || !citas.has(ref)) continue
    const codigos = Object.keys(datos)
    if (!/^E[1-9]\d*$/.test(ref) || vistas.has(ref) || codigos.length !== 1) return false
    vistas.add(ref)
    fuentes.add(codigos[0])
  }
  return vistas.size === citas.size && fuentes.size === r.fuentes.length &&
    [...fuentes].every(k => r.fuentes.includes(k))
}
function adjuntoValido(r: ResultadoChat, historial: boolean, conAdjunto: boolean, originales?: Originales) {
  const { citas, discrepancias } = r
  if (citas !== undefined && (!Array.isArray(citas) || !citas.every(c =>
    datosValidos(c) && typeof c.id === 'string' && typeof c.origen === 'string' && typeof c.texto === 'string'
  ))) return false
  if (!r.nativo) return true
  if (!r.fuentes.includes('DOC')) {
    // Una aclaración o un parcial pueden llegar antes de la primera lectura.
    return !citas?.length && (conAdjunto ? !!r.parcial || r.aclaracion === true : !discrepancias?.length)
  }
  if (!historial && (!conAdjunto || !originales)) return false
  // Los hilos antiguos omitían los dos campos al guardar la respuesta.
  if (historial && citas === undefined && discrepancias === undefined) {
    return !/\bF\d+\b/.test(r.texto) && !r.pasos.some(p => p.datos.DOC &&
      p.hechos?.some(h => typeof h.ruta === 'string' && h.ruta.startsWith('/fragmentos/')))
  }
  if (!citas || !discrepancias || (!r.parcial && r.fuentes.length < 2)) return false

  // El servidor retira las páginas y publica una única cita por fragmento seleccionado.
  const publicas = new Map<string, Cita>()
  for (const c of citas) {
    if (!/^F[1-9]\d*$/.test(c.id) || publicas.has(c.id) || !c.origen.trim() || !c.texto.trim()) return false
    const f = originales?.fragmentos[c.id]
    if (originales && (!f || f.origen !== c.origen || f.texto !== c.texto)) return false
    publicas.set(c.id, c)
  }
  for (const [id] of r.texto.matchAll(/\bF\d+\b/g)) {
    if (!publicas.has(id)) return false
  }
  let tipo = originales?.tipo
  let total: number | undefined
  for (const { solicitud, datos, hechos } of r.pasos) {
    const ref = solicitud.referencia
    const doc = datos.DOC
    if (!doc || !ref || !/^E[1-9]\d*$/.test(ref)) continue
    const citado = r.texto.includes('[' + ref + ']') ||
      (r.parcial && r.suficiencia?.some(meta => meta.referencias.includes(ref)))
    if (!citado) continue
    const diferencias = doc.discrepancias
    if (solicitud.herramienta !== 'leer_adjunto' || doc.aplicado !== false ||
        (doc.tipo !== 'texto' && doc.tipo !== 'planilla') || (tipo && doc.tipo !== tipo) ||
        typeof doc.total !== 'number' || !Number.isSafeInteger(doc.total) || doc.total < Math.max(1, publicas.size) ||
        (total !== undefined && doc.total !== total) ||
        !Array.isArray(diferencias) || diferencias.length !== discrepancias.length ||
        diferencias.some((d, i) => d !== discrepancias[i])) return false
    tipo = doc.tipo
    total = doc.total
    for (const hecho of hechos ?? []) {
      const id = typeof hecho.ruta === 'string' && /^\/fragmentos\/(F\d+)\//.exec(hecho.ruta)?.[1]
      if (!id) continue
      const cita = publicas.get(id)
      if (!cita) return false
      if (historial && hecho.origen === undefined) continue
      if (hecho.origen !== id + ' · ' + cita.origen) return false
    }
  }
  if (total === undefined) return false
  const cantidad = originales && Object.keys(originales.fragmentos).length
  if (tipo === 'planilla') {
    const limite = total
    return citas.length > 0 && (cantidad === undefined || total === cantidad) &&
      citas.every(c => Number(c.id.slice(1)) <= limite)
  }
  // Un acta puede omitir filas reservadas sin renumerar las demás o carecer de una cita inequívoca.
  return cantidad === undefined || total <= cantidad
}
function valido(
  r: ResultadoChat,
  version: number,
  ensayo: number,
  origen: 'motor' | 'historial' = 'motor',
  conAdjunto = false,
  originales?: Originales
) {
  const o = r.operacion
  // El motor debe enviar su contrato original. Solo el navegador guarda el nombre neutro.
  const informado = origen === 'historial' && o?.deepseek === undefined ? o?.neto : o?.deepseek
  return (
    r.tipo === 'resultado' &&
    (r.nativo === undefined || typeof r.nativo === 'boolean') &&
    (r.respaldo_local === undefined || typeof r.respaldo_local === 'boolean') &&
    r.ensayo === ensayo &&
    r.version === version &&
    typeof r.texto === 'string' &&
    !!r.texto.trim() &&
    (r.cobertura === undefined || (Array.isArray(r.cobertura) && r.cobertura.every(Number.isSafeInteger))) &&
    (r.parcial === undefined || (r.nativo === true && typeof r.parcial === 'string' &&
      Object.hasOwn(motivosParciales, r.parcial) && Array.isArray(r.suficiencia) &&
      (r.parcial === 'plan_invalido'
        ? r.aclaracion === true && r.suficiencia.length === 0 && r.fuentes?.length === 0 &&
          r.pasos?.length === 0 && /^¿[^¿?]+\?$/.test(r.texto) && !/\[E\d+\]/.test(r.texto)
        : r.parcial === 'partida_ausente'
          ? r.aclaracion === false && !r.suficiencia.length && r.fuentes?.length === 0 &&
            r.pasos?.length === 0 && r.llamadas?.length === 0 && r.cobertura?.length === 0 &&
            !/\[E\d+\]/.test(r.texto)
          : r.suficiencia.length > 0))) &&
    (r.suficiencia === undefined || (Array.isArray(r.suficiencia) && r.suficiencia.every(m =>
      typeof m?.id === 'string' && typeof m.objetivo === 'string' && typeof m.detalle === 'string' &&
      typeof m.estado === 'string' && Array.isArray(m.referencias) &&
      m.referencias.every(ref => typeof ref === 'string' && /^E\d+$/.test(ref))))) &&
    Array.isArray(r.fuentes) &&
    (r.fuentes.length > 0 || (r.nativo === true && (r.aclaracion === true || !!r.parcial))) &&
    r.fuentes.every((k) =>
      r.nativo === true
        ? typeof k === 'string' && /^[A-Za-z0-9_.-]{1,64}$/.test(k)
        : ['DOC', 'C01', 'P02', 'R04', 'B03', 'T06', 'S05', 'GRAIL'].includes(k)
    ) &&
    Number.isFinite(r.ms) &&
    Array.isArray(r.pasos) &&
    r.pasos.every(
      (p) =>
        typeof p?.solicitud?.partida === 'string' &&
        (p.solicitud.referencia === undefined || typeof p.solicitud.referencia === 'string') &&
        (p.solicitud.herramienta === undefined || typeof p.solicitud.herramienta === 'string') &&
        (p.solicitud.argumentos === undefined || datosValidos(p.solicitud.argumentos)) &&
        (p.hechos === undefined || (Array.isArray(p.hechos) && p.hechos.every(datosValidos))) &&
        Number.isInteger(p.ronda) &&
        datosValidos(p.datos) &&
        Object.values(p.datos).every(datosValidos)
    ) &&
    (r.nativo ? referenciasValidas(r) : origen === 'historial' || r.pasos.length > 0) &&
    (r.consultas === undefined || (Number.isSafeInteger(r.consultas) && r.consultas >= 0)) &&
    Array.isArray(r.llamadas) &&
    r.llamadas.every(
      (l) =>
        typeof l?.modelo === 'string' &&
        (l.id == null || typeof l.id === 'string') &&
        (l.tokens == null || Number.isFinite(l.tokens))
    ) &&
    (r.discrepancias === undefined ||
      (Array.isArray(r.discrepancias) && r.discrepancias.every((d) => typeof d === 'string'))) &&
    adjuntoValido(r, origen === 'historial', conAdjunto, originales) &&
    (o == null ||
      ([o.motor, informado, o.extension, o.refuerzo].every(Number.isSafeInteger) &&
        o.motor === informado))
  )
}
type Solicitud = {
  consentimiento: true
  hilo: string
  version: number
  pregunta: string
  documento?: string
  compartir_texto: boolean
}
export async function conversar(
  datos: Solicitud,
  ensayo: number,
  signal: AbortSignal,
  paso: (e: Evento) => void,
  originales?: Originales
): Promise<ResultadoChat> {
  const res = await fetchPanel('/api/chat/eventos', {
    method: 'POST',
    mode: 'same-origin',
    cache: 'no-store',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ modo: 'chat', ...datos }),
    signal,
    redirect: 'error',
  })
  if (res.status === 409) throw new CambioCierre('El cierre cambió. Vuelve a consultar.')
  if ([502, 503, 504].includes(res.status)) throw new Error(corteChat)
  if (!res.ok || !res.body)
    throw new Error('No se pudo iniciar el chat. Comprueba el servidor local.')
  const lector = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let pendiente = ''
  try {
    while (true) {
      const { done, value } = await lector.read()
      pendiente += value ?? ''
      const lineas = pendiente.split('\n')
      pendiente = done ? '' : lineas.pop()!
      for (const linea of lineas) {
        if (!linea.trim()) continue
        const e = JSON.parse(linea, filtroChat)
        if (e?.nativo === true) delete e.salida_modelo
        if (e.tipo === 'error') {
          if (e.codigo === 409)
            throw new CambioCierre('El cierre cambió o la vista previa venció. Vuelve a consultar.')
          throw new Error(fallo)
        }
        if (
          (e.tipo === 'cierre' || e.tipo === 'resultado') &&
          (e.version !== datos.version || e.ensayo !== ensayo)
        )
          throw new CambioCierre('La respuesta pertenece a otro cierre.')
        if (e.tipo === 'resultado') {
          if (e.nativo !== true || e.respaldo_local ||
              !valido(e, datos.version, ensayo, 'motor', !!datos.documento, originales))
            throw new Error('La respuesta no supera la comprobación de cifras y fuentes.')
          return resultadoVisible(e)
        }
        if (
          [
            'cierre',
            'documento',
            'relectura',
            'contraste',
            'cobertura',
            'suficiencia',
            'consulta',
            'proveedor',
            'plan',
            'herramienta',
            'bloqueo',
            'verificacion',
            'correccion',
          ].includes(e.tipo)
        ) {
          if (!pasoValido(e)) throw new Error('El servidor devolvió un paso incompleto.')
          paso(evidencia(e))
        }
      }
      if (done) throw new Error(corteChat)
    }
  } finally {
    await lector.cancel().catch(() => {})
  }
}
