import React, { useEffect, useState } from 'react'
import { type Panel, solicitarApi } from './motor'
import { ConMontos } from './Cifras'
import { I, Modal } from './ui'
import { fecha, pesos, textoLocal } from './formato'

type Registro = {
  version: number
  evento: string
  escenario: string
  entrega: string
  utilidad: number
  criticas: string[]
  partidas: string[]
  observacion: string
  categoria: string
}
type MemoriaLocal = { version: number; ensayo: number; pendientes: number; antecedentes: Registro[] }
type Respuesta = {
  version: number
  ensayo: number
  origen: string
  aviso: string
  bloques: { tema: string; texto: string; fuente: string }[]
}

export function Memoria({ p }: { p: Panel }) {
  const [datos, leer] = useState<MemoriaLocal | null>(null)
  const [intento, reintentar] = useState(0)
  const [error, fallo] = useState('')
  useEffect(() => {
    let vigente = true,
      temporizador = 0,
      consultas = 0
    leer(null)
    fallo('')
    async function actualizar() {
      try {
        const r = await solicitarApi<MemoriaLocal>('/api/memoria')
        if (!vigente) return
        if (r.version !== p.version || r.ensayo !== p.estado.ronda)
          throw new Error('La versión cambió. Actualiza la página para revisar el nuevo cierre.')
        if (!r.pendientes) {
          const ultima = r.antecedentes[0]
          if (
            !ultima ||
            ultima.version !== p.version ||
            ultima.entrega !== p.activo.entrega ||
            ultima.utilidad !== p.activo.utilidad ||
            JSON.stringify(ultima.criticas) !== JSON.stringify(p.criticas) ||
            r.antecedentes.some(
              (a) =>
                !a.observacion ||
                a.categoria !==
                  [p.calculo.obra, 'ensayo-' + r.ensayo, p.calculo.corte, 'v' + a.version].join('/'),
            )
          )
            throw new Error('Los antecedentes de GRAIL no coinciden con este cierre.')
        }
        leer(r)
        if (r.pendientes && ++consultas < 24) temporizador = window.setTimeout(actualizar, 1600)
      } catch (e) {
        if (vigente) fallo(e instanceof Error ? e.message : 'Memoria sin conexión.')
      }
    }
    void actualizar()
    return () => {
      vigente = false
      clearTimeout(temporizador)
    }
  }, [p, intento])
  const actual = datos?.version === p.version ? datos : null
  return (
    <section className="sheet memoria-obra">
      <div className="juntos">
        <h2>
          Memoria GRAIL <small>Ensayo {p.estado.ronda}</small>
        </h2>
        <span
          role="status"
          className={'etiqueta ' + (error || actual?.pendientes ? 'naranja' : actual ? 'verde' : '')}
        >
          {error
            ? 'Sin verificar'
            : actual
              ? actual.pendientes
                ? 'Pendiente · ' + actual.pendientes
                : 'Verificada'
              : 'Consultando…'}
        </span>
      </div>
      {actual && !actual.pendientes && !error ? (
        <details>
          <summary>Ver antecedentes del ensayo ({actual.antecedentes.length})</summary>
          {actual.antecedentes.map((a) => (
            <article key={a.version}>
              <b>
                v{a.version} · {a.evento}
              </b>
              <p>
                {a.escenario} · <span className="numero">{pesos(a.utilidad)}</span> ·{' '}
                {fecha(a.entrega, true)}
              </p>
              <p>
                Críticas · {a.criticas.join(', ') || 'Ninguna'}
                {a.partidas.length ? ' · Rectificadas · ' + a.partidas.join(', ') : ''}
              </p>
            </article>
          ))}
        </details>
      ) : (
        <div className="juntos">
          <p>
            {error ||
              'Registro en SQLite. La memoria opcional debe verificar los eventos de este ensayo.'}
          </p>
          <button className="linkbtn" onClick={() => reintentar((x) => x + 1)}>
            Actualizar
          </button>
        </div>
      )}
    </section>
  )
}
const sugerencias = [
  '¿Cuál es la utilidad prevista?',
  'Comparar dotaciones de P165',
  '¿Qué determina la ruta crítica?',
  '¿Qué falta para aprobar?',
  '¿Qué alertas hay?',
  '¿Qué indica Bodega para P165?',
  '¿Cuál es el estado de las últimas promesas?',
  '¿Qué recuerda GRAIL?',
]
type Perfil = { id: string; modelo: string; externo: boolean }

