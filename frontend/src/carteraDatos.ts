import { mensajePublico } from './formato'
import { fetchPanel } from './sesion'

export type Cuenta = {
  id: number
  revision: number
  nombre: string
  usuario: string
  rol: 'lector' | 'editor' | 'administrador'
  activa: boolean
  obras: number[]
}

export type PartidaObra = {
  codigo: string
  actividad: string
  unidad: string
  cantidad: number
  precio: number
  avance: number
  real: number
  pendiente: number
  dias: number
  desfase?: number
  pre: string[]
}

export type Ficha = {
  nombre: string
  ubicacion: string
  responsable: string
  inicio: string
  termino: string
  contrato: number
  generales: number
  partidas: PartidaObra[]
}

export type Calculada = Omit<Ficha, 'partidas'> & {
  partidas: (PartidaObra & { inicio: string; fin: string; holgura: number })[]
  avance_pct: number | null
  presupuesto: number
  costo: number
  utilidad: number
  entrega: string | null
  atraso: number
}

export type Obra = Calculada & {
  partidas_con_ofertas?: string[]
  partidas_con_promesas?: string[]
  cchc?: import('./ImportarCChC').BaseCChC
  semanal: boolean
  sintetico: boolean
  abiertos: string[]
  verificadas: number
  cumplidas: number
  id: number
  revision: number
  archivada: boolean
  historial: {
    revision: number
    autor: string
    accion: 'guardar' | 'archivar' | 'restaurar'
    fecha: string
  }[]
}

export type CarteraActiva = {
  inicial?: false
  yo: Cuenta
  obras: Obra[]
  usuarios: Cuenta[]
  demo: boolean
}

type Ruta =
  | 'ia'
  | 'registro'
  | 'entrar'
  | 'clave'
  | 'usuario'
  | 'demo'
  | 'calcular'
  | 'obra'
  | 'ofertas'
  | 'semanal'
  | 'evolucion'
  | 'ejecutivo'
  | 'simular'
  | 'decision'
  | 'cchc'
export class ErrorGestion extends Error {
  constructor(
    public codigo: number,
    mensaje: string
  ) {
    super(mensajePublico(mensaje))
  }
}

export async function gestionar<T = { ok: boolean }>(ruta: Ruta, datos: object) {
  const respuesta = await fetchPanel('/api/gestion/' + ruta, {
    signal: AbortSignal.timeout(30000),
    method: 'POST',
    mode: 'same-origin',
    credentials: 'same-origin',
    redirect: 'error',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  })
  return leerGestion<T>(respuesta)
}

export async function leerGestion<T>(respuesta: Response): Promise<T> {
  const fallo = respuesta.status >= 500
    ? 'El servidor no pudo confirmar la operación. Revisa el resultado antes de volver a intentarlo.'
    : 'El servidor envió una respuesta inesperada. Vuelve a consultar.'
  let contenido
  try {
    contenido = await respuesta.json()
  } catch (e) {
    if (!(e instanceof SyntaxError)) throw e
    throw new ErrorGestion(respuesta.status, fallo)
  }
  if (!respuesta.ok || !contenido || typeof contenido !== 'object' || Array.isArray(contenido))
    throw new ErrorGestion(
      respuesta.status,
      !respuesta.ok && typeof contenido?.error === 'string' && contenido.error || fallo
    )
  return contenido as T
}

export type Ejecutar = (accion: () => Promise<void>) => void
