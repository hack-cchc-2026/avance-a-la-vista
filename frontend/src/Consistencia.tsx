import { useEffect, useState, type ReactNode } from 'react'
import { fetchPanel } from './sesion'
import { I } from './ui'
import './consistencia.css'

type Fila = {
  nombre: string
  intentos: number
  exitos: number
  tasa: number
  pass5: number | null
  ms: number
  tokens: number | null
  usd_por_exito: number | null
  fallos_agente: number
  fallos_proveedor: number
  fases: Record<string, number | null>
}

type Informe = {
  fecha: string
  version: string
  modelo: string
  estrategia: 'normal' | 'compacta'
  modo: 'simulado' | 'real'
  total: Fila
  tareas: Fila[]
  categorias: Fila[]
}

const porcentaje = (n: number | null) =>
  n == null ? '—' : n.toLocaleString('es-CL', { maximumFractionDigits: 1 }) + ' %'
const fecha = new Intl.DateTimeFormat('es-CL', { dateStyle: 'medium', timeStyle: 'short' })

type Columna = [string, (fila: Fila) => ReactNode]
const resumen: Columna[] = [
  ['Éxito', f => <><b>{porcentaje(f.tasa)}</b><small>{f.exitos} de {f.intentos}</small></>],
  ['Pass⁵', f => porcentaje(f.pass5)],
  ['Tiempo medio', f => f.ms < 1000
    ? f.ms.toLocaleString('es-CL') + ' ms'
    : (f.ms / 1000).toLocaleString('es-CL') + ' s'],
  ['Tokens', f => f.tokens?.toLocaleString('es-CL') ?? '—'],
  ['USD por éxito', f => f.usd_por_exito?.toLocaleString('es-CL', { maximumFractionDigits: 9 }) ?? '—'],
  ['Fallos', f => <>{f.fallos_agente} del agente<small>{f.fallos_proveedor} del proveedor</small></>],
]
const fases: Columna[] = [
  ['Recuperación', f => porcentaje(f.fases.recuperacion)],
  ['Planificación', f => porcentaje(f.fases.planificacion)],
  ['Ejecución', f => porcentaje(f.fases.ejecucion)],
  ['Respaldo', f => porcentaje(f.fases.respaldo)],
  ['Abstención', f => porcentaje(f.fases.abstencion)],
  ['Respuesta final', f => porcentaje(f.fases.respuesta)],
]

