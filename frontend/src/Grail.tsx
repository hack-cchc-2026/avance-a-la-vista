import { Nombre } from './Nombres'
import { useState } from 'react'
import { useEstadoServidor } from './EstadoServidor'
import { pesos } from './formato'
import { solicitarApi } from './motor'
import type { Datos } from './chat'
import './grail.css'

export type Inventario = {
  eventos: number
  pendientes: number
  fuentes: { fuente: string; nombre: string; registros: number; entidades: string[]; version: number; verificado: boolean }[]
}

type Pagina = {
  version: number
  ensayo: number
  lectura: string
  reiniciada: boolean
  resultado: Datos
}

const estados: Record<string, string> = {
  pendiente: 'Verificación pendiente. Vuelve a consultar en unos minutos.',
  sin_resultados: 'Sin coincidencias para estos filtros.',
  no_disponible: 'No se pudo consultar la memoria de obra. Vuelve a intentarlo.',
  inconsistente: 'Las fuentes y el índice no coinciden. Se bloqueó la lectura.',
  desactualizada: 'El cierre cambió durante la búsqueda. Actualiza y vuelve a consultar.',
  parcial: 'Lectura parcial',
  verificada: 'Evidencia verificada',
}

function cierre(fila: Datos, consultado: unknown) {
  if (fila.vigencia === 'historica' && Number.isSafeInteger(consultado) && fila.version === consultado)
    return 'antecedente del cierre ' + consultado
  const nombre = fila.vigencia === 'historica' ? 'cierre anterior'
    : fila.vigencia === 'revision_actual' ? 'cierre consultado' : 'cierre'
  return Number.isSafeInteger(fila.version) ? nombre + ' ' + fila.version : 'sin número de cierre'
}

