export const vistas = {
  Resumen: 'LayoutDashboard',
  Análisis: 'ChartNoAxesCombined',
  Controller: 'Scan',
  Gemelos: 'Box',
  Partidas: 'Layers',
  Importar: 'CloudUpload',
  Decisión: 'GitFork',
  Promesas: 'ClipboardCheck',
  Archivo: 'FolderOpen',
  Bitácora: 'History',
} as const
export type Vista = keyof typeof vistas
export type Seccion = Vista | 'Chat'
export const nombreAgente = 'Odin Agent'
export const grupos: [string, Seccion[]][] = [
  ['Obra', ['Resumen', 'Chat', 'Análisis', 'Partidas', 'Importar']],
  ['Operación', ['Controller', 'Gemelos', 'Decisión']],
  ['Seguimiento', ['Promesas', 'Archivo', 'Bitácora']],
]
export function nombreVista(v: Seccion) {
  return v === 'Resumen' ? 'Hoy' : v === 'Chat' ? nombreAgente : v
}
