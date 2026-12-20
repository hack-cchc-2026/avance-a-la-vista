import { filtroChat } from './resguardoChat'
import { mensajePublico } from './formato'
import { fetchPanel } from './sesion'
import type { Impacto } from './carga'

export type Datos = Record<string, unknown>
export type Evento = {
  tipo: string
  ms: number
  datos?: Datos
  referencia?: string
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
type Objetivo = { id: string; objetivo: string; detalle: string; estado: string; referencias: string[] }
export const motivosParciales = {
  tiempo: 'límite de tiempo',
  acciones: 'límite de acciones',
  rondas: 'límite de rondas',
  fuentes: 'falta información de la obra',
  proveedor: 'servicio interrumpido',
  plan_invalido: 'falta precisar la consulta',
  herramienta_rechazada: 'falta corregir los datos de la consulta',
  cita_invalida: 'quedan datos sin respaldo en las fuentes',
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
  discrepancias?: string[]
  citas?: { id: string; origen: string; texto: string }[]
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
const datosValidos = (v: unknown) => v !== null && typeof v === 'object' && !Array.isArray(v)
function pasoValido(e: Evento) {
  return (
    !!e &&
    typeof e.tipo === 'string' &&
    Number.isFinite(e.ms) &&
    (e.tipo !== 'cobertura' || (Array.isArray(e.escenarios) && e.escenarios.every(Number.isSafeInteger))) &&
    (e.tipo !== 'contraste' || (Number.isSafeInteger(e.cantidad) && Number(e.cantidad) >= 0)) &&
    (e.tipo !== 'plan' ||
      (Array.isArray(e.herramientas) && e.herramientas.every((h) => typeof h === 'string'))) &&
    (e.tipo !== 'herramienta' || (typeof e.codigo === 'string' && datosValidos(e.datos))) &&
    (e.datos === undefined || datosValidos(e.datos)) &&
    (e.tokens == null || Number.isFinite(e.tokens))
  )
}
export function leerHilos(cuenta: number, ensayo: number) {
  const hilos: Hilo[] = []
  let advertencia = ''
  try {
    for (const clave of Object.keys(localStorage)) {
      if (!clave.startsWith(prefijoChat(cuenta, ensayo))) continue
      try {
        const h: Hilo = JSON.parse(localStorage.getItem(clave) ?? 'null', filtroChat)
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
const avisos = [
  'La consulta superó el tiempo de espera.',
  'El cierre cambió. Vuelve a consultar.',
  'La conexión terminó sin una respuesta verificada.',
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
  if (r.nativo) {
    const { tipo, version, ensayo, ms, fuentes, cobertura, guardado, aclaracion, texto, pasos } = r
    return { tipo, version, ensayo, ms, fuentes, cobertura, guardado, aclaracion, texto,
      parcial: r.parcial, suficiencia: r.suficiencia?.map(({id, objetivo, detalle, estado, referencias}) =>
        ({ id, objetivo, detalle, estado, referencias })),
      citas: r.citas, discrepancias: r.discrepancias, consultas: r.consultas ?? r.llamadas.length,
      pasos: pasos.map(({ ronda, hechos, solicitud: { partida, herramienta, argumentos, referencia }, datos }) =>
        ({ ronda, hechos, solicitud: { partida, herramienta, argumentos, referencia }, datos })),
      nativo: true, llamadas: r.llamadas.map(({ modelo, tokens }) => ({ modelo, tokens, id: null })) }
  }
  const { tipo, version, ensayo, ms, fuentes, operacion: o, citas, discrepancias } = r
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
function valido(
  r: ResultadoChat,
  version: number,
  ensayo: number,
  origen: 'motor' | 'historial' = 'motor'
) {
  const o = r.operacion
  // El motor debe enviar su contrato original. Solo el navegador guarda el nombre neutro.
  const informado = origen === 'historial' && o?.deepseek === undefined ? o?.neto : o?.deepseek
  return (
    r.tipo === 'resultado' &&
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
        : r.suficiencia.length > 0))) &&
    (r.suficiencia === undefined || (Array.isArray(r.suficiencia) && r.suficiencia.every(m =>
      typeof m?.id === 'string' && typeof m.objetivo === 'string' && typeof m.detalle === 'string' &&
      typeof m.estado === 'string' && Array.isArray(m.referencias) &&
      m.referencias.every(ref => typeof ref === 'string' && /^E\d+$/.test(ref))))) &&
    Array.isArray(r.fuentes) &&
    (r.fuentes.length > 0 || (r.nativo === true && (r.aclaracion === true || !!r.parcial))) &&
    r.fuentes.every((k) =>
      r.nativo === true
        ? typeof k === 'string' && /^[A-Za-z0-9_.-]{1,64}$/.test(k) &&
          Array.isArray(r.pasos) && r.pasos.some(p => p?.datos && Object.hasOwn(p.datos, k))
        : ['DOC', 'C01', 'P02', 'R04', 'B03', 'T06', 'S05', 'GRAIL'].includes(k)
    ) &&
    Number.isFinite(r.ms) &&
    Array.isArray(r.pasos) &&
    r.pasos.every(
      (p) =>
        typeof p?.solicitud?.partida === 'string' &&
        (p.solicitud.herramienta === undefined || typeof p.solicitud.herramienta === 'string') &&
        (p.solicitud.argumentos === undefined || datosValidos(p.solicitud.argumentos)) &&
        (p.hechos === undefined || (Array.isArray(p.hechos) && p.hechos.every(datosValidos))) &&
        Number.isInteger(p.ronda) &&
        datosValidos(p.datos) &&
        Object.values(p.datos).every(datosValidos)
    ) &&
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
    (r.citas === undefined ||
      (Array.isArray(r.citas) &&
        r.citas.every(
          (c) =>
            typeof c.id === 'string' && typeof c.origen === 'string' && typeof c.texto === 'string'
        ))) &&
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
  paso: (e: Evento) => void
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
          if (e.nativo !== true || e.respaldo_local || !valido(e, datos.version, ensayo))
            throw new Error('La respuesta no supera la comprobación de cifras y fuentes.')
          return resultadoVisible(e)
        }
        if (
          [
            'cierre',
            'documento',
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
      if (done) throw new Error('La conexión terminó sin una respuesta verificada.')
    }
  } finally {
    await lector.cancel().catch(() => {})
  }
}
