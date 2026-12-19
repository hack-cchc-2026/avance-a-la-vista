import type { Panel } from './motor'
import { I, type IconName } from './ui'
import simbolo from './assets/simbolo.svg'
import { fecha, textoLocal } from './formato'

// El motor decide y ordena las preguntas. La etiqueta corta solo sirve para presentarlas.
function tema(texto: string): [IconName, string] {
  if (/ruta crítica/i.test(texto)) return ['Route', 'Ruta crítica']
  if (/personas/i.test(texto)) return ['HardHat', 'Comparar dotaciones']
  if (/bodega|material/i.test(texto)) return ['Box', 'Abastecimiento']
  if (/promesa/i.test(texto)) return ['ClipboardCheck', 'Promesas']
  if (/decisión/i.test(texto)) return ['ListChecks', 'Seguimiento']
  if (/alerta/i.test(texto)) return ['Bell', 'Alertas']
  if (/presupuesto/i.test(texto)) return ['ChartNoAxesCombined', 'Sobrecostos']
  if (/utilidad/i.test(texto)) return ['ChartNoAxesCombined', 'Utilidad al cierre']
  return ['MessageSquareText', 'Consulta de obra']
}
type Props = { p: Panel; elegir: (q: string) => void; breve?: boolean }
export function Preguntas({ p, elegir, breve }: Props) {
  if (!p.sugerencias.length)
    return <small>Sin sugerencias para este corte. Puedes escribir una pregunta.</small>
  return (
    <div className={breve ? 'atajos55' : 'ch-ideas'} role="group" aria-label="Preguntas del corte">
      {p.sugerencias.map((q) => {
        const [icono, titulo] = tema(q)
        const codigo = q.match(/\bP\d+\b/)?.[0]
        return (
          <button type="button" key={q} onClick={() => elegir(q)} title={q} aria-label={q}>
            <span>
              <I name={icono} size={breve ? 16 : 19} />
            </span>
            <div>
              <b>
                {titulo}
                {codigo && <em>{codigo}</em>}
              </b>
              {!breve && <small>{textoLocal(q)}</small>}
            </div>
            {!breve && <I name="ArrowUpRight" size={17} />}
          </button>
        )
      })}
    </div>
  )
}

export function Inicio({ p, elegir, ejemploRuta }: Props & { ejemploRuta: () => void }) {
  return (
    <div className="ch-inicio">
      <div className="ch-saludo">
        <img src={simbolo} alt="" width="44" height="44" />
        <div>
          <div className="ch-rotulo">
            {p.calculo.obra} · Corte {fecha(p.calculo.corte, true)}
          </div>
          <h2>¿Qué quieres revisar?</h2>
        </div>
      </div>
      <Preguntas p={p} elegir={elegir} />
      <button className="ch-ejemplo" onClick={ejemploRuta}>
        <I name="FileSpreadsheet" size={17} /> Probar con la planilla 04 · Cambio de ruta
      </button>
    </div>
  )
}
