import { Nombre, Nombres } from './Nombres'
import type { Cuenta, Obra } from './carteraDatos'
import { porcentaje } from './cortes'
import { fecha, numero, pesos, retraso } from './formato'
import { I } from './ui'
import { nombreAgente } from './secciones'
import './resumenObra.css'

type Props = {
  obra: Obra
  rol: Cuenta['rol']
  volver: () => void
  ficha: (irAPartidas?: boolean) => void
  consultar: (partida?: string) => void
  evolucion: () => void
  importar: () => void
}

type Partida = Obra['partidas'][number]
type Sobrecosto = { partida: Partida; monto: number }

function indicadores(obra: Obra) {
  const criticas = obra.partidas
    .filter(p => p.holgura === 0 && p.avance < p.cantidad)
    .sort((a, b) => a.inicio.localeCompare(b.inicio) || a.fin.localeCompare(b.fin))
  const abiertas = new Set(obra.abiertos)
  const alertas = obra.partidas.filter(p => abiertas.has(p.codigo))
  let mayor: Sobrecosto | undefined
  for (const partida of obra.partidas) {
    const monto = partida.real + partida.pendiente - partida.precio * partida.cantidad
    if (monto > (mayor?.monto ?? 0)) mayor = { partida, monto }
  }
  return { criticas, alertas, mayor }
}

function proporcion(utilidad: number, base: number) {
  if (!base) return porcentaje(null)
  const valor = 100 * utilidad / base
  // Evolución usa round(..., 2) de Python. En un empate exacto (p. ej. 3,125)
  // se elige la centésima par, es decir, el múltiplo de 0,02 más cercano.
  const empate = Math.abs(valor % 0.25) === 0.125
  return porcentaje(empate ? Math.round(valor * 50) / 50 : Number(valor.toFixed(2)))
}

function Proyeccion({ obra, mayor }: { obra: Obra; mayor?: Sobrecosto }) {
  const base = obra.contrato - obra.presupuesto
  return (
    <section className="proyeccion51 valor51" aria-label="Proyección de la obra">
      <div className="cifras51">
        <div>
          <span>Utilidad prevista</span>
          <strong className="importe51"><span className="cifra">{pesos(obra.utilidad)}</span></strong>
          <p>Margen <b>{proporcion(obra.utilidad, obra.contrato)}</b></p>
          <small>
            {base > 0
              ? proporcion(obra.utilidad, base) + ' de la utilidad presupuestada'
              : 'Utilidad presupuestada de ' + pesos(base)}
          </small>
        </div>
        <div>
          <span>Entrega proyectada</span>
          <strong><span className="cifra">{obra.entrega ? fecha(obra.entrega, true) : 'Sin programa'}</span></strong>
          {obra.entrega && (
            <p className={obra.atraso ? 'atraso' : 'en-fecha'}>
              <I name={obra.atraso ? 'Clock3' : 'CircleCheck'} size={16} />
              {retraso(obra.atraso)}
            </p>
          )}
          <small>Meta contractual el {fecha(obra.termino, true)}</small>
        </div>
      </div>
      <dl className="ro-datos">
        <div>
          <dt>Avance valorizado</dt>
          <dd>
            {porcentaje(obra.avance_pct)}
            {obra.avance_pct !== null && (
              <progress aria-label="Avance valorizado" value={obra.avance_pct} max={100} />
            )}
          </dd>
        </div>
        <div>
          <dt>Presupuesto con gastos generales</dt>
          <dd>{pesos(obra.presupuesto)}</dd>
        </div>
        <div>
          <dt>Mayor sobrecosto</dt>
          <dd>{mayor ? <><Nombre>{mayor.partida.codigo}</Nombre> · {pesos(mayor.monto)}</> : 'Sin sobrecostos'}</dd>
        </div>
      </dl>
    </section>
  )
}

function prioridadObra(obra: Obra, criticas: Partida[], mayor?: Sobrecosto) {
  if (obra.atraso > 0) {
    // La fecha del programa puede exceder la meta incluso con todas las críticas terminadas.
    const partida = criticas[0] ?? obra.partidas.find(p => p.fin === obra.entrega && p.holgura === 0)
    if (!partida) return
    const saldo = partida.cantidad - partida.avance
    const detalle = saldo
      ? (saldo === 1 ? 'Queda ' : 'Quedan ') + numero(saldo) + ' ' + partida.unidad +
        ' por validar. La partida no tiene holgura para absorber más atrasos.'
      : 'La partida está terminada, pero el programa supera la fecha contractual. Revisa la entrega.'
    return { partida, etiqueta: 'Ruta crítica', detalle }
  }
  if (mayor) {
    const { partida, monto } = mayor
    return {
      partida,
      etiqueta: 'Mayor sobrecosto',
      detalle: 'El costo proyectado de ' + pesos(partida.real + partida.pendiente) +
        ' supera en ' + pesos(monto) + ' el presupuesto de la partida.',
    }
  }
}

