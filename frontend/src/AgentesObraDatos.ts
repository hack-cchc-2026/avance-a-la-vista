import type { Obra } from './carteraDatos'
import type { ResultadoChat } from './chat'
import { ErrorGestion, leerGestion } from './carteraDatos'
import { cuentaId, fetchPanel } from './sesion'

import type { Diferencia, Tarea, Validacion } from './Seguimiento54'
type Base = { id: number; revision: number; autor: string; verificada: boolean }
export type FuenteCorreccion = {
  acta: number
  ref: string
  campo: string
  valor: number | string
  corte: string
}
export type Correccion = FuenteCorreccion & {
  id: number
  propia: boolean
  turno?: number
  afirmacion: string
  motivo: 'fuente_omitida' | 'interpretacion'
  estado: 'privada' | 'en_revision' | 'validada' | 'rechazada' | 'revocada' | 'obsoleta' | 'conflicto'
  revision: number
  fecha: string
}
export type Acta = Base & {
  tipo: 'acta'
  consultables: number
  lectura?: {
    ref: string
    folio: string | null
    partida: string
    sector: string | null
    concepto?: string
    valor?: number | string
    unidad?: string
    estado: 'constatado' | 'declarado' | 'historico' | 'incierto' | 'propuesta'
    firma: 'firmada' | 'sin_firma' | 'no_indicada'
    vigencia: 'vigente' | 'historica' | 'sustituida' | 'anulada'
  }[]
  nombre: string
  fragmentos: Record<string, { origen: string; texto: string }>
  datos: {
    sustituye?: number
    dotacion_plan?: number
    corte: string
    hechos: unknown[]
    diferencias: { anterior: number; ref_anterior: string; ref: string }[]
  }
}
type Hito = 'despacho' | 'recepcion_parcial' | 'disponible'
type Promesa = Base & {
  tipo: 'promesa'
  responsable: string
  evidencia: string
  humano_plazo?: number
  datos: {
    corte?: string
    productividad?: {tipo: string; unidad: string; meta: number; previo: number; indice: number | null; aviso: string}
    costo?: { presupuesto: number; previsto: number; indice: number | null; aviso: string }
    meta: string
    inicio: string
    decision?: { tipo: string }
  }
}
export type Registro =
  | (Base & {tipo: 'suministro'; evidencia: string; datos: {promesa: number; fecha: string; estado: string}})
  | (Base & {
      tipo: 'productividad'
      datos: {
        estado: string
        promesa: number
        real: number
        meta: number
        unidad: string
        corte: string
      }
    })
  | Acta
  | (Base & { tipo: 'anulacion'; datos: { sustituye: number; corte: string } })
  | (Base & {
      tipo: 'decision' | 'control' | 'solicitud' | 'resolucion'
      motivo?: string
      datos: { estado: string }
    })
  | Promesa
  | (Base & {
      tipo: 'costo_final'
      evidencia: string
      datos: { estado: string; real: number; promesa: number; corte: string; desvio: number }
    })
  | (Base & {
      tipo: 'investigacion'
      datos: { caso: number; estado: 'abierto' | 'revisado' | 'superado' }
      evidencia?: string
    })
  | (Base & {
      tipo: 'resultado'
      evidencia: string
      datos: { promesa: number; estado: string; fecha: string }
    })
  | (Base & { tipo: 'programa'; datos: { partidas: number; entrega: string | null } })
export type Vista = {
  id: number
  revision: number
  partida: string
  tareas: Tarea[]
  conflictos: Diferencia[]
  reemplazos: Record<number, number>
  corte?: string
  cursor: number
  pendientes: number
  registros: Registro[]
  costo_pendiente?: Promesa
  abierta: Promesa | null
  sugerencias: string[]
  indice: {
    productividad: {tipos: string[]; unidad: string | null; pendiente: Promesa | null}
    abastecimiento: {
      material: string; promesa: number; emision: string; necesidad: string; pedido_confirmado: boolean
      estado: string; cumple: boolean | null; siguientes: Hito[]; hitos: {hito: Hito; fecha: string}[]
    }[]
    validacion: Validacion
    verificadas: number
    cumplidas: number
    aviso: string
    emision?: { indice: number | null; aviso: string }
  }
  roles: Record<string, string>
  gemelos: Record<string, string>
  alertas: { rol: string; detalle: string; paso: string }[]
  proveedores: { id: string; modelo: string; externo?: boolean }[]
  preferencia: { formato: 'breve' | 'detallado'; version: number; vence: string } | null
  fuentesCorreccion: FuenteCorreccion[]
  correcciones: Correccion[]
  validarCorrecciones: boolean
  chat: {
    id: number
    nativo?: boolean
    parcial?: ResultadoChat['parcial'] | null
    suficiencia?: ResultadoChat['suficiencia']
    aclaracion?: boolean
    pregunta: string
    proveedor: string
    revision: number
    cursor: number
    conclusion: string
    siguiente?: string
    pasos: { rol: string; dato: string; referencia?: string }[]
    referencias?: string[]
    citas_actas?: { acta: number; ref: string; folio: string | null; cita: string }[]
    llamadas: { modelo: string; tokens: number | null }[]
  }[]
}

export async function consultar(
  obra: Pick<Obra, 'id' | 'revision'>,
  partida: string,
  accion: string,
  datos: object = {},
  signal?: AbortSignal
) {
  const cuenta = cuentaId()
  const r = await fetchPanel('/api/gestion/agentes', {
    method: 'POST',
    credentials: 'same-origin',
    redirect: 'error',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...datos, cuenta_activa: cuenta, id: obra.id, revision: obra.revision, partida, accion }),
    signal,
  })
  const v = await leerGestion<Vista>(r)
  if (cuentaId() !== cuenta) throw new ErrorGestion(403, 'Cambió la cuenta.')
  if (
    v.id !== obra.id ||
    v.partida !== partida ||
    v.revision !== obra.revision ||
    !Number.isInteger(v.cursor)
  )
    throw new ErrorGestion(409, 'La obra cambió. Vuelve a abrirla desde Mis obras.')
  return v
}

export async function archivo(f: File) {
  if (!f.size || f.size > 2_000_000)
    throw new Error('Selecciona un documento con contenido de hasta 2 MB.')
  const lector = new FileReader()
  const base64 = await new Promise<string>((resolve, reject) => {
    lector.onload = () => resolve(String(lector.result).split(',')[1])
    lector.onerror = () => reject(new Error('No se pudo leer el documento.'))
    lector.readAsDataURL(f)
  })
  return { nombre: f.name, base64 }
}
