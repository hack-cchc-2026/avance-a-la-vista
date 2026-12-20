import { Hallazgos } from './Grail'
import { useCallback, useEffect, useRef, useState } from 'react'
import { type Cuenta, type Obra, ErrorGestion } from './carteraDatos'
import { ConMontos } from './Cifras'
import { useEstadoServidor } from './EstadoServidor'
import { fecha, numero, pesos, textoLocal } from './formato'
import { fetchPanel } from './sesion'
import { I } from './ui'
import './informe-corte.css'

type Props = {
  obra: Obra
  cuenta: Cuenta
  analisis: number
  tipo: string
  onConflicto: () => void
  onCerrar: () => void
}

type Accion = 'ver' | 'local' | 'flash'
type Paso = {
  fecha: string
  revision: number
  personal: number | null
  suministro: string | null
  fin: string | null
  holgura: number | null
  costo: number
  avance: number | null
  unidad?: string | null
  fichas: Record<string, string>
  citas: { tipo: string; evento: number; referencias: string[]; grail: string | null }[]
}
type Informe = {
  obra: number
  analisis: number
  nombre: string
  tipo: string
  titulo: string
  partida: string
  hechos: string[]
  pasos: [Paso, Paso]
  roles: Record<string, string>
  plan: string[]
  prioridad: string
  propuesta: string[]
  evidencias?: Record<string, { clave: string; grail?: Record<string, unknown> }>
  indicio: string
  hipotesis: string
  incertidumbres: string[]
  modo: string
  llamadas: { id: string | null; modelo: string; tokens: number | null }[]
  actualizado?: string
}

function frase(texto: string) {
  return textoLocal(texto).replaceAll('$-', '−$')
}

