import type { Vista } from './AgentesObraDatos'
import { ErrorGestion, leerGestion } from './carteraDatos'
import { motivosParciales } from './chat'
import { cuentaId, fetchPanel } from './sesion'

const etapas: Record<string, string> = {
  consulta: 'Consultando al modelo',
  proveedor: 'Revisando la respuesta',
  objetivos: 'Preparando la consulta',
  plan: 'Buscando antecedentes de la obra',
  herramienta: 'Contrastando los datos de la obra',
  relectura: 'Revisando otra página de la fuente',
  bloqueo: 'Comprobando la información disponible',
  verificacion: 'Verificando cifras y citas',
  correccion: 'Revisando las citas',
  suficiencia: 'Comprobando los respaldos',
}

const interrumpida = 'No se recibió una respuesta completa. Actualiza antes de repetir la consulta.'
const cambio = 'Cambió la obra, su memoria o el proveedor. Actualiza antes de volver a consultar.'

function referencias(datos: unknown) {
  return Array.isArray(datos) && datos.every(r => typeof r === 'string')
}

function turnoValido(t: Vista['chat'][number]) {
  return Number.isSafeInteger(t?.id) && Number.isSafeInteger(t.revision) && Number.isSafeInteger(t.cursor) &&
    typeof t.pregunta === 'string' && typeof t.proveedor === 'string' &&
    typeof t.conclusion === 'string' && !!t.conclusion.trim() &&
    (t.siguiente == null || typeof t.siguiente === 'string') &&
    (t.parcial == null || (typeof t.parcial === 'string' && Object.hasOwn(motivosParciales, t.parcial))) &&
    (t.referencias == null || referencias(t.referencias)) &&
    Array.isArray(t.pasos) && t.pasos.every(p =>
      typeof p?.rol === 'string' && typeof p.dato === 'string' &&
      (p.referencia == null || typeof p.referencia === 'string')) &&
    Array.isArray(t.llamadas) && t.llamadas.every(l =>
      l && (l.modelo == null || typeof l.modelo === 'string') &&
      (l.tokens == null || Number.isSafeInteger(l.tokens))) &&
    (t.suficiencia == null || (Array.isArray(t.suficiencia) && t.suficiencia.every(m =>
      typeof m?.id === 'string' && typeof m.objetivo === 'string' && typeof m.detalle === 'string' &&
      typeof m.estado === 'string' && referencias(m.referencias)))) &&
    (t.citas_actas == null || (Array.isArray(t.citas_actas) && t.citas_actas.every(c =>
      Number.isSafeInteger(c?.acta) && typeof c.ref === 'string' && typeof c.cita === 'string' &&
      (c.folio == null || typeof c.folio === 'string'))))
}

/** El progreso solo contiene etapas. El historial llega al confirmar la escritura del turno. */
export async function consultarEnVivo(
  v: Vista,
  pregunta: string,
  compartir: boolean,
  cancelar: AbortSignal,
  avanzar: (etapa: string) => void
): Promise<Vista> {
  const cuenta = cuentaId()
  const { id, partida, revision, cursor } = v
  const { id: proveedor, modelo, externo } = v.proveedores[0]
  const signal = AbortSignal.any([cancelar, AbortSignal.timeout(145000)])
  const respuesta = await fetchPanel('/api/gestion/chat/eventos', {
    method: 'POST',
    credentials: 'same-origin',
    redirect: 'error',
    cache: 'no-store',
    headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' },
    body: JSON.stringify({
      accion: 'chat', cuenta_activa: cuenta, id, partida, revision, cursor, pregunta, proveedor,
      perfil: { modelo, externo: externo !== false },
      consentimiento: true, compartir_texto: compartir,
    }),
    signal,
  })
  if (!respuesta.ok) await leerGestion(respuesta)
  if (!respuesta.body || !respuesta.headers.get('content-type')?.startsWith('application/x-ndjson'))
    throw new Error(interrumpida)

  const lector = respuesta.body.pipeThrough(new TextDecoderStream('utf-8', { fatal: true })).getReader()
  let pendiente = ''
  try {
    while (true) {
      const { done, value } = await lector.read()
      signal.throwIfAborted()
      if (done) throw new Error(interrumpida)
      const lineas = (pendiente + value).split('\n')
      pendiente = lineas.pop()!
      for (const linea of lineas) {
        if (!linea.trim()) continue
        const e = JSON.parse(linea)
        if (e?.tipo === 'error') {
          if (e.codigo === 401 || e.codigo === 403) {
            window.dispatchEvent(new Event('odinia-sesion'))
            throw new ErrorGestion(e.codigo, 'Cambió tu acceso a la obra.')
          }
          if (e.codigo === 409) throw new ErrorGestion(409, cambio)
          throw new Error('La consulta se interrumpió. Revisa la pregunta y las fuentes disponibles.')
        }
        if (e?.cuenta_activa !== cuenta || cuentaId() !== cuenta || e.obra !== id ||
            e.revision !== revision || e.partida !== partida || e.cursor !== cursor)
          throw new ErrorGestion(409, cambio)
        if (e.tipo === 'resultado') {
          const chat: Vista['chat'] = e.chat
          const ultimo = Array.isArray(chat) && chat.at(-1)
          if (!ultimo || chat.length > 20 || !chat.every(turnoValido) ||
              ultimo.cursor !== cursor || ultimo.revision !== revision ||
              ultimo.proveedor !== proveedor || ultimo.pregunta !== pregunta ||
              ultimo.id <= (v.chat.at(-1)?.id ?? 0))
            throw new Error(interrumpida)
          return { ...v, chat }
        }
        if (typeof e.tipo === 'string' && Object.hasOwn(etapas, e.tipo)) avanzar(etapas[e.tipo])
      }
    }
  } catch (e) {
    if (e instanceof SyntaxError) throw new Error(interrumpida)
    throw e
  } finally {
    // Un proxy puede cortar el flujo después de haber entregado el último evento.
    await lector.cancel().catch(() => {})
  }
}
