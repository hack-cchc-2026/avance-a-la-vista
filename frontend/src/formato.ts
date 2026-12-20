const clp = new Intl.NumberFormat('es-CL')
export const pesos = (n: number) => (n < 0 ? '−$' : '$') + clp.format(Math.abs(n))
export const pesosConSigno = (n: number) => (n > 0 ? '+' : '') + pesos(n)
export const numero = (n: number) => clp.format(n)
const meses = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
export function fecha(s: string, anio = false) {
  const [y, m, d] = s.slice(0, 10).split('-')
  return Number(d) + ' ' + meses[Number(m) - 1] + (anio ? ' ' + y : '')
}
export const retraso = (n: number) =>
  n === 0 ? 'En fecha' : n === 1 ? '1 día de atraso' : n + ' días de atraso'

// Respeta los puntos de miles de los importes CLP que ya formateó el motor.
export function textoLocal(texto: string) {
  return texto
    .replace(/\b\d{4}-\d{2}-\d{2}\b/g, (f) => fecha(f, true))
    .replace(/\bm2\b/g, 'm²')
    .replace(/\bm3\b/g, 'm³')
    .replace(
      /\$[\d.]+|(\d+)\.(\d+)(?=\s*(?:m²|m³|kg|m|L|un|saco|global|h\/m²|%|\/100)(?:[.,)\s]|$))/g,
      (dato, entero, decimal) => (dato.startsWith('$') ? dato : entero + ',' + decimal),
    )
}

// Los diagnósticos del proveedor no forman parte de la interfaz ni del historial exportado.
export function mensajePublico(mensaje: string) {
  return /deepseek|\bflash\b|openai|api[_ -]?key|traceback|https?:\/\//i.test(mensaje)
    ? 'El servicio no pudo completar la consulta. Revisa los datos y vuelve a intentarlo.'
    : mensaje
}