export function Hallazgos({ datos, desactivada = false }: { datos: Datos; desactivada?: boolean }) {
  const filas = Array.isArray(datos.evidencias) ? datos.evidencias.filter(e => e && typeof e === 'object') : []
  const titulo = datos.filtrado ? 'Lectura limitada por permisos o privacidad'
    : datos.memoria_desactivada || (desactivada && datos.estado === 'pendiente') ? 'Memoria documental desactivada'
    : datos.truncamiento && !filas.length ? 'La evidencia supera el límite de la consulta'
    : datos.sin_hechos && datos.estado === 'sin_resultados' ? 'Acta sin hechos verificables'
    : estados[String(datos.estado)] ?? 'Estado sin confirmar'
  return (
    <div className="gr-hallazgos">
      <strong>{titulo}</strong>
      {datos.vigencia === 'historica' && <p>Antecedentes históricos. No confirman el cierre vigente.</p>}
      {datos.escribiendo === true && <p>GRAIL está actualizando el índice.</p>}
      {typeof datos.version_consultada === 'number' && <p>Cierre consultado {datos.version_consultada}
        {typeof datos.ultima_version_verificada === 'number' && ' · Último cierre verificado ' + datos.ultima_version_verificada}
      </p>}
      {typeof datos.version_consultada !== 'number' && typeof datos.ultima_version_verificada === 'number' &&
        <p>Último cierre verificado {datos.ultima_version_verificada}</p>}
      {typeof datos.pendientes === 'number' && datos.pendientes > 0 &&
        <p>{datos.pendientes === 1 ? '1 evento pendiente' : datos.pendientes + ' eventos pendientes'}</p>}
      {datos.sin_hechos === true && <p>Hay actas sin mediciones verificables. Consulta otra fuente o solicita la medición.</p>}
      {datos.linea_base === 'no_disponible' && <p>No se pudo verificar la línea base.</p>}
      {filas.length > 0 && <p>{filas.length === 1 ? '1 resultado' : filas.length + ' resultados'}
        {datos.parcial === true && !datos.truncamiento && ' (vista parcial)'}</p>}
      {datos.truncamiento === 'filas' || datos.truncamiento === 'caracteres' ? (
        <p>Límite de {datos.truncamiento} alcanzado. {typeof datos.siguiente === 'number'
          ? 'Hay más resultados desde la posición ' + (datos.siguiente + 1) + '.' : 'Acota la búsqueda.'}</p>
      ) : null}
      {datos.contradicciones_truncadas === true && <p>Se muestran las primeras 12 contradicciones.</p>}
      {filas.map((e, i) => (
        <details key={i}>
          <summary>
            {String(e.tipo === 'Línea base' ? e.categoria : e.tipo || 'Evidencia')}
            {typeof e.folio === 'string' && e.folio && ' ' + e.folio}
            {typeof e.fragmento === 'string' && ', fragmento ' + e.fragmento}
            {' (' + cierre(e, datos.version_consultada) + ')'}
          </summary>
          <small>{String(e.fuente)}{Array.isArray(e.filas) && (e.filas.length === 1 ? ', fila ' : ', filas ') + e.filas.join(', ')}</small>
          {Array.isArray(e.relaciones) && e.relaciones.length > 0 &&
            <ul>{e.relaciones.map((rel: string, j: number) => {
              const [origen, destino, tipo] = String(rel).split('|')
              return <li key={j}>{destino ? <>{origen} → {destino} <small>{tipo?.replaceAll('_', ' ')}</small></> : String(rel)}</li>
            })}</ul>}
          {Array.isArray(e.contenido) ? e.contenido.map((fila: Datos, j: number) =>
            <dl key={j} className="gr-ficha">
              {Object.entries(fila).filter(([,v]) => v !== '').map(([k,v]) =>
                <div key={k}><dt>{k.replaceAll('_', ' ')}</dt>
                  <dd>{k.endsWith('_clp') && Number.isFinite(Number(v)) ? pesos(Number(v)) : String(v)}</dd>
                </div>)}
            </dl>) : <pre>{String(e.contenido ?? e.folio ?? '')}</pre>}
          {Array.isArray(e.hechos) && e.hechos.map((h: Datos, j: number) =>
            <p key={j}>{[h.indicador ?? h.campo, h.valor, h.unidad, h.corte ?? e.corte].filter(v => v != null).join(' · ')}</p>)}
          {e.contradiccion === true && <b>Hay contradicciones en esta acta.</b>}
          {e.truncado === true && <small>Se muestra un extracto de la fuente.</small>}
          <small>Observación {String(e.observacion ?? e.id)}</small>
        </details>
      ))}
    </div>
  )
}

function enfocarAviso(aviso: HTMLParagraphElement | null) {
  // El botón de página pierde el foco al deshabilitarse. Respeta si la persona ya se movió.
  if (aviso && document.activeElement === document.body) aviso.focus()
}

