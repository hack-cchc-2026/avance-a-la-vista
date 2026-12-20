import type { Datos } from './chat'
import { numero, pesos, pesosConSigno, textoLocal } from './formato'

const costos = new Map([
  ['presupuesto_clp', 'Presupuesto de la partida'],
  ['ac_clp', 'Costo real'],
  ['etc_clp', 'Costo pendiente'],
  ['eac_clp', 'Costo final proyectado'],
  ['desvio_clp', 'Desvío sobre el presupuesto'],
  ['utilidad_clp', 'Utilidad de la obra'],
])

function valor(k: string, v: unknown) {
  if (v === null || v === undefined) return 'Sin dato'
  if (typeof v === 'boolean') return v ? 'Sí' : 'No'
  if (typeof v === 'number' && costos.has(k))
    return k === 'desvio_clp' ? pesosConSigno(v) : pesos(v)
  if (typeof v === 'number')
    return [
      'utilidad',
      'extension',
      'costo',
      'extension_evitada',
      'refuerzo_adicional',
      'variacion_clp',
    ].includes(k)
      ? pesos(v)
      : numero(v)
  return typeof v === 'string' ? textoLocal(v) : JSON.stringify(v)
}

export function Evidencia({ datos, nivel = 0 }: { datos: Datos; nivel?: number }) {
  return (
    <dl className="ch-evidencia">
      {Object.entries(datos).map(([k, v]) => (
        <div key={k} className={costos.has(k) && typeof v === 'number' ? 'ch-costo' : undefined}>
          <dt>{costos.get(k) ?? k.replaceAll('_', ' ')}</dt>
          <dd>{nivel < 3 && v && typeof v === 'object' ? (
            <details>
              <summary>{Array.isArray(v) ? `${v.length} elementos` : 'Ver datos'}</summary>
              <Evidencia datos={v as Datos} nivel={nivel + 1} />
            </details>
          ) : valor(k, v)}</dd>
        </div>
      ))}
    </dl>
  )
}
