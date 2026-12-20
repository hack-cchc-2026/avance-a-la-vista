import { useState, type FormEvent } from 'react'
import { gestionar } from './carteraDatos'
import { archivo } from './AgentesObraDatos'
import { pesos, fecha } from './formato'
import { I } from './ui'
import './revision54.css'
import presupuesto from './assets/Presupuesto.xlsx?url'
import programa from './assets/Programa.xlsx?url'

export type BaseCChC = {
  nombre: string
  ubicacion: string
  inicio: string
  termino: string
  directo: number
  generales: number
  contrato: number
  bruto: number
  uf: number
  programa: number
  items: {
    item: string
    nombre: string
    unidad: string
    cantidad: string
    precio: string
    uf: number
    pesos: number
  }[]
  tareas: {
    id: string
    edt: string
    actividad: string
    pre: string
    inicio: string
    fin: string
    dias: number
    uf: number
    pesos: number
  }[]
}
type Archivos = { presupuesto: string; programa: string }
const uf = (n: number) => n.toLocaleString('es-CL', { maximumFractionDigits: 4 }) + ' UF'
function Detalle({
  titulo,
  columnas,
  filas,
}: {
  titulo: string
  columnas: string[]
  filas: (string | number)[][]
}) {
  return (
    <details>
      <summary>
        {filas.length}{' '}
        {filas.length === 1
          ? titulo.startsWith('partidas')
            ? 'partida del presupuesto'
            : 'actividad del programa'
          : titulo}
        <I name="ChevronDown" size={17} />
      </summary>
      <div tabIndex={0} role="region" aria-label={titulo} className="b54-scroll">
        <table>
          <thead>
            <tr>
              {columnas.map((c) => (
                <th key={c} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f[0]}>
                {f.map((v, i) => (
                  <td key={i}>{v}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

export function LineaBase({ datos: x }: { datos: BaseCChC }) {
  return (
    <div className="b54">
      <dl className="b54-montos">
        {[
          ['Costo directo', x.directo],
          ['Gastos generales', x.generales],
          ['Venta neta', x.contrato],
          ['Total con IVA', x.bruto],
        ].map(([k, n]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{pesos(Number(n))}</dd>
          </div>
        ))}
      </dl>
      <section className="b54-plano">
        <h3>Conciliación del costo directo</h3>
        <dl className="b54-montos">
          <div>
            <dt>Presupuesto</dt>
            <dd>{uf(x.uf)}</dd>
          </div>
          <div>
            <dt>Carta Gantt</dt>
            <dd>{uf(x.programa)}</dd>
          </div>
          <div>
            <dt>Gantt menos presupuesto</dt>
            <dd>
              {x.programa > x.uf ? '+' : ''}
              {uf(x.programa - x.uf)}
            </dd>
          </div>
        </dl>
        <p>
          El motor distribuye {pesos(x.directo)} según el peso de cada actividad en la Gantt. El
          reparto es estimado. Actividades sin costo asignado{' '}
          {x.tareas.filter((t) => !t.uf).length}.
        </p>
      </section>
      <Detalle
        titulo="partidas del presupuesto"
        columnas={['Ítem', 'Descripción', 'Unidad', 'Cantidad', 'Precio unitario', 'Total', 'CLP']}
        filas={x.items.map((i) => [
          i.item,
          i.nombre,
          i.unidad,
          i.cantidad,
          uf(Number(i.precio)),
          uf(i.uf),
          pesos(i.pesos),
        ])}
      />
      <Detalle
        titulo="actividades del programa"
        columnas={[
          'ID',
          'EDT',
          'Actividad',
          'Predecesoras',
          'Inicio',
          'Fin',
          'Días hábiles',
          'Origen',
          'CLP asignados',
        ]}
        filas={x.tareas.map((t) => [
          t.id,
          t.edt,
          t.actividad,
          t.pre || '—',
          t.inicio,
          t.fin,
          t.dias,
          uf(t.uf),
          pesos(t.pesos),
        ])}
      />
    </div>
  )
}
export function ImportarCChC({
  guardar,
  volver,
}: {
  guardar: (a: Archivos) => void
  volver: () => void
}) {
  const [vista, ver] = useState<{ datos: BaseCChC; archivos: Archivos }>()
  const [error, avisar] = useState('')
  const [ocupado, esperar] = useState(false)
  async function revisar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (ocupado) return
    const f = new FormData(e.currentTarget)
    avisar('')
    esperar(true)
    try {
      const [p, g] = await Promise.all(
        ['presupuesto', 'programa'].map((k) => archivo(f.get(k) as File))
      )
      const archivos = { presupuesto: p.base64, programa: g.base64 }
      const datos = await gestionar<BaseCChC>('cchc', { accion: 'vista', ...archivos })
      ver({ datos, archivos })
    } catch (e) {
      avisar(e instanceof Error ? e.message : 'No se pudo leer el programa.')
    } finally {
      esperar(false)
    }
  }
  return (
    <section className="b54 b54-importar">
      <header className="ct-titulo">
        <div>
          <p>{vista ? 'Vista previa sin guardar' : 'Nueva obra'}</p>
          <h1>{vista ? vista.datos.nombre : 'Presupuesto y programa'}</h1>
          {vista && (
            <p>
              {vista.datos.ubicacion}, del {fecha(vista.datos.inicio, true)} al{' '}
              {fecha(vista.datos.termino, true)}
            </p>
          )}
        </div>
        <button className="vbtn" onClick={volver}>
          <I name="ArrowLeft" size={16} />
          {vista ? 'Descartar' : 'Volver a mis obras'}
        </button>
      </header>
      {vista ? (
        <>
          <LineaBase datos={vista.datos} />
          <footer>
            <p>
              Se creará una obra nueva sin avance ni costos ejecutados. Los hitos duran un día y los
              desfases se expresan en días corridos.
            </p>
            <button className="vbtn" onClick={() => ver(undefined)}>
              Cambiar archivos
            </button>
            <button className="vbtn primary" onClick={() => guardar(vista.archivos)}>
              Confirmar importación
              <I name="Check" size={17} />
            </button>
          </footer>
        </>
      ) : (
        <form onSubmit={revisar}>
          <p>
            Elige dos archivos de la misma obra. Recalcula las fórmulas en Excel antes de
            guardarlos. Máximo 2 MB por archivo.
          </p>
          <div>
            <p>Descarga ambos ejemplos con datos sintéticos y reemplaza los datos de la obra.</p>
            <div className="ct-acciones">
              <a className="vbtn" href={presupuesto} download="Presupuesto.xlsx">Descargar plantilla de presupuesto</a>
              <a className="vbtn" href={programa} download="Programa.xlsx">Descargar ejemplo de carta Gantt</a>
            </div>
          </div>
          <fieldset disabled={ocupado} className="b54-par">
            {(['presupuesto', 'programa'] as const).map((k, i) => (
              <label key={k}>
                <I name={i ? 'CalendarDays' : 'FileSpreadsheet'} size={26} />
                <span>
                  {i + 1}. {i ? 'Carta Gantt' : 'Presupuesto de construcción'}
                </span>
                <small>{i ? 'Excel o XML de MS Project' : 'Plantilla CChC en Excel'}</small>
                <input name={k} type="file" accept={i ? '.xlsx,.xml' : '.xlsx'} required />
              </label>
            ))}
          </fieldset>
          {error && (
            <p role="alert" className="ct-error">
              {error}
            </p>
          )}
          <footer>
            <p>Podrás revisar las diferencias antes de crear la obra.</p>
            <button disabled={ocupado} className="vbtn primary">
              {ocupado ? 'Conciliando…' : 'Ver vista previa'}
              <I name="ArrowRight" size={17} />
            </button>
          </footer>
        </form>
      )}
    </section>
  )
}
