import React, { useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Modal, I } from './ui'
import { nombreAgente } from './secciones'
import { solicitarApi, type Panel } from './motor'
import type { Adjunto, Lectura } from './AdjuntoChat'
import { fecha, numero } from './formato'
import {
  Referencias,
  Hechos,
  Diferencias,
  comprobarPropuesta,
  cantidad,
} from './EvidenciaDocumental'

type Extraccion = Required<Pick<Lectura, 'propuesta' | 'llamadas' | 'descartados'>> & {
  token: string
  version: number
}
type Props = {
  p: Panel
  adjunto: Adjunto
  lectura: Lectura
  flash: boolean
  cerrar: () => void
  reemplazar: (a: Adjunto) => void
  invalidar: () => void
  archivada: () => void
  releer: (corte: string) => Promise<Adjunto>
}

export function RevisionActa({
  p,
  adjunto,
  lectura,
  flash,
  cerrar,
  reemplazar,
  invalidar,
  archivada,
  releer,
}: Props) {
  const { propuesta: doc, llamadas, descartados, fragmentos } = lectura
  const [corte, cambiar] = useState(doc.corte)
  const [permiso, autorizar] = useState(false)
  const [seleccion, elegir] = useState<number[]>([])
  const [confirmando, confirmar] = useState(false)
  const [error, fallar] = useState('')
  const [avance, informar] = useState('')
  const lock = useRef(false)
  const inicio = useRef<HTMLDivElement>(null)
  const ocupado = !!avance
  const cambio = corte !== doc.corte
  const sugerencias = doc.hechos.filter((h) => h.metodo === 'deepseek-flash' || h.metodo === 'ia')
  const locales = doc.hechos.length - sugerencias.length
  function arriba() {
    requestAnimationFrame(() => {
      const dialogo = inicio.current?.closest('dialog')
      dialogo?.scrollTo(0, 0)
      inicio.current?.focus({ preventScroll: true })
    })
  }
  async function operar(accion: 'fecha' | 'extraer' | 'archivar') {
    if (lock.current || !adjunto.token || !corte) return
    if (cambio !== (accion === 'fecha')) return
    if (accion === 'extraer' && (!permiso || !flash)) return
    if (accion === 'archivar' && !confirmando) return
    if (adjunto.version !== p.version || Date.now() >= adjunto.vence) return invalidar()
    lock.current = true
    autorizar(false)
    fallar('')
    informar(
      accion === 'fecha'
        ? 'Actualizando lectura local…'
        : accion === 'archivar'
          ? 'Archivando el acta…'
          : 'El servicio externo está leyendo el acta y revisando diferencias con los gemelos…',
    )
    const { token, version } = adjunto
    try {
      if (accion === 'archivar') {
        const r = await solicitarApi<{ version: number; estado: { ronda: number } }>(
          '/api/accion',
          {
            accion,
            version,
            token,
            corte,
            seleccion,
          },
        )
        if (
          !Number.isSafeInteger(r.version) ||
          r.version <= version ||
          r.estado?.ronda !== p.estado.ronda
        )
          return invalidar()
        archivada()
        return
      }
      if (accion === 'fecha') {
        const nuevo = await releer(corte)
        if (nuevo.error) throw new Error(nuevo.error)
        reemplazar(nuevo)
      } else {
        const vence = Date.now() + 15 * 60_000
        const r = await solicitarApi<Extraccion>('/api/chat/extraer', {
          version,
          token,
          compartir_texto: true,
        })
        if (r.version !== version || r.propuesta?.corte !== corte) return invalidar()
        comprobarPropuesta(r.propuesta, fragmentos)
        if (!r.token || !Array.isArray(r.llamadas) || !Number.isInteger(r.descartados))
          throw new Error('La lectura del servicio externo está incompleta. Se conserva la vista anterior.')
        reemplazar({
          ...adjunto,
          token: r.token,
          vence,
          lectura: {
            ...lectura,
            propuesta: r.propuesta,
            llamadas: r.llamadas,
            descartados: r.descartados,
          },
        })
      }
      elegir([])
    } catch (e) {
      const mensaje = e instanceof Error ? e.message : 'No se pudo completar la operación.'
      if (mensaje.startsWith('409')) return invalidar()
      confirmar(false)
      fallar(mensaje)
    } finally {
      lock.current = false
      informar('')
      arriba()
    }
  }
  return createPortal(
    <Modal
      kind="ad-revision"
      title={confirmando ? '¿Archivar esta acta?' : 'Revisar acta'}
      sub={'Ensayo ' + p.estado.ronda + ' con datos simulados'}
      close={() => {
        if (!lock.current) cerrar()
      }}
    >
      <div className="ad-contenido" ref={inicio} tabIndex={-1}>
        <div className="ad-linea">
          <b>{adjunto.nombre}</b>
          {!confirmando && (
            <label>
              Fecha de referencia
              <input
                type="date"
                value={corte}
                disabled={ocupado}
                onChange={(e) => {
                  cambiar(e.currentTarget.value)
                  autorizar(false)
                  fallar('')
                }}
              />
            </label>
          )}
        </div>
        {error && (
          <div className="ad-error" role="alert">
            {error}
          </div>
        )}
        {confirmando ? (
          <>
            <p>
              Se guardará el texto completo en el archivo local del ensayo para el{' '}
              {fecha(corte, true)}.
            </p>
            <p>
              <b>
                {cantidad(locales, 'hecho local', 'hechos locales')} y{' '}
                {cantidad(seleccion.length, 'propuesta del servicio externo', 'propuestas del servicio externo')}
              </b>{' '}
              pasarán a la memoria de obra. Las diferencias se recalcularán con esos datos.
            </p>
            <p>
              El registro crea una versión nueva e invalida las vistas previas. Los cálculos se
              mantienen.
            </p>
            <div className="ad-acciones">
              <button className="vbtn" disabled={ocupado} onClick={() => confirmar(false)}>
                Volver
              </button>
              <button
                className="vbtn primary"
                disabled={ocupado}
                onClick={() => void operar('archivar')}
              >
                Confirmar archivo
              </button>
            </div>
          </>
        ) : cambio ? (
          <>
            <p>
              Actualiza la lectura para comparar esta fecha. Se descartarán las sugerencias de la
              lectura anterior.
            </p>
            <div className="ad-acciones">
              <button className="vbtn" disabled={ocupado} onClick={() => cambiar(doc.corte)}>
                Cancelar cambio
              </button>
              <button
                className="vbtn dark"
                disabled={!corte || ocupado}
                onClick={() => void operar('fecha')}
              >
                Actualizar lectura
              </button>
            </div>
          </>
        ) : (
          <>
            <Referencias fragmentos={fragmentos} titulo="Revisar texto extraído" />
            <div className="ad-linea">
              <h3>{cantidad(doc.hechos.length, 'hecho detectado', 'hechos detectados')}</h3>
              {llamadas && (
                <small>
                  {cantidad(sugerencias.length, 'propuesta')},{' '}
                  {cantidad(descartados ?? 0, 'descartada')}
                </small>
              )}
            </div>
            {!!sugerencias.length && (
              <p>
                Marca solo las sugerencias del servicio externo que respaldan las citas. Los hechos locales se
                incluyen al archivar.
              </p>
            )}
            <Hechos
              p={p}
              doc={doc}
              fragmentos={fragmentos}
              seleccion={seleccion}
              elegir={ocupado ? undefined : elegir}
            />
            {!!doc.contrastes.length && (
              <>
                <h3>Posibles contradicciones ({doc.contrastes.length})</h3>
                {!!sugerencias.length && (
                  <small>
                    Vista previa con todas las propuestas, incluidas las que aún no seleccionas.
                  </small>
                )}
                <Diferencias p={p} doc={doc} />
              </>
            )}
            {llamadas ? (
              <details>
                <summary>
                  Ver ejecución ({cantidad(llamadas.length, 'llamada')}){' '}
                  <I name="ChevronDown" size={16} />
                </summary>
                {llamadas.map((l, i) => (
                  <small key={i}>
                    {i ? 'Priorización' : 'Extracción'},{' '}
                    {l.tokens == null ? 'Tokens sin informar' : numero(l.tokens) + ' tokens'}

                  </small>
                ))}
              </details>
            ) : (
              <div className="ad-externa">
                <b>Lectura con IA (opcional)</b>
                {flash ? (
                  <>
                    <p>
                      El servicio externo puede recibir la fecha, el texto y datos de diferencias y gemelos en
                      hasta dos llamadas con costo. Usa solo datos simulados.
                    </p>
                    <label>
                      <input
                        type="checkbox"
                        checked={permiso}
                        disabled={ocupado}
                        onChange={(e) => autorizar(e.currentTarget.checked)}
                      />{' '}
                      Autorizo el envío al servicio externo para esta extracción.
                    </label>
                    <button
                      className="vbtn dark"
                      disabled={!permiso || ocupado}
                      onClick={() => void operar('extraer')}
                    >
                      Extraer e investigar con asistencia externa
                    </button>
                  </>
                ) : (
                  <p>El servicio externo no está disponible. Puedes archivar la lectura local.</p>
                )}
              </div>
            )}
            <div className="ad-acciones">
              <button className="vbtn" disabled={ocupado} onClick={cerrar}>
                Volver a {nombreAgente}
              </button>
              <button
                className="vbtn primary"
                disabled={ocupado}
                onClick={() => {
                  autorizar(false)
                  confirmar(true)
                  arriba()
                }}
              >
                <I name="FolderOpen" />
                Archivar evidencia
              </button>
            </div>
          </>
        )}
        {avance && <p role="status">{avance}</p>}
      </div>
    </Modal>,
    document.getElementById('root')!,
  )
}
