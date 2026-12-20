import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ConfiguracionIA } from './ConfiguracionIA'
import { I } from './ui'
import { fetchPanel } from './sesion'
import logo from './assets/simbolo.svg'
import { Revelado } from './Revelado'
import { BotonTema, PreferenciaTema } from './Tema'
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
import { ResumenObra } from './ResumenObra'
import './cartera.css'
import { EstadoServidor } from './EstadoServidor'
import { Evolucion } from './Evolucion'
import { AgentesObra, type PanelObra } from './AgentesObra'
import { MenuObra, SeccionesObra, seccionesObra, type DetalleObra } from './SeccionesObra'
import { OfertasObra } from './OfertasObra'
import { nombreAgente, nombreVista, type Seccion } from './secciones'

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
    </div>
  )
}

function Clave({
  titulo,
  actual = false,
  opcional = false,
  acceso = false,
  entrada = false,
  fallo,
}: {
  titulo: string
  actual?: boolean
  opcional?: boolean
  acceso?: boolean
  entrada?: boolean
  fallo?: string
}) {
  const [visible, ver] = useState(false)
  const nombre = actual ? 'actual' : 'clave'
  const mostrarRequisitos = !actual && !acceso
  return (
    <div className="ct-campo">
      <label htmlFor={'ct-' + nombre}>{titulo}</label>
      <div className="ct-secreto">
        <input
          id={'ct-' + nombre}
          aria-invalid={fallo ? true : undefined}
          aria-describedby={fallo || mostrarRequisitos ? 'ct-requisitos-clave' : undefined}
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
          aria-controls={'ct-' + nombre}
          aria-label={
            (visible ? 'Ocultar ' : 'Mostrar ') + (opcional ? 'contraseña nueva' : titulo.toLowerCase())
          }
        >
          {entrada ? <I name={visible ? 'EyeOff' : 'Eye'} size={20} /> : visible ? 'Ocultar' : 'Mostrar'}
        </button>
      </div>
      {(fallo || mostrarRequisitos) && (
        <small id="ct-requisitos-clave" className={fallo ? 'ct-invalido' : undefined}>
          {entrada ? fallo || 'Entre 12 y 128 caracteres' : (
            <>{opcional ? 'Déjala en blanco para conservar la actual. ' : ''}Usa entre 12 y 128 caracteres.</>
          )}
        </small>
      )}
    </div>
  )
}

type FalloEntrada = { campo: 'nombre' | 'usuario' | 'clave'; mensaje: string }

function validarEntrada(datos: FormData, inicial: boolean): FalloEntrada | undefined {
  const nombre = String(datos.get('nombre') ?? '').trim()
  const usuario = String(datos.get('usuario') ?? '').trim()
  const clave = String(datos.get('clave') ?? '')
  if (inicial && Array.from(nombre).length < 2)
    return { campo: 'nombre', mensaje: 'Escribe un nombre de al menos 2 caracteres.' }
  if (Array.from(usuario).length < 3)
    return { campo: 'usuario', mensaje: 'Escribe un usuario de al menos 3 caracteres.' }
  if (inicial && /[^\p{L}\p{N}._@-]/u.test(usuario))
    return { campo: 'usuario', mensaje: 'Usa letras, números, punto, guion, guion bajo o @, sin espacios.' }
  if (!clave || (inicial && (!clave.trim() || Array.from(clave).length < 12)))
    return { campo: 'clave', mensaje: inicial ? 'Usa entre 12 y 128 caracteres, no solo espacios.' : 'Escribe tu contraseña.' }
}

