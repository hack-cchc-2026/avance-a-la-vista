import React, { useLayoutEffect, useRef } from 'react'

// El fundido confirma el cambio de dotación. Solo se pinta el valor recibido.
export function Cifra({ texto, escenario }: { texto: string; escenario: number }) {
  const ultimo = useRef({ texto, escenario })
  const final = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => {
    const previo = ultimo.current
    ultimo.current = { texto, escenario }
    if (
      previo.escenario === escenario ||
      previo.texto === texto ||
      !final.current?.animate ||
      matchMedia('(prefers-reduced-motion: reduce)').matches
    )
      return
    const cambio = final.current.animate([{ opacity: 0.84 }, { opacity: 1 }], {
      duration: 180,
      easing: 'ease-out',
    })
    return () => cambio.cancel()
  }, [texto, escenario])
  return (
    <span className="numero cifra">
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
