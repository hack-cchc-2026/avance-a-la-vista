import { useNombres } from './Nombres'
import { cierreVigente, autoria } from './motor'
import { Hallazgos } from './Grail'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ConMontos } from './Cifras'
import { textoLocal, pesos, fecha } from './formato'
import { solicitarApi, type Panel, type Rol } from './motor'
import { I, Modal, type IconName } from './ui'
import './informe-controller.css'

const pruebas = {
  ritmo: 'Productividad observada',
  dotacion: 'Comparación de equipos',
  ruta: 'Ruta crítica',
}
const iconos: Record<Rol, IconName> = {
  direccion: 'Building2',
  administracion: 'FileStack',
  terreno: 'HardHat',
  bodega: 'Box',
}
const motores = { reglas: 'Reglas de obra', deepseek: 'Consulta con IA' }
type Motor = keyof typeof motores
type Fuente = {
  rol: Rol
  nombre: string
  estado: string
  dato: string
  valor: string
  fuente: string
  historial: { version: number; estado: string }[]
}
type Informe = {
  version: number
  ensayo: number
  partida: string
  origen: Motor
  aviso: string
  memoria: 'Verificada' | 'Pendiente' | 'Inconsistente'
  conclusion: string
  analisis?: { evidencias?: Record<string, { clave: string; simulacion?: string; grail?: Record<string, unknown> }> }
  prueba: keyof typeof pruebas
  simulacion: string
  consultas: Fuente[]
  contrastes: { roles: string; hecho: string; pregunta: string }[]
  pendientes: Panel['investigacion']['tareas']
}
type Proveedores = { proveedores: { id: string; modelo: string }[] }

function completo(r: Informe, proveedor: Motor) {
  const texto = (s: unknown) => typeof s === 'string' && !!s.trim()
  return (
    r.origen === proveedor &&
    typeof r.aviso === 'string' &&
    ['Verificada', 'Pendiente', 'Inconsistente'].includes(r.memoria) &&
    Object.keys(pruebas).includes(r.prueba) &&
    texto(r.conclusion) &&
    texto(r.simulacion) &&
    Array.isArray(r.consultas) &&
    r.consultas.length === 4 &&
    Object.keys(iconos).every((rol) => r.consultas.some((f) => f?.rol === rol)) &&
    r.consultas.every(
      (f) =>
        [f.nombre, f.estado, f.dato, f.valor, f.fuente].every(texto) &&
        Array.isArray(f.historial) &&
        f.historial.every(
          (h) => Number.isInteger(h?.version) && h.version <= r.version && texto(h.estado),
        ),
    ) &&
    Array.isArray(r.contrastes) &&
    r.contrastes.every((c) => texto(c?.roles) && texto(c.hecho) && texto(c.pregunta)) &&
    Array.isArray(r.pendientes) &&
    r.pendientes.every((t) => texto(t?.nombre) && texto(t.pregunta))
  )
}

function Evidencia({ f, prioridad }: { f: Fuente; prioridad: number }) {
  const nombres = useNombres()
  return (
    <details className="ic-fuente" open={prioridad === 1}>
      <summary>
        <span className="numero">{prioridad}.</span>
        <I name={iconos[f.rol]} />
        <strong>{f.nombre}</strong>
        <span data-estado={f.estado}>{f.estado}</span>
        <I name="ChevronDown" size={16} />
      </summary>
      <div>
        <p>
          {f.dato}{' '}
          <strong>
            <ConMontos texto={nombres(textoLocal(f.valor))} />
          </strong>
        </p>
        <small>Fuente de obra<br />{f.fuente}</small>
        {f.historial.map((h) => (
          <small key={h.version}>
            Cierre {h.version} ({h.estado})
          </small>
        ))}
      </div>
    </details>
  )
}

