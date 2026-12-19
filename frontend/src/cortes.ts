import { fecha, numero, pesos } from './formato'

export type Alerta = {
  tipo: 'margen' | 'plazo' | 'ruta' | 'contrato'
  estado: 'deterioro' | 'mejora' | 'cambio'
  titulo: string
  antes: number | string | string[]
  despues: number | string | string[]
  motivo: string
  seguidos: number
  inicio: string
}
export type Corte = {
  fecha: string
  revision: number
  origen: string
  entrega: string
  termino: string
  atraso: number
  costo: number
  utilidad: number
  avance: number | null
  margen: number | null
  criticas: string[]
  cambio?: {
    margen: number | null
    utilidad: number
    dias: number
    costo: number
    avance: number | null
  }
  analisis?: { id: number; desde?: string; alertas: Alerta[]; faltantes: string[] }
  fuentes: { id: number; partida: string; grail: boolean }[]
}
export type Escenario = 'margen' | 'ruta' | 'recuperacion'
export type Serie = {
  cortes: Corte[]
  siguiente?: string | null
  escenario?: Escenario
  vigente?: boolean
}
export type Medida = 'utilidad' | 'margen' | 'entrega'
export const porcentaje = (n: number | null) => (n === null ? 'Sin base' : numero(n) + ' %')
export function valor(c: Corte, m: Medida) {
  if (m === 'utilidad') return pesos(c.utilidad)
  if (m === 'margen') return porcentaje(c.margen)
  return fecha(c.entrega, true)
}
export function variacion(c: Corte, m: Medida) {
  const cambio = c.cambio
  if (!cambio) return 'Primer corte'
  const n = m === 'entrega' ? cambio.dias : cambio[m]
  if (n === null) return 'Sin base comparable'
  if (n === 0) return 'Sin variación'
  const texto =
    m === 'utilidad'
      ? pesos(n)
      : numero(n) + (m === 'margen' ? ' pp' : Math.abs(n) === 1 ? ' día' : ' días')
  return (n > 0 ? '+' : '') + texto
}
