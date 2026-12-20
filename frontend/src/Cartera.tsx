import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ConfiguracionIA } from './ConfiguracionIA'
import { I } from './ui'
import { fetchPanel } from './sesion'
import { Plano } from './Modelo'
import logo from './assets/simbolo.svg'
import { Revelado } from './Revelado'
import lateral from './assets/lateral.webp'
import { ImportarCChC } from './ImportarCChC'
import { fecha, pesos, retraso } from './formato'
import {
  ErrorGestion,
  gestionar,
  type CarteraActiva,
  type Cuenta,
  type Obra,
  type Ejecutar,
} from './carteraDatos'
import { EditorObra } from './CarteraObra'
import './cartera.css'
import { EstadoServidor } from './EstadoServidor'
import { Evolucion } from './Evolucion'
import { AgentesObra } from './AgentesObra'

export type Sesion =
  | CarteraActiva
  | {
      inicial: boolean
      yo?: undefined
      obras?: undefined
      usuarios?: undefined
      demo?: undefined
    }

type Props = {
  sesion: Sesion
  recargar: () => Promise<void>
  abrirDemo: () => void
  salir: () => void
}

function Marca() {
  return (
    <div className="ct-marca">
      <img src={logo} width={48} height={48} alt="" />
      <strong>OdinIA</strong>
      <span>Control de obra</span>
    </div>
  )
}

function Clave({
  titulo,
  actual = false,
  opcional = false,
  acceso = false,
}: {
  titulo: string
  actual?: boolean
  opcional?: boolean
  acceso?: boolean
}) {
  const [visible, ver] = useState(false)
  const nombre = actual ? 'actual' : 'clave'
  return (
    <div className="ct-campo">
      <label htmlFor={'ct-' + nombre}>{titulo}</label>
      <div className="ct-secreto">
        <input
          id={'ct-' + nombre}
          name={nombre}
          required={!opcional}
          type={visible ? 'text' : 'password'}
          autoComplete={actual || acceso ? 'current-password' : 'new-password'}
          minLength={actual || acceso ? undefined : 12}
          maxLength={128}
          spellCheck={false}
          autoCapitalize="none"
        />
        <button
          type="button"
          onClick={() => ver(!visible)}
          aria-pressed={visible}
          aria-label={'Mostrar ' + titulo.toLowerCase()}
        >
          {visible ? 'Ocultar' : 'Mostrar'}
        </button>
      </div>
      {!actual && !acceso && (
        <small>
          {opcional ? 'Déjala en blanco para conservar la actual. ' : ''}Usa entre 12 y 128
          caracteres.
        </small>
      )}
    </div>
  )
}

function Identidad({ registro, cuenta }: { registro: boolean; cuenta?: Cuenta }) {
  return (
    <>
      {registro && (
        <label className="ct-campo">
          Nombre
          <input
            name="nombre"
            autoComplete={cuenta ? 'off' : 'name'}
            required
            minLength={2}
            maxLength={100}
            defaultValue={cuenta?.nombre}
          />
        </label>
      )}
      <label className="ct-campo">
        Usuario
        <input
          name="usuario"
          required
          minLength={3}
          maxLength={64}
          defaultValue={cuenta?.usuario}
          spellCheck={false}
          autoCapitalize="none"
          autoComplete="username"
        />
      </label>
      <Clave
        titulo={cuenta ? 'Restablecer contraseña' : 'Contraseña'}
        opcional={!!cuenta}
        acceso={!registro}
      />
    </>
  )
}

function Aviso({ error }: { error: string }) {
  const aviso = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    if (error) aviso.current?.scrollIntoView({ block: 'nearest' })
  }, [error])
  return error ? (
    <p className="ct-error" ref={aviso} role="alert">
      <I name="CircleAlert" />
      {error}
    </p>
  ) : null
}

