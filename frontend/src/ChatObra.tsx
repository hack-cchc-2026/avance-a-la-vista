import { Nombre, useNombres } from './Nombres'
import { cierreVigente } from './motor'
import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Panel } from './motor'
import { cambioDeVersion, useEstadoServidor } from './EstadoServidor'
import { type Previa, ejemplo } from './carga'
import { createPortal } from 'react-dom'
import { I, Modal } from './ui'
import { nombreAgente } from './secciones'
import { fecha, pesos, pesosConSigno } from './formato'
import { guardarBlob } from './Importar'
import { originalesAdjunto, prepararAdjunto, VistaAdjunto, type Adjunto } from './AdjuntoChat'
import { fetchPanel, cuentaId } from './sesion'
import {
  conversar,
  exportarHilo,
  filtroHistorial,
  actualizacionChat,
  avisoChat,
  corteChat,
  leerHilos,
  prefijoChat,
  claveHilo,
  CambioCierre,
  type Turno,
  type Hilo,
} from './chat'
import { filtroChat } from './resguardoChat'
import { Intercambio } from './TrazaChat'
import { avisoVerificacion } from './DetalleTurno'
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
  ir: (destino: 'Controller' | 'Resumen' | 'Gemelos' | 'Decisión', ancla?: 'comparador') => void
  informe: () => void
  actualizar: () => Promise<void>
  revisar: (previa: Previa, lote: File[]) => void
}
const costoConsulta = 'Hasta 11 llamadas con costo por consulta.'
const sinProveedor = `Un administrador debe configurar la IA para habilitar ${nombreAgente}.`
const preguntaDoc =
  'Analiza el adjunto, contrasta con los gemelos e identifica riesgos y próximos pasos.'