function Cortes({ informe, unidad }: { informe: Informe; unidad?: string }) {
  const [previo, actual] = informe.pasos
  const filas: [string, (p: Paso) => string | null][] = [
    ['Costo CLP', (p) => (p.fin ? pesos(p.costo) : null)],
    ['Fin de partida', (p) => p.fin && fecha(p.fin, true)],
    [
      'Holgura',
      (p) => (p.holgura === null ? null : p.holgura + (p.holgura === 1 ? ' día' : ' días')),
    ],
    [
      'Avance',
      (p) => (p.avance === null ? null : [numero(p.avance), p.unidad ?? unidad].join(' ').trim()),
    ],
    ['Personas', (p) => (p.personal === null ? null : numero(p.personal))],
    ['Suministro', (p) => p.suministro],
  ]
  return (
    <table className="ic-matriz">
      <caption className="sr-only">Partida {informe.partida} en los dos cortes confirmados</caption>
      <thead>
        <tr>
          <th scope="col">
            Partida <strong>{informe.partida}</strong>
          </th>
          {informe.pasos.map((p) => (
            <th key={p.revision} scope="col">
              <time dateTime={p.fecha}>{fecha(p.fecha, true)}</time>
              <small>Rev. {p.revision}</small>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {filas.map(([campo, leer]) => {
          const antes = leer(previo)
          const despues = leer(actual)
          if (antes === null && despues === null) return null
          return (
            <tr key={campo}>
              <th scope="row">{campo}</th>
              <td>{antes ?? 'Sin dato'}</td>
              <td>{antes === despues ? despues : <strong>{despues ?? 'Sin dato'}</strong>}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function Gemelos({ informe }: { informe: Informe }) {
  return (
    <details className="ic-bloque">
      <summary>
        <I name="Layers" /> Voces de los gemelos <span>{informe.plan.length}</span>
        <I name="ChevronDown" />
      </summary>
      {informe.plan.map((rol) => (
        <div className="ic-rol" key={rol}>
          <h4>
            {informe.roles[rol]}
            {rol === informe.prioridad && <small>Revisar primero</small>}
          </h4>
          {informe.pasos.map((p) => (
            <p key={p.revision}>
              <time dateTime={p.fecha}>{fecha(p.fecha, true)}</time>
              <ConMontos texto={frase(p.fichas[rol])} />
            </p>
          ))}
        </div>
      ))}
    </details>
  )
}

function Fuentes({ informe }: { informe: Informe }) {
  return (
    <details className="ic-bloque">
      <summary>
        <I name="FileStack" /> Fuentes y ejecución <I name="ChevronDown" />
      </summary>
      {informe.pasos.map((p) => (
        <section className="ic-fuentes" key={p.revision}>
          <h4>
            {fecha(p.fecha, true)} · Revisión {p.revision}
          </h4>
          {p.citas.length === 0 && <p>Sin referencias para este corte.</p>}
          {p.citas.map((c) => (
            <div key={c.evento}>
              <b>
                {c.tipo === 'acta' ? 'Acta' : 'Programa'} #{c.evento}
              </b>
              {c.referencias.length > 0 && <span>{c.referencias.join(' · ')}</span>}
              <small>
                {c.grail ? 'Verificada en GRAIL · ' + c.grail : 'Local · sin verificar en GRAIL'}
              </small>
            </div>
          ))}
        </section>
      ))}
      <div className="ic-traza">
        <h4>{modoVisible(informe.modo)}</h4>
        <p>
          El motor Python calcula los importes y las fechas. La hipótesis orienta la revisión de
          jefatura.
        </p>
        <p>
          {informe.nombre} · Obra #{informe.obra} · Análisis #{informe.analisis}
        </p>
        {informe.actualizado && (
          <p>
            Guardado el {fecha(informe.actualizado, true)} a las {informe.actualizado.slice(11, 16)}{' '}
            UTC.
          </p>
        )}
        {Object.entries(informe.evidencias ?? {}).map(([ref, fuente]) => (
          fuente.grail ? <details key={ref}><summary>[{ref}] GRAIL</summary>
            <Hallazgos datos={fuente.grail} /></details> :
            <p key={ref}>[{ref}] {informe.roles[fuente.clave] ?? fuente.clave}</p>
        ))}
        {informe.propuesta.length > 0 && (
          <p>
            Selección del servicio externo ·{' '}
            {informe.propuesta.map((rol) => informe.roles[rol] ?? rol).join(' → ')}
          </p>
        )}
        <p>
          {informe.llamadas.length === 1
            ? '1 llamada registrada'
            : informe.llamadas.length + ' llamadas registradas'}
        </p>
        {informe.llamadas.map((llamada, i) => (
          <small key={i}>
            {i + 1}. Consulta asistida ·{' '}
            {llamada.tokens == null ? 'Consumo sin informar' : numero(llamada.tokens) + ' tokens'}

          </small>
        ))}
      </div>
    </details>
  )
}

function Resultado({ informe, obra, grail }: { informe: Informe; obra: Obra; grail: boolean }) {
  const unidad = obra.semanal
    ? obra.partidas.find((p) => p.codigo === informe.partida)?.unidad
    : undefined
  return (
    <>
      <section className="ic-hechos">
        <h3>
          <I name="ListChecks" /> Hechos comprobados
        </h3>
        {informe.hechos.map((hecho) => (
          <p key={hecho}>
            <ConMontos texto={frase(hecho)} />
          </p>
        ))}
      </section>
      <aside className="ic-indicio">
        <h3>
          <I name="Search" size={16} /> Hipótesis por verificar
        </h3>
        <p>{informe.hipotesis}</p>
        <small>
          {informe.roles[informe.prioridad]} · {informe.indicio}
        </small>
      </aside>
      <Cortes informe={informe} unidad={unidad} />
      <ul className="ic-dudas">
        {informe.incertidumbres.map((duda) => (
          <li key={duda}>
            {!grail && duda.startsWith('Análisis local. Usa Contrastar con GRAIL')
              ? 'Análisis local. Las referencias están pendientes de contraste con GRAIL.'
              : duda}
          </li>
        ))}
      </ul>
      <Gemelos informe={informe} />
      <Fuentes informe={informe} />
    </>
  )
}

function Consulta({ obra, cuenta, analisis, tipo, onCerrar, onConflicto }: Props) {
  const { flash, grail, estado } = useEstadoServidor()
  const [informe, mostrar] = useState<Informe | null>(null)
  const [accion, ocupar] = useState<Accion | null>('ver')
  const [error, avisar] = useState('')
  const [mensaje, anunciar] = useState('')
  const [consentimiento, autorizar] = useState(false)
  const solicitud = useRef<AbortController | null>(null)
  const conflicto = useRef(onConflicto)
  const lector = cuenta.rol === 'lector'
  const permiteFlash = !lector && estado === 'listo' && flash
  const { id, revision } = obra

  useEffect(() => {
    conflicto.current = onConflicto
  }, [onConflicto])
  useEffect(() => {
    if (!permiteFlash) autorizar(false)
  }, [permiteFlash])

  const consultar = useCallback(
    async (operacion: Accion) => {
      if (solicitud.current) return
      const peticion = new AbortController()
      solicitud.current = peticion
      autorizar(false)
      ocupar(operacion)
      avisar('')
      anunciar('')
      const limite = setTimeout(() => peticion.abort(), operacion === 'flash' ? 120000 : 45000)
      try {
        const respuesta = await fetchPanel('/api/gestion/investigar', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          redirect: 'error',
          signal: peticion.signal,
          body: JSON.stringify({
            id,
            revision,
            analisis,
            tipo,
            accion: operacion,
            consentimiento: operacion === 'flash',
          }),
        })
        if (solicitud.current !== peticion) return
        if ([401, 403, 409].includes(respuesta.status)) {
          mostrar(null)
          avisar('La obra o tu acceso cambiaron. Actualiza la cartera.')
          conflicto.current()
          return
        }
        const datos = await respuesta.json()
        if (solicitud.current !== peticion) return
        if (!respuesta.ok)
          throw new ErrorGestion(
            respuesta.status,
            datos.error || 'No se pudo recuperar el informe.'
          )
        if (
          datos.obra !== id ||
          datos.tipo !== tipo ||
          datos.analisis !== analisis ||
          datos.pasos?.length !== 2
        )
          throw new ErrorGestion(422, 'El informe no coincide con la alerta seleccionada.')
        mostrar(datos)
        if (operacion !== 'ver') {
          anunciar(
            modoVisible(datos.modo) +
              (lector
                ? ' · Consulta personal, sin cambios en el informe compartido.'
                : ' · Informe actualizado.')
          )
        }
      } catch (e) {
        if (solicitud.current === peticion) {
          avisar(
            e instanceof ErrorGestion
              ? e.message
              : operacion === 'ver'
                ? 'No se pudo abrir la investigación. Revisa la conexión y vuelve a intentarlo.'
                : 'No se recibió la respuesta. Vuelve a abrir el informe antes de repetir la consulta.'
          )
        }
      } finally {
        clearTimeout(limite)
        if (solicitud.current === peticion) {
          solicitud.current = null
          ocupar(null)
        }
      }
    },
    [id, revision, analisis, tipo, lector]
  )

  useEffect(() => {
    void consultar('ver')
    return () => {
      solicitud.current?.abort()
      solicitud.current = null
    }
  }, [consultar])

  const citas = informe?.pasos.flatMap((p) => p.citas) ?? []
  const verificadas = citas.filter((c) => c.grail).length
  return (
    <div className="ic-panel">
      <header className="ic-barra">
        <div>
          <small>
            <I name="Layers" size={16} /> Investigación · {informe?.partida ?? '#' + analisis}
          </small>
          <h2 id="titulo-informe-corte">{informe?.titulo ?? 'Análisis de cortes'}</h2>
          <p>
            {informe
              ? fecha(informe.pasos[0].fecha, true) + ' → ' + fecha(informe.pasos[1].fecha, true)
              : obra.nombre}
          </p>
        </div>
        <button
          className="iconBtn"
          type="button"
          aria-label="Cerrar investigación"
          onClick={onCerrar}
        >
          <I name="X" size={21} />
        </button>
      </header>
      <div className="ic-cuerpo">
        {accion === 'ver' && <p role="status">Consultando los dos cortes…</p>}
        {informe && (
          <>
            <Resultado informe={informe} obra={obra} grail={estado === 'listo' && grail} />
            <section className="ic-servicios">
              <h3>
                <I name="ShieldCheck" /> Respaldos en GRAIL
              </h3>
              <p>
                {citas.length
                  ? verificadas +
                    ' de ' +
                    citas.length +
                    ' referencias verificadas en este informe.'
                  : 'No hay fuentes que contrastar.'}
              </p>
              {estado === 'listo' && grail && citas.length > 0 && (
                <>
                  <button
                    type="button"
                    className="vbtn dark"
                    disabled={!!accion}
                    onClick={() => consultar('local')}
                  >
                    <I name="Scan" />{' '}
                    {accion === 'local' ? 'Contrastando…' : 'Contrastar con GRAIL'}
                  </button>
                  <small>
                    {lector
                      ? 'La consulta es privada y conserva el informe compartido.'
                      : 'El contraste actualiza el informe compartido con las reglas locales.'}
                  </small>
                </>
              )}
              {permiteFlash && (
                <div className="ic-flash">
                  <label>
                    <input
                      type="checkbox"
                      checked={consentimiento}
                      disabled={!!accion}
                      onChange={(e) => autorizar(e.target.checked)}
                    />
                    <span>
                      Autorizar al servicio externo solo para esta investigación
                      <small>
                        Se enviarán la alerta, indicios, fechas, fichas de los gemelos y antecedentes de GRAIL de ambos cortes al servicio externo.
                        Hasta cinco llamadas con costo. Se registrará la consulta y se actualizará el
                        informe compartido.
                      </small>
                    </span>
                  </label>
                  <button
                    className="vbtn primary"
                    type="button"
                    disabled={!consentimiento || !!accion}
                    onClick={() => {
                      if (permiteFlash && consentimiento) void consultar('flash')
                    }}
                  >
                    <I name="Search" />{' '}
                    {accion === 'flash' ? 'Investigando…' : 'Investigar con asistencia externa'}
                  </button>
                </div>
              )}
              <p role="status">{mensaje}</p>
            </section>
          </>
        )}
        {error && (
          <div className="ic-fallo" role="alert">
            <p>{error}</p>
            <button type="button" className="vbtn" onClick={() => consultar('ver')}>
              Volver a consultar informe
            </button>
          </div>
        )}
        {informe && (
          <footer className="ic-pie">
            {estado === 'listo' ? (
              <>
                <span>{grail ? 'GRAIL activo' : 'GRAIL desactivado'}</span>
                <span>
                  {lector ? 'Solo lectura' : flash ? 'Servicio externo configurado' : 'Servicio externo desactivado'}
                </span>
              </>
            ) : estado === 'cargando' ? (
              'Comprobando servicios…'
            ) : (
              'No se pudo comprobar el estado de los servicios.'
            )}
          </footer>
        )}
      </div>
    </div>
  )
}

export function InformeCorte(props: Props) {
  // Un cambio de cuenta o de revisión desecha la consulta y cualquier permiso de envío anterior.
  const { cuenta, obra, analisis, tipo } = props
  return (
    <Consulta
      key={[cuenta.id, cuenta.rol, obra.id, obra.revision, analisis, tipo].join('/')}
      {...props}
    />
  )
}

function modoVisible(modo: string) {
  if (modo === 'Reglas locales') return modo
  return modo.includes('reglas locales') ? 'Sin respuesta válida · reglas locales' : 'Consulta asistida'
}
