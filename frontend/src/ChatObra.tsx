import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Panel } from './motor'
import { EstadoServidor, useEstadoServidor } from './EstadoServidor'
import { type Previa, ejemplo } from './carga'
import { createPortal } from 'react-dom'
import { I, Modal } from './ui'
import { fecha, pesos } from './formato'
import { guardarBlob } from './Importar'
import { Plano } from './Modelo'
import { prepararAdjunto, VistaAdjunto, type Adjunto } from './AdjuntoChat'
import { fetchPanel, cuentaId } from './sesion'
import {
  conversar,
  exportarHilo,
  avisoChat,
  leerHilos,
  prefijoChat,
  claveHilo,
  CambioCierre,
  type Turno,
  type Hilo,
} from './chat'
import { Intercambio } from './TrazaChat'
import simbolo from './assets/simbolo.svg'
import { Inicio, Preguntas } from './PreguntasChat'
import './chat-lateral.css'

type Props = {
  p: Panel
  visible: boolean
  resumen?: HTMLDivElement | null
  lateral?: boolean
  cerrarLateral?: () => void
  ampliar?: () => void
  abrirArchivo?: () => void
  preguntaExterna?: { texto: string; id: number }
  lector?: boolean
  ir: (destino: 'Controller' | 'Resumen' | 'Gemelos' | 'Decisión') => void
  informe: () => void
  actualizar: () => Promise<void>
  revisar: (previa: Previa, lote: File[]) => void
}
const preguntaDoc =
  'Analiza el adjunto, contrasta con los gemelos e identifica riesgos y próximos pasos.'