export function Consulta({
  p,
  cerrar,
  recargar,
}: {
  p: Panel
  recargar: () => Promise<void>
  cerrar: () => void
}) {
  const [texto, editar] = useState(sugerencias[0])
  const [respuesta, mostrar] = useState<Respuesta | null>(null)
  const [ocupado, esperar] = useState(false)
  const [error, fallo] = useState('')
  const [opciones, configurar] = useState<Perfil[]>([])
  const [id, elegir] = useState('reglas')
  const [permiso, permitir] = useState(false)
  const [aviso, avisar] = useState('')
  const [vencida, invalidar] = useState(false)
  const perfil = opciones.find((o) => o.id === id)
  const pregunta = texto.trim()
  const externo = id === 'deepseek' || !!perfil?.externo
  useEffect(() => {
    let vigente = true
    solicitarApi<{ proveedores: Perfil[] }>('/api/proveedores')
      .then(({ proveedores }) => {
        if (vigente)
          configurar(proveedores.filter((o) => typeof o.externo === 'boolean' && o.id !== 'reglas'))
      })
      .catch(() => {
        if (vigente)
          avisar('No se pudo consultar la lista de proveedores. Siguen disponibles las reglas locales.')
      })
    return () => {
      vigente = false
    }
  }, [])
  async function consultar() {
    if (ocupado || vencida || (externo && !permiso) || pregunta.length < 3) return
    esperar(true)
    permitir(false)
    fallo('')
    mostrar(null)
    try {
      const res = await solicitarApi<Respuesta>('/api/controller', {
        version: p.version,
        pregunta,
        proveedor: perfil?.id ?? 'reglas',
      })
      if (res.version !== p.version || res.ensayo !== p.estado.ronda)
        throw new Error('409 · Cierre desactualizado.')
      mostrar(res)
    } catch (e) {
      const mensaje = e instanceof Error ? e.message : 'No se pudo responder.'
      if (mensaje.startsWith('409')) invalidar(true)
      else fallo(mensaje)
    } finally {
      esperar(false)
    }
  }
  function cambiar(t: string) {
    editar(t)
    mostrar(null)
    permitir(false)
    fallo('')
  }
  return (
    <Modal
      title="Consultar al Controller"
      sub={'Solo lectura · ' + p.calculo.obra + ' · v' + p.version}
      close={cerrar}
      kind="consulta-modal"
    >
      <form
        className="consulta"
        onSubmit={(e) => {
          e.preventDefault()
          void consultar()
        }}
      >
        <label>
          Pregunta sobre el cierre
          <textarea
            required
            minLength={3}
            maxLength={500}
            disabled={ocupado || vencida}
            value={texto}
            onChange={(e) => cambiar(e.target.value)}
          />
        </label>
        {opciones.length > 0 && (
          <label>
            Método de consulta
            <select
              value={id}
              disabled={ocupado || vencida}
              onChange={(e) => {
                elegir(e.target.value)
                cambiar(texto)
              }}
            >
              <option value="reglas">Reglas locales</option>
              {opciones.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.id === 'deepseek' ? 'DeepSeek Flash' : o.id + ' · ' + o.modelo} ·{' '}
                  {o.id === 'deepseek' || o.externo ? 'externo' : 'local'}
                </option>
              ))}
            </select>
          </label>
        )}
        {aviso && <p role="status">{aviso}</p>}
        {externo && (
          <label className="permiso-proveedor">
            <input
              type="checkbox"
              checked={permiso}
              onChange={(e) => permitir(e.target.checked)}
              disabled={ocupado || vencida}
            />
            Autorizo enviar esta pregunta completa a {perfil?.id}. Usaré solo datos simulados, sin
            información personal ni claves.
          </label>
        )}
        <div className="juntos consulta-pie">
          <span>
            {perfil?.id === 'deepseek' ? 'DeepSeek Flash' : (perfil?.id ?? 'Reglas locales')} · Una
            partida por pregunta
          </span>
          <button
            type="submit"
            className="vbtn primary"
            disabled={ocupado || pregunta.length < 3 || vencida || (externo && !permiso)}
          >
            {ocupado ? 'Consultando…' : 'Consultar'} <I name="ArrowRight" />
          </button>
        </div>
        {vencida && (
          <div role="alert">
            El cierre cambió. Actualiza antes de consultar otra vez.{' '}
            <button
              className="linkbtn"
              type="button"
              onClick={() => {
                cerrar()
                void recargar()
              }}
            >
              Recargar panel
            </button>
          </div>
        )}
        {error && <p role="alert">{error}</p>}
        {respuesta && (
          <div role="status" className="consulta-resultado">
            <strong>
              {respuesta.origen === 'reglas'
                ? 'Reglas locales'
                : respuesta.origen === 'deepseek'
                  ? 'DeepSeek Flash'
                  : respuesta.origen}{' '}
              · Ensayo {respuesta.ensayo} · v{respuesta.version}
            </strong>
            {respuesta.aviso && <p>{respuesta.aviso}</p>}
            {respuesta.bloques.map((b, i) => (
              <article key={b.tema + i}>
                <p>
                  <ConMontos texto={textoLocal(b.texto)} />
                </p>
                <small>Fuente · {b.fuente}</small>
              </article>
            ))}
          </div>
        )}
        <div className="temas">
          {sugerencias.map((t) => (
            <button
              key={t}
              type="button"
              disabled={ocupado || vencida}
              aria-pressed={t === texto}
              onClick={() => cambiar(t)}
            >
              {t}
            </button>
          ))}
        </div>
      </form>
    </Modal>
  )
}