function Resultado({ r }: { r: Informe }) {
  const nombres = useNombres()
  return (
    <article aria-label="Informe para jefatura">
      {r.aviso && (
        <p role="alert" className="alerta">
          {r.aviso}
        </p>
      )}
      <div className="ic-conclusion plano-azul">
        <div className="juntos">
          <h3>{r.origen === 'reglas' ? 'Recomendación' : 'Análisis con IA'}</h3>
          <span data-memoria={r.memoria}>
            <I name={r.memoria === 'Verificada' ? 'CircleCheck' : 'CircleAlert'} size={16} />
            Memoria {r.memoria.toLocaleLowerCase('es-CL')}
          </span>
        </div>
        <p>
          <ConMontos texto={nombres(textoLocal(r.conclusion))} />
        </p>
        {Object.entries(r.analisis?.evidencias ?? {}).map(([ref, fuente]) => (
          <details key={ref}><summary>[{ref}] {fuente.clave}</summary>{fuente.grail ? <Hallazgos datos={fuente.grail} /> : fuente.simulacion}</details>
        ))}
        <div className="ic-prueba">
          <strong>
            {pruebas[r.prueba]}
          </strong>
          <p>
            <ConMontos texto={nombres(textoLocal(r.simulacion))} />
          </p>
        </div>
      </div>
      <div className="ic-columnas">
        <section>
          <h3>Gemelos del cierre</h3>
          <p>{motores[r.origen]}</p>
          {r.consultas.map((f, i) => (
            <Evidencia key={f.rol} f={f} prioridad={i + 1} />
          ))}
        </section>
        <section>
          <h3>Preguntas de seguimiento</h3>
          {r.contrastes.map((c, i) => (
            <details key={i} open={i === 0}>
              <summary>
                {c.roles} <I name="ChevronDown" size={16} />
              </summary>
              <div>
                <p>
                  <ConMontos texto={nombres(textoLocal(c.hecho))} />
                </p>
                <p>
                  <strong>
                    <ConMontos texto={nombres(textoLocal(c.pregunta))} />
                  </strong>
                </p>
              </div>
            </details>
          ))}
          {!r.contrastes.length && <p>Sin contrastes adicionales.</p>}
          <details className="ic-pendientes">
            <summary>
              Solicitudes internas ({r.pendientes.length}) <I name="ChevronDown" size={16} />
            </summary>
            <div>
              {r.pendientes.map((t) => (
                <p key={t.clave}>
                  <strong>{t.nombre}</strong> <ConMontos texto={nombres(textoLocal(t.pregunta))} />
                </p>
              ))}
              {!r.pendientes.length && <p>Sin solicitudes pendientes para los gemelos.</p>}
            </div>
          </details>
        </section>
      </div>
    </article>
  )
}

const estadoFlash = {
  comprobando: 'Comprobando la disponibilidad del servicio externo…',
  ausente:
    'Consulta asistida sin configurar. Cada ciclo puede generar hasta cinco llamadas externas de pago.',
  error: 'No se pudo comprobar la disponibilidad del servicio externo.',
  disponible:
    'El servicio externo puede recibir alertas, indicadores, estados de los cuatro gemelos y antecedentes de la memoria de obra. Hasta cinco llamadas externas con costo por ciclo.',
}

