import { useRef, useEffect, useState, type CSSProperties, type FormEvent, type KeyboardEvent } from 'react'
import { solicitarApi, type Accion, type Panel, type Respaldo, type Rol } from './motor'
import { sinRefuerzo } from './propuesta'
import { textoLocal } from './formato'
import { Plano } from './Modelo'
import { I, type IconName } from './ui'
import { OpcionesRespuesta } from './OpcionesRespuesta'
import './gemelos.css'

type Props = {
  lector?: boolean
  p: Panel
  accion: (a: Accion) => Promise<boolean>
  ocupado: boolean
  partida: string
  seleccionar: (s: string) => void
  rol: Rol
  cambiar: (rol: Rol) => void
  recargar: () => Promise<void>
  controller: (rol?: Rol) => void
}
type Control = { pregunta: string; clave: Respaldo }
type Ficha = {
  rol: Rol
  nombre: string
  datos: [string, string][]
  tarea: string
  fuente: string
  estado: string
  control: Control | null
  historial: { version: number; estado: string; observacion: string }[]
}
type Consulta = {
  version: number
  ensayo: number
  partida: string
  fichas: Ficha[]
  memoria: 'Verificada' | 'Pendiente' | 'Inconsistente'
}
const iconos: Record<Rol, IconName> = {
  direccion: 'Building2',
  administracion: 'FileStack',
  terreno: 'HardHat',
  bodega: 'Box',
}
const estados: Record<string, IconName> = {
  Confirmado: 'CircleCheck',
  Bloqueado: 'CircleX',
  Pendiente: 'Clock3',
  'Por verificar': 'Clock3',
  'Oferta vencida': 'TriangleAlert',
  'Decisión cerrada': 'LockKeyhole',
  Terminada: 'ClipboardCheck',
}

function Estado({ estado }: { estado: string }) {
  return (
    <span className="gm-estado" data-estado={estado}>
      <I name={estados[estado] ?? 'Info'} size={15} />
      {estado}
    </span>
  )
}

const columnas = ['disponible', 'cuarentena', 'faltante al corte'] as const
type Movimiento = (typeof columnas)[number]
type Cantidad = { valor: number; unidad: string }
type Inventario = Map<string, Partial<Record<Movimiento, Cantidad>>>

// La API intercala existencias, conciliaciones pendientes, promesas y reportes en datos.
function clasificar(ficha: Ficha) {
  const inventario: Inventario = new Map()
  const notas: Ficha['datos'] = []
  let decimales = 3
  for (const [nombre, dato] of ficha.datos) {
    const columna = columnas.find((c) => nombre.endsWith(' · ' + c))
    const medida = /^(\d+(?:\.(\d+))?) (\S+)$/.exec(dato)
    if (ficha.rol === 'bodega' && columna && medida) {
      const material = nombre.slice(0, -(' · ' + columna).length)
      const fila = inventario.get(material) ?? {}
      if (!fila[columna]) {
        fila[columna] = { valor: Number(medida[1]), unidad: textoLocal(medida[3]) }
        decimales = Math.max(decimales, medida[2]?.length ?? 0)
        inventario.set(material, fila)
        continue
      }
    }
    notas.push([nombre, dato])
  }
  return { inventario, notas, decimales }
}

