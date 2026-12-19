import { useEffect, useRef } from 'react'
import simbolo from './assets/simbolo.svg'
import './glass-reveal.js'

declare global {
  interface Window {
    GlassReveal: {
      mount: (host: HTMLElement, options: Record<string, unknown>) => { dispose(): void }
    }
  }
}

export function Revelado() {
  const host = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const root = host.current!
    const reducir = matchMedia('(prefers-reduced-motion: reduce)')
    let efecto: ReturnType<typeof window.GlassReveal.mount> | undefined
    function limpiar() {
      efecto?.dispose()
      efecto = undefined
      root.replaceChildren()
    }
    function iniciar() {
      limpiar()
      if (reducir.matches) return
      try {
        efecto = window.GlassReveal.mount(root, {
          logo: simbolo,
          background: '#FFFFFF',
          originalColors: true,
          look: 'light',
          loop: false,
          interactive: false,
          tileSize: 440,
          logoScale: 0.8,
          finalScale: 1.08,
          tuning: { startZoom: 2.3, shadow: 2.4 },
        })
      } catch {
        limpiar()
      }
    }
    iniciar()
    reducir.addEventListener('change', iniciar)
    return () => {
      reducir.removeEventListener('change', iniciar)
      limpiar()
    }
  }, [])
  return (
    <aside aria-hidden="true" className="ct-vidrio">
      <div className="ct-sello">
        <img src={simbolo} alt="" />
        <div ref={host} />
      </div>
    </aside>
  )
}