function Acceso({
  inicial,
  ocupado,
  error,
  enviar,
}: {
  inicial: boolean
  ocupado: boolean
  error: string
  enviar: (datos: FormData) => void
}) {
  return (
    <main className="ct ct-acceso">
      <section className="ct-ingreso">
        <Marca />
        <form
          onSubmit={(e) => {
            e.preventDefault()
            enviar(new FormData(e.currentTarget))
          }}
          method="post"
        >
          <h1>{inicial ? 'Crear administrador' : 'Iniciar sesión'}</h1>
          <p>
            {inicial
              ? 'La primera cuenta administra las obras y los permisos de este equipo.'
              : 'Ingresa con tu usuario para acceder a tus obras.'}
          </p>
          <fieldset disabled={ocupado} className="ct-pila">
            <Identidad registro={inicial} />
            <Aviso error={error} />
            <button className="vbtn primary">
              {ocupado ? 'Ingresando…' : inicial ? 'Crear cuenta y entrar' : 'Entrar'}
              <I name="ArrowRight" />
            </button>
          </fieldset>
        </form>
        <div className="ct-local">
          <I name="LockKeyhole" size={16} />
          Acceso local
        </div>
      </section>
      <Revelado />
    </main>
  )
}

function Demo({
  habilitada,
  abrir,
  ocupado,
}: {
  habilitada: boolean
  abrir: () => void
  ocupado: boolean
}) {
  const [nombre, cambiar] = useState('')
  useEffect(() => {
    if (!habilitada) return
    const controller = new AbortController()
    fetchPanel('/api/ficha', { signal: controller.signal, cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((f) => {
        if (!controller.signal.aborted && f?.revision > 0) cambiar(f.nombre)
      })
      .catch(() => {
        /* La ficha es opcional para acceder al ensayo. */
      })
    return () => controller.abort()
  }, [habilitada])
  return (
    <section className="ct-demo ct-pliego">
      <div>
        <div className="ct-linea">
          <I name="FlaskConical" />
          DEMO-01 <span>Datos simulados</span>
        </div>
        <h2>{nombre || 'Centro de servicios'}</h2>
        <p>
          Compara 6, 8 y 12 personas en P165. Este comparador es exclusivo de la demo de 200
          partidas y conserva tus obras por separado.
        </p>
        <button className="vbtn" disabled={ocupado} onClick={abrir}>
          {habilitada ? 'Abrir demo' : ocupado ? 'Preparando demo…' : 'Cargar datos demo'}{' '}
          <I name="ArrowRight" />
        </button>
      </div>
      <div className="ct-estructura">
        <img
          src={lateral}
          width="1400"
          height="1000"
          alt="Estructura metálica de la obra simulada"
        />
      </div>
    </section>
  )
}

type Vista =
  | { pagina: 'obras' | 'cchc' | 'usuarios' | 'perfil' | 'configuracion' }
  | { pagina: 'usuario'; cuenta?: Cuenta }
  | { pagina: 'obra'; obra?: Obra }
  | { pagina: 'agentes'; obra: Obra; partida?: string }
  | { pagina: 'evolucion'; id?: number }

function MisObras({
  datos,
  ir,
  abrir,
  archivar,
  ocupado,
}: {
  datos: CarteraActiva
  ir: (v: Vista) => void
  abrir: () => void
  archivar: (o: Obra) => void
  ocupado: boolean
}) {
  const admin = datos.yo.rol === 'administrador'
  const activas = datos.obras.filter((o) => !o.archivada)
  const historicas = datos.obras.filter((o) => o.archivada)
  const lista = (obras: Obra[]) => (
    <div className="ct-lista ev-obras">
      {obras.map((o) => (
        <article key={o.id} className="ct-fila">
          <div className="ct-dato">
            <small>
              {o.semanal ? 'Ensayo semanal' : 'Obra'} {o.id} · Revisión {o.revision}
              {o.sintetico && ' · Datos sintéticos'}
            </small>
            <h3>{o.nombre}</h3>
            <p>
              {o.ubicacion ? o.ubicacion + ' · ' : ''}
              {o.partidas.length === 1 ? '1 partida' : o.partidas.length + ' partidas'}
            </p>
          </div>
          <div className="ct-dato">
            <small>Presupuesto</small>
            <b>{pesos(o.presupuesto)}</b>
          </div>
          <div className="ct-dato">
            <small>Término programado</small>
            <b>{o.entrega ? fecha(o.entrega, true) : 'Sin programa'}</b>
            {o.entrega && (
              <span className={o.atraso ? 'ct-atraso' : 'ct-plazo'}>{retraso(o.atraso)}</span>
            )}
          </div>
          <div className="ct-acciones">
            {!o.archivada && (
              <button
                className="vbtn ev-abrir"
                onClick={() => ir({ pagina: 'evolucion', id: o.id })}
              >
                <I name="ChartNoAxesCombined" size={17} /> Ver evolución
              </button>
            )}
            {admin && (!o.semanal || o.archivada) && (
              <button className="linkbtn" onClick={() => archivar(o)}>
                {o.archivada ? 'Restaurar' : 'Archivar'}
              </button>
            )}
            {!o.partidas.length && !o.archivada && (
              <small>Agrega partidas y fechas para obtener preguntas de obra. <a className="linkbtn" href="/operacion">Consultar cartera</a></small>
            )}
            {o.partidas.length > 0 && (
              <button className="vbtn dark" onClick={() => ir({ pagina: 'agentes', obra: o })}>
                Controller
              </button>
            )}
            {admin && o.semanal && !o.archivada && (
              <a className="vbtn" href={'/operacion?ensayo=' + o.id}>
                Ver semanas
              </a>
            )}
            <button className="vbtn" onClick={() => ir({ pagina: 'obra', obra: o })}>
              Abrir obra <I name="ArrowRight" size={16} />
            </button>
          </div>
        </article>
      ))}
    </div>
  )
  return (
    <>
      <div className="ct-titulo">
        <h1>Mis obras</h1>
        <div className="ct-acciones">
          <a className="vbtn" href="/operacion">
            <I name="CalendarDays" size={17} />
            {admin ? 'Seguimiento y cortes semanales' : 'Seguimiento de obras'}
          </a>
          {admin && (
            <button className="vbtn" onClick={() => ir({ pagina: 'cchc' })}>
              <I name="Upload" size={16} />
              Importar CChC
            </button>
          )}
          {admin && (
            <button className="vbtn primary" onClick={() => ir({ pagina: 'obra' })}>
              <I name="Plus" />
              Nueva obra
            </button>
          )}
        </div>
      </div>
      {(admin || datos.demo) && <Demo habilitada={datos.demo} abrir={abrir} ocupado={ocupado} />}
      <section className="ct-grupo">
        <h2>
          Obras activas <span>{activas.length}</span>
        </h2>
        {activas.length ? (
          lista(activas)
        ) : (
          <div className="ct-vacia">
            <Plano />
            <div>
              <h3>{admin ? 'Crea tu primera obra' : 'Sin obras activas'}</h3>
              <p>
                {admin
                  ? 'Registra el contrato y agrega partidas para calcular el presupuesto y la fecha de entrega.'
                  : 'El administrador puede asignarte obras desde Usuarios.'}
              </p>
            </div>
            {admin && (
              <button className="vbtn" onClick={() => ir({ pagina: 'obra' })}>
                Crear obra desde cero <I name="ArrowRight" size={16} />
              </button>
            )}
          </div>
        )}
      </section>
      {!!historicas.length && (
        <section className="ct-grupo">
          <h2>
            Archivadas <span>{historicas.length}</span>
          </h2>
          {lista(historicas)}
        </section>
      )}
    </>
  )
}

function Usuarios({ datos, ir }: { datos: CarteraActiva; ir: (v: Vista) => void }) {
  return (
    <>
      <div className="ct-titulo">
        <h1>Usuarios</h1>
        <button className="vbtn primary" onClick={() => ir({ pagina: 'usuario' })}>
          <I name="Plus" />
          Nuevo usuario
        </button>
      </div>
      <div className="ct-lista">
        {datos.usuarios.map((u) => (
          <article key={u.id} className="ct-fila">
            <div className="ct-dato">
              <h3>{u.nombre}</h3>
              <p>{u.usuario}</p>
            </div>
            <div className="ct-dato">
              <b className="ct-rol">{u.rol}</b>
              <p>
                {u.rol === 'administrador'
                  ? 'Todas las obras'
                  : u.obras.length === 1
                    ? '1 obra asignada'
                    : u.obras.length + ' obras asignadas'}
              </p>
            </div>
            <b className={u.activa ? 'ct-plazo' : 'ct-atraso'}>
              {u.activa ? 'Activa' : 'Desactivada'}
            </b>
            <button className="vbtn" onClick={() => ir({ pagina: 'usuario', cuenta: u })}>
              <I name="SquarePen" />
              Editar accesos
            </button>
          </article>
        ))}
      </div>
    </>
  )
}

function EditorUsuario({
  desactualizado,
  cuenta,
  datos,
  enviar,
  volver,
}: {
  desactualizado: boolean
  cuenta?: Cuenta
  datos: CarteraActiva
  enviar: (datos: object) => void
  volver: () => void
}) {
  const [rol, elegir] = useState(cuenta?.rol ?? 'lector')
  const propio = cuenta?.id === datos.yo.id
  const lista = datos.obras
  const enviarUsuario = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (desactualizado) return
    const campos = new FormData(e.currentTarget)
    enviar({
      ...Object.fromEntries(campos),
      id: cuenta?.id,
      revision: cuenta?.revision,
      rol,
      activa: propio || campos.has('activa'),
      obras: rol === 'administrador' ? [] : campos.getAll('obras').map(Number),
    })
  }
  return (
    <form method="post" className="ct-tarjeta ct-pila ct-cuenta" onSubmit={enviarUsuario}>
      <h1>{cuenta ? 'Editar usuario' : 'Nuevo usuario'}</h1>
      <Identidad registro cuenta={cuenta} />
      <label className="ct-campo">
        Rol
        <select
          name="rol"
          value={rol}
          disabled={propio}
          onChange={(e) => elegir(e.target.value as Cuenta['rol'])}
        >
          <option value="lector">Lector</option>
          <option value="editor">Editor</option>
          <option value="administrador">Administrador</option>
        </select>
        <small>
          {rol === 'administrador'
            ? 'Administra todas las obras y los usuarios.'
            : rol === 'lector'
              ? 'Solo puede consultar las obras que le asignes.'
              : 'Puede consultar y modificar las obras que le asignes.'}
        </small>
      </label>
      <fieldset className="ct-permisos" hidden={rol === 'administrador'}>
        <legend>Obras asignadas</legend>
        {datos.demo && (
          <label>
            <input
              type="checkbox"
              name="obras"
              value={0}
              defaultChecked={cuenta?.obras.includes(0)}
            />
            DEMO-01 · Datos simulados
          </label>
        )}
        {lista.map((o) => (
          <label key={o.id}>
            <input
              type="checkbox"
              name="obras"
              value={o.id}
              defaultChecked={cuenta?.obras.includes(o.id)}
            />
            {o.nombre} · {o.id}
            {o.archivada && ' · Archivada'}
          </label>
        ))}
        {!lista.length && !datos.demo && <p>Aún no hay obras para asignar.</p>}
      </fieldset>
      <label className="ct-check">
        <input
          name="activa"
          type="checkbox"
          disabled={propio}
          defaultChecked={cuenta?.activa ?? true}
        />
        Cuenta activa
      </label>
      {cuenta && (
        <p>
          {propio
            ? 'Al guardar tendrás que iniciar sesión de nuevo.'
            : 'Al guardar se cerrarán todas las sesiones de esta cuenta.'}
        </p>
      )}
      <div className="ct-acciones">
        <button type="button" className="vbtn" onClick={volver}>
          Cancelar
        </button>
        <button className="vbtn primary" disabled={desactualizado}>
          Guardar usuario
        </button>
      </div>
    </form>
  )
}

function Perfil({ yo, cambiar }: { yo: Cuenta; cambiar: (datos: object) => void }) {
  return (
    <form
      method="post"
      className="ct-tarjeta ct-pila ct-cuenta"
      onSubmit={(e) => {
        e.preventDefault()
        const fd = new FormData(e.currentTarget)
        cambiar({ actual: fd.get('actual'), clave: fd.get('clave') })
      }}
    >
      <div>
        <h1>Mi cuenta</h1>
        <p>
          {yo.nombre} · {yo.usuario} · {yo.rol}
        </p>
      </div>
      <input name="usuario" autoComplete="username" readOnly hidden value={yo.usuario} />
      <Clave titulo="Contraseña actual" actual />
      <Clave titulo="Contraseña nueva" />
      <p>Se cerrarán todas tus sesiones. Vuelve a entrar con la contraseña nueva.</p>
      <button className="vbtn primary">Cambiar contraseña y cerrar sesiones</button>
    </form>
  )
}

export function Cartera(props: Props) {
  const { sesion, recargar } = props
  const [ocupado, bloquear] = useState(false)
  const [error, avisar] = useState('')
  const enviando = useRef(false)
  const ejecutar: Ejecutar = async (accion) => {
    if (enviando.current) return
    enviando.current = true
    bloquear(true)
    avisar('')
    try {
      await accion()
    } catch (e) {
      avisar(
        e instanceof TypeError
          ? 'Sin conexión con el servidor. Verifica el estado antes de reintentar.'
          : e instanceof Error
            ? e.message
            : 'No se pudo completar la operación.'
      )
      if (e instanceof ErrorGestion && ((sesion.yo && e.codigo === 401) || e.codigo === 409)) {
        try {
          await recargar()
        } catch {
          avisar('No se pudo actualizar la sesión. Recarga la página.')
        }
      }
    } finally {
      enviando.current = false
      bloquear(false)
    }
  }
  if (!sesion.yo)
    return (
      <Acceso
        key={String(sesion.inicial)}
        inicial={sesion.inicial}
        ocupado={ocupado}
        error={error}
        enviar={(campos) =>
          ejecutar(async () => {
            await gestionar(sesion.inicial ? 'registro' : 'entrar', Object.fromEntries(campos))
            await recargar()
          })
        }
      />
    )
  return (
    <Espacio
      key={sesion.yo.id}
      {...props}
      datos={sesion}
      ejecutar={ejecutar}
      ocupado={ocupado}
      error={error}
      limpiar={() => avisar('')}
    />
  )
}

function Espacio({
  datos,
  recargar,
  abrirDemo,
  salir,
  ejecutar,
  ocupado,
  error,
  limpiar,
}: Omit<Props, 'sesion'> & {
  datos: CarteraActiva
  ejecutar: Ejecutar
  ocupado: boolean
  error: string
  limpiar: () => void
}) {
  const primera = datos.obras.find((o) => !o.archivada)?.id
  const [vista, cambiar] = useState<Vista>(() => {
    const query = new URLSearchParams(location.search)
    if (query.get('vista') === 'configuracion' && datos.yo.rol === 'administrador') return { pagina: 'configuracion' }
    if (query.get('vista') !== 'evolucion') return { pagina: 'obras' }
    return { pagina: 'evolucion', id: Number(query.get('obra')) || primera }
  })
  // Una actualización de la cartera no debe cambiar el análisis que está leyendo el usuario.
  useEffect(() => {
    if (vista.pagina !== 'evolucion') return
    if (!vista.id && primera) {
      cambiar({ pagina: 'evolucion', id: primera })
      return
    }
    const query = '?vista=evolucion' + (vista.id ? '&obra=' + vista.id : '')
    if (location.search !== query) history.replaceState(null, '', location.pathname + query)
  }, [vista, primera])
  const [sucio, editar] = useState(false)
  const [exito, confirmar] = useState('')
  const [accesoRevocado, revocar] = useState(false)
  const principal = useRef<HTMLElement>(null)
  const admin = datos.yo.rol === 'administrador'
  const { pagina } = vista
  const seccion =
    pagina === 'usuario'
      ? 'usuarios'
      : pagina === 'obra' || pagina === 'agentes' || pagina === 'cchc'
        ? 'obras'
        : pagina
  const navegacion = [
    { id: 'obras', texto: 'Mis obras' },
    { id: 'evolucion', texto: 'Evolución' },
    { id: 'usuarios', texto: 'Usuarios' },
    { id: 'configuracion', texto: 'Configuración' },
    { id: 'perfil', texto: 'Mi cuenta' },
  ] as const
  useEffect(() => {
    if (!sucio) return
    function proteger(e: BeforeUnloadEvent) {
      e.preventDefault()
      e.returnValue = true
    }
    window.addEventListener('beforeunload', proteger)
    return () => window.removeEventListener('beforeunload', proteger)
  }, [sucio])

  const obraAbierta = vista.pagina === 'obra' || vista.pagina === 'agentes' ? vista.obra : undefined
  const seleccionada = datos.obras.find((o) => o.id === obraAbierta?.id)
  const sinAcceso = !!obraAbierta && !seleccionada
  useEffect(() => {
    if (!sinAcceso) return
    editar(false)
    confirmar('')
    cambiar({ pagina: 'obras' })
    revocar(true)
    window.scrollTo(0, 0)
    principal.current?.focus({ preventScroll: true })
  }, [sinAcceso])

  function descartar() {
    return !sucio || window.confirm('¿Descartar los cambios sin guardar?')
  }
  function mostrar(v: Vista, aviso = '') {
    limpiar()
    revocar(false)
    confirmar(aviso)
    editar(false)
    cambiar(v)
    if (v.pagina === 'configuracion') history.replaceState(null, '', location.pathname + '?vista=configuracion')
    else if (pagina === 'configuracion' || (pagina === 'evolucion' && v.pagina !== 'evolucion'))
      history.replaceState(null, '', location.pathname)
    window.scrollTo(0, 0)
    principal.current?.focus({ preventScroll: true })
  }
  function ir(v: Vista) {
    if (pagina === 'perfil' && v.pagina === 'perfil') return
    if (v.pagina === 'evolucion' && !v.id) {
      if (
        vista.pagina === 'evolucion' &&
        datos.obras.some((o) => o.id === vista.id && !o.archivada)
      )
        return
      v = { ...v, id: primera }
    }
    if (!descartar()) return
    mostrar(v)
    if (v.pagina === 'obras' || v.pagina === 'usuarios') ejecutar(recargar)
  }
  // Conservar el borrador ante un conflicto sin reintentar con una revisión distinta.
  const desactualizado =
    (vista.pagina === 'obra' &&
      vista.obra &&
      datos.obras.find((o) => o.id === vista.obra?.id)?.revision !== vista.obra.revision) ||
    (vista.pagina === 'usuario' &&
      vista.cuenta &&
      datos.usuarios.find((u) => u.id === vista.cuenta?.id)?.revision !== vista.cuenta.revision)
  function abrir() {
    if (datos.demo) return abrirDemo()
    ejecutar(async () => {
      await gestionar('demo', {})
      await recargar()
      abrirDemo()
    })
  }
  function archivar(o: Obra) {
    const accion = o.archivada ? 'restaurar' : 'archivar'
    if (!window.confirm('¿Quieres ' + accion + ' la obra «' + o.nombre + '»?')) return
    ejecutar(async () => {
      await gestionar('obra', { id: o.id, revision: o.revision, accion })
      await recargar()
      confirmar(o.archivada ? 'Obra restaurada.' : 'Obra archivada.')
    })
  }
  return (
    <div className="ct" aria-busy={ocupado}>
      <header className="ct-barra">
        <div className="ct-ancho">
          <Marca />
          <nav aria-label="Cartera">
            {navegacion.map(
              ({ id, texto }) =>
                (admin || (id !== 'usuarios' && id !== 'configuracion')) && (
                  <button
                    key={id}
                    disabled={ocupado}
                    aria-current={seccion === id ? 'page' : undefined}
                    onClick={() => ir({ pagina: id })}
                  >
                    {texto}
                  </button>
                )
            )}
          </nav>
          <div className="ct-perfil">
            <div>
              <b>{datos.yo.nombre}</b>
              <span className="ct-rol">{datos.yo.rol}</span>
            </div>
            <button
              className="vbtn"
              disabled={ocupado}
              onClick={() => {
                if (descartar()) {
                  editar(false)
                  salir()
                }
              }}
            >
              Salir
            </button>
          </div>
        </div>
      </header>
      <main id="principal" ref={principal} className="ct-ancho ct-contenido" tabIndex={-1}>
        <Aviso
          error={
            accesoRevocado || sinAcceso
              ? 'Se cerró la ficha porque esta obra ya no está asignada a tu cuenta.'
              : desactualizado
                ? 'Otra sesión guardó una revisión nueva. Copia tus cambios y vuelve a abrir la ficha para continuar.'
                : error
          }
        />
        {exito && !error && (
          <p role="status" className="ct-exito">
            <I name="CircleCheck" />
            {exito}
          </p>
        )}
        <fieldset
          className="ct-vista"
          disabled={ocupado}
          onChange={() => {
            if (pagina !== 'agentes' && pagina !== 'evolucion') editar(true)
            confirmar('')
            limpiar()
          }}
        >
          {vista.pagina === 'evolucion' && (
            <Evolucion
              datos={datos}
              id={vista.id}
              abrir={(id) => ir({ pagina: 'evolucion', id })}
              ficha={(obra) => ir({ pagina: 'obra', obra })}
              investigar={(obra, partida) => ir({ pagina: 'agentes', obra, partida })}
              actualizado={recargar}
            />
          )}
          {vista.pagina === 'agentes' && seleccionada && (
            <AgentesObra
              key={[vista.obra.id, vista.obra.revision].join(':')}
              obra={vista.obra}
              inicial={vista.partida}
              desactualizada={vista.obra.revision !== seleccionada.revision}
              revisar={recargar}
              recargarObra={() =>
                ir({ pagina: 'agentes', obra: seleccionada, partida: vista.partida })
              }
              lector={datos.yo.rol === 'lector' || vista.obra.archivada}
              volver={() =>
                ir(
                  vista.partida ? { pagina: 'evolucion', id: seleccionada.id } : { pagina: 'obras' }
                )
              }
              ficha={() => ir({ pagina: 'obra', obra: seleccionada })}
              editar={editar}
              sucio={sucio}
            />
          )}
          {vista.pagina === 'cchc' && admin && (
            <ImportarCChC
              volver={() => mostrar({ pagina: 'obras' })}
              guardar={(archivos) =>
                ejecutar(async () => {
                  const { id } = await gestionar<{ id: number }>('cchc', {
                    ...archivos,
                    accion: 'confirmar',
                  })
                  mostrar(
                    { pagina: 'obras' },
                    'Obra ' + id + ' creada desde CChC. Revisa la línea base en Abrir obra.'
                  )
                  await recargar()
                })
              }
            />
          )}
          {vista.pagina === 'obras' && (
            <MisObras datos={datos} ir={ir} abrir={abrir} archivar={archivar} ocupado={ocupado} />
          )}
          {vista.pagina === 'usuarios' && admin && <Usuarios datos={datos} ir={ir} />}
          {vista.pagina === 'usuario' && admin && (
            <EditorUsuario
              desactualizado={!!desactualizado}
              cuenta={vista.cuenta}
              datos={datos}
              volver={() => ir({ pagina: 'usuarios' })}
              enviar={(usuario) =>
                ejecutar(async () => {
                  await gestionar('usuario', usuario)
                  mostrar({ pagina: 'usuarios' }, 'Usuario guardado.')
                  await recargar()
                })
              }
            />
          )}
          {vista.pagina === 'configuracion' && admin && <ConfiguracionIA guardado={() => { editar(false); void recargar(); window.dispatchEvent(new Event('focus')) }} />}
          {vista.pagina === 'perfil' && (
            <Perfil
              yo={datos.yo}
              cambiar={(cambios) =>
                ejecutar(async () => {
                  await gestionar('clave', cambios)
                  await recargar()
                })
              }
            />
          )}
          {vista.pagina === 'obra' && !sinAcceso && (
            <EditorObra
              key={vista.obra?.id}
              desactualizado={!!desactualizado}
              original={vista.obra}
              solo={datos.yo.rol === 'lector' || !!vista.obra?.archivada || !!vista.obra?.semanal}
              sucio={sucio}
              modificar={() => {
                editar(true)
                confirmar('')
                limpiar()
              }}
              volver={() => ir({ pagina: 'obras' })}
              ejecutar={ejecutar}
              guardar={async (obra, corte, sintetico) => {
                await gestionar('obra', {
                  id: vista.obra?.id,
                  revision: vista.obra?.revision,
                  accion: 'guardar',
                  sintetico,
                  corte,
                  obra,
                })
                mostrar(
                  { pagina: 'obras' },
                  corte
                    ? 'Obra guardada con corte al ' + fecha(corte, true) + '.'
                    : 'Obra guardada.'
                )
                await recargar()
              }}
            />
          )}
        </fieldset>
        {pagina !== 'evolucion' && <EstadoServidor />}
      </main>
    </div>
  )
}
