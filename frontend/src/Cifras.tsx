import React, { useLayoutEffect, useRef } from 'react'

// El giro saluda a quien vuelve al panel tras una ausencia larga. No acompaña cada visita.
const AUSENCIA = 4 * 60 * 60 * 1000
function anotarVisita(panel: string) {
  try {
    const clave = 'odinia-visita-' + panel
    const ultima = localStorage.getItem(clave)
    const ahora = Date.now()
    localStorage.setItem(clave, String(ahora))
    return ultima === null || ahora - Number(ultima) >= AUSENCIA
  } catch {
    // Sin almacenamiento no hay saludo.
    return false
  }
}

// Los rodillos son decorativos: el texto accesible y copiable es siempre el valor recibido.
// Cada dígito gira en su columna durante cerca de un segundo y se detiene en el valor real.
function rodar(caja: HTMLElement, final: HTMLElement, giro: AbortController) {
  const nodo = final.firstChild
  if (!(nodo instanceof Text)) return giro.abort()
  const texto = nodo.data
  const origen = caja.getBoundingClientRect()
  const capa = document.createElement('span')
  capa.className = 'cifra-capa'
  capa.setAttribute('aria-hidden', 'true')
  const rango = document.createRange()
  const giros: [HTMLElement, number][] = []
  ;[...texto].forEach((c, i) => {
    if (!c.trim()) return
    rango.setStart(nodo, i)
    rango.setEnd(nodo, i + 1)
    const r = rango.getBoundingClientRect()
    const celda = document.createElement('span')
    celda.style.cssText = `left:${r.left - origen.left}px;top:${r.top - origen.top}px;height:${r.height}px;line-height:${r.height}px`
    if (/\d/.test(c)) {
      const rueda = document.createElement('i')
      giros.push([rueda, +c])
      celda.append(rueda)
    } else celda.dataset.c = c
    capa.append(celda)
  })
  caja.append(capa)
  const total = 620 + giros.length * 55
  const animaciones = giros.map(([rueda, a], i) =>
    rueda.animate(
      [
        { transform: 'translateY(0)' },
        { transform: `translateY(${-(a + 10)}lh)` },
      ],
      { duration: 620 + i * 55, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'both' },
    ),
  )
  const oculto = final.animate([{ opacity: 0 }, { opacity: 0 }], { duration: total, fill: 'both' })
  giro.signal.addEventListener(
    'abort',
    () => {
      capa.remove()
      oculto.cancel()
      animaciones.forEach((a) => a.cancel())
    },
    { once: true },
  )
  oculto.onfinish = () => giro.abort()
}

// Sin `panel`, la cifra solo confirma el cambio de dotación con un fundido breve.
export function Cifra({
  texto,
  escenario,
  panel,
  cierre,
  respaldado = true,
}: {
  texto: string
  escenario: number
  panel?: string
  cierre?: number
  respaldado?: boolean
}) {
  const ultimo = useRef({ texto, escenario, respaldado })
  const giro = useRef<AbortController | null>(null)
  const caja = useRef<HTMLSpanElement>(null)
  const final = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => {
    const previo = ultimo.current
    ultimo.current = { texto, escenario, respaldado }
    // Un cierre nuevo sustituye el giro antes de pintar, sin encadenar otro efecto.
    if (giro.current && !giro.current.signal.aborted) {
      giro.current.abort()
      return
    }
    const reducir = matchMedia('(prefers-reduced-motion: reduce)')
    if (
      previo.escenario === escenario ||
      previo.texto === texto ||
      !final.current?.animate ||
      document.hidden ||
      reducir.matches ||
      !final.current.getClientRects().length
    )
      return
    const cambio = final.current.animate([{ opacity: 0.84 }, { opacity: 1 }], {
      duration: 180,
      easing: 'ease-out',
    })
    const cancelar = () => cambio.cancel()
    reducir.addEventListener('change', cancelar)
    return () => {
      reducir.removeEventListener('change', cancelar)
      cancelar()
    }
  }, [texto, escenario, cierre, respaldado])
  useLayoutEffect(() => {
    if (!panel) return
    const reducir = matchMedia('(prefers-reduced-motion: reduce)')
    const cancelar = () => giro.current?.abort()
    const llegar = () => {
      if (!anotarVisita(panel) || !ultimo.current.respaldado || reducir.matches) return
      const actual = new AbortController()
      giro.current = actual
      // Una espera de fuentes anterior nunca puede pintar sobre otra visita o cierre.
      void document.fonts.ready.then(() => {
        if (actual.signal.aborted) return
        if (
          document.hidden ||
          reducir.matches ||
          !caja.current?.getClientRects().length ||
          !final.current?.animate
        )
          return actual.abort()
        rodar(caja.current, final.current, actual)
      })
    }
    const alternar = () => {
      cancelar()
      if (document.hidden) anotarVisita(panel)
      else llegar()
    }
    if (!document.hidden) llegar()
    document.addEventListener('visibilitychange', alternar)
    reducir.addEventListener('change', cancelar)
    return () => {
      cancelar()
      document.removeEventListener('visibilitychange', alternar)
      reducir.removeEventListener('change', cancelar)
      if (!document.hidden) anotarVisita(panel)
    }
  }, [panel])
  return (
    <span ref={caja} className="numero cifra">
      <span ref={final} className="cifra-final">
        {texto}
      </span>
    </span>
  )
}

// Aísla los importes sin alterar la tipografía ni el texto de la oración.
export function ConMontos({ texto }: { texto: string }) {
  const partes = texto.split(/([+−-]?\$\d+(?:\.\d{3})*|[+−-]?\d+(?:,\d+)?\s?%)/g)
  return (
    <>
      {partes.map((s, i) =>
        i % 2 ? (
          <bdi className="monto-en-texto" key={i}>
            {s}
          </bdi>
        ) : (
          s
        ),
      )}
    </>
  )
}
