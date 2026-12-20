import { Nombre } from './Nombres'
import type { Datos } from './chat'
import { numero, pesos, pesosConSigno, textoLocal } from './formato'

const costos = new Map([
  ['presupuesto_clp', 'Presupuesto de la partida'],
  ['ac_clp', 'Costo real'],
  ['etc_clp', 'Costo pendiente'],
  ['eac_clp', 'Costo final proyectado'],
  ['desvio_clp', 'Desvío sobre el presupuesto'],
  ['utilidad_clp', 'Utilidad de la obra'],
  ['costo_dia_atraso_clp', 'Costo por día de atraso'],
  ['utilidad_base_clp', 'Utilidad del escenario base'],
])

const etiquetas = new Map([
  ...costos,
  ['tiene_cotizacion', 'Tiene cotización'],
  ['disponibilidad_respaldada', 'Disponibilidad confirmada por Terreno'],
])

// La fuente conserva el orden calculado por el motor, incluso en los empates.
function partidas(datos: Datos) {
  const filas = datos.partidas
  if (!Array.isArray(filas) || !filas.length) return null
  // RANK identifica la medida en cada fila. Ante datos mixtos se conserva la vista original.
  const indicador = ['desvio_clp', 'etc_clp', 'holgura'].find(k =>
    filas.every(f => typeof f?.partida === 'string' && Object.keys(f).length === 2 && Number.isSafeInteger(f[k])))
  if (!indicador || datos.unidad !== (indicador === 'holgura' ? 'días' : 'CLP')) return null
  const sobrecostos = indicador === 'desvio_clp' && filas.every(f => f.desvio_clp > 0)
  return (
    <>
      <strong>{sobrecostos ? 'Sobrecosto proyectado' : etiquetas.get(indicador) ?? 'Holgura'}</strong>
      <dl className="ch-evidencia">
        {filas.map(f => (
          <div key={f.partida} className="ch-costo">
            <dt><Nombre>{f.partida}</Nombre></dt>
            <dd>{indicador === 'holgura'
              ? numero(f.holgura) + (Math.abs(f.holgura) === 1 ? ' día' : ' días')
              : sobrecostos ? pesos(f.desvio_clp) : valor(indicador, f[indicador])}</dd>
          </div>
        ))}
      </dl>
      <details>
        <summary>Registro original de las partidas</summary>
        <Evidencia datos={datos} nivel={1} />
      </details>
    </>
  )
}

function valor(k: string, v: unknown) {
  if (v === null || v === undefined) return 'Sin dato'
  if (typeof v === 'boolean') return v ? 'Sí' : 'No'
  if (typeof v === 'number' && costos.has(k))
    return k === 'desvio_clp' ? pesosConSigno(v) : pesos(v)
  if (typeof v === 'number')
    return [
      'utilidad',
      'extension',
      'refuerzo',
      'ahorro_extension',
      'costo',
      'extension_evitada',
      'refuerzo_adicional',
      'variacion_clp',
    ].includes(k)
      ? pesos(v)
      : numero(v)
  if (typeof v !== 'string') return JSON.stringify(v)
  return ['partida', 'entidad', 'criticas', 'alcance', 'ruta', 'hito'].includes(k)
    ? <Nombre>{textoLocal(v)}</Nombre> : textoLocal(v)
}

export function Evidencia({ datos, nivel = 0 }: { datos: Datos; nivel?: number }) {
  if (!nivel && datos.partidas) {
    const ordenadas = partidas(datos)
    if (ordenadas) return ordenadas
  }
  return (
    <dl className="ch-evidencia">
      {Object.entries(datos).map(([k, v]) => (
        <div key={k} className={costos.has(k) && typeof v === 'number' ? 'ch-costo' : undefined}>
          <dt>{etiquetas.get(k) ?? k.replaceAll('_', ' ')}</dt>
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
