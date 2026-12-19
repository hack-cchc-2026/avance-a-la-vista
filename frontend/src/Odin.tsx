import React, { useEffect, useState } from 'react'
import { type Panel, solicitarApi } from './motor'
import { fecha, pesos } from './formato'

type Registro = {
  version: number
  evento: string
  escenario: string
  entrega: string
  utilidad: number
  criticas: string[]
  partidas: string[]
  observacion: string
  categoria: string
}
type MemoriaLocal = { version: number; ensayo: number; pendientes: number; antecedentes: Registro[] }

export function Memoria({ p }: { p: Panel }) {
  const [datos, leer] = useState<MemoriaLocal | null>(null)
  const [intento, reintentar] = useState(0)
  const [error, fallo] = useState('')
  useEffect(() => {
    let vigente = true,
      temporizador = 0,
      consultas = 0
    leer(null)
    fallo('')
    async function actualizar() {
      try {
        const r = await solicitarApi<MemoriaLocal>('/api/memoria')
        if (!vigente) return
        if (r.version !== p.version || r.ensayo !== p.estado.ronda)
          throw new Error('La versión cambió. Actualiza la página para revisar el nuevo cierre.')
        if (!r.pendientes) {
          const ultima = r.antecedentes[0]
          if (
            !ultima ||
            ultima.version !== p.version ||
            ultima.entrega !== p.activo.entrega ||
            ultima.utilidad !== p.activo.utilidad ||
            JSON.stringify(ultima.criticas) !== JSON.stringify(p.criticas) ||
            r.antecedentes.some(
              (a) =>
                !a.observacion ||
                a.categoria !==
                  [p.calculo.obra, 'ensayo-' + r.ensayo, p.calculo.corte, 'v' + a.version].join('/'),
            )
          )
            throw new Error('Los antecedentes de GRAIL no coinciden con este cierre.')
        }
        leer(r)
        if (r.pendientes && ++consultas < 24) temporizador = window.setTimeout(actualizar, 1600)
      } catch (e) {
        if (vigente) fallo(e instanceof Error ? e.message : 'Memoria sin conexión.')
      }
    }
    void actualizar()
    return () => {
      vigente = false
      clearTimeout(temporizador)
    }
  }, [p, intento])
  const actual = datos?.version === p.version ? datos : null
  return (
    <section className="sheet memoria-obra">
      <div className="juntos">
        <h2>
          Memoria GRAIL <small>Ensayo {p.estado.ronda}</small>
        </h2>
        <span
          role="status"
          className={'etiqueta ' + (error || actual?.pendientes ? 'naranja' : actual ? 'verde' : '')}
        >
          {error
            ? 'Sin verificar'
            : actual
              ? actual.pendientes
                ? 'Pendiente · ' + actual.pendientes
                : 'Verificada'
              : 'Consultando…'}
        </span>
      </div>
      {actual && !actual.pendientes && !error ? (
        <details>
          <summary>Ver antecedentes del ensayo ({actual.antecedentes.length})</summary>
          {actual.antecedentes.map((a) => (
            <article key={a.version}>
              <b>
                v{a.version} · {a.evento}
              </b>
              <p>
                {a.escenario} · <span className="numero">{pesos(a.utilidad)}</span> ·{' '}
                {fecha(a.entrega, true)}
              </p>
              <p>
                Críticas · {a.criticas.join(', ') || 'Ninguna'}
                {a.partidas.length ? ' · Rectificadas · ' + a.partidas.join(', ') : ''}
              </p>
            </article>
          ))}
        </details>
      ) : (
        <div className="juntos">
          <p>
            {error || (actual
              ? 'Los cambios se guardaron en este equipo. Falta verificar los antecedentes del ensayo.'
              : 'Consultando los antecedentes del ensayo…')}
          </p>
          <button className="linkbtn" onClick={() => reintentar((x) => x + 1)}>
            Actualizar
          </button>
        </div>
      )}
    </section>
  )
}