function Identidad({ registro, cuenta, entrada = false, fallo }: {
  registro: boolean
  cuenta?: Cuenta
  entrada?: boolean
  fallo?: FalloEntrada
}) {
  const ayuda = registro && entrada && fallo?.campo !== 'usuario'
  return (
    <>
      {registro && (
        <div className="ct-campo">
          <label htmlFor="ct-nombre">Nombre</label>
          <input
            id="ct-nombre"
            name="nombre"
            autoComplete={cuenta ? 'off' : 'name'}
            required
            minLength={2}
            maxLength={100}
            defaultValue={cuenta?.nombre}
            aria-invalid={fallo?.campo === 'nombre' || undefined}
            aria-describedby={fallo?.campo === 'nombre' ? 'ct-error-nombre' : undefined}
          />
          {fallo?.campo === 'nombre' && <small id="ct-error-nombre" className="ct-invalido">{fallo.mensaje}</small>}
        </div>
      )}
      <div className="ct-campo">
        <label htmlFor="ct-usuario">Usuario</label>
        <input
          id="ct-usuario"
          name="usuario"
          required
          minLength={3}
          maxLength={64}
          defaultValue={cuenta?.usuario}
          spellCheck={false}
          autoCapitalize="none"
          autoComplete="username"
          aria-invalid={fallo?.campo === 'usuario' || undefined}
          aria-describedby={ayuda || fallo?.campo === 'usuario' ? 'ct-ayuda-usuario' : undefined}
        />
        {ayuda && <small id="ct-ayuda-usuario">De 3 a 64 caracteres, sin espacios</small>}
        {fallo?.campo === 'usuario' && <small id="ct-ayuda-usuario" className="ct-invalido">{fallo.mensaje}</small>}
      </div>
      <Clave
        titulo={cuenta ? 'Restablecer contraseña' : 'Contraseña'}
        opcional={!!cuenta}
        acceso={!registro}
        entrada={entrada}
        fallo={fallo?.campo === 'clave' ? fallo.mensaje : undefined}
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
  const formulario = useRef<HTMLFormElement>(null)
  const aviso = useRef<HTMLParagraphElement>(null)
  const [fallo, indicar] = useState<FalloEntrada>()
  const [editando, editar] = useState(false)
  const progreso = inicial ? 'Creando cuenta…' : 'Ingresando…'

  useEffect(() => {
    if (fallo) formulario.current?.querySelector<HTMLInputElement>('[aria-invalid="true"]')?.focus()
  }, [fallo])

  useEffect(() => {
    if (error && !ocupado && !editando) aviso.current?.focus()
  }, [error, ocupado, editando])

  function continuar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (ocupado) return
    const datos = new FormData(e.currentTarget)
    const problema = validarEntrada(datos, inicial)
    indicar(problema)
    if (problema) return
    editar(false)
    enviar(datos)
  }

  return (
    <main className="ct ct-acceso">
      <BotonTema />
      <section className="ct-ingreso" aria-labelledby="ct-titulo-acceso">
        <div className="ct-marca">
          <Revelado />
          <strong>OdinIA</strong>
        </div>
        <form
          ref={formulario}
          method="post"
          noValidate
          onSubmit={continuar}
          onInput={(e) => {
            editar(true)
            if ((e.target as HTMLInputElement).name === fallo?.campo) indicar(undefined)
          }}
        >
          <h1 id="ct-titulo-acceso">{inicial ? 'Crear administrador' : 'Iniciar sesión'}</h1>
          {inicial && <p>Gestiona las obras y los permisos de tu equipo.</p>}
          <fieldset disabled={ocupado} className="ct-pila">
            <Identidad registro={inicial} entrada fallo={fallo} />
            {error && !editando && (
              <p className="ct-error" role="alert" tabIndex={-1} ref={aviso}>
                <I name="CircleAlert" />{error}
              </p>
            )}
            <button className="vbtn primary" type="submit" aria-busy={ocupado}>
              {ocupado && <I name="LoaderCircle" className="ct-espera" />}
              {ocupado ? progreso : inicial ? 'Crear cuenta y entrar' : 'Entrar'}
            </button>
          </fieldset>
          <span className="sr-only" role="status">{ocupado ? progreso : ''}</span>
        </form>
      </section>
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
    <section className="ct-demo">
      <div>
        <h2>{nombre || 'Centro de servicios'}</h2>
        <p>200 partidas con datos simulados</p>
      </div>
      <button className="vbtn" disabled={ocupado} onClick={abrir}>
        {habilitada ? 'Abrir demo' : ocupado ? 'Preparando demo…' : 'Cargar datos demo'}
      </button>
    </section>
  )
}

