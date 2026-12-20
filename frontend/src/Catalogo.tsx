import { Nombre, useNombres, nombrePartida, useFrente } from './Nombres'
import React, { useState, useEffect } from 'react'
import type { Partida } from './tipos'
import { I, Modal } from './ui'
import { campos, csv } from './motor'
import { numero, pesos, pesosConSigno } from './formato'
export type Descarga = (id: string) => void
export type Filtros = { busca: string; estado: string; zona: string; pagina: number; orden: number }
export const filtrosInicio: Filtros = {
  busca: '',
  estado: 'En ejecución',
  zona: 'Todas',
  pagina: 0,
  orden: 0,
}
const coincide = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
function edicionInicial(p: Partida) {
  return { avance: p.avance, ac_clp: p.ac, etc_clp: p.etc, dias_restantes: p.manual }
}
const patronEntero = '[0-9]{1,12}'
const entero = new RegExp('^' + patronEntero + '$')

function ImporteEditado({ texto, actual }: { texto: string; actual: number }) {
  if (!entero.test(texto) || Number(texto) === actual) return null
  const nuevo = Number(texto)
  return (
    <span className="importe-editado">
      Nuevo <span className="cifra-cat">{pesos(nuevo)}</span>{' '}
      <span className="cifra-cat">({pesosConSigno(nuevo - actual)})</span>
    </span>
  )
}