function Seguimiento({ obra, consultar, ficha }: Pick<Props, 'obra' | 'consultar' | 'ficha'>) {
  const { criticas, mayor, alertas } = indicadores(obra)
  const prioridad = prioridadObra(obra, criticas, mayor)
  return (
    <>
      <Proyeccion obra={obra} mayor={mayor} />
      {prioridad && (
        <section className="siguiente51" aria-label="Prioridad de la obra">
          <span className="etiqueta51">{prioridad.etiqueta}</span>
          <h2 id="ro-prioridad"><Nombre>{prioridad.partida.codigo}</Nombre></h2>
          <p>{prioridad.detalle}</p>
          <div className="paso51">
            <button
              className="vbtn primary"
              aria-describedby="ro-prioridad"
              onClick={() => consultar(prioridad.partida.codigo)}
            >
              Revisar <Nombre>{prioridad.partida.codigo}</Nombre> <I name="ArrowRight" />
            </button>
          </div>
        </section>
      )}
      <div className="ro-seguimiento">
        <section aria-labelledby="ro-criticas">
          <div className="ct-juntos">
            <h2 id="ro-criticas">Partidas críticas abiertas</h2>
            <button className="linkbtn" onClick={() => ficha(true)}>
              <I name="ListChecks" /> {obra.archivada ? 'Ver programación' : 'Abrir programación'}
            </button>
          </div>
          {criticas.length ? (
            <ul>
              {criticas.map(p => (
                <li key={p.codigo}>
                  <span>{p.actividad}</span>
                  <span>Fin el {fecha(p.fin, true)}</span>
                </li>
              ))}
            </ul>
          ) : <p>No quedan partidas abiertas sin holgura.</p>}
        </section>
        <section aria-labelledby="ro-alertas">
          <div className="ct-juntos">
            <h2 id="ro-alertas">Alertas abiertas</h2>
          </div>
          {alertas.length ? (
            <ul>
              {alertas.map(p => (
                <li key={p.codigo}>
                  <span id={'ro-alerta-' + p.codigo}>{p.actividad}</span>
                  <button
                    className="linkbtn"
                    aria-describedby={'ro-alerta-' + p.codigo}
                    onClick={() => consultar(p.codigo)}
                  >
                    Consultar <Nombre>{p.codigo}</Nombre> <I name="ArrowRight" size={16} />
                  </button>
                </li>
              ))}
            </ul>
          ) : <p>Sin alertas abiertas registradas.</p>}
        </section>
      </div>
    </>
  )
}

export function ResumenObra({ obra, rol, volver, ficha, consultar, evolucion, importar }: Props) {
  const lectura = rol === 'lector' || obra.archivada || obra.semanal
  const conPartidas = obra.partidas.length > 0
  return (
    <section className="ro" aria-label="Resumen ejecutivo">
      <header>
        <div className="ct-juntos">
          <button className="linkbtn" onClick={volver}>
            <I name="ArrowLeft" size={16} /> Volver a mis obras
          </button>
          <p className="ct-meta">
            <span role="status" aria-atomic="true">Obra {obra.id} · Revisión {obra.revision}</span>
            {obra.semanal ? <span>Ensayo semanal con datos simulados</span> : obra.sintetico && <span>Datos sintéticos</span>}
            {lectura && (
              <span>
                {obra.archivada ? 'Archivada · Solo lectura' : rol === 'lector' ? 'Solo lectura' : 'Ficha de solo lectura'}
              </span>
            )}
          </p>
        </div>
        <div className="ct-titulo">
          <div>
            <span className="etiqueta51">Resumen ejecutivo</span>
            <h1>{obra.nombre}</h1>
          </div>
          <div className="ct-acciones">
            <button className="linkbtn" onClick={() => ficha()}>
              <I name={lectura ? 'FileText' : 'PencilLine'} size={16} />
              {lectura ? 'Ver ficha' : 'Editar ficha'}
            </button>
            {!obra.archivada && (
              <button className="vbtn" onClick={evolucion}>
                <I name="ChartNoAxesCombined" size={16} /> Ver evolución
              </button>
            )}
            {conPartidas && (
              <button className="vbtn" onClick={() => consultar()} aria-describedby="ro-consulta">
                <I name="MessageSquareText" size={16} /> Consultar a {nombreAgente}
              </button>
            )}
          </div>
        </div>
        {conPartidas && (
          <p id="ro-consulta" className="ct-meta">
            {obra.archivada || rol === 'lector'
              ? `En ${nombreAgente} puedes revisar las alertas, las actas y las promesas por partida.`
              : `Pregunta a ${nombreAgente} por costos y plazos de la obra o revisa alertas, actas y promesas por partida.`}
          </p>
        )}
      </header>
      {conPartidas ? (
        <Nombres partidas={obra.partidas}>
          <Seguimiento obra={obra} consultar={consultar} ficha={ficha} />
        </Nombres>
      ) : (
        <section className="ct-tarjeta ct-pila">
          <h2>Esta obra aún no tiene partidas</h2>
          <p>
            {lectura
              ? 'La proyección estará disponible cuando el equipo incorpore las partidas.'
              : 'Agrega las partidas y sus plazos para calcular la utilidad, el avance y la entrega.'}
          </p>
          {!lectura && (
            <div className="ct-acciones">
              <button className="vbtn primary" onClick={() => ficha(true)}>
                <I name="Plus" /> Agregar partidas
              </button>
              {rol === 'administrador' && (
                <button className="linkbtn" onClick={importar}>
                  Importar presupuesto CChC en una obra nueva
                </button>
              )}
            </div>
          )}
        </section>
      )}
    </section>
  )
}
