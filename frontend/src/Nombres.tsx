import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { I } from './ui'
import type { Partida } from './tipos'
import type { NombresObra } from './motor'

type Ficha = Pick<Partida, 'id' | 'actividad' | 'ubicacion'> | { codigo: string; actividad: string }
const mayuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

// Nombre y ubicación vienen de los datos de la obra. No definirlos aquí.
export function nombrePartida(f: Pick<Partida, 'actividad' | 'ubicacion'>) {
  return f.actividad + (f.ubicacion ? ' ' + f.ubicacion : '')
}

function crearNombres(partidas: readonly Ficha[], datos?: NombresObra) {
  const catalogo = new Map(partidas.map(f => {
    const id = 'codigo' in f ? f.codigo : f.id
    const nombre = 'codigo' in f ? f.actividad : nombrePartida(f)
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
      const hito = datos?.[id.replace(/^(?:Recepción|Entrega) /, '')]
      if (hito && id.includes(' ')) return hito.nombre
      if (texto[pos - 1] === '[' && texto[pos + id.length] === ']') return id
      const antes = texto.slice(0, pos).replace(/\*\*/g, '')
      const inicio = /(?:^|[.!?\n])\s*(?:[-•] )?$/.test(antes)
      if (hito?.tipo === 'hito') {
        if (id !== 'H05' || texto === id) return hito.nombre
        return inicio ? mayuscula(hito.en_frase) : hito.en_frase
      }
      const f = catalogo.get(id)
      if (!f) return id
      const repetida = vistas.has(id)
      vistas.add(id)
      if (datos && (breve || repetida)) return f.actividad
      return f.nombre
    })
  }
}

// Partida con ofertas de refuerzo, informada por el motor.
const ContextoFrente = createContext('')
export const useFrente = () => useContext(ContextoFrente)
export function Frente() {
  return <>{useNombres()(useFrente())}</>
}

const Contexto = createContext<ReturnType<typeof crearNombres>>(texto => texto)
export const useNombres = () => useContext(Contexto)

export function Nombres({ partidas, datos, frente = '', children }: {
  partidas: readonly Ficha[]; datos?: NombresObra; frente?: string; children: ReactNode
}) {
  const formato = useMemo(() => crearNombres(partidas, datos), [partidas, datos])
  return (
    <Contexto.Provider value={formato}>
      <ContextoFrente.Provider value={frente}>{children}</ContextoFrente.Provider>
    </Contexto.Provider>
  )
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