export function ChatObra(props: Props) {
  const cuenta = cuentaId()
  return (
    <ChatActual
      key={[cuenta, props.p.estado.ronda, !!props.lector].join('.')}
      cuenta={cuenta}
      {...props}
    />
  )
}
function ChatActual({
  p,
  visible,
  resumen,
  lateral = false,
  cerrarLateral,
  ampliar,
  ir,
  informe,
  actualizar,
  revisar,
  abrirArchivo,
  preguntaExterna,
  lector,
  cuenta,
}: Props & { cuenta: number }) {
  const [desplegar, mostrarRespuesta] = useState(false)
  const ensayo = p.estado.ronda
  const [inicial] = useState(() => leerHilos(cuenta, ensayo))
  const [hilos, guardar] = useState(inicial.hilos)
  const [id, activar] = useState<string | null>(() => inicial.hilos[0]?.id ?? null)
  const [aviso, avisar] = useState(inicial.advertencia)
  const [borrador, escribir] = useState('')
  const [turno, cambiar] = useState<Turno | null>(null)
  const [adjunto, adjuntar] = useState<Adjunto | null>(null)
  const [leyendo, procesar] = useState(false)
  const [analizado, analizar] = useState(false)
  const [permiso, autorizar] = useState(false)
  const [expirado, vencer] = useState(false)
  const [arrastre, resaltar] = useState(false)
  const [modal, abrir] = useState<'historial' | 'eliminar' | 'datos' | null>(null)
  const [pendiente, bajar] = useState(false)
  const servicios = useEstadoServidor(visible)
  const nombreIA = !servicios.modelo || servicios.modelo === 'deepseek-flash' ? 'DeepSeek Flash' : servicios.modelo
  const perfil = servicios.estado === 'cargando' ? null : servicios.flash
  const [externo, elegirFlash] = useState(false)
  const local = !externo || perfil !== true
  const sugerida = useRef(false)
  useEffect(() => {
    elegirFlash(false)
    if (sugerida.current) editar('')
    autorizar(false)
    mostrarRespuesta(false)
  }, [p.version])
  useEffect(() => {
    if (perfil === false) {
      if (borrador || adjunto) elegirFlash(false)
      autorizar(false)
    }
  }, [perfil, borrador, adjunto])
  const campo = useRef<HTMLTextAreaElement>(null),
    archivo = useRef<HTMLInputElement>(null)
  const log = useRef<HTMLDivElement>(null),
    seguir = useRef(true)
  const externa = useRef<number | undefined>(undefined)
  // Si falla una escritura, mantenemos la última versión que el resto de pestañas conoce.
  const soloSesion = useRef(new Map<string, string | null>())
  const proceso = useRef<AbortController | null>(null)
  const hilo = hilos.find((h) => h.id === id)
  const ocupado = !!turno || leyendo
  const vencido = expirado || (!!adjunto && adjunto.version !== p.version)
  const pregunta = borrador.trim() || (adjunto ? preguntaDoc : '')
  const enviarHabilitado =
    !lector &&
    perfil !== null &&
    (!local || (!adjunto && pregunta.length >= 3 && borrador.length <= 500)) &&
    !ocupado &&
    !!pregunta &&
    (!adjunto || (!!adjunto.token && !vencido && (adjunto.tipo !== 'texto' || permiso)))
  const impacto = !vencido && !adjunto?.error ? adjunto?.impacto : undefined
  useEffect(
    () => () => {
      proceso.current?.abort()
    },
    [p.version]
  )
  useEffect(() => {
    if (!adjunto) return
    const timer = window.setTimeout(() => vencer(true), Math.max(0, adjunto.vence - Date.now()))
    return () => clearTimeout(timer)
  }, [adjunto])
  useLayoutEffect(() => {
    if (visible && lateral && !document.querySelector('dialog[open]')) {
      const destino = lector ? log.current : campo.current
      destino?.focus({ preventScroll: true })
    }
  }, [visible, lateral, lector])
  useLayoutEffect(() => {
    if (resumen || !visible || !log.current || !seguir.current) return
    const lista = log.current
    if (!hilo && !turno) {
      lista.scrollTop = 0
      return
    }
    const respuesta = lista.querySelector<HTMLElement>('.ch-turno:last-child')
    if (!turno && respuesta && respuesta.offsetHeight > lista.clientHeight) {
      lista.scrollTop = respuesta.offsetTop
    } else lista.scrollTop = lista.scrollHeight
  }, [turno, hilo, visible, adjunto, leyendo, modal, lateral, resumen])
  useEffect(() => {
    if (!visible) {
      abrir(null)
      autorizar(false)
      resaltar(false)
    }
  }, [visible])
  function editar(s: string) {
    sugerida.current = false
    escribir(s)
    autorizar(false)
  }
  function elegir(s: string) {
    editar(s)
    sugerida.current = p.sugerencias.includes(s)
    campo.current?.focus()
  }
  function quitar() {
    adjuntar(null)
    autorizar(false)
    analizar(false)
    vencer(false)
  }
  function elegirHilo(valor: string | null) {
    if (ocupado) return
    activar(valor)
    abrir(null)
    quitar()
    editar('')
    seguir.current = true
    bajar(false)
    requestAnimationFrame(() => campo.current?.focus())
  }
  useEffect(() => {
    if (!visible || lector || ocupado || !preguntaExterna || externa.current === preguntaExterna.id)
      return
    externa.current = preguntaExterna.id
    if (!preguntaExterna.texto) return
    if (
      (borrador.trim() || adjunto) &&
      !window.confirm(
        'Tienes una consulta en preparación. ¿Descartar su contenido y comenzar la investigación de Archivo?'
      )
    )
      return
    elegirHilo(null)
    editar(preguntaExterna.texto.slice(0, 800))
  }, [visible, lector, ocupado, preguntaExterna, borrador, adjunto])
  function vigente(h: Hilo) {
    const base = soloSesion.current.get(h.id)
    try {
      return (
        localStorage.getItem(claveHilo(cuenta, h)) ===
        (base === undefined ? JSON.stringify(h) : base)
      )
    } catch {
      return base === null
    }
  }
  function sincronizar() {
    const datos = leerHilos(cuenta, ensayo)
    for (const h of hilos) {
      if (soloSesion.current.has(h.id) && !vigente(h)) soloSesion.current.delete(h.id)
    }
    guardar((prev) => [
      ...prev.filter((h) => soloSesion.current.has(h.id)),
      ...datos.hilos.filter((h) => !soloSesion.current.has(h.id)),
    ])
    if (hilo && !vigente(hilo)) {
      proceso.current?.abort('conflicto')
      activar(null)
      autorizar(false)
      abrir(null)
      quitar()
      avisar(
        'Otra pestaña cambió o eliminó este hilo. Abre la conversación vigente para continuar.'
      )
    }
  }
  useEffect(() => {
    function alCambiar(e: StorageEvent) {
      if (
        cuenta === cuentaId() &&
        (e.key === null || e.key.startsWith(prefijoChat(cuenta, ensayo)))
      )
        sincronizar()
    }
    window.addEventListener('storage', alCambiar)
    return () => window.removeEventListener('storage', alCambiar)
  }, [cuenta, ensayo, hilo, hilos])
  async function eliminar() {
    if (!hilo || ocupado || cuenta !== cuentaId()) return
    if (!vigente(hilo)) return sincronizar()
    try {
      const versiones = new Set(hilo.turnos.filter(t => t.respuesta?.nativo).map(t => t.version))
      for (const version of versiones) {
        const r = await fetchPanel('/api/chat/borrar', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ hilo: hilo.id, ensayo, version }),
        })
        if (!r.ok) throw Error()
      }
      if (cuenta !== cuentaId() || !vigente(hilo)) return sincronizar()
      localStorage.removeItem(claveHilo(cuenta, hilo))
    } catch {
      avisar('No se pudo completar el borrado del hilo. Vuelve a intentarlo.')
      abrir(null)
      return
    }
    soloSesion.current.delete(hilo.id)
    const resto = hilos.filter((h) => h !== hilo)
    guardar(resto)
    elegirHilo(resto[0]?.id ?? null)
  }
  async function cargar(archivos?: File[]) {
    if (lector || cuenta !== cuentaId() || ocupado || archivos?.length === 0) return
    procesar(true)
    quitar()
    try {
      const lote = archivos ?? (await ejemplo(['04_ruta.xlsx'], new AbortController().signal))
      if (cuenta !== cuentaId()) return
      const a = await prepararAdjunto(p, lote)
      adjuntar(a)
      if (!archivos && a.token)
        editar(
          '¿Cómo afecta la planilla a la entrega y a la utilidad? ¿Qué debe revisar Dirección?'
        )
      if (a.error?.startsWith('409')) void actualizar()
    } catch {
      avisar('No se pudo abrir la planilla de ejemplo. Vuelve a adjuntarla.')
    } finally {
      procesar(false)
    }
  }
  async function enviar() {
    if (lector || cuenta !== cuentaId() || !enviarHabilitado || proceso.current) return
    if (hilo && !vigente(hilo)) return sincronizar()
    if (adjunto && Date.now() >= adjunto.vence) {
      vencer(true)
      return
    }
    const control = new AbortController()
    proceso.current = control
    const { version } = p
    const actual: Hilo = hilo ?? {
      id: crypto.randomUUID(),
      ensayo,
      turnos: [],
      actualizado: Date.now(),
    }
    const registro: Turno = {
      local,
      version,
      pregunta,
      eventos: [],
      documento: adjunto?.nombre,
      impacto: adjunto?.impacto,
    }
    const previas = actual.turnos
      .filter((t) => !t.error && t.version === version &&
        (t.local ? local && !!t.bloques : !t.respuesta?.respaldo_local && t.respuesta?.version === version && t.respuesta.ensayo === ensayo))
      .slice(-6)
      .map((t) => t.pregunta)
    const compartir_texto = adjunto?.tipo === 'texto' && permiso
    seguir.current = true
    bajar(false)
    mostrarRespuesta(true)
    cambiar({ ...registro })
    editar('')
    const pausa = window.setTimeout(() => control.abort('tiempo'), 150000)
    try {
      if (local) {
        const consulta = await fetchPanel('/api/controller', {
          method: 'POST',
          signal: control.signal,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pregunta, version, previas, proveedor: 'reglas' }),
        })
        const datos = await consulta.json()
        if (consulta.status === 409) throw new CambioCierre('El cierre cambió. Vuelve a consultar.')
        if (!consulta.ok) throw new Error(datos.error || 'No se pudo consultar el cierre.')
        if (
          control.signal.aborted ||
          datos.origen !== 'reglas' ||
          datos.version !== version ||
          datos.ensayo !== ensayo
        )
          throw new CambioCierre('El cierre cambió. Vuelve a consultar.')
        registro.bloques = datos.bloques
      } else {
        const r = await conversar(
          { pregunta, version, previas, hilo: actual.id, documento: adjunto?.token, compartir_texto },
          ensayo,
          control.signal,
          (e) => {
            registro.eventos = [...registro.eventos, e]
            cambiar({ ...registro })
          }
        )
        if (control.signal.aborted) throw new CambioCierre('El cierre cambió. Vuelve a consultar.')
        registro.respuesta = r
        registro.eventos = [...registro.eventos, { tipo: 'fin', ms: r.ms }]
        if (adjunto) analizar(true)
      }
    } catch (e) {
      if (e instanceof CambioCierre) {
        if (adjunto) vencer(true)
        void actualizar()
      }
      registro.error = control.signal.aborted
        ? control.signal.reason === 'tiempo'
          ? 'La consulta superó el tiempo de espera.'
          : 'El cierre cambió. Vuelve a consultar.'
        : e instanceof SyntaxError || e instanceof TypeError
          ? 'La conexión terminó sin una respuesta verificada.'
          : e instanceof Error
            ? avisoChat(e.message)
            : 'No se pudo recibir la respuesta.'
    } finally {
      clearTimeout(pausa)
      proceso.current = null
    }
    if (hilo && !vigente(hilo)) {
      cambiar(null)
      sincronizar()
      return
    }
    if (cuenta !== cuentaId()) return
    const nuevo = { ...actual, turnos: [...actual.turnos, registro], actualizado: Date.now() }
    guardar((prev) => [nuevo, ...prev.filter((h) => h.id !== nuevo.id)])
    activar(nuevo.id)
    cambiar(null)
    try {
      localStorage.setItem(claveHilo(cuenta, nuevo), JSON.stringify(nuevo))
      soloSesion.current.delete(nuevo.id)
    } catch {
      if (!soloSesion.current.has(nuevo.id))
        soloSesion.current.set(nuevo.id, hilo ? JSON.stringify(hilo) : null)
      avisar('Sin espacio en el navegador. Descarga el registro antes de salir.')
    }
  }
  function invalidarActa() {
    autorizar(false)
    vencer(true)
    void actualizar()
  }
  async function archivada() {
    quitar()
    await actualizar()
    if (cuenta !== cuentaId()) return
    if (abrirArchivo) abrirArchivo()
    else avisar('Acta archivada. Los cálculos se mantienen.')
  }
  if (!visible || resumen === null) return null
  const entrada = (
    <textarea
      rows={resumen ? 1 : 2}
      value={borrador}
      maxLength={local ? 500 : 800}
      aria-label="Mensaje para OdinIA"
      aria-describedby="ch-limite"
      ref={campo}
      onChange={(e) => editar(e.currentTarget.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault()
          void enviar()
        }
      }}
      placeholder={
        resumen
          ? 'Pregunta a OdinIA…'
          : adjunto
            ? 'Pregunta por el adjunto o envíalo para analizar…'
            : 'Pregunta por una partida o arrastra un archivo…'
      }
    />
  )
  const motor =
    perfil === true ? (
      <select
        aria-label="Motor del chat"
        value={local ? 'reglas' : 'flash'}
        disabled={ocupado}
        onChange={(e) => {
          elegirFlash(e.target.value === 'flash')
          autorizar(false)
        }}
      >
        <option value="reglas">Análisis local</option>
        <option value="flash">Autorizar {nombreIA}</option>
      </select>
    ) : null
  const avisoEnvio = local
    ? perfil === null
      ? 'Consultando servicios…'
      : borrador.length > 500
        ? 'Acorta la pregunta a 500 caracteres.'
        : adjunto
          ? 'Quita el adjunto para consultar el cierre'
          : 'Datos simulados · Sin envío externo'
    : 'Envío externo · Hasta 8 llamadas con costo'
  const problema = aviso && (
    <div className="ch-error" role="alert">
      <span>{aviso}</span>
      <button onClick={() => avisar('')}>Cerrar</button>
    </div>
  )
  if (resumen) {
    const ultimo = turno ?? hilo?.turnos.at(-1)
    return createPortal(
      <section className="hoy55" aria-label="Chat de obra">
        {problema}
        {adjunto || leyendo ? (
          <button className="volver55" onClick={ampliar}>
            <I name="Paperclip" />
            {leyendo ? 'Preparando vista previa…' : 'Continuar con el adjunto en el chat'}{' '}
            <I name="ArrowRight" size={17} />
          </button>
        ) : (
          <>
            <form
              className="preguntar55"
              onSubmit={(e) => {
                e.preventDefault()
                void enviar()
              }}
            >
              <img src={simbolo} width="30" height="30" alt="" />
              {entrada}
              <div className="modo55">
                {motor ?? (
                  <span title="Sin envío a terceros">
                    <I name="LockKeyhole" size={14} />
                    <b>Análisis local</b>
                  </span>
                )}
              </div>
              <button
                className="envio55"
                disabled={!enviarHabilitado}
                aria-label="Enviar"
                title="Enviar pregunta"
              >
                <I name={ocupado ? 'LoaderCircle' : 'ArrowUp'} size={20} />
              </button>
            </form>
            <div id="ch-limite" className={local && borrador.length <= 500 ? 'ch-sr' : 'limite55'}>
              {avisoEnvio}
              {!local &&
                ' · Se comparte la pregunta, hasta 20 turnos asistidos de este hilo y cierre y datos de la obra. Solo datos simulados.'}
            </div>
            <div className="debajo55">
              <Preguntas p={p} elegir={elegir} breve />
              <button className="abrir55" onClick={ampliar}>
                <I name="Maximize2" size={15} /> Abrir chat
              </button>
            </div>
            {ultimo && (
              <div className="ultimo55">
                <button
                  className="plegar55"
                  aria-expanded={desplegar}
                  onClick={() => mostrarRespuesta(!desplegar)}
                >
                  <I name="MessageSquareText" size={17} />
                  {turno
                    ? 'Consultando…'
                    : desplegar
                      ? 'Ocultar respuesta'
                      : 'Ver última respuesta'}
                  {ultimo.version !== p.version && ' · Cierre anterior'}
                  <I name="ChevronDown" size={16} />
                </button>
                {desplegar && (
                  <Intercambio
                    t={ultimo}
                    version={p.version}
                    vivo={!!turno}
                    repetir={ocupado ? undefined : elegir}
                    abrirArchivo={abrirArchivo}
                  />
                )}
                <span role="status" className="ch-sr">
                  {turno
                    ? 'Consulta en curso'
                    : ultimo.error
                      ? 'Consulta sin respuesta'
                      : 'Respuesta disponible en el resumen'}
                </span>
              </div>
            )}
          </>
        )}
      </section>,
      resumen
    )
  }
  const panel = (
    <>
      <section className="ch-obra plano-azul">
        <Plano />
        <div className="ch-rotulo">
          <span />
          Cierre vigente · v{p.version}
        </div>
        <div className="ch-indicadores">
          <div>
            Utilidad prevista<b>{pesos(p.activo.utilidad)}</b>
          </div>
          <div>
            Entrega H05<strong>{fecha(p.activo.entrega, true)}</strong>
          </div>
        </div>
        <button
          onClick={() => {
            abrir(null)
            ir('Controller')
          }}
        >
          <span>
            {p.investigacion.partida ?? 'H05'} · {p.investigacion.fase}
          </span>
          <I name="ArrowRight" size={17} />
        </button>
      </section>
      <div className="ch-archivo">
        {!lector && (
          <button className="ch-nuevo" disabled={ocupado} onClick={() => elegirHilo(null)}>
            <I name="SquarePen" size={17} />
            Nueva conversación
          </button>
        )}
        <div className="ch-rotulo">Historial · Ensayo {ensayo}</div>
        <div className="ch-lista">
          {hilos.map((h) => (
            <button
              key={h.id}
              aria-current={id === h.id ? 'true' : undefined}
              disabled={ocupado}
              onClick={() => elegirHilo(h.id)}
            >
              <I name="MessageSquareText" size={16} />
              <span>{h.turnos[0].pregunta}</span>
            </button>
          ))}
          {!hilos.length && (
            <p>
              {lector
                ? 'No hay conversaciones de tu cuenta en este ensayo.'
                : 'Las conversaciones de tu cuenta se guardarán en este navegador.'}
            </p>
          )}
        </div>
      </div>
      {abrirArchivo && (
        <button
          className="ch-informe"
          onClick={() => {
            abrir(null)
            abrirArchivo()
          }}
        >
          <I name="FolderOpen" size={18} /> Memoria documental <I name="ChevronRight" size={16} />
        </button>
      )}
      {!lector && (
        <button
          className="ch-informe"
          onClick={() => {
            abrir(null)
            informe()
          }}
        >
          <I name="FileChartColumn" size={18} />
          Informe para jefatura
          <I name="ChevronRight" size={16} />
        </button>
      )}
    </>
  )
  return (
    <div className={lateral ? 'ch-area ch-acoplado' : 'ch-area'}>
      {!lateral && (
        <aside className="ch-lateral" aria-label="Cierre y conversaciones">
          {modal !== 'historial' && panel}
        </aside>
      )}
      <section
        className={'ch-dialogo' + (arrastre ? ' ch-arrastre' : '')}
        aria-label="Chat de obra"
        onKeyDown={(e) => {
          if (
            lateral &&
            e.key === 'Escape' &&
            !e.defaultPrevented &&
            !e.nativeEvent.isComposing &&
            !document.querySelector('dialog[open]')
          ) {
            e.preventDefault()
            cerrarLateral?.()
          }
        }}
        onDragOver={(e) => {
          if (e.dataTransfer.types.includes('Files')) {
            e.preventDefault()
            if (!lector && !ocupado && !document.querySelector('dialog[open]')) resaltar(true)
          }
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node)) resaltar(false)
        }}
        onDrop={(e) => {
          e.preventDefault()
          resaltar(false)
          if (!document.querySelector('dialog[open]')) void cargar([...e.dataTransfer.files])
        }}
      >
        <div className="ch-cab">
          <button
            className="ch-icon ch-movil"
            aria-label="Historial y cierre"
            title="Historial y cierre"
            aria-haspopup="dialog"
            onClick={() => abrir('historial')}
          >
            <I name={lateral ? 'History' : 'PanelLeft'} />
          </button>
          {lateral ? <h2>Chat de obra</h2> : <h1>Chat con OdinIA</h1>}
          <span className="ch-modelo">
            {lector
              ? 'Solo lectura'
              : local && perfil !== null
                ? 'Motor local'
                : perfil === null
                  ? 'Consultando…'
                  : nombreIA}
          </span>
          <div className="ch-herramientas">
            {hilo && (
              <>
                <button
                  title="Descargar JSON"
                  aria-label="Descargar JSON"
                  className="ch-icon"
                  onClick={() =>
                    guardarBlob(
                      new Blob([JSON.stringify(exportarHilo(hilo), null, 2)], {
                        type: 'application/json',
                      }),
                      'odinia-ensayo-' + ensayo + '-v' + p.version + '.json'
                    )
                  }
                >
                  <I name="Download" />
                </button>
                <button
                  title="Eliminar conversación"
                  aria-label="Eliminar conversación"
                  className="ch-icon"
                  disabled={ocupado}
                  onClick={() => abrir('eliminar')}
                >
                  <I name="Trash2" size={17} />
                </button>
              </>
            )}
            {!lector && (
              <button
                className="ch-icon ch-movil"
                aria-label="Nueva conversación"
                title="Nueva conversación"
                disabled={ocupado}
                onClick={() => elegirHilo(null)}
              >
                <I name="SquarePen" />
              </button>
            )}
            {lateral && ampliar && (
              <button
                className="ch-icon"
                aria-label="Ampliar chat"
                title="Ampliar chat"
                onClick={ampliar}
              >
                <I name="Maximize2" size={17} />
              </button>
            )}
            {lateral && cerrarLateral && (
              <button
                className="ch-icon"
                aria-label="Cerrar chat"
                title="Cerrar chat (Esc)"
                onClick={cerrarLateral}
              >
                <I name="X" />
              </button>
            )}
          </div>
        </div>
        {problema}
        {perfil === false && !lector && (
          <div className="ch-error local51" role="status">
            {servicios.estado === 'error'
              ? 'No se pudo consultar el estado del servidor.'
              : adjunto
                ? 'Quita el adjunto para consultar el cierre.'
                : 'Motor local activo · Sin llamadas al proveedor.'}
            <button onClick={informe}>Revisar localmente</button>
          </div>
        )}
        <div className="ch-lectura">
          <div
            className="ch-log"
            tabIndex={0}
            aria-label="Conversación"
            role="region"
            ref={log}
            onScroll={(e) => {
              if (lateral && !hilo && !turno) return
              const l = e.currentTarget
              seguir.current = l.scrollHeight - l.clientHeight - l.scrollTop < 38
              bajar(!seguir.current)
            }}
          >
            {lector && !hilo ? (
              <div className="ch-revision">
                <I name="LockKeyhole" size={24} />
                <h2>Chat de solo lectura</h2>
                <p>Este perfil permite revisar el historial y las fuentes del ensayo.</p>
                {abrirArchivo && (
                  <button className="linkbtn" onClick={abrirArchivo}>
                    Ver archivo documental <I name="ArrowRight" />
                  </button>
                )}
              </div>
            ) : !hilo && !turno ? (
              !adjunto && !leyendo ? (
                <Inicio p={p} elegir={elegir} ejemploRuta={() => void cargar()} />
              ) : impacto ? (
                <section className="ch-efecto" aria-label="Impacto simulado de la planilla">
                  <div className="ch-rotulo">
                    <I name="FileSpreadsheet" size={17} /> Simulación local · Sin aplicar
                  </div>
                  <div className="ch-comparar">
                    <div>
                      Variación de utilidad
                      <strong data-riesgo={impacto.utilidad < 0}>
                        {impacto.utilidad > 0 ? '+' : ''}
                        {pesos(impacto.utilidad)}
                      </strong>
                    </div>
                    <div>
                      Entrega H05
                      <strong>
                        {fecha(impacto.antes.entrega)} → {fecha(impacto.despues.entrega)}
                      </strong>
                    </div>
                  </div>
                  <div className="ch-ruta">
                    <I name="Route" size={17} /> Partidas críticas{' '}
                    <b>{impacto.despues.criticas.join(' · ') || 'Sin partidas críticas'}</b>
                  </div>
                </section>
              ) : (
                <div className="ch-revision">
                  <I name="FileText" size={22} />
                  <h2>
                    {leyendo
                      ? 'Preparando vista previa'
                      : adjunto?.error || vencido
                        ? 'Revisa el adjunto'
                        : 'Revisa el contenido del acta'}
                  </h2>
                  <p>El cierre sigue sin cambios.</p>
                </div>
              )
            ) : (
              <div className="ch-mensajes">
                {hilo?.turnos.map((t, i) => (
                  <Intercambio
                    key={i}
                    t={t}
                    version={p.version}
                    repetir={lector || ocupado ? undefined : elegir}
                    abrirArchivo={abrirArchivo}
                  />
                ))}
                {turno && <Intercambio t={turno} vivo version={p.version} />}
              </div>
            )}
          </div>
          {pendiente && (turno || hilo) && (
            <button
              className="ch-ultimo"
              aria-label="Ir al final"
              onClick={() => {
                if (log.current) log.current.scrollTop = log.current.scrollHeight
              }}
            >
              <I name="ArrowDown" />
            </button>
          )}
        </div>
        {!lector && (
          <div className="ch-pie">
            <div className="ch-adjuntos">
              {hilo && !turno && !adjunto && !leyendo && Boolean(p.sugerencias.length) && (
                <Preguntas p={p} elegir={elegir} breve />
              )}
              {leyendo && (
                <div className="ch-leyendo" role="status">
                  Validando en el servidor local…
                </div>
              )}
              {adjunto && (
                <VistaAdjunto
                  p={p}
                  adjunto={adjunto}
                  flash={!local}
                  reemplazar={(a) => {
                    adjuntar(a)
                    vencer(false)
                    autorizar(false)
                    analizar(false)
                  }}
                  invalidar={invalidarActa}
                  archivada={() => void archivada()}
                  permiso={permiso}
                  autorizar={autorizar}
                  quitar={quitar}
                  bloqueado={ocupado}
                  vencido={vencido}
                  analizado={analizado}
                  aplicar={revisar}
                />
              )}
            </div>
            <form
              className="ch-compositor"
              onSubmit={(e) => {
                e.preventDefault()
                void enviar()
              }}
            >
              <input
                id="archivo-chat"
                ref={archivo}
                hidden
                multiple
                type="file"
                accept=".txt,.docx,.pdf,.csv,.xlsx"
                onChange={(e) => {
                  void cargar(Array.from(e.target.files ?? []))
                  e.target.value = ''
                }}
              />
              {entrada}
              <div className="ch-botones">
                <button
                  type="button"
                  className="ch-adjuntar"
                  disabled={ocupado}
                  onClick={() => archivo.current?.click()}
                  title="Acta PDF, DOCX, TXT o planillas XLSX y CSV"
                >
                  <I name="Paperclip" size={17} />
                  {adjunto ? 'Cambiar archivo' : 'Adjuntar'}
                </button>
                {(!lateral || borrador.length > 0) && (
                  <small>
                    {borrador.length
                      ? borrador.length + (local ? ' / 500' : ' / 800')
                      : 'PDF, DOCX, TXT, CSV, XLSX'}
                  </small>
                )}
                <button
                  type="submit"
                  aria-label="Enviar"
                  className="ch-enviar"
                  disabled={!enviarHabilitado}
                >
                  {turno ? 'Consultando' : 'Enviar'}
                  <I name="ArrowUp" size={18} />
                </button>
              </div>
            </form>
            <div className="ch-privacidad" id="ch-limite">
              {motor}
              <span>{avisoEnvio}</span>
              <button type="button" onClick={() => abrir('datos')}>
                <I name="Info" size={14} />
                Qué se envía
              </button>
            </div>
          </div>
        )}
        {visible && <EstadoServidor />}
        {arrastre && (
          <div className="ch-soltar">
            <I name="CloudUpload" size={34} />
            Suelta el archivo para revisar la vista previa
          </div>
        )}
      </section>
      <span role="status" className="ch-sr">
        {!turno && (hilo?.turnos.at(-1)?.respuesta || hilo?.turnos.at(-1)?.bloques)
          ? 'Respuesta disponible en el chat.'
          : ''}
      </span>
      {modal === 'historial' && (
        <Modal
          title="Cierre y conversaciones"
          sub={p.calculo.obra}
          close={() => abrir(null)}
          kind="ch-modal"
        >
          <div className="ch-historial">{panel}</div>
        </Modal>
      )}
      {modal === 'eliminar' && (
        <Modal
          title="¿Eliminar esta conversación?"
          sub={'Ensayo ' + ensayo}
          close={() => abrir(null)}
        >
          <div className="stack">
            <p>
              Se borrarán los turnos de este hilo en este navegador y su memoria privada del servidor. La bitácora y
              el cierre se conservarán.
            </p>
            <div className="end">
              <button className="vbtn" onClick={() => abrir(null)}>
                Cancelar
              </button>
              <button className="vbtn primary" onClick={eliminar}>
                Eliminar del navegador
              </button>
            </div>
          </div>
        </Modal>
      )}
      {modal === 'datos' && (
        <Modal
          title="Qué se comparte al autorizar la IA"
          sub="Chat de obra · Solo lectura"
          close={() => abrir(null)}
        >
          <div className="stack">
            <p>
              Las preguntas del motor local se quedan en este equipo. El servicio externo recibe la pregunta
              completa, hasta 20 turnos asistidos de este hilo y cierre guardados en el servidor, y
              datos seleccionados de las herramientas.
            </p>
            <p>
              Las planillas comparten el impacto y los cambios. Para las actas se requiere tu
              autorización en cada consulta y para la extracción de hechos. Las citas quedan en el
              historial local y su descarga.
            </p>
            <p>
              El archivo queda en el servidor local. La IA puede recibir los hechos verificados y
              las diferencias de GRAIL si la consulta los requiere.
            </p>
            <p>
              Usa solo datos simulados. Cada consulta requiere internet y puede generar hasta cinco
              llamadas con costo. Si la conexión se corta debes volver a preguntar.
            </p>
            <button className="vbtn dark" onClick={() => abrir(null)}>
              Entendido
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}
