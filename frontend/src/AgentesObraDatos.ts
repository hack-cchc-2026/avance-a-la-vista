import type { Obra } from './carteraDatos'
import { ErrorGestion } from './carteraDatos'
import { fetchPanel } from './sesion'

type Base = { id: number; revision: number; autor: string; verificada: boolean }
export type Acta = Base & {
  tipo: 'acta'
  nombre: string
  fragmentos: Record<string, { origen: string; texto: string }>
  datos: {
    corte: string
    hechos: unknown[]
    diferencias: { anterior: number; ref_anterior: string; ref: string }[]
  }
}
type Promesa = Base & {
  tipo: 'promesa'
  responsable: string
  evidencia: string
  datos: { meta: string; inicio: string }
}
export type Registro =
  | Acta
  | Promesa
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
  cursor: number
  pendientes: number
  registros: Registro[]
  abierta: Promesa | null
  indice: {
    verificadas: number
    cumplidas: number
    aviso: string
    emision?: { indice: number | null; aviso: string }
  }
  roles: Record<string, string>
  gemelos: Record<string, string>
  alertas: { rol: string; detalle: string; paso: string }[]
  proveedores: { id: string; modelo: string }[]
  chat: {
    pregunta: string
    proveedor: string
    revision: number
    cursor: number
    conclusion: string
    siguiente: string
    pasos: { rol: string; dato: string }[]
    llamadas: { modelo: string; tokens: number }[]
  }[]
}

export async function consultar(
  obra: Pick<Obra, 'id' | 'revision'>,
  partida: string,
  accion: string,
  datos: object = {},
  signal?: AbortSignal,
) {
  const r = await fetchPanel('/api/gestion/agentes', {
    method: 'POST',
    credentials: 'same-origin',
    redirect: 'error',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...datos, id: obra.id, revision: obra.revision, partida, accion }),
    signal,
  })
  const v = await r.json()
  if (!r.ok) throw new ErrorGestion(r.status, v.error || 'No se pudo consultar la obra.')
  if (
    v.id !== obra.id ||
    v.partida !== partida ||
    v.revision !== obra.revision ||
    !Number.isInteger(v.cursor)
  )
    throw new ErrorGestion(409, 'La obra cambió. Vuelve a abrirla desde Mis obras.')
  return v as Vista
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
