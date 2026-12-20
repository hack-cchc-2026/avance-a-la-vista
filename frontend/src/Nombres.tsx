import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { I } from './ui'
import type { Partida } from './tipos'

type Ficha = Pick<Partida, 'id' | 'actividad' | 'zona'> | { codigo: string; actividad: string }
const hitos = new Map([
  ['FAB123', 'Fabricación'], ['PRU123', 'Pruebas'], ['RECEP', 'Recepción'],
])
const mayuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

function nombrePartida(f: Ficha) {
  if ('codigo' in f) return { id: f.codigo, actividad: f.actividad, nombre: f.actividad, corto: f.actividad }
  const { id } = f
  const sector = f.zona?.replace(/^Z[1-6] \((.+)\)$/, '$1')
  let actividad = f.actividad
  if (id === 'P165' || id === 'P123') actividad = actividad.replace(/ \d+$/, '')
  if (id === 'P165' && actividad === 'Estructuras y elementos metálicos') actividad = 'Estructura metálica'
  const ubicacion = !sector ? '' : sector.startsWith('Bloque ') ? ' del ' + sector : ' de ' + sector
  const articulo = id === 'P123' ? 'el ' : 'la '
  const corto = id === 'P165' || id === 'P123' ? articulo + actividad.toLowerCase() : actividad
  return { id, actividad, nombre: actividad + ubicacion, corto }
}

// Un conjunto de menciones por bloque, nunca compartido entre mensajes o entre obras.
function crearNombres(partidas: readonly Ficha[], demo: boolean) {
  const catalogo = new Map(partidas.map(f => {
    const item = nombrePartida(f)
    return [item.id, item] as const
  }))
  // Un identificador compuesto y una cita [E1] se conservan íntegros.
  const patron = /\(([\p{L}\p{N}_-]+)\)|(?<![\p{L}\p{N}_-])(?:(?:Recepción|Entrega) H05|[\p{L}\p{N}_]+(?:-[\p{L}\p{N}_]+)*)(?![\p{L}\p{N}_-])/gu
  return (texto: string, mencionadas: string[] = [], sugerencia = false) => {
    const vistas = new Set(mencionadas)
    return texto.replace(patron, (original, parentesis, pos) => {
      const id = parentesis ?? original
      if (demo && id.endsWith(' H05')) return 'Entrega de la obra'
      const f = catalogo.get(id)
      if (!f && !(demo && (id === 'H05' || hitos.has(id)))) return original
      if (/^E\d+$/.test(id) && texto[pos - 1] === '[' && texto[pos + id.length] === ']') return original
      const antes = texto.slice(0, pos).replace(/\*\*/g, '')
      const inicio = /(?:^|[.!?\n])\s*(?:[-•] )?$/.test(antes)
      if (demo && id === 'H05') return inicio ? 'La entrega de la obra' : 'la entrega de la obra'
      if (demo && hitos.has(id)) return hitos.get(id)!
      if (!f) return original
      const repetida = vistas.has(id)
      vistas.add(id)
      if (parentesis) {
        const prefijo = antes.trimEnd().toLowerCase()
        if ([f.nombre, f.corto, f.actividad].some(n => prefijo.endsWith(n.toLowerCase()))) return original
      }
      // En una recomendación de refuerzo se lee «Reforzar la estructura metálica».
      // Las preguntas conservan la primera mención con su código.
      if (demo && !sugerencia && id === 'P165' && /\breforzar $/i.test(antes) && texto.includes('H05')) return f.corto
      if (repetida) return inicio ? mayuscula(f.corto) : f.corto
      return f.nombre + ' (' + id + ')'
    })
  }
}

const Contexto = createContext<ReturnType<typeof crearNombres>>(texto => texto)
export const useNombres = () => useContext(Contexto)

export function Nombres({ partidas, demo = false, children }: {
  partidas: readonly Ficha[]; demo?: boolean; children: ReactNode
}) {
  const formato = useMemo(() => crearNombres(partidas, demo), [partidas, demo])
  return <Contexto.Provider value={formato}>{children}</Contexto.Provider>
}

export function Nombre({ children }: { children: string }) {
  return <>{useNombres()(children)}</>
}

// El select nativo mantiene el teclado, el lector de pantalla y los valores del formulario.
// La etiqueta visible puede ocupar varias líneas incluso en un teléfono estrecho.
export function SelectorPartida({ ids, valor, elegir, bloqueado, vacio, permitirVacio, name }: {
  ids: string[]
  valor: string
  elegir: (id: string) => void
  bloqueado: boolean
  vacio?: string
  permitirVacio?: boolean
  name?: string
}) {
  const nombres = useNombres()
  return (
    <span className="selector-partida">
      <span aria-hidden="true">{valor ? nombres(valor) : vacio}</span>
      <I name="ChevronDown" size={16} />
      <select name={name} value={valor} onChange={e => elegir(e.target.value)} disabled={bloqueado}>
        {vacio && <option value="" disabled={!permitirVacio}>{vacio}</option>}
        {ids.map(id => <option key={id} value={id}>{nombres(id)}</option>)}
      </select>
    </span>
  )
}
