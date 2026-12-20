import { Nombres } from './Nombres'
import './styles.css'
import React, { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { createRoot } from 'react-dom/client'
import { I, Modal, ErrorDeAccion } from './ui'
import logo from './assets/simbolo.svg'
import { Gemelos } from './Gemelos'
import { Investigacion } from './Investigacion'
import { ChatObra } from './ChatObra'
import { InformeController } from './InformeController'
import { type Rol, rolPorClave } from './motor'
import { Decision } from './Decision'
import { Buscador, type Destino } from './Buscador'
import { revision, resultado, sinRefuerzo } from './propuesta'
import { type Dotacion, type Respaldo } from './motor'
import { Catalogo, filtrosInicio } from './Catalogo'
import { Importar, guardarBlob } from './Importar'
import { Resumen, Analisis, Bitacora } from './Resumen'
import { Promesas } from './Promesas'
import { type Previa, previsualizar } from './carga'
import { type Accion, type Panel, operar, aplicar, leer, plantilla } from './motor'
import './decision.css'
import './carga.css'
import './buscador.css'
import './catalogo.css'
import './odin.css'
import './resumen.css'
import './curva.css'
import './interfaz.css'
import './chat.css'
import { ConMontos } from './Cifras'
import { retraso } from './formato'
import { vistas, PieMovil, ContextoMovil } from './Movil'
import { Portal, CuentaMenu, FichaObra, type Acceso, type FichaDemo } from './Portal'
import { Archivo } from './Archivo'
import { solicitarApi } from './motor'
import './v5.css'
import './espacio51.css'
import './consulta55.css'
import { BotonTema } from './Tema'
import './vida.css'
import './oscuro.css'
import './vida'
type Vista = keyof typeof vistas | 'Chat'
const grupos: [string, Vista[]][] = [
  ['Obra', ['Resumen', 'Chat', 'Análisis', 'Partidas', 'Importar']],
  ['Operación', ['Controller', 'Gemelos', 'Decisión']],
  ['Seguimiento', ['Promesas', 'Archivo', 'Bitácora']],
]
function nombreVista(v: Vista) {
  return v === 'Resumen' ? 'Hoy' : v === 'Chat' ? 'Chat IA' : v
}

function Navegacion({
  vista,
  ir,
  conCarga,
  nuevo,
  bloqueado,
  cerrarMenu,
}: {
  vista: Vista
  ir: (v: Vista) => void
  conCarga: boolean
  nuevo?: () => void
  bloqueado: boolean
  cerrarMenu?: () => void
}) {
  const [ayuda, mostrar] = useState<{ nombre: string; x: number; y: number } | null>(null)
  const secciones = useRef<HTMLElement>(null)
  const enDialogo = !!cerrarMenu
  useEffect(() => {
    const nav = secciones.current
    const ultima = nav?.lastElementChild?.lastElementChild
    if (enDialogo || !nav || !ultima) return
    const visibilidad = new IntersectionObserver(
      ([entrada]) => nav.toggleAttribute('data-mas-abajo', entrada.intersectionRatio < 1),
      { root: nav, threshold: 1 },
    )
    visibilidad.observe(ultima)
    return () => visibilidad.disconnect()
  }, [enDialogo])
  const visible = !!ayuda
  useEffect(() => {
    if (!visible) return
    const ocultar = () => mostrar(null)
    const escapar = (e: KeyboardEvent) => {
      if (e.key === 'Escape') ocultar()
    }
    document.addEventListener('keydown', escapar)
    window.addEventListener('resize', ocultar)
    return () => {
      document.removeEventListener('keydown', escapar)
      window.removeEventListener('resize', ocultar)
    }
  }, [visible])
  function indicar(boton: HTMLElement | null) {
    const nombre = boton?.getAttribute('aria-label')
    if (!boton || !nombre || boton.querySelector('span')?.getClientRects().length) {
      mostrar(null)
      return
    }
    const caja = boton.getBoundingClientRect()
    const y = caja.top + caja.height / 2
    const area = boton.closest('nav')?.getBoundingClientRect()
    mostrar(area && (y < area.top || y > area.bottom) ? null : { nombre, x: caja.right, y })
  }
  const destinos = (
    <>
      <nav aria-label="Secciones" ref={secciones}>
        {grupos.map(([grupo, items]) => (
          <div key={grupo} className="grupo51" role="group" aria-label={grupo}>
            <span className="nombre51">{grupo}</span>
            {items.map((v) => {
              const nombre = nombreVista(v)
              return (
                <button
                  key={v}
                  aria-label={nombre}
                  aria-describedby={v === 'Importar' && conCarga ? 'importacion-pendiente' : undefined}
                  aria-current={vista === v ? 'page' : undefined}
                  onClick={() => {
                    cerrarMenu?.()
                    ir(v)
                  }}
                >
                  <I name={v === 'Chat' ? 'MessageSquareText' : vistas[v]} size={18} />
                  <span>{nombre}</span>
                  {v === 'Importar' && conCarga && <i aria-hidden="true" />}
                </button>
              )
            })}
          </div>
        ))}
      </nav>
      {conCarga && <span className="sr-only" id="importacion-pendiente">Carga en borrador</span>}
      <div className="pie51">
        {nuevo && (
          <button
            aria-label="Nuevo ensayo"
            disabled={bloqueado}
            onClick={() => {
              cerrarMenu?.()
              nuevo()
            }}
          >
            <I name="RotateCcw" size={18} />
            <span>Nuevo ensayo</span>
          </button>
        )}
        <a href="/?vista=evolucion" aria-label="Evolución de obras">
          <I name="ChartNoAxesCombined" size={18} />
          <span>Evolución</span>
        </a>
        <a href="/" aria-label="Volver a mis obras">
          <I name="Building2" size={18} />
          <span>Mis obras</span>
        </a>
      </div>
    </>
  )
  if (cerrarMenu)
    return (
      <Modal title="Secciones" kind="menu-riel51" close={cerrarMenu}>
        {destinos}
      </Modal>
    )
  return (
    <aside
      className="rail51"
      onFocus={(e) => {
        if (e.target.matches(':focus-visible')) indicar(e.target)
      }}
      onBlur={() => mostrar(null)}
      onPointerOver={(e) => {
        if (e.pointerType === 'touch' || !(e.target instanceof Element)) return
        if (e.target.closest('.ayuda-riel51')) return
        const boton = e.target.closest<HTMLElement>('button, a')
        if (e.relatedTarget instanceof Node && boton?.contains(e.relatedTarget)) return
        indicar(boton)
      }}
      onPointerLeave={() => mostrar(null)}
      onScrollCapture={(e) => indicar(e.currentTarget.querySelector('button:focus-visible, a:focus-visible'))}
      onClick={() => mostrar(null)}
    >
      <button
        className="marca51"
        aria-label="OdinIA, volver al resumen"
        onClick={() => ir('Resumen')}
      >
        <img src={logo} alt="" />
        <span>OdinIA</span>
      </button>
      {destinos}
      {/* Fuera del contenedor desplazable para no recortar la etiqueta. */}
      {ayuda && createPortal(
        <div className="ayuda-riel51" aria-hidden="true" style={{ left: ayuda.x, top: ayuda.y }}>
          <span>{ayuda.nombre}</span>
        </div>,
        document.body
      )}
    </aside>
  )
}
function Plazo({ dias }: { dias: number | null }) {
  const texto = dias === null ? 'Por calcular' : dias === 0 ? 'Entrega en fecha' : retraso(dias)
  return (
    <span
      className={
        'estado-plazo ' + (dias === null ? 'pendiente' : dias === 0 ? 'en-fecha' : 'atraso')
      }
    >
      <I name={dias === 0 ? 'CircleCheck' : 'Clock3'} size={15} />
      <span className="plazo-largo">{texto}</span>
      <span className="plazo-corto">
        {dias === null ? 'Sin fecha' : dias === 0 ? 'Entrega en fecha' : dias + ' d de atraso'}
      </span>
    </span>
  )
}
function App(acceso: Acceso) {
  const [ficha, identificarObra] = useState<FichaDemo>()
  const [inicial, recibir] = useState<Panel | null>(null)
  const [fallo, error] = useState('')
  const [intento, reintentar] = useState(0)
  useEffect(() => {
    let vigente = true
    Promise.all([leer(), solicitarApi<FichaDemo>('/api/ficha')])
      .then(([p, f]) => {
        if (vigente) {
          recibir(p)
          identificarObra(f)
        }
      })
      .catch((e) => {
        if (vigente) error(e.message)
      })
    return () => {
      vigente = false
    }
  }, [intento])
  if (inicial && ficha) return <PanelObra inicial={inicial} fichaInicio={ficha} {...acceso} />
  return (
    <main className="marco conexion">
      <img src={logo} width="48" alt="" />
      <h1>OdinIA</h1>
      {fallo ? (
        <>
          <p role="alert">{fallo}</p>
          <button
            className="vbtn primary"
            onClick={() => {
              error('')
              reintentar(intento + 1)
            }}
          >
            Reintentar conexión
          </button>
        </>
      ) : (
        <p role="status">Cargando el cierre de obra…</p>
      )}
    </main>
  )
}
// El nombre de la demo ya suele incluir el número de simulación.
function nombreEnsayo(nombre: string) {
  const obra = nombre.replace(/\s*·\s*simulación( \d+)?$/i, ' (simulación$1)')
  return obra.length <= 40 && /\bsimula(?:ción|d[ao]s?)\b/i.test(obra)
    ? obra
    : 'Simulación de ' + nombre.replace(/\s*·\s*simulación( \d+)?$/i, '')
}

function BotonBuscar({ abrir }: { abrir: () => void }) {
  const [oculto, ocultar] = useState(false)
  useEffect(() => {
    if (oculto) return
    function descartar(e: KeyboardEvent) {
      if (e.key === 'Escape') ocultar(true)
    }
    document.addEventListener('keydown', descartar)
    return () => document.removeEventListener('keydown', descartar)
  }, [oculto])
  const atajo = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
  return (
    <button
      className="lupa51"
      aria-label="Buscar en la obra"
      aria-keyshortcuts="Control+K Meta+K"
      aria-haspopup="dialog"
      onPointerEnter={() => ocultar(false)}
      onFocus={() => ocultar(false)}
      onClick={() => { ocultar(true); abrir() }}
    >
      <I name="Search" size={18} />
      <span>Buscar</span>
      {!oculto && <kbd aria-hidden="true">{atajo}</kbd>}
    </button>
  )
}

function PanelObra({
  inicial,
  cuenta,
  salir,
  fichaInicio,
}: { inicial: Panel; fichaInicio: FichaDemo } & Acceso) {
  const clave = 'odinia-05-' + cuenta.id + '-seleccion'
  // En /demo la obra tiene id 0, incluso si cambia el nombre de la ficha.
  const panelHoy = `${cuenta.id}-0-hoy`
  const [ficha, actualizarFicha] = useState(fichaInicio)
  const [configuracion, configurar] = useState(false)
  const [preguntaExterna, preguntar] = useState<{ texto: string; id: number; ronda: number }>()
  const lector = cuenta.rol === 'lector'
  const [p, panel] = useState(inicial)
  useEffect(() => preguntar(undefined), [p.estado.ronda])
  const [vista, ver] = useState<Vista>(() => (location.hash === '#chat' ? 'Chat' : 'Resumen'))
  useEffect(() => {
    const titulo = document.title
    document.title = nombreVista(vista) + ' — OdinIA'
    return () => { document.title = titulo }
  }, [vista])
  const [compacta, plegar] = useState(false)
  const [menu, abrirMenu] = useState(false)
  const [acoplado, fijar] = useState(false)
  const lateral = acoplado && vista !== 'Chat'
  const [huecoChat, situarChat] = useState<HTMLDivElement | null>(null)
  const integrado = !lateral && vista === 'Resumen' && !lector
  const botonChat = useRef<HTMLButtonElement>(null)
  function guardarChat() {
    fijar(false)
    botonChat.current?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (!lateral) return
    const estrecha = window.matchMedia('(width < 1180px)')
    const ampliar = () => {
      if (!estrecha.matches) return
      if (document.querySelector('dialog[open]')) fijar(false)
      else ir('Chat')
    }
    estrecha.addEventListener('change', ampliar)
    return () => estrecha.removeEventListener('change', ampliar)
  }, [lateral, vista, p.version])
  const [informe, informar] = useState(false)
  const origenChat = useRef<{ vista: keyof typeof vistas; y: number; version: number }>({
    vista: 'Resumen',
    y: 0,
    version: p.version,
  })
  const pagina = vista === 'Chat' ? origenChat.current.vista : vista
  const volverChat =
    origenChat.current.vista === 'Resumen'
      ? 'Volver al resumen'
      : 'Volver a ' + origenChat.current.vista
  function regresarDelChat() {
    const origen = origenChat.current
    ir(origen.vista)
    if (origen.version === p.version)
      requestAnimationFrame(() =>
        requestAnimationFrame(() => {
          if (document.getElementById('principal')?.getAttribute('aria-label') === origen.vista)
            window.scrollTo({ top: origen.y, behavior: 'instant' })
        })
      )
  }
  useEffect(() => {
    function volver() {
      if (location.hash === '#chat') ir('Chat')
      else if (vista === 'Chat') regresarDelChat()
    }
    window.addEventListener('hashchange', volver)
    return () => window.removeEventListener('hashchange', volver)
  }, [vista, p.version])
  const [gemelo, verGemelo] = useState<{ partida: string; rol?: Rol }>({ partida: 'P165' })
  const [rolSolicitud, abrirSolicitud] = useState<Rol>()
  const verPartida = (id: string) => saltar({ tipo: 'partida', id })
  function abrirGemelo(partida: string, rol: Rol) {
    verGemelo({ partida, rol })
    ir('Gemelos')
  }
  const [archivos, files] = useState<File[]>([])
  const [previa, preview] = useState<Previa | null>(null)
  const [descarga, descargar] = useState('')
  const [reinicio, reset] = useState<number | null>(null)
  const [mensaje, aviso] = useState('')
  const [error, fallo] = useState('')
  const [ocupado, procesar] = useState('')

  const [seleccion, elegir] = useState(() => {
    try {
      const id = localStorage.getItem(clave + '-partida')
      return id && p.partidas.some((x) => x.id === id) ? id : 'P019'
    } catch {
      return 'P019'
    }
  })
  const [filtros, filtrar] = useState(() =>
    seleccion === 'P019' ? filtrosInicio : { ...filtrosInicio, estado: 'Todas', busca: seleccion }
  )
  const lock = useRef(false)
  const [busqueda, buscar] = useState(false)
  const [cambio, proponer] = useState<{ version: number; personas: Dotacion } | null>(null)
  const obra = nombreEnsayo(ficha.nombre || p.calculo.obra)
  useEffect(() => {
    function atajo(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        if (!document.querySelector('dialog[open]') && !lock.current) buscar(true)
      }
    }
    window.addEventListener('keydown', atajo)
    return () => window.removeEventListener('keydown', atajo)
  }, [])
  const [pendiente, solicitar] = useState<File[] | null>(null)
  useEffect(() => {
    if (!mensaje) return
    const id = setTimeout(() => aviso(''), 4500)
    return () => clearTimeout(id)
  }, [mensaje])
  useEffect(() => {
    try {
      localStorage.setItem(clave + '-partida', seleccion)
    } catch {
      fallo('No se pudo guardar la selección.')
    }
  }, [seleccion])
  const sincronizarPendiente = useRef(false)
  // Sincronizar solo versiones posteriores. El servidor vuelve a validar cada escritura.
  useEffect(() => {
    let vigente = true
    async function actualizar() {
      if (lock.current || document.hidden) {
        sincronizarPendiente.current = true
        return
      }
      sincronizarPendiente.current = false
      try {
        const [proximo, fichaActual] = await Promise.all([
          leer(),
          solicitarApi<FichaDemo>('/api/ficha'),
        ])
        if (!vigente) return
        if (lock.current) {
          sincronizarPendiente.current = true
          return
        }
        actualizarFicha((actual) => (fichaActual.revision > actual.revision ? fichaActual : actual))
        panel((actual) => (proximo.version > actual.version ? proximo : actual))
        if (proximo.version > p.version)
          aviso('Hay un nuevo cierre. Revisa los cambios antes de continuar.')
      } catch {
        if (vigente) fallo('No se pudo consultar el cierre actual. Comprueba el servidor local.')
      }
    }
    const canal = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('odinia-02') : null
    if (canal) canal.onmessage = actualizar
    window.addEventListener('focus', actualizar)
    document.addEventListener('visibilitychange', actualizar)
    if (sincronizarPendiente.current && !ocupado) void actualizar()
    return () => {
      vigente = false
      canal?.close()
      window.removeEventListener('focus', actualizar)
      document.removeEventListener('visibilitychange', actualizar)
    }
  }, [p.version, ocupado])
  function guardar(sig: Panel) {
    panel(sig)
    if (typeof BroadcastChannel !== 'undefined') {
      const canal = new BroadcastChannel('odinia-02')
      canal.postMessage(sig.version)
      canal.close()
    }
  }
  function ir(v: Vista, destino?: string, rol?: Rol) {
    fijar(false)
    abrirSolicitud(rol)
    aviso('')
    if (v === 'Chat' && vista !== 'Chat') {
      origenChat.current = { vista, y: window.scrollY, version: p.version }
      if (location.hash !== '#chat') history.pushState(null, '', '#chat')
    }
    if (v !== 'Chat' && location.hash === '#chat')
      history.replaceState(null, '', location.pathname + location.search)
    const origenFoco = document.activeElement
    ver(v)
    window.scrollTo(0, 0)
    requestAnimationFrame(() => {
      // Si el usuario ya entró en el formulario nuevo, mantener su foco.
      const actual = document.activeElement
      if (actual !== origenFoco && actual?.closest('#principal, dialog[open]')) return
      const objetivo = destino ? document.getElementById(destino) : null
      const destinoFinal = objetivo ?? document.getElementById('principal')
      if (objetivo) {
        objetivo.scrollIntoView({ block: 'center', behavior: 'instant' })
        if (objetivo.id.startsWith('fila-') && window.matchMedia('(max-width:1060px)').matches) {
          objetivo.focus({ preventScroll: true })
          objetivo.click()
          return
        }
      }
      destinoFinal?.focus({ preventScroll: true })
    })
  }
  function revisarPropuesta(clave?: Respaldo) {
    if (sinRefuerzo(p) || p.estado.control || p.decision === 'aprobada') return ir('Controller')
    if (clave && p.decision === 'pendiente' && !p.vencida)
      return abrirGemelo('P165', rolPorClave[clave])
    ir(
      'Decisión',
      p.decision !== 'pendiente' || p.vencida
        ? 'propuesta-actual'
        : clave
          ? 'respaldo-' + clave
          : 'rol-ensayo'
    )
  }
  function saltar(d: Destino) {
    buscar(false)
    switch (d.tipo) {
      case 'vista':
        ir(d.vista)
        break
      case 'respaldo':
        revisarPropuesta(d.clave)
        break
      case 'partida':
        elegir(d.id)
        filtrar({ ...filtrosInicio, estado: 'Todas', busca: d.id })
        ir('Partidas', 'fila-' + d.id)
        break
      case 'zona':
        filtrar({ ...filtrosInicio, estado: 'Todas', zona: d.zona })
        ir('Partidas', 'zona-catalogo')
        break
    }
  }
  async function tarea(rotulo: string, fn: () => Promise<void>) {
    if (lock.current) return false
    lock.current = true
    procesar(rotulo)
    fallo('')
    aviso('')
    try {
      await fn()
      return true
    } catch (e) {
      let texto = e instanceof Error ? e.message : 'No se pudo completar la operación.'
      if (texto.startsWith('409')) {
        try {
          preview((v) => (v ? { ...v, vence: 0 } : null))
          panel(await leer())
        } catch {
          texto = 'No fue posible recuperar el cierre.'
        }
      }
      if (e instanceof DOMException)
        texto = 'No se pudo completar la operación. Consulta el cierre antes de reintentar.'
      fallo(texto.replace(/^409[. ]+/, ''))
      return false
    } finally {
      lock.current = false
      procesar('')
    }
  }
  async function actualizarCierre() {
    await tarea('Actualizando', async () => {
      const nuevo = await leer()
      if (nuevo.version > p.version) guardar(nuevo)
    })
  }
  function limpiar() {
    preview(null)
    files([])
  }
  async function accion(a: Accion, confirmada = false) {
    if (lector) return false
    if (a.accion === 'reiniciar' && p.version !== reinicio) return false
    if (a.accion === 'dotacion') {
      if (!revision(p).habilitada || p.activo.personas === a.personas || lock.current) return false
      if (
        !confirmada &&
        (revision(p).cantidad > 0 || Object.keys(p.estado.reportes ?? {}).length > 0)
      ) {
        proponer({ version: p.version, personas: a.personas })
        return false
      }
      if (confirmada && cambio?.version !== p.version) return false
    }
    return tarea('Guardando', async () => {
      const sig = await operar(p, a)
      guardar(sig)
      if (a.accion === 'reiniciar') {
        reset(null)
        limpiar()
        filtrar(filtrosInicio)
        elegir('P019')
        verGemelo({ partida: 'P165' })
        ir('Resumen')
        aviso('Nuevo ensayo listo. Se conservó la bitácora.')
      } else if (a.accion === 'dotacion') {
        proponer(null)
        aviso(resultado(sig.activo) + (revision(p).cantidad ? '. Se reiniciaron los respaldos.' : ''))
      } else if (
        a.accion === 'investigar' ||
        a.accion === 'responder_gemelo' ||
        a.accion === 'prometer' ||
        a.accion === 'verificar_promesa'
      ) {
        aviso(sig.historial[0].operacion)
      } else {
        ir('Decisión', 'propuesta-actual')
        aviso(
          sig.repetida && sig.recibo
            ? 'Decisión recuperada. ' +
                (sig.recibo.tarea_id || sig.recibo.propuesta_id) +
                '. El registro se conservó.'
            : sig.historial[0]?.operacion
        )
      }
    })
  }
  function revisar(lote: File[], reemplazo = false) {
    if (lock.current) return
    if (p.decision !== 'pendiente') {
      fallo('La decisión está cerrada. Inicia otro ensayo para cargar cambios.')
      return
    }
    if (!reemplazo && archivos.length && lote !== archivos) {
      solicitar(lote)
      return
    }
    solicitar(null)
    preview(null)
    files(lote)
    ir('Importar')
    void tarea('Revisando archivos', async () => {
      const v = await previsualizar(p, lote)
      preview(v)
    })
  }
  function confirmar() {
    if (previa)
      void tarea('Confirmando carga', async () => {
        const sig = await aplicar(p, previa)
        guardar(sig)
        limpiar()
        if (previa.filas.some((f) => f.id === seleccion))
          filtrar({ ...filtrosInicio, estado: 'Todas', busca: seleccion })
        ir('Resumen')
        aviso('Cambios guardados en el cierre.')
      })
  }
  function exportar(tipo: 'xlsx' | 'csv') {
    void tarea('Preparando plantilla', async () => {
      const datos = p.partidas.filter((x) => descarga === 'todas' || x.id === descarga)
      const { archivo, nombre } = await plantilla(descarga, tipo, p.version)
      guardarBlob(archivo, nombre)
      descargar('')
      aviso(
        'Plantilla preparada para ' + datos.length + (datos.length === 1 ? ' partida' : ' partidas')
      )
    })
  }
  return (
    <Nombres partidas={p.partidas} datos={p.calculo.nombres}>
    <ErrorDeAccion.Provider value={error}>
      <div
        className={'espacio51' + (compacta ? ' compacta' : '') + (lateral ? ' acoplado' : '')}
        data-pagina={vista}
      >
        <Navegacion
          cerrarMenu={menu ? () => abrirMenu(false) : undefined}
          vista={vista}
          ir={ir}
          conCarga={archivos.length > 0}
          nuevo={
            lector
              ? undefined
              : () => {
                  fallo('')
                  reset(p.version)
                }
          }
          bloqueado={!!ocupado}
        />
        <div className="area51">
          <header className="superior51" data-version={p.version}>
            <button
              className="secciones51"
              aria-label="Mostrar secciones"
              aria-haspopup="dialog"
              aria-expanded={menu}
              onClick={() => abrirMenu(true)}
            >
              <I name="PanelLeft" size={19} />
            </button>
            <button
              className="plegar51"
              title={compacta ? 'Expandir navegación' : 'Contraer navegación'}
              aria-label={compacta ? 'Expandir navegación' : 'Contraer navegación'}
              aria-expanded={!compacta}
              onClick={() => plegar(!compacta)}
            >
              <I name="PanelLeft" size={19} />
            </button>
            <button
              className="obra51"
              aria-label={`Configurar obra, ${obra}`}
              title={obra}
              onClick={() => configurar(true)}
            >
              <img src={logo} alt="" />
              <span>{obra}</span>
              <I name="Settings2" size={15} />
            </button>
            <div className="acciones51">
              <BotonBuscar abrir={() => buscar(true)} />
              <button
                ref={botonChat}
                className="conversar51"
                aria-label={vista === 'Chat' ? volverChat : 'Chat'}
                title={vista === 'Chat' ? volverChat : lateral ? 'Cerrar chat lateral' : 'Abrir chat de obra'}
                aria-expanded={vista === 'Chat' || lateral}
                onClick={() =>
                  vista === 'Chat'
                    ? regresarDelChat()
                    : lateral
                      ? guardarChat()
                      : window.matchMedia('(min-width:1180px)').matches &&
                          ['Resumen', 'Análisis', 'Archivo', 'Bitácora', 'Controller'].includes(
                            vista
                          )
                        ? fijar(true)
                        : ir('Chat')
                }
              >
                <I name={vista === 'Chat' ? 'ArrowLeft' : 'MessageSquareText'} size={18} />
                <span>{vista === 'Chat' ? 'Volver' : 'Chat'}</span>
              </button>
              {!lector && (
                <button
                  className="nuevo51"
                  aria-label="Nuevo ensayo"
                  onClick={() => {
                    fallo('')
                    reset(p.version)
                  }}
                  disabled={!!ocupado}
                >
                  <I name="RotateCcw" size={17} />
                </button>
              )}
              <BotonTema />
              <CuentaMenu cuenta={cuenta} salir={salir} configurar={() => configurar(true)} />
            </div>
          </header>
          <ContextoMovil p={p} obra={obra} mostrarPlazo={vista !== 'Resumen'}>
            <Plazo dias={p.activo.atraso} />
          </ContextoMovil>
          <main
            aria-label={vista}
            className={'marco' + (vista === 'Chat' ? ' marco-chat' : '')}
            id="principal"
            tabIndex={-1}
            aria-busy={!!ocupado}
          >
            {lector && (
              <p className="aviso-motor v5-lectura">
                <I name="LockKeyhole" size={16} />
                Solo lectura. Puedes comparar alternativas.
              </p>
            )}
            {configuracion && (
              <FichaObra
                ficha={ficha}
                lector={lector}
                cerrar={() => configurar(false)}
                partidas={() => {
                  configurar(false)
                  ir('Partidas')
                }}
                guardar={(f) => {
                  actualizarFicha(f)
                  configurar(false)
                  aviso('Ficha de obra guardada.')
                }}
              />
            )}
            <div
              className={lateral ? 'chat51-lateral' : 'chat51-completo'}
              hidden={!lateral && vista !== 'Chat'}
            >
              <ChatObra
                lateral={lateral}
                ampliar={() => ir('Chat')}
                cerrarLateral={guardarChat}
                abrirArchivo={() => ir('Archivo')}
                preguntaExterna={
                  preguntaExterna?.ronda === p.estado.ronda ? preguntaExterna : undefined
                }
                lector={lector}
                key={p.estado.ronda}
                p={p}
                visible={vista === 'Chat' || lateral || integrado}
                resumen={integrado ? huecoChat : undefined}
                ir={ir}
                informe={() => informar(true)}
                actualizar={actualizarCierre}
                revisar={(_, lote) => revisar(lote)}
              />
            </div>
            {!lector && informe && (
              <InformeController
                p={p}
                actualizar={actualizarCierre}
                cerrar={() => informar(false)}
              />
            )}
            <div className="pagina51" hidden={vista === 'Chat'}>
              {pagina === 'Archivo' && (
                <Archivo
                  p={p}
                  lector={lector}
                  actualizar={actualizarCierre}
                  irChat={(texto) => {
                    if (texto) preguntar({ texto, id: Date.now(), ronda: p.estado.ronda })
                    ir('Chat')
                  }}
                />
              )}
              {pagina === 'Análisis' && (
                <Analisis p={p} />
              )}
              {p.decision !== 'pendiente' && (pagina === 'Importar' || pagina === 'Partidas') && (
                <p className="aviso-motor" role="status">
                  <I name="LockKeyhole" size={16} />
                  Decisión cerrada. Inicia un nuevo ensayo para modificar partidas.
                </p>
              )}
              {pagina === 'Resumen' && (
                <Resumen
                  panelVisible={vista === 'Resumen' ? panelHoy : undefined}
                  situarChat={situarChat}
                  lector={lector}
                  comparar={() => ir('Decisión', 'comparador')}
                  p={p}
                  ir={ir}
                  accion={accion}
                  ocupado={!!ocupado}
                  revisar={revisarPropuesta}
                  ficha={() => saltar({ tipo: 'partida', id: 'P165' })}
                />
              )}
              {pagina === 'Partidas' && (
                <Catalogo
                  cerrada={lector || p.decision !== 'pendiente'}
                  version={p.version}
                  partidas={p.partidas}
                  seleccion={seleccion}
                  elegir={elegir}
                  descargar={descargar}
                  importar={() => ir('Importar')}
                  enviar={revisar}
                  ocupado={!!ocupado}
                  filtros={filtros}
                  filtrar={filtrar}
                  borrador={!!archivos.length}
                />
              )}
              {pagina === 'Importar' && lector && (
                <div className="sheet v5-importacion">
                  <I name="LockKeyhole" />
                  <h1>Importar cambios</h1>
                  <p>Para previsualizar o aplicar una carga se requiere una cuenta de edición.</p>
                  <button className="vbtn" onClick={() => ir('Partidas')}>
                    Ver partidas
                  </button>
                </div>
              )}
              {pagina === 'Importar' && !lector && (
                <Importar
                  p={p}
                  archivos={archivos}
                  ocupado={!!ocupado}
                  pre={previa}
                  subir={files}
                  revisar={revisar}
                  editar={() => {
                    preview(null)
                    ir('Importar', 'agregar-archivos')
                  }}
                  descartar={() => {
                    limpiar()
                    ir('Importar', 'agregar-archivos')
                    aviso('Carga descartada. Se mantuvo el cierre actual.')
                  }}
                  confirmar={confirmar}
                  descargar={descargar}
                  seleccion={seleccion}
                />
              )}
              {pagina === 'Controller' && (
                <Investigacion
                  p={p}
                  accion={accion}
                  lector={lector}
                  ocupado={!!ocupado || lector}
                  gemelo={abrirGemelo}
                  bitacora={() => ir('Bitácora')}
                  verPartida={verPartida}
                  rolInicial={rolSolicitud}
                  informe={() => informar(true)}
                  consultar={() => ir('Chat')}
                  decision={() => ir('Decisión')}
                />
              )}
              {pagina === 'Gemelos' && (
                <Gemelos
                  lector={lector}
                  p={p}
                  accion={accion}
                  ocupado={!!ocupado}
                  partida={gemelo.partida}
                  seleccionar={(partida) => verGemelo((x) => ({ ...x, partida }))}
                  rol={gemelo.rol ?? 'direccion'}
                  cambiar={(rol) => verGemelo((x) => ({ ...x, rol }))}
                  recargar={actualizarCierre}
                  controller={(rol) => ir('Controller', rol ? 'solicitudes' : undefined, rol)}
                />
              )}
              {pagina === 'Decisión' && (
                <Decision
                  lector={lector}
                  verPartida={verPartida}
                  panel={p}
                  accion={accion}
                  ocupado={!!ocupado}
                  gemelo={(rol) => abrirGemelo('P165', rol)}
                  controller={() => ir('Controller')}
                />
              )}
              {pagina === 'Promesas' && (
                <Promesas p={p} accion={accion} ocupado={!!ocupado || lector} />
              )}
              {pagina === 'Bitácora' && <Bitacora p={p} ir={() => ir('Resumen')} />}
            </div>
          </main>
        </div>
      </div>
      {vista !== 'Chat' && (
        <PieMovil
          lector={lector}
          verDireccion={(id) => abrirGemelo(id, 'direccion')}
          p={p}
          vista={vista}
          ir={ir}
          buscar={() => buscar(true)}
          chat={() => ir('Chat')}
          conCarga={archivos.length > 0}
          verPartida={verPartida}
        />
      )}
      {busqueda && <Buscador panel={p} cerrar={() => buscar(false)} saltar={saltar} />}
      {cambio && (
        <Modal
          title={'¿Cambiar a ' + cambio.personas + ' personas?'}
          sub="Cambio de dotación"
          close={() => !lock.current && proponer(null)}
        >
          <div className="stack">
            {cambio.version !== p.version ? (
              <p role="alert" className="alerta">
                El cierre cambió. Vuelve a revisar la dotación y sus respaldos.
              </p>
            ) : (
              <>
                <p>
                  Se pasará de {p.activo.personas} a {cambio.personas} personas.{' '}
                  {revision(p).cantidad === 0
                    ? 'Las respuestas anteriores quedarán en la bitácora.'
                    : revision(p).cantidad === 1
                      ? 'Se perderá el respaldo confirmado.'
                      : 'Se perderán los ' + revision(p).cantidad + ' respaldos confirmados.'}{' '}
                  La nueva propuesta requiere volver a verificarlos.
                </p>
                <div className="antes-cambio">
                  <I name="Info" />
                  <span>
                    El avance medido al corte se conserva. Esta simulación no aprueba acciones.
                  </span>
                </div>
              </>
            )}
            <div className="end">
              <button className="vbtn" disabled={!!ocupado} onClick={() => proponer(null)}>
                Cancelar
              </button>
              <button
                className="vbtn primary"
                disabled={!!ocupado || cambio.version !== p.version}
                onClick={() => void accion({ accion: 'dotacion', personas: cambio.personas }, true)}
              >
                Cambiar y reiniciar
              </button>
            </div>
          </div>
        </Modal>
      )}
      {descarga && (
        <Modal
          title={descarga === 'todas' ? 'Catálogo completo' : 'Plantilla de ' + descarga}
          sub={'Cierre ' + p.version}
          close={() => descargar('')}
        >
          <div className="stack">
            <p>
              {descarga === 'todas'
                ? '200 partidas, incluidos los estados fuera del filtro.'
                : 'Una fila con los datos de la partida seleccionada.'}{' '}
              Cambia solo los valores necesarios y vuelve a cargar el archivo en Importar.
            </p>
            {(['xlsx', 'csv'] as const).map((tipo) => (
              <button
                key={tipo}
                className="archivo exportar"
                disabled={!!ocupado}
                onClick={() => exportar(tipo)}
              >
                <span className="fileicon">
                  <I name="FileSpreadsheet" />
                </span>
                <span>{tipo === 'xlsx' ? 'Excel (.xlsx)' : 'CSV (.csv)'}</span>
                <I name="Download" />
              </button>
            ))}
          </div>
        </Modal>
      )}
      {reinicio && (
        <Modal
          title="¿Iniciar un nuevo ensayo?"
          sub="Restaurar la obra simulada"
          close={() => !lock.current && reset(null)}
        >
          <div className="stack">
            {p.version !== reinicio && (
              <p role="alert" className="alerta">
                El cierre cambió. Cancela y revisa la nueva versión antes de iniciar otro ensayo.
              </p>
            )}
            <p>
              Se restaurarán las 200 partidas originales y la dotación de 8 personas. Se borrarán la
              carga pendiente y los respaldos. El historial se conserva. Las promesas quedarán en el
              ensayo anterior.
            </p>
            <div className="end">
              <button className="vbtn" disabled={!!ocupado} onClick={() => reset(null)}>
                Cancelar
              </button>
              <button
                className="vbtn primary"
                disabled={!!ocupado || reinicio !== p.version}
                onClick={() => void accion({ accion: 'reiniciar' })}
              >
                Restaurar base
              </button>
            </div>
          </div>
        </Modal>
      )}
      {pendiente && (
        <Modal title="¿Reemplazar la carga pendiente?" sub="Importar" close={() => solicitar(null)}>
          <div className="stack">
            <p>
              Se descartarán los archivos pendientes y su vista previa. Se mantiene el cierre
              actual.
            </p>
            <div className="end">
              <button className="vbtn" onClick={() => solicitar(null)}>
                Cancelar
              </button>
              <button className="vbtn primary" onClick={() => revisar(pendiente, true)}>
                Reemplazar carga
              </button>
            </div>
          </div>
        </Modal>
      )}
      {error && (
        <div role="alert" className="flotante error">
          <I name="CircleAlert" />
          {error}
          <button aria-label="Cerrar aviso" onClick={() => fallo('')}>
            <I name="X" />
          </button>
        </div>
      )}
      {ocupado && ocupado !== 'Guardando' && (
        <div className="flotante" role="status">
          <I name="Clock3" />
          {ocupado}
        </div>
      )}
      <div role="status" aria-atomic="true" className="sr-only">
        {mensaje}
      </div>
      {mensaje && (
        <div
          className={
            'flotante' +
            (vista === 'Resumen' && mensaje.startsWith(resultado(p.activo))
              ? ' aviso-resultado'
              : '')
          }
          aria-hidden="true"
        >
          <I name="CircleCheck" />
          <span>
            <ConMontos texto={mensaje} />
          </span>
        </div>
      )}
    </ErrorDeAccion.Provider>
    </Nombres>
  )
}
createRoot(document.getElementById('root')!).render(
  <Portal
    panel={(acceso) => <App key={acceso.cuenta.id + ':' + acceso.cuenta.rol} {...acceso} />}
  />
)
