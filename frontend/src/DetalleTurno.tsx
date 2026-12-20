import { useId, useRef, useState, type ReactNode } from 'react'
import { I } from './ui'
import './DetalleTurno.css'

// El informe del servidor intercala estados de objetivos con frases verificadas.
// La vista de detalle y la exportación siempre reciben la respuesta original.
export function lectura(texto: string, parcial: boolean, conRespaldo = false) {
  const lineas = texto.split(/\r?\n/).filter(linea =>
    !/^\s*(?:O\d+\s*·|Investigación parcial\. Revisa los resultados por objetivo\.\s*$)/.test(linea))
  const respuesta = lineas.join('\n')
    .replace(/[ \t]*\[E\d+\]/g, '')
    .replace(/^[ \t]+/gm, '')
    .trim()
  if (!respuesta && (conRespaldo || /^\s*O\d+\s*·\s*Con respaldo\b/im.test(texto)))
    return 'Hay información verificada. Abre los detalles para consultar los objetivos con respaldo.'
  if (!respuesta) return 'No pude verificar la respuesta con los antecedentes disponibles.'
  if (parcial && !respuesta.includes('¿') && !/\b(?:falta|pendiente|sin verificar|no pude|no se pudo)\b/i.test(respuesta))
    return respuesta + '\nQueda parte de la consulta sin verificar.'
  return respuesta
}

export function DetalleTurno({ children }: { children: ReactNode }) {
  const [abierto, mostrar] = useState(false)
  const id = useId()
  const boton = useRef<HTMLButtonElement>(null)
  const etiqueta = abierto ? 'Ocultar detalles' : 'Ver detalles'
  return (
    <div className="detalle-turno" onKeyDown={e => {
      if (abierto && e.key === 'Escape') {
        e.stopPropagation()
        mostrar(false)
        boton.current?.focus()
      }
    }}>
      <button type="button" ref={boton} aria-controls={id} aria-expanded={abierto}
        aria-label={etiqueta} title={etiqueta} onClick={() => mostrar(!abierto)}>
        <I name="Info" size={16} />
      </button>
      <div id={id} hidden={!abierto}>{abierto && children}</div>
    </div>
  )
}