function Ciclo({
  version,
  ensayo,
  partida,
  actualizar,
}: {
  version: number
  ensayo: number
  partida: string
  actualizar: () => Promise<void>
}) {
  const [flash, configurar] = useState<keyof typeof estadoFlash>('comprobando')
  const [permiso, permitir] = useState(false)
  const [informe, mostrar] = useState<Informe>()
  const [error, avisar] = useState('')
  const [ocupado, esperar] = useState<Motor | null>('reglas')
  const enCurso = useRef(false)
  const vencida = error.startsWith('409')

  const investigar = useCallback(
    async (proveedor: Motor) => {
      if (enCurso.current) return
      enCurso.current = true
      permitir(false)
      esperar(proveedor)
      avisar('')
      mostrar(undefined)
      try {
        const r = await solicitarApi<Informe>('/api/controller', {
          modo: 'investigar',
          proveedor,
          consentimiento: proveedor !== 'reglas',
          version,
        })
        if (r?.version !== version || r.ensayo !== ensayo || r.partida !== partida)
          throw new Error('409 El informe corresponde a otro cierre.')
        if (!completo(r, proveedor)) throw new Error('El informe está incompleto.')
        mostrar(r)
      } catch (e) {
        avisar(e instanceof Error ? e.message : 'No se pudo obtener el informe.')
      } finally {
        esperar(null)
        enCurso.current = false
      }
    },
    [version, ensayo, partida],
  )

  useEffect(() => {
    // Abrir el informe o cambiar de versión solo ejecuta las reglas locales.
    void investigar('reglas')
    let vigente = true
    solicitarApi<Proveedores>('/api/proveedores')
      .then(({ proveedores }) => {
        const disponible = proveedores.some((p) => p.id === 'deepseek' && !!p.modelo)
        if (vigente) configurar(disponible ? 'disponible' : 'ausente')
      })
      .catch(() => {
        if (vigente) configurar('error')
      })
    return () => {
      vigente = false
    }
  }, [investigar])

  const autorizado = flash === 'disponible' && permiso
  return (
    <div className="ic-ciclo">
      <div className="ic-controles">
        <div>
          <p id="ic-costo">{estadoFlash[flash]}</p>
          {flash === 'disponible' && (
            <label>
              <input
                type="checkbox"
                aria-describedby="ic-costo"
                checked={permiso}
                onChange={(e) => permitir(e.target.checked)}
                disabled={!!ocupado || vencida}
              />
              Autorizo el envío solo para este ciclo.
            </label>
          )}
        </div>
        <button
          type="button"
          className={'vbtn ' + (autorizado ? 'primary' : 'dark')}
          disabled={!!ocupado || vencida}
          onClick={() => void investigar(autorizado ? 'deepseek' : 'reglas')}
        >
          <I
            name={ocupado ? 'LoaderCircle' : autorizado ? 'Scan' : 'RotateCcw'}
            className={ocupado ? 'animate-spin' : ''}
            size={17}
          />
          {ocupado ? 'Revisando…' : autorizado ? 'Investigar con asistencia externa' : 'Revisar localmente'}
        </button>
      </div>
      <div role="status" className={ocupado ? 'ic-cargando' : 'sr-only'}>
        {ocupado
          ? 'Contrastando la evidencia de los cuatro gemelos…'
          : informe && 'Informe disponible. ' + motores[informe.origen] + '. Memoria ' + informe.memoria.toLocaleLowerCase('es-CL') + '.'}
      </div>
      {error && (
        <p className="alerta" role="alert">
          {vencida
            ? 'El cierre cambió. Actualiza el panel antes de investigar otra vez.'
            : error}
        </p>
      )}
      {vencida && (
        <button type="button" className="vbtn" onClick={() => void actualizar()}>
          Actualizar cierre
        </button>
      )}
      {informe && <Resultado r={informe} />}
    </div>
  )
}

export function InformeController({
  p,
  cerrar,
  actualizar,
}: {
  p: Panel
  cerrar: () => void
  actualizar: () => Promise<void>
}) {
  const nombres = useNombres()
  const { partida } = p.investigacion
  const ensayo = p.estado.ronda
  const declaracion = p.estado.reportes?.terreno?.declaracion
  const base = cierreVigente(p)
  return (
    <Modal
      kind="ic-dialog"
      title="Informe para jefatura"
      sub={nombres(partida || 'H05') + ' (ensayo ' + ensayo + ')'}
      close={cerrar}
    >
      <p className="ic-alcance">
        Simulación de solo lectura
      </p>
      {base && <p>
        Cierre vigente · {base.personas} personas · {pesos(base.utilidad)} · {fecha(base.entrega, true)}<br />
        <b>Escenario por respaldar</b> · {p.activo.personas} personas · {pesos(p.activo.utilidad)} · {fecha(p.activo.entrega, true)}
      </p>}
      {declaracion && <p>Jefatura de terreno · {autoria(declaracion)}</p>}
      {partida ? (
        <Ciclo
          key={[ensayo, p.version, partida].join('-')}
          version={p.version}
          ensayo={ensayo}
          partida={partida}
          actualizar={actualizar}
        />
      ) : (
        <p role="status">No hay un frente abierto para investigar.</p>
      )}
    </Modal>
  )
}
