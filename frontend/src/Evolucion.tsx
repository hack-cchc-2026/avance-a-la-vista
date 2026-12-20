import { useEffect, useRef, useState } from 'react'
import { type CarteraActiva, type Obra, gestionar, ErrorGestion } from './carteraDatos'
import { type Corte, type Serie, porcentaje } from './cortes'
import { fecha, pesos, retraso } from './formato'
import { I } from './ui'
import { Plano } from './Modelo'
import { GraficoCortes } from './GraficoCortes'
import { AlertasCorte } from './AlertasCorte'
import { EstadoServidor } from './EstadoServidor'
import { CargarSemana, CrearSemanas } from './Semanas'
import './evolucion.css'
import { Intervencion } from './Intervencion'

type Props = {
  datos: CarteraActiva
  id?: number
  abrir: (id?: number) => void
  ficha: (o: Obra) => void
  investigar: (o: Obra, partida: string) => void
  actualizado: () => Promise<void>
}

function Historial({
  cortes,
  pos,
  elegir,
}: {
  cortes: Corte[]
  pos: number
  elegir: (pos: number) => void
}) {
  const [ampliado, ampliar] = useState(false)
  const actual = cortes[pos]
  const visibles = cortes.map((c, index) => ({ c, index })).reverse()
  const filas = ampliado ? visibles : visibles.filter(({ index }, i) => i < 5 || pos === index)
  return (
    <section className="ev-historial" aria-label="Cortes confirmados">
      <div className="ev-h-cab">
        <h2>Historial de cortes</h2>
        <span>{actual.origen} · CLP sin IVA</span>
      </div>
      <div className="ev-tabla" tabIndex={0} role="region" aria-label="Comparación por fecha">
        <table>
          <thead>
            <tr>
              {[
                'Corte',
                'Avance',
                'Costo proyectado',
                'Utilidad',
                'Margen',
                'Entrega',
                'Ruta crítica',
              ].map((h) => (
                <th key={h} scope="col">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map(({ c, index }) => (
              <tr
                key={c.revision}
                className={pos === index ? 'ev-seleccion' : ''}
                onClick={() => elegir(index)}
              >
                <th scope="row">
                  <button
                    aria-pressed={index === pos}
                    aria-label={'Ver corte del ' + fecha(c.fecha, true)}
                  >
                    {fecha(c.fecha, true)}
                    <span>v{c.revision}</span>
                  </button>
                </th>
                <td>{porcentaje(c.avance)}</td>
                <td>{pesos(c.costo)}</td>
                <td className={c.utilidad < 0 ? 'ev-baja' : ''}>
                  <b>{pesos(c.utilidad)}</b>
                </td>
                <td>{porcentaje(c.margen)}</td>
                <td>
                  {fecha(c.entrega, true)}
                  <small>{retraso(c.atraso)}</small>
                </td>
                <td>{c.criticas.join(' · ') || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {cortes.length > 5 && (
        <button className="linkbtn" onClick={() => ampliar(!ampliado)}>
          {ampliado ? 'Mostrar recientes' : 'Ver los ' + cortes.length + ' cortes'}
        </button>
      )}
      <details key={actual.revision} className="ev-fuentes">
        <summary>
          <I name="FileStack" size={16} /> Fuentes del {fecha(actual.fecha)} ·{' '}
          {actual.fuentes.length} <I name="ChevronDown" size={16} />
        </summary>
        {actual.fuentes.length ? (
          <ul>
            {actual.fuentes.map((f) => (
              <li key={f.id}>
                <span>
                  {f.partida || 'Programa'} · Entrada #{f.id}
                </span>
                <span>{f.grail ? 'Registrada en GRAIL' : 'Registro local'}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p>Sin referencias documentales para esta revisión.</p>
        )}
      </details>
    </section>
  )
}

function nombre(o: Obra) {
  return o.nombre.replace(/^Ensayo · /, '')
}

function Lectura({
  obra,
  datos,
  ficha,
  investigar,
  actualizado,
  nuevo,
  cargar,
  abrir,
}: Omit<Props, 'id'> & { obra: Obra; nuevo: () => void; cargar: (serie: Serie) => void }) {
  const [serie, guardar] = useState<Serie>()
  const [error, fallo] = useState('')
  const [pos, seleccionar] = useState(0)
  const [intento, reintentar] = useState(0)
  const mantener = useRef(false)
  const [obsoleta, invalidar] = useState(false)
  const semanal = obra.semanal && datos.yo.rol === 'administrador'
  const editor = !obra.semanal && datos.yo.rol !== 'lector'
  const visor = useRef<HTMLDivElement>(null)
  useEffect(() => {
    let vigente = true
    const solicitud = semanal
      ? gestionar<Serie>('semanal', { accion: 'ver', id: obra.id })
      : gestionar<Serie>('evolucion', { id: obra.id, revision: obra.revision })
    solicitud
      .then((s) => {
        if (!vigente) return
        if (semanal && s.vigente && s.cortes.length + 1 !== obra.revision) {
          invalidar(true)
          return
        }
        if (!mantener.current) seleccionar(Math.max(0, s.cortes.length - 1))
        mantener.current = false
        guardar(s)
      })
      .catch((e) => {
        if (!vigente) return
        if (e instanceof ErrorGestion && [401, 403, 409].includes(e.codigo)) {
          invalidar(true)
          return
        }
        fallo(
          e instanceof ErrorGestion
            ? e.message
            : 'No se pudieron consultar los cortes. Comprueba la conexión local.'
        )
      })
    return () => {
      vigente = false
    }
  }, [obra.id, obra.revision, semanal, intento])
  function recargar() {
    mantener.current = false
    guardar(undefined)
    fallo('')
    invalidar(false)
    reintentar((n) => n + 1)
    void actualizado()
  }
  function elegir(i: number) {
    seleccionar(i)
    if (visor.current && visor.current.getBoundingClientRect().top < 0) {
      visor.current.scrollIntoView({ block: 'start' })
    }
  }
  if (obsoleta || error)
    return (
      <div className="ev-aviso" role="alert">
        <I name="CircleAlert" />
        {error || 'La obra o tu acceso cambiaron. Actualiza la cartera antes de continuar.'}
        <button className="vbtn" onClick={recargar}>
          Actualizar
        </button>
      </div>
    )
  if (!serie)
    return (
      <p className="ev-aviso" role="status">
        <I name="LoaderCircle" /> Consultando los cortes de {obra.nombre}…
      </p>
    )
  const { cortes } = serie
  const actual = cortes[pos]
  const nAlertas = actual?.analisis?.alertas.length ?? 0
  const siguiente = semanal && serie.siguiente && serie.vigente && serie.escenario
  const acciones = (
    <>
      {siguiente && (
        <button className={'vbtn ' + (actual ? 'dark' : 'primary')} onClick={() => cargar(serie)}>
          <I name="Upload" size={16} /> Cargar semana {cortes.length + 1}
        </button>
      )}
      {editor && (
        <button className="vbtn" onClick={() => ficha(obra)}>
          <I name="PencilLine" size={16} />
          Editar obra
        </button>
      )}
    </>
  )
  const intervencion = obra.partidas.length > 0 && obra.id > 0 && (
    <Intervencion
      key={datos.yo.id + ':' + intento}
      obra={obra}
      admin={datos.yo.rol === 'administrador' && !obra.archivada}
      cuenta={datos.yo.id}
      recargar={recargar}
      investigar={investigar}
    />
  )
  return (
    <>
      <div className="ev-obra">
        <div className="ev-nombre">
          <div className="ev-sobretitulo">
            <I name={obra.semanal ? 'FlaskConical' : 'Building2'} size={16} />
            {obra.semanal
              ? 'Ensayo semanal · Datos simulados'
              : 'Obra ' + obra.id + ' · Revisión ' + obra.revision + (obra.sintetico ? ' · Datos sintéticos' : '')}
          </div>
          <div className="ev-cambiar">
            <h1>{nombre(obra)}</h1>
            <I name="ChevronDown" size={21} />
            <select
              aria-label="Cambiar obra"
              value={obra.id}
              onChange={(e) => abrir(Number(e.target.value))}
            >
              {datos.obras
                .filter((o) => !o.archivada)
                .map((o) => (
                  <option value={o.id} key={o.id}>
                    {o.nombre} · #{o.id}
                  </option>
                ))}
            </select>
          </div>
          <p>
            {obra.ubicacion && <>{obra.ubicacion} · </>}
            {cortes.length === 1 ? '1 corte' : cortes.length + ' cortes'}
            {obra.semanal ? ' de 4' : ''}
          </p>
        </div>
        <div className="ct-acciones">
          {datos.yo.rol === 'administrador' && (
            <button
              className="vbtn ev-nuevo"
              title="Nuevo ensayo"
              aria-label="Nuevo ensayo"
              onClick={nuevo}
            >
              <I name="Plus" size={16} />
              <span>Nuevo ensayo</span>
            </button>
          )}
          {!!nAlertas && (
            <button
              className="vbtn ev-saltar"
              onClick={() => {
                const destino = document.getElementById('alertas-corte')
                destino?.focus({ preventScroll: true })
                destino?.scrollIntoView({ block: 'start' })
              }}
            >
              {nAlertas === 1 ? '1 alerta' : nAlertas + ' alertas'}
              <I name="ChevronDown" size={15} />
            </button>
          )}
          {acciones}
        </div>
      </div>
      {!serie.vigente && semanal && (
        <p className="ev-aviso">
          <I name="LockKeyhole" /> Programa editado fuera del ensayo. Los cortes históricos se
          conservan en modo de consulta.
        </p>
      )}
      {actual ? (
        <>
          <div ref={visor} className="ev-lectura">
            <GraficoCortes cortes={cortes} pos={pos} elegir={seleccionar} />
            <AlertasCorte
              key={actual.revision}
              corte={actual}
              obra={obra}
              cuenta={datos.yo}
              actualizarFuentes={() => {
                mantener.current = true
                reintentar((n) => n + 1)
              }}
              conflicto={() => invalidar(true)}
            />
          </div>
          {pos === cortes.length - 1 && intervencion}
          <Historial cortes={cortes} pos={pos} elegir={elegir} />
        </>
      ) : (
        <section className="ev-inicio">
          <div className="ev-plano">
            <Plano />
          </div>
          <div>
            <h2>Aún no hay cortes</h2>
            <p>
              {siguiente
                ? 'Carga el primer CSV para establecer el punto de partida. Desde el segundo corte podrás investigar cada cambio.'
                : editor
                  ? 'En Editar obra agrega una partida e indica la fecha de corte antes de guardar.'
                  : 'La evolución se mostrará al registrar el primer corte de esta obra.'}
            </p>
          </div>
        </section>
      )}
      {!actual && intervencion}
    </>
  )
}

export function Evolucion({ id, datos, abrir, ficha, investigar, actualizado }: Props) {
  const [nuevo, mostrar] = useState(false)
  // La vista previa queda ligada a la revisión original aunque otra pestaña cargue la semana.
  const [pendiente, preparar] = useState<{ obra: Obra; serie: Serie }>()
  async function terminar() {
    preparar(undefined)
    await actualizado()
  }
  const opciones = datos.obras.filter((o) => !o.archivada)
  const obra = id ? opciones.find((o) => o.id === id) : opciones[0]
  const admin = datos.yo.rol === 'administrador'
  return (
    <div className="ev">
      {obra ? (
        <Lectura
          key={obra.id + ':' + obra.revision}
          datos={datos}
          obra={obra}
          abrir={abrir}
          ficha={ficha}
          investigar={investigar}
          actualizado={actualizado}
          nuevo={() => mostrar(true)}
          cargar={(serie) => preparar({ obra, serie })}
        />
      ) : id ? (
        <div className="ev-aviso" role="alert">
          Esta obra ya no está disponible.{' '}
          <button className="vbtn" onClick={() => abrir()}>
            Ver obras disponibles
          </button>
        </div>
      ) : (
        <section className="ev-bienvenida">
          <div>
            <span className="ev-sobretitulo">
              <I name="Layers" size={17} />
              Seguimiento de obras
            </span>
            <h1>Evolución por corte</h1>
            <p>
              Compara utilidad, margen y entrega entre dos fechas. Abre una alerta para revisar qué
              cambió en terreno y qué queda por verificar.
            </p>
            {admin ? (
              <>
                <button className="vbtn primary" onClick={() => mostrar(true)}>
                  Nuevo ensayo <I name="ArrowRight" />
                </button>
                <small>
                  Cuatro semanas de prueba con datos simulados. DEMO-01 conserva su propio cierre.
                </small>
              </>
            ) : (
              <p>Necesitas una obra activa asignada a tu cuenta.</p>
            )}
          </div>
          <div className="ev-plano ct-pliego">
            <Plano />
          </div>
        </section>
      )}
      {pendiente && admin && obra && obra.id === pendiente.obra.id && (
        <CargarSemana
          obra={pendiente.obra}
          serie={pendiente.serie}
          obsoleta={obra.revision !== pendiente.obra.revision}
          cerrar={() => void terminar()}
          actualizar={terminar}
        />
      )}
      <EstadoServidor />
      {nuevo && admin && (
        <CrearSemanas
          cerrar={() => {
            mostrar(false)
            void actualizado()
          }}
          actualizar={async (id) => {
            await actualizado()
            mostrar(false)
            abrir(id)
          }}
        />
      )}
    </div>
  )
}
