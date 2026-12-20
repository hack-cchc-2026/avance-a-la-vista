import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { I } from './ui'
import type { Partida } from './tipos'

type Ficha = Pick<Partida, 'id' | 'actividad' | 'zona'> | { codigo: string; actividad: string }
const hitos = new Map([
  ['FAB123', 'Fabricación'], ['PRU123', 'Pruebas'], ['RECEP', 'Recepción'],
])
const mayuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

const demoPartidas = new Map([
  ['P165', 'Estructura metálica del Bloque D'],
  ['P123', 'Montaje de equipos del Bloque D'],
  ['P063', 'Fachada del Bloque D'],
  ['P033', 'Moldajes del Bloque D'],
  ['P008', 'Estructura metálica del Bloque C'],
  ['P019', 'Instalación sanitaria del Bloque B'],
  ['P040', 'Pavimentos de servicios comunes'],
])

export function nombreDemo(f: Pick<Partida, 'id' | 'actividad' | 'zona'>) {
  const sector = f.zona?.replace(/^Z\d+ \((.+)\)$/, '$1')
  const ubicacion = !sector ? '' : sector.startsWith('Bloque ') ? ' del ' + sector : ' de ' + sector
  return demoPartidas.get(f.id) ?? f.actividad + ubicacion
}

function crearNombres(partidas: readonly Ficha[], demo: boolean) {
  const catalogo = new Map(partidas.map(f => {
    const id = 'codigo' in f ? f.codigo : f.id
    const nombre = 'codigo' in f ? f.actividad : nombreDemo(f)
    return [id, { nombre, actividad: f.actividad }] as const
  }))
  // No dividir identificadores compuestos ni sustituir las referencias de evidencia.
  const patron = /(?<![\p{L}\p{N}_-])(?:(?:Recepción|Entrega) H05|[\p{L}\p{N}_]+(?:-[\p{L}\p{N}_]+)*)(?![\p{L}\p{N}_-])/gu
  return (texto: string, mencionadas: string[] = [], breve = false) => {
    const vistas = new Set(mencionadas)
    // El servidor puede presentar el nombre de origen seguido del código.
    if (texto.includes('(')) {
      for (const [, id] of texto.matchAll(/\(([\w-]+)\)/g)) {
        const f = catalogo.get(id)
        if (!f) continue
        for (const nombre of [f.nombre, f.actividad]) {
          texto = texto.split(nombre + ' (' + id + ')').join(id)
        }
        texto = texto.split('(' + id + ')').join(id)
      }
    }
    return texto.replace(patron, (id, pos) => {
      if (demo && id.endsWith(' H05')) return 'Entrega final de la obra'
      if (texto[pos - 1] === '[' && texto[pos + id.length] === ']') return id
      const antes = texto.slice(0, pos).replace(/\*\*/g, '')
      const inicio = /(?:^|[.!?\n])\s*(?:[-•] )?$/.test(antes)
      if (demo && id === 'H05') {
        if (texto === id) return 'Entrega final de la obra'
        const entrega = texto.slice(pos + 3).startsWith(' se proyecta') ? 'la entrega final' : 'la entrega final de la obra'
        return inicio ? mayuscula(entrega) : entrega
      }
      if (demo && hitos.has(id)) return hitos.get(id)!
      const f = catalogo.get(id)
      if (!f) return id
      if (demo && breve && demoPartidas.has(id)) return f.nombre.replace(/ del Bloque [A-D]$| de servicios comunes$/, '')
      const repetida = vistas.has(id)
      vistas.add(id)
      if (demo && (id === 'P165' || id === 'P123') && (repetida || /(?:reforzar|pasar de \d+ a \d+ personas en) $/i.test(antes))) {
        const corto = id === 'P165' ? 'la estructura metálica' : 'el montaje de equipos'
        return inicio ? mayuscula(corto) : corto
      }
      return f.nombre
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
