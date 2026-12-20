export interface Partida {
  id: string
  actividad: string
  zona: string
  ubicacion?: string
  unidad: string
  avance: number
  total: number
  ac: number
  etc: number
  holgura: number | null
  dias_restantes: number | null
  manual: number | null
  critica: boolean
  fuentes: string[]
  estado: 'En ejecución' | 'Terminada' | 'Por iniciar' | 'Por recalcular'
}