// La traza con modelo y consumo solo se muestra en la sesión que la recibió.
function serializarHilo(hilo: Hilo) {
  const turnos = hilo.turnos.map(t => {
    const r = t.respuesta
    if (!r?.nativo) return t
    return { ...t, respuesta: { ...r, llamadas: [], consultas: r.consultas ?? r.llamadas.length } }
  })
  return JSON.stringify({ ...hilo, turnos }, filtroChat)
}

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
  const nombres = useNombres()
  const [borrador, escribir] = useState('')
  const [plantilla, recordar] = useState('')
  const [reenvio, indicarReenvio] = useState(false)
  const [turno, cambiar] = useState<Turno | null>(null)
  const [adjunto, adjuntar] = useState<Adjunto | null>(null)
  const [leyendo, procesar] = useState(false)
  const [analizado, analizar] = useState(false)
  const [permiso, autorizar] = useState(false)
  const [expirado, vencer] = useState(false)
  const [arrastre, resaltar] = useState(false)
  const [modal, abrir] = useState<'historial' | 'eliminar' | 'datos' | 'preguntas' | null>(null)
  const [pendiente, bajar] = useState(false)
  const servicios = useEstadoServidor(visible)
  const perfil = servicios.estado === 'cargando' ? null : servicios.flash
  const habilitado = perfil === true
  const sugerida = useRef(false)
  useEffect(() => {
    if (sugerida.current) editar('')
    indicarReenvio(false)
    autorizar(false)
    mostrarRespuesta(false)
  }, [p.version])
  useEffect(() => {
    autorizar(false)
  }, [perfil, servicios.modelo])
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
  // Solo restaurar códigos procedentes de la sugerencia elegida. Si se borra
  // el nombre al editar, la consulta deja de incluir esa partida.
  const codigos = plantilla.match(/\b(?:P\d+|H05)\b/g) ?? []
  const original = plantilla && nombres(plantilla) === borrador ? plantilla :
    codigos.reduce((texto, id) => texto.split(nombres(id)).join(id), borrador)
  const pregunta = original.trim() || (adjunto ? preguntaDoc : '')
  const enviarHabilitado =
    !lector &&
    habilitado &&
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
  function editar(s: string, origen = '') {
    recordar(origen)
    sugerida.current = false
    indicarReenvio(false)
    escribir(s)
    autorizar(false)
  }
  function elegir(s: string) {
    editar(nombres(s), s)
    sugerida.current = p.sugerencias.includes(s)
    campo.current?.focus()
  }
  function prepararReenvio(s: string) {
    elegir(s)
    indicarReenvio(true)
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
    const original = preguntaExterna.texto.slice(0, 800)
    editar(nombres(original), original)
  }, [visible, lector, ocupado, preguntaExterna, borrador, adjunto])
  function vigente(h: Hilo) {
    const base = soloSesion.current.get(h.id)
    try {
      const guardado = localStorage.getItem(claveHilo(cuenta, h))
      if (base !== undefined) return guardado === base
      // Los hilos anteriores conservaban también los datos de consumo.
      const visible = guardado && JSON.stringify(JSON.parse(guardado, filtroHistorial))
      return visible === serializarHilo(h) || visible === JSON.stringify(h, filtroChat)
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
      local: false,
      version,
      pregunta,
      eventos: [],
      documento: adjunto?.nombre,
      impacto: adjunto?.impacto,
    }
    const compartir_texto = adjunto?.tipo === 'texto' && permiso
    seguir.current = true
    bajar(false)
    mostrarRespuesta(true)
    cambiar({ ...registro })
    editar('')
    const pausa = window.setTimeout(() => control.abort('tiempo'), 150000)
    try {
      const r = await conversar(
        { pregunta, version, consentimiento: true, hilo: actual.id, documento: adjunto?.token, compartir_texto },
        ensayo,
        control.signal,
        (e) => {
          registro.eventos = [...registro.eventos, e]
          cambiar({ ...registro })
        },
        originalesAdjunto(adjunto)
      )
      if (control.signal.aborted) throw new CambioCierre('El cierre cambió. Vuelve a consultar.')
      registro.respuesta = r
      registro.eventos = [...registro.eventos, { tipo: 'fin', ms: r.ms }]
      if (adjunto) analizar(true)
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
          ? corteChat
          : e instanceof Error
            ? avisoChat(e.message)
            : 'No se pudo recibir la respuesta.'
      if (registro.error === corteChat) {
        clearTimeout(pausa)
        if (await cambioDeVersion(servicios.commit)) registro.error = actualizacionChat
      }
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
    if (!control.signal.aborted && (registro.error === corteChat || registro.error === actualizacionChat)) {
      // Restaurar solo en el hilo vigente, sin pisar un mensaje escrito durante la espera.
      recordar(actual => actual || plantilla)
      escribir((actual) => actual || (borrador.trim() ? borrador : pregunta))
    }
    const nuevo = { ...actual, turnos: [...actual.turnos, registro], actualizado: Date.now() }
    guardar((prev) => [nuevo, ...prev.filter((h) => h.id !== nuevo.id)])
    activar(nuevo.id)
    cambiar(null)
    try {
      localStorage.setItem(claveHilo(cuenta, nuevo), serializarHilo(nuevo))
      soloSesion.current.delete(nuevo.id)
    } catch {
      if (!soloSesion.current.has(nuevo.id))
        soloSesion.current.set(nuevo.id, hilo ? serializarHilo(hilo) : null)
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
      maxLength={800}
      aria-label={`Mensaje para ${nombreAgente}`}
      aria-describedby={!resumen && perfil === false ? 'ch-sin-ia' : 'ch-limite'}
      ref={campo}
      onChange={(e) => editar(e.currentTarget.value, e.currentTarget.value ? plantilla : '')}
      onKeyDown={(e) => {
        if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
          e.preventDefault()
          void enviar()
        }
      }}
      placeholder={
        resumen
          ? `Pregunta a ${nombreAgente}…`
          : adjunto
            ? 'Pregunta por el adjunto o envíalo para analizar…'
            : 'Pregunta por una partida o arrastra un archivo…'
      }
    />
  )
  const informacionIA = modal === 'datos' && (
    <Modal
      title="Qué se comparte al enviar"
      sub="Solo lectura"
      close={() => abrir(null)}
    >
      <div className="stack">
        <p>
          El servicio externo recibe la pregunta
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
          las diferencias de la memoria de obra si la consulta los requiere.
        </p>
        <p>
          Usa solo datos simulados. {costoConsulta} Si la conexión se corta debes volver a preguntar.
        </p>
        <button className="vbtn dark" onClick={() => abrir(null)}>
          Entendido
        </button>
      </div>
    </Modal>
  )
  const avisoIA = (
    <div className="aviso-ia">
      <span id="ch-limite" role="status">
        {reenvio && enviarHabilitado && <strong>Revisa la pregunta y pulsa Enviar. </strong>}
        {perfil === null
          ? 'Consultando disponibilidad de IA…'
          : servicios.estado === 'error'
            ? 'No se pudo comprobar la conexión con el servidor.'
            : !perfil
              ? sinProveedor
              : (servicios.modelo || 'IA configurada') + '. ' + costoConsulta}
      </span>
      {perfil ? (
        <button type="button" onClick={() => abrir('datos')} aria-haspopup="dialog">
          <I name="Info" size={15} /> Qué se envía
        </button>
      ) : null}
    </div>
  )
  const atajos = (
    <>
      <Preguntas p={p} elegir={elegir} breve />
      {p.sugerencias.length > 0 && (
        <button
          type="button"
          className="preguntas55"
          aria-haspopup="dialog"
          onClick={() => abrir('preguntas')}
        >
          <I name="ListChecks" size={16} /> Preguntas del corte
        </button>
      )}
      {modal === 'preguntas' && (
        <Modal title="Preguntas del corte" sub={fecha(p.calculo.corte, true)} close={() => abrir(null)}>
          <div className="lista-preguntas55">
            <Preguntas
              p={p}
              elegir={(texto) => {
                abrir(null)
                elegir(texto)
                requestAnimationFrame(() => campo.current?.focus())
              }}
            />
          </div>
        </Modal>
      )}
    </>
  )
  const problema = aviso && (
    <div className="ch-error" role="alert">
      <span>{aviso}</span>
      <button onClick={() => avisar('')}>Cerrar</button>
    </div>
  )
  const ultimo = turno ?? hilo?.turnos.at(-1)
  const salvedad = avisoVerificacion(ultimo?.respuesta)
  if (resumen) {
    return createPortal(
      <section className="hoy55" aria-label={nombreAgente}>
        {problema}
        {adjunto || leyendo ? (
          <button className="volver55" onClick={ampliar}>
            <I name="Paperclip" />
            {leyendo ? 'Preparando vista previa…' : `Continuar con el adjunto en ${nombreAgente}`}{' '}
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
              <button
                className="envio55"
                disabled={!enviarHabilitado}
                aria-label="Enviar"
                title="Enviar pregunta"
              >
                <I name={ocupado ? 'LoaderCircle' : 'ArrowUp'} size={20} />
              </button>
            </form>
            {avisoIA}
            {informacionIA}
            <div className="debajo55">
              {atajos}
              {ultimo && (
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
                  {ultimo.version !== p.version && ' (cierre anterior)'}
                  <I name="ChevronDown" size={16} />
                </button>
              )}
              <button className="abrir55" onClick={ampliar}>
                <I name="Maximize2" size={16} /> Ampliar {nombreAgente}
              </button>
            </div>
            {ultimo && (
              <div className="ultimo55">
                {desplegar && (
                  <Intercambio
                    t={ultimo}
                    version={p.version}
                    vivo={!!turno}
                    repetir={ocupado ? undefined : prepararReenvio}
                    abrirArchivo={abrirArchivo}
                  />
                )}
                <span role="status" className="ch-sr">
                  {turno
                    ? 'Consulta en curso'
                    : ultimo.error
                      ? 'Consulta sin respuesta'
                      : salvedad ?? 'Respuesta disponible en el resumen'}
                </span>
              </div>
            )}
          </>
        )}
      </section>,
      resumen
    )
  }
  const baseVigente = cierreVigente(p)
  const panel = (
    <>
      <section className="ch-obra">
        <div className="ch-rotulo">
          Cierre del {fecha(p.calculo.corte, true)}
        </div>
        {baseVigente && <p>Cierre vigente · {baseVigente.personas} personas · {pesos(baseVigente.utilidad)} · {fecha(baseVigente.entrega, true)}</p>}
        <div className="ch-indicadores">
          <div>
            {baseVigente ? 'Escenario por respaldar' : 'Utilidad prevista'}<b>{pesos(p.activo.utilidad)}</b>
          </div>
          <div>
            Entrega proyectada<strong>{fecha(p.activo.entrega, true)}</strong>
          </div>
        </div>
        <button
          onClick={() => {
            abrir(null)
            ir('Controller')
          }}
        >
          <span>
            {p.investigacion.fase} · <Nombre>{p.investigacion.partida ?? 'H05'}</Nombre>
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
        <div className="ch-rotulo">Historial</div>
        <div className="ch-lista">
          {hilos.map((h) => (
            <button
              key={h.id}
              aria-current={id === h.id ? 'true' : undefined}
              disabled={ocupado}
              onClick={() => elegirHilo(h.id)}
            >
              <I name="MessageSquareText" size={16} />
              <span><Nombre>{h.turnos[0].pregunta}</Nombre></span>
            </button>
          ))}
          {!hilos.length && (
            <p>
              {lector
                ? 'No hay conversaciones de tu cuenta en este ensayo.'
                : 'Aquí verás tus conversaciones guardadas en este navegador.'}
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
        aria-label={nombreAgente}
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
          {lateral ? <h2>{nombreAgente}</h2> : <h1>{nombreAgente}</h1>}
          <span className="ch-modelo">
            {lector ? 'Solo lectura' : 'Corte al ' + fecha(p.calculo.corte, true)}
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
                aria-label={`Ampliar ${nombreAgente}`}
                title={`Ampliar ${nombreAgente}`}
                onClick={ampliar}
              >
                <I name="Maximize2" size={17} />
              </button>
            )}
            {lateral && cerrarLateral && (
              <button
                className="ch-icon"
                aria-label={`Cerrar ${nombreAgente}`}
                title={`Cerrar ${nombreAgente} (Esc)`}
                onClick={cerrarLateral}
              >
                <I name="X" />
              </button>
            )}
          </div>
        </div>
        {problema}
        {perfil === false && !lector && (
          <div className="ch-error local51" id="ch-sin-ia" role="status">
            {servicios.estado === 'error'
              ? 'No se pudo consultar el estado del servidor.'
              : sinProveedor}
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
                <h2>Conversación de solo lectura</h2>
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
                    <I name="FileSpreadsheet" size={17} /> Simulación sin aplicar
                  </div>
                  <div className="ch-comparar">
                    <div>
                      Variación de utilidad
                      <strong data-riesgo={impacto.utilidad < 0}>
                        {pesosConSigno(impacto.utilidad)}
                      </strong>
                    </div>
                    <div>
                      <Nombre>H05</Nombre>
                      <strong>
                        {fecha(impacto.antes.entrega)} → {fecha(impacto.despues.entrega)}
                      </strong>
                    </div>
                  </div>
                  <div className="ch-ruta">
                    <I name="Route" size={17} /> Partidas críticas{' '}
                    <b><Nombre>{impacto.despues.criticas.join(', ') || 'Sin partidas críticas'}</Nombre></b>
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
              <div className="ch-mensajes" key={hilo?.id}>
                {baseVigente && <p className="ao-nota">
                  Escenario por respaldar · {p.activo.personas} personas · {pesos(p.activo.utilidad)} · {fecha(p.activo.entrega, true)}.
                  Cierre vigente · {baseVigente.personas} personas · {pesos(baseVigente.utilidad)} · {fecha(baseVigente.entrega, true)}.
                </p>}
                {hilo?.turnos.map((t, i) => (
                  <Intercambio
                    key={i}
                    t={t}
                    version={p.version}
                    repetir={lector || ocupado ? undefined : prepararReenvio}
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
              {hilo && !turno && !adjunto && !leyendo && p.sugerencias.length > 0 && atajos}
              {leyendo && (
                <div className="ch-leyendo" role="status">
                  Validando en el servidor local…
                </div>
              )}
              {adjunto && (
                <VistaAdjunto
                  p={p}
                  adjunto={adjunto}
                  flash={habilitado}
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
                      ? borrador.length + ' / 800'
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
            {perfil !== false && avisoIA}
          </div>
        )}
        {arrastre && (
          <div className="ch-soltar">
            <I name="CloudUpload" size={34} />
            Suelta el archivo para revisar la vista previa
          </div>
        )}
      </section>
      <span role="status" className="ch-sr">
        {!turno && (ultimo?.respuesta || ultimo?.bloques)
          ? salvedad ?? `Respuesta disponible en ${nombreAgente}.`
          : ''}
      </span>
      {informacionIA}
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
    </div>
  )
}
