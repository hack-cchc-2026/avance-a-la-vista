import { useSyncExternalStore } from 'react'
import { I } from './ui'

type Tema = 'light' | 'dark'
type Preferencia = Tema | 'system'

declare global {
  interface Window {
    temaOdinia?: {
      actual(): Tema
      preferencia(): Preferencia
      elegir(valor: Preferencia): void
      alternar(): void
      suscribir(actualizar: () => void): () => void
    }
  }
}

const tema = window.temaOdinia
// Una interrupción al descargar /tema.js no debe impedir el acceso a las obras.
const sinSuscripcion = () => () => {}
const claro = () => 'light' as const

export function useTemaOscuro() {
  return useSyncExternalStore(tema?.suscribir ?? sinSuscripcion, tema?.actual ?? claro) === 'dark'
}

export function BotonTema() {
  const oscuro = useTemaOscuro()
  if (!tema) return null
  const accion = oscuro ? 'Activar modo claro' : 'Activar modo oscuro'
  return (
    <button type="button" className="boton-tema" aria-label={accion} title={accion} onClick={tema.alternar}>
      <I name={oscuro ? 'Sun' : 'Moon'} size={19} />
    </button>
  )
}

export function PreferenciaTema() {
  const preferencia = useSyncExternalStore(tema?.suscribir ?? sinSuscripcion, tema?.preferencia ?? claro)
  if (!tema) return null
  return (
    <label className="ct-campo">
      Apariencia en este navegador
      <select
        value={preferencia}
        onChange={e => {
          // La apariencia se guarda al instante, fuera del flujo de cambio de contraseña.
          e.stopPropagation()
          tema.elegir(e.target.value as Preferencia)
        }}
      >
        <option value="system">Seguir al sistema</option>
        <option value="light">Claro</option>
        <option value="dark">Oscuro</option>
      </select>
    </label>
  )
}
