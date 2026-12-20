import type { Ficha } from './carteraDatos'

export function siguienteCodigo(form: HTMLFormElement) {
  const usados = new Set(Array.from(form.querySelectorAll<HTMLInputElement>('input[name=codigo]'),
    campo => campo.value.toUpperCase()))
  let n = 1
  while (usados.has('P' + String(n).padStart(2, '0'))) n++
  return 'P' + String(n).padStart(2, '0')
}

// Señalar la primera fila que se puede corregir antes de enviar la ficha al servidor.
export function problemaFicha(obra: Ficha) {
  if (obra.nombre.trim().length < 2) return { campo: 'nombre', mensaje: 'Escribe al menos dos caracteres.' }
  if (obra.termino < obra.inicio) return { campo: 'termino', mensaje: 'El término es anterior al inicio.' }

  const indices = new Map<string, number>()
  const red = obra.partidas.map(p => p.pre.map(c => c.toUpperCase()))
  for (const [fila, p] of obra.partidas.entries()) {
    const codigo = p.codigo.toUpperCase()
    if (indices.has(codigo)) return { fila, campo: 'codigo', mensaje: 'El código ' + codigo + ' ya está en uso.' }
    indices.set(codigo, fila)
    if (!p.actividad.trim()) return { fila, campo: 'actividad', mensaje: 'Indica la actividad.' }
    if (!p.unidad.trim()) return { fila, campo: 'unidad', mensaje: 'Indica la unidad.' }
    if (p.avance > p.cantidad) return { fila, campo: 'avance', mensaje: 'El avance supera la cantidad de ' + p.cantidad + '.' }
    if (p.precio * p.cantidad > 1e15) return { fila, campo: 'precio', mensaje: 'El presupuesto de la partida supera el máximo admitido.' }
  }
  const visitadas = new Set<number>()
  const ruta = new Set<number>()
  function revisar(fila: number): { fila: number; campo: string; mensaje: string } | undefined {
    if (visitadas.has(fila)) return
    ruta.add(fila)
    for (const codigo of red[fila]) {
      const anterior = indices.get(codigo)
      if (anterior === undefined) return { fila, campo: 'pre', mensaje: 'Predecesora inexistente. Revisa el código ' + codigo + '.' }
      if (ruta.has(anterior)) return { fila, campo: 'pre', mensaje: 'La relación con ' + codigo + ' crea un ciclo.' }
      const error = revisar(anterior)
      if (error) return error
    }
    ruta.delete(fila)
    visitadas.add(fila)
  }
  for (const fila of red.keys()) {
    const error = revisar(fila)
    if (error) return error
  }
}
