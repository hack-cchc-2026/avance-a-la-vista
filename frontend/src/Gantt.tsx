import type { Consulta } from './Comparador'
import { I, Selector } from './ui'
import { fecha, retraso } from './formato'
import './gantt.css'

const nombres: Record<string, string> = {
  FAB123: 'Fabricación',
  PRU123: 'Pruebas',
  RECEP: 'Recepción',
  P165: 'Estructura',
  P123: 'Equipamiento',
}
const dia = (iso: string) => Date.parse(iso.slice(0, 10)) / 86400000

// La escala es común a las tres cadenas. El motor incluye el día final de cada actividad.
function calendario({ corte, objetivo, escenarios }: Consulta['panel']['calculo']) {
  const tramos = escenarios.flatMap((e) => [...e.ruta, ...(e.frentes ?? [])])
  const meta = dia(objetivo) + 1
  const inicio = Math.min(dia(corte) + 1, meta - 1, ...tramos.map((t) => dia(t.desde)))
  const ultima = Math.max(meta, ...tramos.map((t) => dia(t.hasta) + 1))
  const limite = new Date((ultima - 1) * 86400000)
  const fin = Date.UTC(limite.getUTCFullYear(), limite.getUTCMonth() + 1, 1) / 86400000
  const escala = (n: number) => (100 * (n - inicio)) / (fin - inicio)
  const referencia = new Date(inicio * 86400000)
  const meses = []
  const paso = Math.max(1, Math.ceil((fin - inicio) / 185))
  for (let i = 0; i < 7; i++) {
    const m = new Date(
      Date.UTC(referencia.getUTCFullYear(), referencia.getUTCMonth() + i * paso, 1),
    )
    const pos = Math.max(0, escala(m.valueOf() / 86400000))
    if (pos >= 100) break
    meses.push({ pos, nombre: fecha(m.toISOString()).slice(2) })
  }
  return { escala, meta: escala(meta), meses }
}

export function Gantt({
  panel,
  vista,
  ver,
  verPartida,
}: Consulta & { verPartida?: (id: string) => void }) {
  const { escenarios, activo, calculo } = panel
  const { escala, meta, meses } = calendario(calculo)
  const criticas = vista.criticas ?? (activo.id === vista.id ? panel.criticas : null)
  const otros = vista.frentes ?? []
  const filas = [...vista.ruta, ...otros]
  // Una cadena distinta se dibuja de inmediato, sin interpolar entre funciones distintas.
  const cadena = filas.map(t => t.id + ('critica' in t ? (t.critica ? '-par' : '-hol') : '')).join('/')
  const anio = (iso: string) => iso.slice(0, 4) !== calculo.objetivo.slice(0, 4)
  return (
    <div
      id="ruta-consultada"
      tabIndex={-1}
      className="gt-view"
      aria-label="Ruta a la recepción"
      role="region"
    >
      <div className="dc-flex">
        <div>
          <h2>Ruta a la recepción</h2>
          <p className="dc-note" id="gt-consulta">
            Solo consulta. La dotación activa es de {activo.personas} personas.
          </p>
        </div>
        <Selector
          aria="Consultar ruta por dotación"
          descripcion="gt-consulta"
          current={vista.personas}
          labels={escenarios.map((e) => e.personas + ' pers.')}
          values={escenarios.map((e) => e.personas)}
          select={(n) => ver(escenarios.find((e) => e.personas === n)!)}
        />
      </div>
      <div className="dc-flex gt-status" role="status">
        <b>
          Con {vista.personas} personas, entrega el {fecha(vista.entrega, true)} ({retraso(vista.atraso)})
        </b>
        <span>Meta {fecha(calculo.objetivo, true)}</span>
      </div>
      {vista.ruta.length ? (
        <div className="gt-axis">
          <div className="gt-head" aria-hidden="true">
            <span>Actividad</span>
            <div>
              {meses.map(({ pos, nombre }, i) => (
                <span key={pos} style={{ left: pos + '%' }}>
                  {(meses[i + 1]?.pos ?? 100) - pos > 8 ? nombre : ''}
                </span>
              ))}
            </div>
            <span>Inicio y término</span>
          </div>
          <ol key={panel.version + ':' + cadena} className="dc-path" aria-label={'Ruta y frentes en paralelo con ' + vista.personas + ' personas'}>
            {filas.map((t, indice) => {
              const adicional = 'critica' in t
              const estado = adicional ? (t.critica ? 'paralela' : 'holgura') : undefined
              const inicio = escala(dia(t.desde))
              const fin = escala(dia(t.hasta) + 1)
              const nombre = nombres[t.id] ?? panel.partidas.find((p) => p.id === t.id)?.actividad
              return (
                <li
                  key={t.id}
                  data-frente={estado}
                  data-separador={indice === vista.ruta.length || undefined}
                >
                  <span className="gt-task">
                    <b>{t.id}</b> {nombre}
                    {adicional && (
                      <small>{t.critica ? 'Crítica en paralelo' : 'Con holgura'}</small>
                    )}
                  </span>
                  <span className="gt-track" aria-hidden="true">
                    {meses.map((m) => (
                      <i key={m.pos} style={{ left: m.pos + '%' }} />
                    ))}
                    <i className="gt-goal" style={{ left: meta + '%' }} />
                    <b
                      className={t.id === 'RECEP' ? 'gt-end' : ''}
                      style={{ left: inicio + '%', width: fin - inicio + '%' }}
                    >
                      {fin > meta && (
                        <i
                          style={{
                            left: (100 * Math.max(0, meta - inicio)) / (fin - inicio) + '%',
                          }}
                        />
                      )}
                    </b>
                  </span>
                  <span className="gt-dates">
                    <time dateTime={t.desde}>{fecha(t.desde, anio(t.desde))}</time> –{' '}
                    <time dateTime={t.hasta}>{fecha(t.hasta, anio(t.hasta))}</time>
                    <span className="sr-only">, {t.dias} {t.dias === 1 ? 'día' : 'días'}</span>
                  </span>
                </li>
              )
            })}
          </ol>
        </div>
      ) : (
        <p className="dc-note">Sin cadena de precedencias para esta dotación.</p>
      )}
      <div className="dc-chips">
        <b>Partidas críticas</b>
        {!criticas
          ? 'Sin datos para esta dotación'
          : !criticas.length
            ? 'Ninguna pendiente'
            : criticas.map((id) =>
                verPartida ? (
                  <button
                    key={id}
                    onClick={() => verPartida(id)}
                    aria-label={'Abrir ficha de ' + id + ' del cierre activo'}
                  >
                    {id} <I name="ArrowUpRight" size={14} />
                  </button>
                ) : (
                  <span key={id}>{id}</span>
                ),
              )}
      </div>
      {verPartida && !!criticas?.length && vista.personas !== activo.personas && (
        <p className="dc-note">Las fichas muestran el cierre activo de {activo.personas} personas.</p>
      )}
      {otros.some((t) => t.critica) && (
        <p className="dc-note">
          Las partidas críticas en paralelo también deben terminar a tiempo para mantener la
          entrega.
        </p>
      )}
    </div>
  )
}