type Vista =
  | { pagina: 'obras' | 'cchc' | 'usuarios' | 'perfil' | 'configuracion' }
  | { pagina: 'usuario'; cuenta?: Cuenta }
  | { pagina: 'resumen'; id: number }
  | { pagina: 'detalle'; id: number; seccion: DetalleObra }
  | { pagina: 'ofertas'; obra: Obra; partida: string }
  | { pagina: 'obra'; obra?: Obra; irAPartidas?: boolean }
  | { pagina: 'agentes'; obra: Obra; partida?: string; origen: 'Mis obras' | 'Resumen ejecutivo' | 'Evolución'; panel?: PanelObra }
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
  const nombres = new Map<string, number>()
  for (const obra of datos.obras) nombres.set(obra.nombre, (nombres.get(obra.nombre) ?? 0) + 1)
  const lista = (obras: Obra[]) => (
    <div className="ct-lista ev-obras">
      {obras.map((o) => (
        <article key={o.id} className="ct-fila" aria-labelledby={'obra-' + o.id}>
          <div className="ct-dato">
            {(o.semanal || o.sintetico) && (
              <small>{o.semanal ? 'Ensayo semanal con datos simulados' : 'Datos sintéticos'}</small>
            )}
            <h3 id={'obra-' + o.id}>
              {o.nombre}
              {(nombres.get(o.nombre) ?? 0) > 1 && ' (obra ' + o.id + ')'}
            </h3>
            <p className="ct-meta">
              {o.ubicacion && <span>{o.ubicacion}</span>}
              <span>{o.partidas.length === 1 ? '1 partida' : o.partidas.length + ' partidas'}</span>
            </p>
            {!o.partidas.length && !o.archivada && (
              <small>
                {datos.yo.rol === 'lector' || o.semanal
                  ? `Faltan partidas y fechas para consultar a ${nombreAgente}.`
                  : `Agrega partidas y fechas para consultar a ${nombreAgente}.`}
              </small>
            )}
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
            <button
              className="vbtn"
              aria-describedby={'obra-' + o.id}
              onClick={() => ir({ pagina: 'resumen', id: o.id })}
            >
              Abrir obra
            </button>
            {!o.archivada && (
              <button
                className="vbtn ev-abrir"
                aria-describedby={'obra-' + o.id}
                onClick={() => ir({ pagina: 'evolucion', id: o.id })}
              >
                <I name="ChartNoAxesCombined" size={17} /> Ver evolución
              </button>
            )}
            {o.partidas.length > 0 && (
              <button
                className="linkbtn"
                aria-describedby={'obra-' + o.id}
                onClick={() => ir({ pagina: 'agentes', obra: o, origen: 'Mis obras' })}
              >
                Consultar a {nombreAgente}
              </button>
            )}
            {admin && o.semanal && !o.archivada && (
              <a
                className="linkbtn"
                aria-describedby={'obra-' + o.id}
                href={'/operacion?ensayo=' + o.id}
              >
                Ver semanas
              </a>
            )}
            {admin && (!o.semanal || o.archivada) && (
              <button
                className="linkbtn"
                aria-describedby={'obra-' + o.id}
                onClick={() => archivar(o)}
              >
                {o.archivada ? 'Restaurar' : 'Archivar'}
              </button>
            )}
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
            <button className="vbtn primary" onClick={() => ir({ pagina: 'cchc' })}>
              <I name="Upload" size={16} />
              Importar CChC
            </button>
          )}
          {admin && (
            <button className="vbtn" onClick={() => ir({ pagina: 'obra' })}>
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
          <p className="ct-vacia">
            {admin
              ? 'Importa el presupuesto y la carta Gantt con «Importar CChC» o elige «Nueva obra» para ingresar las partidas a mano.'
              : 'Pide al administrador que te asigne una obra.'}
          </p>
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
              <h3 id={'cuenta-' + u.id}>{u.nombre}</h3>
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
            <button
              className="vbtn"
              aria-describedby={'cuenta-' + u.id}
              onClick={() => ir({ pagina: 'usuario', cuenta: u })}
            >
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
            DEMO-01 (datos simulados)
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
            <span>
              {o.nombre} (obra {o.id}){o.archivada && ', archivada'}
            </span>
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
        <p className="ct-meta">
          <span>{yo.nombre} ({yo.usuario})</span>
          <span className="ct-rol">{yo.rol}</span>
        </p>
      </div>
      <PreferenciaTema />
      <input name="usuario" autoComplete="username" readOnly hidden value={yo.usuario} />
      <Clave titulo="Contraseña actual" actual />
      <Clave titulo="Contraseña nueva" />
      <p>Al guardar se cerrarán todas tus sesiones.</p>
      <button className="vbtn primary">Cambiar contraseña</button>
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
      if (!sesion.yo && !(e instanceof ErrorGestion)) {
        avisar(
          e instanceof Error && e.name === 'TimeoutError'
            ? 'El servidor está tardando. Recarga la página para comprobar si se completó el acceso.'
            : 'No se pudo confirmar el acceso. Revisa la conexión y recarga la página.'
        )
      } else {
        avisar(
          e instanceof TypeError
            ? 'Sin conexión con el servidor. Verifica el estado antes de reintentar.'
            : e instanceof Error
              ? e.message
              : 'No se pudo completar la operación.'
        )
      }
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
  const [entrada, cambiarEntrada] = useState(0)
  const [exito, confirmar] = useState('')
  const [accesoRevocado, revocar] = useState(false)
  const principal = useRef<HTMLElement>(null)
  const admin = datos.yo.rol === 'administrador'
  const { pagina } = vista
  const seccion =
    pagina === 'usuario'
      ? 'usuarios'
      : pagina === 'obra' || pagina === 'resumen' || pagina === 'agentes' || pagina === 'cchc' || pagina === 'detalle' || pagina === 'ofertas'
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

  // El resumen lee la revisión vigente. El editor y las consultas conservan su versión de origen.
  const idAbierto = vista.pagina === 'resumen' || vista.pagina === 'detalle' ? vista.id : 'obra' in vista ? vista.obra?.id : undefined
  const seleccionada = datos.obras.find((o) => o.id === idAbierto)
  const sinAcceso = idAbierto !== undefined && !seleccionada
  const obraMenu = vista.pagina === 'evolucion'
    ? datos.obras.find(o => o.id === vista.id && !o.archivada)
    : seleccionada
  const activa: Seccion =
    vista.pagina === 'detalle' ? vista.seccion :
    vista.pagina === 'ofertas' ? (obraMenu?.partidas_con_ofertas?.includes(vista.partida) ? 'Decisión' : 'Partidas') :
    vista.pagina === 'evolucion' ? 'Análisis' :
    vista.pagina === 'obra' ? 'Partidas' :
    vista.pagina === 'agentes' ?
      (vista.panel === 'Gemelos' || vista.panel === 'Promesas' ? vista.panel : 'Chat') : 'Resumen'
  useEffect(() => {
    document.title = obraMenu ? nombreVista(activa) + ' — ' + obraMenu.nombre + ' — OdinIA' : 'OdinIA'
  }, [activa, obraMenu?.nombre])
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
    if (v.pagina === 'agentes') cambiarEntrada(n => n + 1)
    cambiar(v)
    if (v.pagina === 'configuracion') history.replaceState(null, '', location.pathname + '?vista=configuracion')
    else if (pagina === 'configuracion' || (pagina === 'evolucion' && v.pagina !== 'evolucion'))
      history.replaceState(null, '', location.pathname)
    window.scrollTo(0, 0)
    const enfocar = () => principal.current?.focus({ preventScroll: true })
    // El contenido principal sigue inerte hasta que se desmonte el menú modal.
    if (document.querySelector('dialog[open]')) requestAnimationFrame(enfocar)
    else enfocar()
  }
  function ir(v: Vista) {
    if (ocupado) return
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
  function navegarObra(destino: Seccion) {
    const obra = obraMenu
    if (!obra || !seccionesObra(obra).includes(destino)) return
    const id = obra.id
    if (destino === 'Resumen') return ir({ pagina: 'resumen', id })
    if (destino === 'Decisión') {
      const partida = obra.partidas_con_ofertas?.[0]
      if (partida && (vista.pagina !== 'ofertas' || activa !== 'Decisión' || vista.obra.revision !== obra.revision))
        ir({ pagina: 'ofertas', obra, partida })
      return
    }
    if (destino === 'Chat' || destino === 'Promesas' || destino === 'Gemelos') {
      const panel = destino === 'Chat' ? 'Consultar' : destino
      if (vista.pagina === 'agentes' && (vista.panel ?? 'Consultar') === panel) return
      const actual = 'partida' in vista ? vista.partida : undefined
      const partida = destino === 'Promesas' && !obra.partidas_con_promesas?.includes(actual ?? '')
        ? obra.partidas_con_promesas?.[0]
        : actual
      ir({ pagina: 'agentes', obra, partida, panel, origen: 'Resumen ejecutivo' })
    } else if (destino !== 'Importar') {
      ir({ pagina: 'detalle', seccion: destino, id })
    }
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
    if (!window.confirm('¿Quieres ' + accion + ' la obra ' + o.id + ' «' + o.nombre + '»?')) return
    ejecutar(async () => {
      await gestionar('obra', { id: o.id, revision: o.revision, accion })
      await recargar()
      confirmar(o.archivada ? 'Obra restaurada.' : 'Obra archivada.')
    })
  }
  return (
    <div className={obraMenu ? 'ct espacio51 ct-obra' : 'ct'} aria-busy={ocupado}>
      {obraMenu && <MenuObra key={obraMenu.id} obra={obraMenu} vista={activa} ir={navegarObra} ocupado={ocupado} />}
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
                  onClick={() => ir(id === 'evolucion' && obraMenu && !obraMenu.archivada ? { pagina: id, id: obraMenu.id } : { pagina: id })}
                  >
                    {texto}
                  </button>
                )
            )}
          </nav>
          <div className="ct-perfil">
            <BotonTema />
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
              ? 'Se cerró la obra porque ya no está asignada a tu cuenta.'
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
            if (pagina === 'obra' || pagina === 'usuario' || pagina === 'perfil' || pagina === 'cchc' || pagina === 'configuracion') editar(true)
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
              investigar={(obra, partida) => ir({ pagina: 'agentes', obra, partida, origen: 'Evolución' })}
              actualizado={recargar}
            />
          )}
          {vista.pagina === 'detalle' && seleccionada && (
            <SeccionesObra
              key={vista.id + ':' + vista.seccion}
              obra={seleccionada} seccion={vista.seccion} lector={datos.yo.rol === 'lector'}
              consultar={partida => ir({ pagina: 'agentes', obra: seleccionada, partida, origen: 'Resumen ejecutivo' })}
              ofertas={partida => ir({ pagina: 'ofertas', obra: seleccionada, partida })}
              ficha={() => ir({ pagina: 'obra', obra: seleccionada, irAPartidas: true })}
              evolucion={() => ir({ pagina: 'evolucion', id: seleccionada.id })}
            />
          )}
          {vista.pagina === 'ofertas' && seleccionada && (
            <OfertasObra
              key={[vista.obra.id, vista.obra.revision, vista.partida].join(':')}
              obra={vista.obra.revision === seleccionada.revision ? seleccionada : vista.obra}
              codigo={vista.partida}
              desactualizada={vista.obra.revision !== seleccionada.revision}
              volver={() => ir({ pagina: 'detalle', seccion: 'Partidas', id: seleccionada.id })}
              elegir={partida => ir({ pagina: 'ofertas', obra: seleccionada, partida })}
              ejecutar={ejecutar} editar={editar} recargar={recargar}
            />
          )}
          {vista.pagina === 'resumen' && seleccionada && (
            <ResumenObra
              obra={seleccionada}
              rol={datos.yo.rol}
              volver={() => ir({ pagina: 'obras' })}
              ficha={(irAPartidas) => ir({ pagina: 'obra', obra: seleccionada, irAPartidas })}
              consultar={(partida) => ir({ pagina: 'agentes', obra: seleccionada, partida, origen: 'Resumen ejecutivo' })}
              evolucion={() => ir({ pagina: 'evolucion', id: seleccionada.id })}
              importar={() => ir({ pagina: 'cchc' })}
            />
          )}
          {vista.pagina === 'agentes' && seleccionada && (
            <AgentesObra
              key={[vista.obra.id, vista.obra.revision, entrada].join(':')}
              obra={vista.obra}
              inicial={vista.partida}
              panelInicial={vista.panel}
              alCambiarPanel={panel => cambiar(actual => actual.pagina === 'agentes' ? { ...actual, panel } : actual)}
              alCambiarPartida={partida => cambiar(actual => actual.pagina === 'agentes' ? { ...actual, partida } : actual)}
              origen={vista.origen}
              desactualizada={vista.obra.revision !== seleccionada.revision}
              revisar={recargar}
              recargarObra={(codigo) => {
                if (!seleccionada.partidas.some(p => p.codigo === codigo)) {
                  ir({ pagina: 'resumen', id: seleccionada.id })
                  return
                }
                ir({ ...vista, obra: seleccionada, partida: codigo })
              }}
              lector={datos.yo.rol === 'lector' || vista.obra.archivada}
              volver={() =>
                ir(
                  vista.origen === 'Resumen ejecutivo'
                    ? { pagina: 'resumen', id: seleccionada.id }
                    : vista.origen === 'Evolución' ? { pagina: 'evolucion', id: seleccionada.id } : { pagina: 'obras' }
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
                    'Obra ' + id + ' creada desde CChC. Abre la obra y revisa la línea base en su ficha.'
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
              irAPartidas={vista.irAPartidas}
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
        {pagina === 'perfil' && <EstadoServidor />}
      </main>
    </div>
  )
}
