import { Nombre } from './Nombres'
import { useId, useRef, useState, type ReactNode } from 'react'
import { I } from './ui'
import type { ResultadoChat } from './chat'
import './DetalleTurno.css'

type Verificacion = {
  parcial?: ResultadoChat['parcial'] | null
  suficiencia?: ResultadoChat['suficiencia']
}

// Una pregunta o un importe válido pueden convivir con otra cita que falló.
export function avisoVerificacion(turno?: Verificacion) {
  if (turno?.parcial === 'cita_invalida') return 'No se pudieron verificar todas las citas'
  if (turno?.suficiencia?.some(m => m.estado === 'solo_cita')) return 'Hay interpretaciones sin verificar'
}

// Un código como O1 también puede ser una partida. Solo retirar el estado exacto del plan.
export function paraLectura(texto: string, turno: Verificacion) {
  const estados = new Set(turno.suficiencia?.flatMap(m =>
    [m.id + ' · ' + m.detalle, m.detalle + ' para ' + m.id + '.']))
  return {
    texto: texto.split(/\r?\n/).filter(linea =>
      !estados.has(linea.replace(/[ \t]*\[E\d+\]/g, '').trim())).join('\n'),
    parcial: avisoVerificacion(turno) || turno.parcial === 'partida_ausente' ? undefined : turno.parcial ?? undefined,
    suficiencia: turno.suficiencia,
  }
}

// El informe del servidor intercala estados de objetivos con frases verificadas.
// La vista de detalle y la exportación siempre reciben la respuesta original.
export function lectura(texto: string, parcial: boolean, conRespaldo = false) {
  const lineas = texto.split(/\r?\n/).filter(linea =>
    !/^\s*Investigación parcial\. Revisa los resultados por objetivo\.\s*$/.test(linea))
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

export function ObjetivosTurno({ turno, referencia }: {
  turno: Verificacion
  referencia?: (ref: string) => ReactNode
}) {
  const metas = turno.suficiencia
  if (!metas?.length) return null
  const confirmadas = metas.filter(m => m.estado === 'confirmada').length
  const consultaPendiente = turno.parcial === 'fuentes' && confirmadas === metas.length
  return (
    <details className="ch-objetivos" open={!!turno.parcial || confirmadas < metas.length}>
      <summary>
        {consultaPendiente ? 'Objetivos del plan con respaldo' : 'Objetivos con respaldo'} ({confirmadas} de {metas.length})
        <I name="ChevronDown" size={16} />
      </summary>
      {metas.map(m => (
        <p key={m.id}><strong>[{m.id}] <Nombre>{m.objetivo}</Nombre></strong><br />
          <Nombre>{m.detalle}</Nombre>{m.referencias.map(ref => (
            <span key={ref}> {referencia ? referencia(ref) : '[' + ref + ']'}</span>
          ))}
        </p>
      ))}
    </details>
  )
}

export function DetalleTurno({ turno, children, avisoExterno }: {
  turno: Verificacion; children: ReactNode; avisoExterno?: string
}) {
  const [abierto, mostrar] = useState(false)
  const id = useId()
  const aviso = !avisoExterno && avisoVerificacion(turno)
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
        aria-describedby={avisoExterno ?? (aviso ? id + '-aviso' : undefined)}
        aria-label={etiqueta} title={etiqueta} onClick={() => mostrar(!abierto)}>
        <I name="Info" size={16} />
      </button>
      {aviso && <small id={id + '-aviso'}>{aviso}</small>}
      <div id={id} hidden={!abierto}>{abierto && children}</div>
    </div>
  )
}