type Edita = {
  desactualizada: boolean
  p: Partida
  cerrar: () => void
  enviar: (files: File[]) => void
  ocupado: boolean
}
function Editor({ p, cerrar, enviar, ocupado, desactualizada }: Edita) {
  const frente = useFrente()
  const nombres = useNombres()
  const id = React.useId()
  const actual = edicionInicial(p)
  const [datos, cambiar] = useState<Record<string, string>>({})
  const entradas = Object.entries(datos).filter(
    ([k, v]) => v !== '' && Number(v) !== actual[k as keyof typeof campos],
  )
  const formatoInvalido = Object.values(datos).some(v => v !== '' && !entero.test(v))
  return (
    <Modal title={nombrePartida(p)} sub={nombres('Simular cambio en ' + p.id)} close={cerrar}>
      <form
        className="stack editor-partida"
        onSubmit={(e) => {
          e.preventDefault()
          if (desactualizada || formatoInvalido || !entradas.length || ocupado) return
          enviar([
            csv(
              p.id + '_manual.csv',
              'partida_id,' +
                entradas.map(([k]) => k).join(',') +
                '\n' +
                p.id +
                ',' +
                entradas.map(([, v]) => v).join(','),
            ),
          ])
        }}
      >
        {desactualizada ? (
          <p role="alert" className="alerta">
            El cierre cambió durante la edición de <Nombre>{p.id}</Nombre>. Revisa la ficha actualizada antes de volver a
            simular.
          </p>
        ) : (
          <p>
            Los campos vacíos conservan su valor.{' '}
            {p.id === frente
              ? nombres('La duración de ' + frente + ' depende de la dotación.')
              : 'Usa 0 para calcular la duración automáticamente.'}
          </p>
        )}
        <div className="edit-grid">
          {(Object.keys(campos) as (keyof typeof campos)[]).map((k) => (
            <label key={k}>
              <span id={id + k}>
                {campos[k]} {k === 'avance' ? '(' + p.unidad + ')' : k.endsWith('clp') ? '(CLP)' : ''}
              </span>
              <input
                aria-labelledby={id + k}
                aria-describedby={id + k + '-detalle'}
                aria-invalid={!!datos[k] && !entero.test(datos[k])}
                inputMode="numeric"
                pattern={patronEntero}
                title="Ingresa hasta 12 dígitos sin puntos ni comas"
                disabled={k === 'dias_restantes' && p.id === frente}
                placeholder={actual[k]?.toString() ?? (p.id === frente ? 'Por dotación' : 'Automático')}
                value={datos[k] ?? ''}
                onChange={(e) => cambiar({ ...datos, [k]: e.target.value })}
              />
              <small id={id + k + '-detalle'}>
                Actual{' '}
                <span className="cifra-cat">
                  {actual[k] === null
                    ? p.dias_restantes + ' días'
                    : k.endsWith('clp')
                      ? pesos(actual[k]!)
                      : numero(actual[k]!)}
                </span>
                {datos[k] && !entero.test(datos[k]) ? (
                  <span className="entero-invalido">Usa hasta 12 dígitos sin separadores.</span>
                ) : (k === 'ac_clp' || k === 'etc_clp') && (
                  <ImporteEditado texto={datos[k] ?? ''} actual={actual[k]} />
                )}
              </small>
            </label>
          ))}
        </div>
        {p.id === 'P019' && p.etc === 1255239 && (
          <button
            type="button"
            className="linkbtn"
            onClick={() => cambiar((anteriores) => ({ ...anteriores, etc_clp: '1755239' }))}
          >
            <I name="FlaskConical" />
            <span>
              Probar con <span className="cifra-cat">$1.755.239</span> pendientes
            </span>
          </button>
        )}
        <div className="end">
          <button type="button" className="vbtn" onClick={cerrar}>
            Cancelar
          </button>
          <button disabled={ocupado || desactualizada || formatoInvalido || !entradas.length} className="vbtn primary">
            Ver impacto <I name="ArrowRight" />
          </button>
        </div>
      </form>
    </Modal>
  )
}
function Avance({ p }: { p: Partida }) {
  const porcentaje = (100 * p.avance) / p.total
  return (
    <div className="cuota">
      <div className="micro" aria-hidden="true">
        <i style={{ transform: 'scaleX(' + Math.min(1, porcentaje / 100) + ')' }} />
      </div>
      <span className="cifra-cat">{numero(Math.round(porcentaje * 10) / 10)} %</span>
    </div>
  )
}
function Ficha({
  p,
  descargar,
  editar,
  bloqueada,
}: {
  p: Partida
  descargar: Descarga
  editar: () => void
  bloqueada: boolean
}) {
  return (
    <section className="sheet ficha" aria-label={'Ficha ' + p.id}>
      <div className="ficha-top">
        <div className="texto-ficha" key={p.id}>
          <div className="renglon">
            <strong className="p-code">{p.id}</strong>
            <span className="f-state">{p.estado}</span>
          </div>
          <h2>{nombrePartida(p)}</h2>
          <div className="renglon">
            <I name="MapPin" size={15} />
            {p.zona}
          </div>
        </div>
      </div>
      <div className="ficha-contenido">
        <div className="juntos">
          <span>Avance físico</span>
          <strong>
            {numero(p.avance)} de {numero(p.total)} {p.unidad}
          </strong>
        </div>
        <Avance p={p} />
        <dl className="costos">
          <div>
            <dt>
              Costo real <abbr title="Costo real acumulado">AC</abbr>
            </dt>
            <dd className="cifra-cat">{pesos(p.ac)}</dd>
          </div>
          <div>
            <dt>
              Costo pendiente <abbr title="Costo para terminar">ETC</abbr>
            </dt>
            <dd className="cifra-cat">{pesos(p.etc)}</dd>
          </div>
          <div>
            <dt>Días restantes</dt>
            <dd>{p.dias_restantes ?? '—'}</dd>
          </div>
          <div>
            <dt>Holgura</dt>
            <dd>
              {p.holgura === null ? 'Sin dato' : p.critica ? '0 días (crítica)' : p.holgura + ' días'}
            </dd>
          </div>
        </dl>
        <details key={p.id} className="referencias">
          <summary>
            <I name="FileStack" size={17} />
            Fuentes de la partida <span>{p.fuentes.length}</span>
            <I name="ChevronDown" size={16} />
          </summary>
          <ul>
            {p.fuentes.map((f, k) => (
              <li key={k}>{f}</li>
            ))}
          </ul>
        </details>
        <button className="vbtn primary" onClick={editar} disabled={bloqueada}>
          <I name="PencilLine" size={17} />
          Simular cambio
        </button>
        <button className="vbtn" onClick={() => descargar(p.id)}>
          <I name="Download" size={17} />
          Plantilla de <Nombre>{p.id}</Nombre>
        </button>
      </div>
    </section>
  )
}
const limite = 8
export function Catalogo({
  version,
  partidas,
  seleccion,
  elegir,
  descargar,
  importar,
  enviar,
  ocupado,
  filtros: f,
  filtrar: set,
  borrador,
  cerrada,
}: {
  version: number
  partidas: Partida[]
  seleccion: string
  elegir: (id: string) => void
  descargar: Descarga
  importar: () => void
  enviar: (a: File[]) => void
  ocupado: boolean
  filtros: Filtros
  filtrar: (f: Filtros) => void
  borrador: boolean
  cerrada: boolean
}) {
  const [modo, ver] = useState<'ficha' | { partida: Partida; version: number } | null>(null)

  const seleccionada = partidas.find((t) => t.id === seleccion)!
  const zonas = [...new Set(partidas.map((x) => x.zona))].sort()
  const consulta = coincide(f.busca.trim())
  const porZona = partidas.filter(
    (x) =>
      (f.zona === 'Todas' || x.zona === f.zona) &&
      coincide([x.id, x.actividad, x.zona, nombrePartida(x)].join(' ')).includes(consulta),
  )
  const lista = porZona.filter((x) => f.estado === 'Todas' || x.estado === f.estado)
  if (f.orden) lista.sort((a, b) => f.orden * (a.etc - b.etc))
  const pagina = Math.min(f.pagina, Math.max(0, Math.ceil(lista.length / limite) - 1))
  const inicio = pagina * limite
  const visibles = lista.slice(inicio, inicio + limite)
  const p = visibles.find((x) => x.id === seleccion) ?? visibles[0] ?? seleccionada
  useEffect(() => {
    if (p.id !== seleccion) elegir(p.id)
  }, [p.id, seleccion, elegir])
  const filtrar = (c: Partial<Filtros>) => set({ ...f, pagina: 0, ...c })
  function abrir(x: Partida) {
    document.getElementById('fila-' + x.id)?.focus({ preventScroll: true })
    elegir(x.id)
    if (matchMedia('(max-width: 1060px)').matches) ver('ficha')
  }
  function recorrer(e: React.KeyboardEvent<HTMLButtonElement>, posicion: number) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const siguiente = visibles[posicion + (e.key === 'ArrowDown' ? 1 : -1)]
    if (!siguiente) return
    document.getElementById('fila-' + siguiente.id)?.focus()
    elegir(siguiente.id)
  }
  const ficha = (
    <Ficha
      bloqueada={ocupado || cerrada}
      p={p}
      descargar={(id) => {
        ver(null)
        descargar(id)
      }}
      editar={() => ver({ partida: p, version })}
    />
  )
  return (
    <>
      <div className="cabecera">
        <h1>Catálogo de partidas</h1>
        <div className="renglon">
          <button className="vbtn" onClick={() => descargar('todas')}>
            <I name="Download" />
            Descargar catálogo
          </button>
          <button className="vbtn" onClick={importar}>
            <I name="Upload" />
            {borrador ? 'Revisar carga' : 'Importar cambios'}
          </button>
        </div>
      </div>
      <div className="catalogo">
        <section className="sheet inventario" aria-label="Catálogo">
          <div className="filtros">
            <div className="buscar">
              <I name="Search" size={19} />
              <input
                value={f.busca}
                placeholder="Código, actividad o zona"
                aria-label="Buscar partida"
                onChange={(e) =>
                  filtrar({
                    busca: e.target.value,
                    estado:
                      e.target.value.trim() && f.estado === filtrosInicio.estado ? 'Todas' : f.estado,
                  })
                }
              />
              {f.busca ? (
                <button aria-label="Limpiar búsqueda" onClick={() => filtrar({ busca: '' })}>
                  <I name="X" size={16} />
                </button>
              ) : null}
            </div>
            <label className="zona">
              <I name="MapPin" size={17} />
              <select
                id="zona-catalogo"
                value={f.zona}
                aria-label="Filtrar por zona"
                onChange={(e) => filtrar({ zona: e.target.value })}
              >
                <option value="Todas">Todas las zonas</option>
                {zonas.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
              <I name="ChevronDown" size={16} />
            </label>
          </div>
          <div className="estados" role="group" aria-label="Estado de la partida">
            {[
              'Todas',
              'En ejecución',
              'Por iniciar',
              'Terminada',
              ...(partidas.some((x) => x.estado === 'Por recalcular') ? ['Por recalcular'] : []),
            ].map((x) => (
              <button key={x} aria-pressed={f.estado === x} onClick={() => filtrar({ estado: x })}>
                {x === 'Terminada' ? 'Terminadas' : x}
                <span>
                  {x === 'Todas' ? porZona.length : porZona.filter((t) => t.estado === x).length}
                </span>
              </button>
            ))}
          </div>
          <table className="lista">
            <thead>
              <tr>
                <th>Partida</th>
                <th>Avance</th>
                <th>Costo real</th>
                <th aria-sort={f.orden === 1 ? 'ascending' : f.orden === -1 ? 'descending' : 'none'}>
                  <button
                    onClick={() => filtrar({ orden: f.orden === 0 ? -1 : f.orden === -1 ? 1 : 0 })}
                  >
                    Pendiente{' '}
                    <I
                      name={f.orden ? 'ArrowDown' : 'ArrowUpDown'}
                      className={f.orden === 1 ? 'rotate-180' : ''}
                      size={14}
                    />
                  </button>
                </th>
                <th aria-label="Seleccionar" />
              </tr>
            </thead>
            <tbody>
              {visibles.map((x, posicion) => (
                <tr key={x.id} className={p.id === x.id ? 'selected' : ''} onClick={() => abrir(x)}>
                  <td>
                    <button
                      id={'fila-' + x.id}
                      aria-pressed={x.id === p.id}
                      onKeyDown={(e) => recorrer(e, posicion)}
                    >
                      <strong>{x.id}</strong>
                      <span>
                        {nombrePartida(x)}
                        <small>
                          {x.zona} ({x.unidad})
                        </small>
                      </span>
                    </button>
                  </td>
                  <td>
                    <Avance p={x} />
                  </td>
                  <td className="cifra-cat">{pesos(x.ac)}</td>
                  <td className="cifra-cat">{pesos(x.etc)}</td>
                  <td>
                    <I name="ChevronRight" size={15} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!lista.length ? (
            <div className="empty">
              <I name="Search" size={26} />
              <h3>Sin coincidencias</h3>
              <p>Prueba otro código o amplía los filtros.</p>
              <button className="vbtn" onClick={() => set({ ...filtrosInicio, estado: 'Todas' })}>
                Limpiar filtros
              </button>
            </div>
          ) : (
            <div className="paginar">
              <span aria-live="polite">
                {lista.length === 1
                  ? '1 partida'
                  : `${inicio + 1}–${inicio + visibles.length} de ${lista.length} partidas`}
              </span>
              <div className="renglon">
                <button
                  aria-label="Página anterior"
                  className="iconBtn"
                  disabled={!pagina}
                  onClick={() => filtrar({ pagina: pagina - 1 })}
                >
                  <I name="ChevronLeft" />
                </button>
                <span>
                  {pagina + 1} / {Math.ceil(lista.length / limite)}
                </span>
                <button
                  aria-label="Página siguiente"
                  className="iconBtn"
                  disabled={inicio + limite >= lista.length}
                  onClick={() => filtrar({ pagina: pagina + 1 })}
                >
                  <I name="ChevronRight" />
                </button>
              </div>
            </div>
          )}
        </section>
        <div className="ficha-desktop">
          {lista.length ? (
            ficha
          ) : (
            <div className="sheet empty">
              <I name="Layers" />
              <p>Selecciona una partida para ver sus costos y fuentes.</p>
            </div>
          )}
        </div>
      </div>
      {modo === 'ficha' && (
        <Modal title="Ficha de partida" sub="" close={() => ver(null)} kind="ficha-mobile">
          {ficha}
        </Modal>
      )}
      {modo && modo !== 'ficha' && (
        <Editor
          p={modo.partida}
          desactualizada={cerrada || modo.version !== version || modo.partida.id !== p.id}
          ocupado={ocupado}
          cerrar={() => ver(null)}
          enviar={(files) => {
            ver(null)
            enviar(files)
          }}
        />
      )}
    </>
  )
}