function Comparacion({ informes }: { informes: Informe[] }) {
  const [seleccion, elegir] = useState('total')
  const [detalle, verFases] = useState(false)
  const columnas = detalle ? fases : resumen
  const grupos = ['categorias', 'tareas'] as const
  const muestras = new Set(informes.map(i => i.tareas
    .filter(f => !seleccion.startsWith('tareas/') || seleccion === 'tareas/' + f.nombre)
    .map(f => f.nombre + ':' + f.intentos).sort().join('|')))
  const mixto = new Set(informes.map(i => i.modo)).size > 1
  const nombres = (grupo: typeof grupos[number]) =>
    [...new Set(informes.flatMap(i => i[grupo].map(f => f.nombre)))]
  function fila(i: Informe) {
    if (seleccion === 'total') return i.total
    for (const grupo of grupos) {
      const dato = i[grupo].find(f => grupo + '/' + f.nombre === seleccion)
      if (dato) return dato
    }
  }
  return (
    <>
      <div className="ia-eval-filtros">
        <label>Comparar
          <select value={seleccion} onChange={e => {
            // La lectura de informes no debe marcar el perfil de IA como modificado.
            e.stopPropagation()
            elegir(e.target.value)
          }}>
            <option value="total">Todas las tareas</option>
            {grupos.map(grupo =>
              <optgroup key={grupo} label={grupo === 'tareas' ? 'Tareas' : 'Categorías'}>
                {nombres(grupo).map(nombre =>
                  <option key={nombre} value={grupo + '/' + nombre}>{nombre}</option>)}
              </optgroup>)}
          </select>
        </label>
        <div role="group" aria-label="Métricas de consistencia">
          <button type="button" aria-pressed={!detalle} onClick={() => verFases(false)}>Resumen</button>
          <button type="button" aria-pressed={detalle} onClick={() => verFases(true)}>Por fase</button>
        </div>
      </div>
      {(mixto || muestras.size > 1) && <p className="ia-eval-aviso">
        {mixto && 'Solo las filas de proveedor real miden el rendimiento del modelo. Las simulaciones comprueban el flujo local. '}
        {muestras.size > 1 && 'Los informes difieren en las tareas o el número de intentos. Revisa esos datos antes de comparar.'}
      </p>}
      <table aria-label={detalle ? 'Éxito por fase' : 'Resultados por modelo y estrategia'}>
        {seleccion !== 'total' && <caption>{seleccion.slice(seleccion.indexOf('/') + 1)}</caption>}
        <thead><tr><th scope="col">Modelo y estrategia</th>
          {columnas.map(([titulo]) => <th key={titulo} scope="col">{titulo}</th>)}
        </tr></thead>
        <tbody>{informes.map((i, indice) => {
          const f = fila(i)
          return <tr key={indice}>
            <th scope="row">
              <b>{i.modelo}</b>
              <small><span className={'ia-eval-' + i.modo}>{i.modo === 'real' ? 'Proveedor real' : 'Simulación'}</span> · {i.estrategia}</small>
              <small>{i.version} · <time dateTime={i.fecha}>{fecha.format(new Date(i.fecha))}</time></small>
            </th>
            {f ? columnas.map(([titulo, valor]) =>
              <td key={titulo}><span aria-hidden="true">{titulo}</span>{valor(f)}</td>)
              : <td colSpan={columnas.length}>Sin resultados para esta selección.</td>}
          </tr>
        })}</tbody>
      </table>
      <p>{detalle
        ? 'Cada fase muestra su porcentaje de éxito. El guion indica que la fase no se evaluó.'
        : 'Pass⁵ mide qué porcentaje de tareas se resolvió en los cinco intentos. El tiempo es por intento y los tokens se suman. El guion indica que falta información para calcular la métrica.'}</p>
    </>
  )
}

export function Consistencia() {
  const [informes, guardar] = useState<Informe[]>()
  const [error, fallo] = useState(false)
  const [revision, recargar] = useState(0)
  useEffect(() => {
    let vigente = true
    guardar(undefined)
    fallo(false)
    fetchPanel('/api/gestion/consistencia', {
      cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(10000),
    }).then(async r => {
      if (!r.ok) throw new Error()
      const datos = await r.json()
      if (!Array.isArray(datos?.informes)) throw new Error()
      if (vigente) guardar(datos.informes)
    }).catch(() => { if (vigente) fallo(true) })
    return () => { vigente = false }
  }, [revision])
  const pendiente = !error && !informes
  return (
    <section className="ia-eval" aria-labelledby="ia-eval-titulo" aria-busy={pendiente}>
      <div className="ia-eval-cabecera">
        <div>
          <h2 id="ia-eval-titulo">Consistencia del Controller</h2>
          <p>Compara modelos y estrategias con tareas sintéticas. El modelo activo se conserva.</p>
        </div>
        <button type="button" className="vbtn" disabled={pendiente} onClick={() => recargar(n => n + 1)}>
          <I name="RotateCcw" /> Actualizar informes
        </button>
      </div>
      {error ? <p role="alert">No se pudieron leer los informes. Intenta actualizar de nuevo.</p>
        : !informes ? <p role="status">Consultando informes…</p>
        : informes.length ? <Comparacion informes={informes} />
        : <div className="ia-eval-vacia">
          <b>Aún no hay informes de consistencia</b>
          <p>Desde la raíz del proyecto, ejecuta esta prueba local sin llamadas al proveedor y actualiza los informes.</p>
          <code>python pruebas/ag27/evaluar.py --guardar</code>
        </div>}
    </section>
  )
}