export function Explorador({ inventario, version, ensayo }: {
  inventario: Inventario; version: number; ensayo: number
}) {
  const { fuentes, pendientes, eventos } = inventario
  const { estado, grail, recuperando } = useEstadoServidor()
  const [entidad, cambiar] = useState('')
  const [pagina, mostrar] = useState<Pagina & { ruta: number[] }>()
  const resultado = pagina?.resultado
  const paginas = pagina?.ruta ?? [0]
  const [leyendo, esperar] = useState(false)
  const [error, avisar] = useState('')
  const entidades = [...new Set(fuentes.flatMap(f => f.entidades))].filter(id => /^P\d{3}$/.test(id)).sort()
  const visibles = fuentes.filter(f => !entidad || f.entidades.includes(entidad))
  async function consultar(ruta?: number[]) {
    if (leyendo) return
    esperar(true)
    avisar('')
    try {
      const params = new URLSearchParams({ version: String(version), ensayo: String(ensayo) })
      if (entidad) params.set('entidad', entidad)
      // Anterior puede volver a cero. Solo una consulta nueva descarta la lectura.
      if (ruta && pagina) params.set('lectura', pagina.lectura)
      params.set('desde', ruta ? String(ruta[ruta.length - 1]) : '0')
      const r = await solicitarApi<Pagina>('/api/archivo/grail?' + params)
      if (r.version !== version || r.ensayo !== ensayo) throw Error('Actualiza el archivo para ver el cierre vigente.')
      mostrar({ ...r, ruta: r.reiniciada || !ruta ? [0] : ruta })
    } catch (e) {
      mostrar(undefined)
      avisar(e instanceof Error ? e.message.replace(/^409 /, '') : 'No se pudo consultar la memoria de obra.')
    } finally {
      esperar(false)
    }
  }
  return (
    <section className="ad-lista gr-explorar" aria-label="Explorar GRAIL">
      <h2>Fuentes de la obra</h2>
      <div className="gr-cifras">
        <span><b>{fuentes.filter(f => f.verificado).length} de {fuentes.length}</b> Fuentes verificadas</span>
        <span><b>{eventos - pendientes} de {eventos}</b> Eventos verificados</span>
        <span><b>{entidades.length}</b> Partidas en las fuentes</span>
      </div>
      <p role="status">{estado === 'error' ? 'No se pudo verificar el estado de GRAIL. Usa «Actualizar» para reintentar.'
        : estado !== 'listo' ? 'Comprobando las fuentes…'
        : recuperando ? 'Reanudando la sincronización…'
        : !grail ? 'Memoria documental desactivada. Los cambios quedan pendientes de verificación.'
        : pendientes || fuentes.some(f => !f.verificado) ? 'Hay cambios por verificar. Pulsa «Actualizar» para ver el avance.'
        : 'Fuentes al día'}</p>
      <form onSubmit={e => { e.preventDefault(); void consultar() }}>
        <label>Partida
          <select value={entidad} disabled={leyendo} onChange={e => {
            cambiar(e.target.value); mostrar(undefined); avisar('')
          }}>
            <option value="">Todas las partidas</option>
            {entidades.map(id => <option key={id} value={id}><Nombre>{id}</Nombre></option>)}
          </select>
        </label>
        <button className="vbtn" disabled={leyendo}>{leyendo ? 'Buscando…' : 'Consultar evidencias'}</button>
      </form>
      {error && <p ref={enfocarAviso} tabIndex={-1} role="alert">{error}</p>}
      {pagina && resultado && <>
        <div aria-live="polite" aria-busy={leyendo}>
          {pagina.reiniciada && <p key={pagina.lectura} ref={enfocarAviso} tabIndex={-1}>
            Las evidencias cambiaron. Se muestra la primera página actualizada.
          </p>}
          <Hallazgos desactivada={estado === 'listo' && !grail && !recuperando} key={pagina.lectura + '-' + paginas[paginas.length - 1]} datos={resultado} />
        </div>
        {(paginas.length > 1 || typeof resultado.siguiente === 'number') &&
          <nav className="gr-paginas" aria-label="Páginas de evidencias">
            <button className="vbtn" disabled={leyendo || paginas.length === 1}
              onClick={() => void consultar(paginas.slice(0, -1))}>Anterior</button>
            <span>Página {paginas.length}</span>
            <button className="vbtn" disabled={leyendo || typeof resultado.siguiente !== 'number'}
              onClick={() => void consultar([...paginas, Number(resultado.siguiente)])}>Siguiente</button>
          </nav>}
      </>}
      <details>
        <summary>Fuentes de origen ({visibles.length})</summary>
        {visibles.map(f => <div className="gr-fuente" key={f.fuente}>
          <div><b>{f.nombre}</b><small>{f.fuente}, cierre {f.version}</small></div>
          <span>{f.registros} {f.registros === 1 ? 'registro' : 'registros'}, {f.verificado ? 'verificada' : 'pendiente'}</span>
        </div>)}
      </details>
    </section>
  )
}