function Matriz({ inventario, decimales }: { inventario: Inventario; decimales: number }) {
  const cifras = new Intl.NumberFormat('es-CL', { minimumFractionDigits: decimales })
  return (
    <table className="gm-inventario" aria-label="Inventario de Bodega al corte">
      <thead>
        <tr>
          <th scope="col">Material</th>
          <th scope="col">Disponible</th>
          <th scope="col">Cuarentena</th>
          <th scope="col">Faltante al corte</th>
        </tr>
      </thead>
      <tbody>
        {Array.from(inventario, ([material, fila]) => (
          <tr key={material}>
            <th scope="row">{material}</th>
            {columnas.map((columna) => {
              const dato = fila[columna]
              if (!dato) return <td key={columna}>Sin dato</td>
              const deficit = columna === 'faltante al corte' && dato.valor > 0
              return (
                <td
                  key={columna}
                  className={deficit ? 'gm-faltante' : dato.valor === 0 ? 'gm-cero' : undefined}
                >
                  {deficit && (
                    <>
                      <I name="TriangleAlert" size={16} />
                      <span className="sr-only">Faltante </span>
                    </>
                  )}
                  <span>
                    {cifras.format(dato.valor)} {dato.unidad}
                  </span>
                </td>
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Evidencia({ ficha, verSolicitud }: { ficha: Ficha; verSolicitud?: () => void }) {
  const { inventario, notas, decimales } = clasificar(ficha)
  return (
    <section className="sheet gm-evidencia">
      <div className="plano-azul gm-tarea">
        <Plano />
        <h2>
          <I name={iconos[ficha.rol]} size={22} /> {ficha.nombre}
        </h2>
        <p>{textoLocal(ficha.tarea)}</p>
      </div>
      <div className="gm-datos">
        {inventario.size > 0 && <Matriz inventario={inventario} decimales={decimales} />}
        {notas.length > 0 && (
          <dl>
            {notas.map(([nombre, dato], i) => (
              <div key={i}>
                <dt>{nombre}</dt>
                <dd>{textoLocal(dato)}</dd>
              </div>
            ))}
          </dl>
        )}
        <p className="gm-fuente">
          <I name="FileStack" size={16} />
          {ficha.fuente}
        </p>
        {verSolicitud && (
          <button className="linkbtn" onClick={verSolicitud}>
            Ver solicitud de {ficha.nombre} <I name="ArrowRight" size={16} />
          </button>
        )}
        {ficha.historial.length > 0 && (
          <details>
            <summary>
              <I name="History" size={16} /> Historial de GRAIL <I name="ChevronDown" size={16} />
            </summary>
            <p>Estos antecedentes pueden corresponder a una propuesta anterior.</p>
            {ficha.historial.map((h) => (
              <p key={h.version}>
                <strong>
                  v{h.version} · {h.estado}
                </strong>{' '}
                · {h.observacion}
              </p>
            ))}
          </details>
        )}
      </div>
    </section>
  )
}

type Borrador = { respuesta: 'si' | 'no' | 'desconocido' | ''; referencia: string }

function Responder({
  ficha,
  control,
  accion,
  ocupado,
  borrador: { respuesta, referencia } = { respuesta: '', referencia: '' },
  otros,
  editar,
}: Pick<Props, 'accion' | 'ocupado'> & {
  ficha: Ficha
  control: Control
  borrador?: Borrador
  otros: string[]
  editar: (borrador: Borrador) => void
}) {
  const completa = Array.from(referencia.trim()).length >= 2
  const falta = !respuesta
    ? completa
      ? 'Elige una respuesta.'
      : 'Elige una respuesta y escribe la referencia.'
    : !completa
      ? 'Escribe una referencia de al menos dos caracteres.'
      : ''
  function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (ocupado || !completa || !respuesta) return
    void accion({
      accion: 'responder_gemelo',
      gemelo: ficha.rol,
      partida: 'P165',
      clave: control.clave,
      respuesta,
      referencia: referencia.trim(),
    })
  }
  return (
    <form className="sheet gm-form" onSubmit={enviar} autoComplete="off" aria-labelledby="gm-titulo">
      <div className="juntos">
        <h2 id="gm-titulo">Respuesta de {ficha.nombre}</h2>
        <Estado estado={ficha.estado} />
      </div>
      <fieldset disabled={ocupado}>
        <legend>{control.pregunta}</legend>
        <OpcionesRespuesta
          valor={respuesta}
          elegir={(valor) => editar({ respuesta: valor, referencia })}
          descripcion="gm-regla gm-consecuencia"
        />
        <p id="gm-regla">Roles simulados. Solo jefatura decide.</p>
        <p id="gm-consecuencia" role="status">
          {respuesta === 'no'
            ? 'El respaldo quedará bloqueado.'
            : respuesta === 'desconocido'
              ? 'El respaldo quedará sin confirmar.'
              : ''}
        </p>
        <label className="gm-referencia">
          Referencia o motivo
          <input
            name="referencia"
            required
            minLength={2}
            maxLength={120}
            placeholder="Folio, vale o antecedente pendiente"
            value={referencia}
            onChange={(e) => editar({ respuesta, referencia: e.target.value })}
            aria-describedby="gm-ayuda"
          />
        </label>
        <p id="gm-ayuda">Usa datos simulados de 2 a 120 caracteres.</p>
      </fieldset>
      {otros.length > 0 && (
        <p className="aviso-borrador" id="gm-borradores" role="status">
          <I name="CircleAlert" size={17} />
          Al guardar cambiará la versión y se descartará lo escrito sin guardar en {otros.join(', ')}.
        </p>
      )}
      <div className="gm-pie">
        <p id="gm-falta" role="status">
          {falta}
        </p>
        <button
          type="submit"
          className="vbtn primary"
          disabled={ocupado || !!falta}
          aria-describedby={otros.length ? 'gm-falta gm-borradores' : 'gm-falta'}
        >
          <I name="ClipboardCheck" size={17} /> Guardar respuesta
        </button>
      </div>
    </form>
  )
}

function Pestanas({
  fichas,
  rol,
  cambiar,
  consulta,
  ocupado,
}: {
  fichas: Ficha[]
  rol: Rol
  cambiar: (rol: Rol) => void
  consulta: boolean
  ocupado: boolean
}) {
  const activa = fichas.findIndex((f) => f.rol === rol)
  function navegar(e: KeyboardEvent<HTMLButtonElement>) {
    const n = fichas.length
    const destinos: Record<string, number> = {
      ArrowRight: (activa + 1) % n,
      ArrowLeft: (activa + n - 1) % n,
      Home: 0,
      End: n - 1,
    }
    const destino = destinos[e.key]
    if (destino === undefined) return
    e.preventDefault()
    const elegido = fichas[destino].rol
    cambiar(elegido)
    document.getElementById('gm-tab-' + elegido)?.focus()
  }
  return (
    <div
      className="sheet gm-roles"
      role="tablist"
      aria-label="Rol simulado"
      style={
        { '--activa': activa, '--columna': activa % 2, '--fila': Math.floor(activa / 2) } as CSSProperties
      }
    >
      {fichas.map((f) => (
        <button
          key={f.rol}
          role="tab"
          id={'gm-tab-' + f.rol}
          aria-selected={rol === f.rol}
          aria-controls="gm-ficha"
          tabIndex={rol === f.rol ? 0 : -1}
          onClick={() => cambiar(f.rol)}
          onKeyDown={navegar}
          disabled={ocupado}
        >
          <I className="gm-rol" name={iconos[f.rol]} size={22} />
          <span>
            {f.nombre}
            <Estado estado={consulta ? 'Consulta' : f.estado} />
          </span>
        </button>
      ))}
    </div>
  )
}

function Fichas({
  p,
  partida,
  accion,
  ocupado,
  rol,
  cambiar,
  controller,
  recargar,
  lector,
}: Pick<Props, 'p' | 'partida' | 'accion' | 'ocupado' | 'controller' | 'recargar' | 'lector'> & {
  rol: Rol
  cambiar: (r: Rol) => void
}) {
  const [vista, mostrar] = useState<Consulta>()
  const [error, fallo] = useState('')
  const [intento, actualizar] = useState(0)
  const [cargando, cargar] = useState(true)
  // Al alternar roles no se pierde lo escrito. Cambiar de cierre o partida descarta los borradores.
  const [borradores, editar] = useState<Partial<Record<Rol, Borrador>>>({})
  const {
    version,
    estado: { ronda },
  } = p
  useEffect(() => {
    let vigente = true
    cargar(true)
    fallo('')
    solicitarApi<Consulta>('/api/gemelos?' + new URLSearchParams({ partida }))
      .then((r) => {
        if (!vigente) return
        if (r.version !== version || r.ensayo !== ronda || r.partida !== partida)
          throw new Error('El cierre cambió. Recarga la página para revisar la versión vigente.')
        mostrar(r)
      })
      .catch((e) => {
        if (vigente) fallo(e instanceof Error ? e.message : 'No se pudieron consultar los gemelos.')
      })
      .finally(() => {
        if (vigente) cargar(false)
      })
    return () => {
      vigente = false
    }
  }, [partida, version, ronda, intento])

  const ficha = vista?.fichas.find((f) => f.rol === rol)
  const control = partida === 'P165' && ficha?.control
  const capacidad = p.investigacion.tareas.find((t) => t.clave === 'capacidad')
  const consultar = !!control && (sinRefuerzo(p) || !!capacidad)
  const ruta = p.investigacion.partida
  const solicitud =
    partida === ruta &&
    p.investigacion.tareas.some((t) => t.rol === rol && t.clave !== 'capacidad')
  const lectura = !control || sinRefuerzo(p)
  async function refrescar() {
    if (error) await recargar()
    actualizar((x) => x + 1)
  }
  return (
    <>
      <div className="gm-memoria">
        <p role="status">
          {cargando
            ? 'Consultando gemelos…'
            : !error &&
              vista && (
                <>
                  Memoria GRAIL · <b>{vista.memoria}</b> · v{vista.version}
                </>
              )}
        </p>
        <button
          className="linkbtn"
          aria-disabled={ocupado || cargando}
          onClick={() => !ocupado && !cargando && void refrescar()}
        >
          <I name="RotateCcw" size={15} /> {error ? 'Reintentar' : 'Actualizar memoria'}
        </button>
      </div>
      {error ? (
        <p className="alerta" role="alert">
          {error}
        </p>
      ) : (
        vista &&
        ficha && (
          <>
            <Pestanas
              fichas={vista.fichas}
              rol={rol}
              cambiar={cambiar}
              consulta={sinRefuerzo(p)}
              ocupado={ocupado}
            />
            <div
              role="tabpanel"
              id="gm-ficha"
              aria-labelledby={'gm-tab-' + rol}
              tabIndex={0}
              className={'gm-detalle' + (lectura && !consultar ? ' gm-lectura' : '')}
            >
              <Evidencia
                key={rol}
                verSolicitud={solicitud ? () => controller(rol) : undefined}
                ficha={
                  sinRefuerzo(p) && partida === 'P165'
                    ? { ...ficha, tarea: p.investigacion.recomendacion }
                    : ficha
                }
              />
              {consultar && (
                <section className="sheet gm-paso">
                  <h2>
                    {capacidad
                      ? 'Primero, confirmar la capacidad'
                      : 'Revisar ' + (ruta ?? 'la ruta crítica')}
                  </h2>
                  <p>
                    {capacidad
                      ? capacidad.pregunta
                      : 'El refuerzo de P165 no adelanta la entrega. Revisa las condiciones de la ruta vigente.'}
                  </p>
                  {capacidad && (
                    <p>
                      La consulta corresponde a {p.activo.personas} personas. La confirmación de Terreno
                      en el Controller simula {p.investigacion.propuesta}. Una respuesta negativa
                      conserva la dotación actual.
                    </p>
                  )}
                  <button
                    type="button"
                    className="vbtn primary"
                    onClick={() => controller(capacidad?.rol)}
                  >
                    {capacidad ? 'Responder en Controller' : 'Revisar en Controller'}
                    <I name="ArrowRight" size={17} />
                  </button>
                </section>
              )}
              {control && !consultar && !lector && (
                <Responder
                  key={'respuesta-' + rol}
                  ficha={ficha}
                  control={control}
                  accion={accion}
                  ocupado={ocupado || cargando}
                  borrador={borradores[rol]}
                  otros={vista.fichas.filter(f => {
                    const otro = borradores[f.rol]
                    return f.rol !== rol && (otro?.respuesta || otro?.referencia.trim())
                  }).map(f => f.nombre)}
                  editar={(b) => editar((prev) => ({ ...prev, [rol]: b }))}
                />
              )}
            </div>
          </>
        )
      )}
    </>
  )
}

export function Gemelos({
  p,
  partida,
  seleccionar,
  accion,
  ocupado,
  rol,
  cambiar,
  controller,
  recargar,
  lector,
}: Props) {
  const confirmados = Object.keys(p.estado.checks).length
  const titulo = useRef<HTMLHeadingElement>(null)
  const version = useRef(p.version)
  useEffect(() => {
    if (version.current !== p.version && document.activeElement === document.body)
      titulo.current?.focus()
    version.current = p.version
  }, [p.version])
  return (
    <div className="gm-page">
      <div className="cabecera">
        <div>
          <h1 ref={titulo} tabIndex={-1}>
            Gemelos de obra
          </h1>
          <p>Consulta la evidencia de cada rol simulado y verifica los respaldos del refuerzo.</p>
        </div>
        <button className="vbtn" onClick={() => controller()}>
          Ver investigación <I name="ArrowRight" size={17} />
        </button>
      </div>
      <div className="gm-seleccion">
        <label>
          Partida
          <select value={partida} onChange={(e) => seleccionar(e.target.value)} disabled={ocupado}>
            {p.partidas.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id} · {r.actividad} · {r.zona}
              </option>
            ))}
          </select>
        </label>
        {partida === 'P165' && sinRefuerzo(p) ? (
          <p>
            <I name="GitFork" size={17} /> Solo consulta · {p.investigacion.fase}
          </p>
        ) : partida === 'P165' ? (
          <p className="gm-conteo" role="status">
            <I name={confirmados === 4 ? 'CircleCheck' : 'ClipboardCheck'} size={18} />
            <b>{confirmados} de 4</b> respaldos confirmados
          </p>
        ) : (
          <button className="linkbtn" disabled={ocupado} onClick={() => seleccionar('P165')}>
            Ver respaldos de P165 <I name="ArrowRight" size={16} />
          </button>
        )}
      </div>
      <Fichas lector={lector}
        key={partida + '-' + p.estado.ronda + '-' + p.version}
        partida={partida}
        p={p}
        accion={accion}
        ocupado={ocupado}
        rol={rol}
        recargar={recargar}
        controller={controller}
        cambiar={cambiar}
      />
    </div>
  )
}
