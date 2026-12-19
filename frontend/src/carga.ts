import { solicitarApi, type Panel } from './motor'

type Resumen = {
  utilidad: number
  costo: number
  margen: number
  entrega: string
  atraso: number
  ev: number
  ac: number
  etc: number
  cv: number
  sv: number
  criticas: string[]
  id: string
  meta: number
  optima: string
  refuerzo: number
  extension: number
}

export type Impacto = {
  antes: Resumen
  despues: Resumen
  directo: number
  refuerzo: number
  extension: number
  utilidad: number
  dias: number
}

export type Cambio = {
  campo: 'avance' | 'ac_clp' | 'etc_clp' | 'dias_restantes'
  antes: number | null
  despues: number | null
}

export type Fila = {
  id: string
  archivo: string
  fila: number
  cambios: Cambio[]
  respaldo: string
}

export type Incidencia = { archivo: string; fila: number; detalle: string }

export type Previa = {
  version: number
  leidas: number
  errores: Incidencia[]
  avisos: string[]
  filas: Fila[]
  impacto: Impacto | null
  token?: string
  vence: number
}

export function problemaLote(archivos: File[]): string {
  if (!archivos.length || archivos.length > 5) return 'Selecciona de 1 a 5 archivos por lote.'
  for (const archivo of archivos) {
    if (!/\.(csv|xlsx)$/i.test(archivo.name)) return archivo.name + ' requiere formato CSV o XLSX.'
    if (archivo.size > 2_000_000) return archivo.name + ' supera el máximo de 2 MB por archivo.'
  }
  return archivos.reduce((n, f) => n + f.size, 0) > 4_000_000
    ? 'El lote supera los 4 MB. Reduce el tamaño de los archivos.'
    : ''
}

export function codificar(archivo: File) {
  return new Promise<{ nombre: string; base64: string }>((resolve, reject) => {
    const lector = new FileReader()
    lector.onload = () => {
      const resultado = String(lector.result)
      resolve({ nombre: archivo.name, base64: resultado.slice(resultado.indexOf(',') + 1) })
    }
    lector.onerror = lector.onabort = () =>
      reject(new Error('No se pudo leer ' + archivo.name + '. Vuelve a seleccionar el archivo.'))
    lector.readAsDataURL(archivo)
  })
}

export async function previsualizar(p: Panel, archivos: File[]): Promise<Previa> {
  const problema = problemaLote(archivos)
  if (problema) throw new Error(problema)
  const lote = await Promise.all(archivos.map(codificar))
  // Contar desde el envío evita prolongar la vigencia por el tiempo de respuesta.
  const vence = Date.now() + 15 * 60_000
  const respuesta = await solicitarApi<Omit<Previa, 'vence'>>('/api/previsualizar', {
    version: p.version,
    archivos: lote,
  })
  if (respuesta.version !== p.version)
    throw new Error('409 · El cierre cambió. Revisa el lote de nuevo.')
  if (!respuesta.errores.length && respuesta.filas.length && !(respuesta.token && respuesta.impacto)) {
    throw new Error('El motor no entregó una vista previa completa. Revisa el lote de nuevo.')
  }
  return { ...respuesta, vence }
}

export const muestras = [
  {
    texto: '01 + 02 + 03',
    nombre: 'Carga múltiple',
    descripcion: 'Avance, costo y plazo',
    archivos: ['01_avance.csv', '02_costo.xlsx', '03_plazo.csv'],
  },
  {
    texto: 'P019',
    nombre: 'Costo pendiente',
    descripcion: 'Una partida sanitaria',
    archivos: ['P019.csv'],
  },
  {
    texto: '04',
    nombre: 'Cambio de ruta',
    descripcion: 'Restricción de P040',
    archivos: ['04_ruta.xlsx'],
  },
  {
    texto: '06',
    nombre: 'Recuperar plazo',
    descripcion: 'Oferta para acortar el montaje',
    archivos: ['06_recuperar.xlsx'],
  },
  {
    texto: '99',
    nombre: 'Errores de carga',
    descripcion: 'Cuatro filas por corregir',
    archivos: ['99_errores.csv'],
  },
]

export function ejemplo(nombres: string[], signal: AbortSignal) {
  return Promise.all(
    nombres.map(async (nombre) => {
      if (nombre === 'P019.csv') {
        return new File(['partida_id,etc_clp\nP019,1755239\n'], nombre, { type: 'text/csv' })
      }
      const r = await fetch('/ejemplos/' + encodeURIComponent(nombre), { signal, redirect: 'error' })
      if (!r.ok) throw new Error('Ejemplo no disponible')
      const blob = await r.blob()
      return new File([blob], nombre, { type: blob.type })
    }),
  )
}
