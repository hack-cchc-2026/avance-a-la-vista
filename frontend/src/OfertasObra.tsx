import { useEffect, useState, type FormEvent } from 'react'
import { ErrorGestion, gestionar, type Ejecutar, type Obra } from './carteraDatos'
import { fecha, pesos, pesosConSigno, retraso } from './formato'
import { EncabezadoObra } from './SeccionesObra'
import { I } from './ui'
import { cuentaId } from './sesion'

type Oferta = {
  id: number
  nombre: string
  autor: string
  fecha: string
  pendiente: number
  dias: number
  fin: string
  entrega: string
  atraso: number
  costo: number
  utilidad: number
  cambio: { dias: number; costo: number; utilidad: number }
}
type Comparacion = {
  id: number
  revision: number
  partida: string
  editable: boolean
  minimo_dias: number
  ofertas: Oferta[]
}
type Props = {
  obra: Obra
  codigo: string
  desactualizada: boolean
  volver: () => void
  elegir: (codigo: string) => void
  ejecutar: Ejecutar
  recargar: () => Promise<void>
  editar: (sucio: boolean) => void
}

const dias = (n: number) => (n === 1 ? '1 día' : n + ' días')
function cambioFecha(n: number) {
  return n === 0 ? 'Sin cambio' : dias(Math.abs(n)) + (n < 0 ? ' antes' : ' después')
}

async function consultar(obra: Obra, codigo: string, campos: object) {
  const cuenta = cuentaId()
  const r = await gestionar<Comparacion>('ofertas', {
    id: obra.id,
    revision: obra.revision,
    partida: codigo,
    cuenta,
    ...campos,
  })
  if (
    cuenta !== cuentaId() ||
    r.id !== obra.id ||
    r.revision !== obra.revision ||
    r.partida !== codigo ||
    !Array.isArray(r.ofertas)
  ) {
    throw new ErrorGestion(409, 'La comparación cambió. Vuelve a abrir la partida.')
  }
  return r
}

export function OfertasObra({
  obra,
  codigo,
  desactualizada,
  volver,
  elegir,
  ejecutar,
  recargar,
  editar,
}: Props) {
  const partida = obra.partidas.find((p) => p.codigo === codigo)
  const [datos, actualizar] = useState<Comparacion>()
  const [intento, reintentar] = useState(0)
  const [error, fallo] = useState('')
  const [aviso, informar] = useState('')
  useEffect(() => {
    if (desactualizada) return
    let vigente = true
    fallo('')
    consultar(obra, codigo, { accion: 'ver' })
      .then((r) => {
        if (vigente) actualizar(r)
      })
      .catch((e) => {
        if (!vigente) return
        fallo(
          e instanceof ErrorGestion
            ? e.message
            : 'No se pudieron consultar las ofertas. Revisa la conexión.'
        )
        if (e instanceof ErrorGestion && e.codigo === 409) void recargar()
      })
    return () => {
      vigente = false
    }
  }, [obra, codigo, intento, recargar, desactualizada])

  function modificar(campos: object, mensaje: string, formulario?: HTMLFormElement) {
    if (desactualizada || !datos?.editable) return
    informar('')
    ejecutar(async () => {
      const r = await consultar(obra, codigo, campos)
      actualizar(r)
      if (formulario) {
        formulario.reset()
        editar(false)
      }
      informar(mensaje)
      await recargar()
    })
  }
  function guardar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    modificar(
      {
        accion: 'registrar',
        nombre: String(f.get('nombre')).trim(),
        pendiente: Number(f.get('pendiente')),
        dias: Number(f.get('dias')),
      },
      'Oferta registrada para esta revisión. El plan se mantiene.',
      e.currentTarget
    )
  }
  function retirar(o: Oferta) {
    if (window.confirm('¿Retirar «' + o.nombre + '» de la comparación de ' + codigo + '?')) {
      modificar({ accion: 'retirar', oferta: o.id }, 'Oferta retirada de la comparación.')
    }
  }

  if (!partida || !obra.entrega)
    return (
      <button className="vbtn" onClick={volver}>
        Volver a partidas
      </button>
    )
  const seleccion = obra.partidas.filter(
    (p) => p.codigo === codigo || obra.partidas_con_ofertas?.includes(p.codigo)
  )
  return (
    <div className="op op-ofertas">
      <button className="linkbtn" onClick={volver}>
        <I name="ArrowLeft" /> Volver a partidas
      </button>
      <EncabezadoObra obra={obra} titulo="Comparar ofertas">
        {seleccion.length > 1 && (
          <label className="ct-campo">
            Partida
            <select disabled={desactualizada} value={codigo} onChange={(e) => elegir(e.target.value)}>
              {seleccion.map((p) => (
                <option key={p.codigo} value={p.codigo}>
                  {p.codigo} · {p.actividad}
                </option>
              ))}
            </select>
          </label>
        )}
      </EncabezadoObra>
      {desactualizada && (
        <p className="ct-error" role="alert">
          La ficha cambió. Conserva los valores que necesites y vuelve a abrir la partida.
        </p>
      )}
      {error && (
        <p className="ct-error" role="alert">
          {error}
          {!desactualizada && (
            <button className="linkbtn" onClick={() => reintentar((n) => n + 1)}>
              Reintentar
            </button>
          )}
        </p>
      )}
      <p role="status">{aviso || (!datos && !error ? 'Consultando ofertas…' : '')}</p>
      {datos && (
        <section className="ct-pila" aria-labelledby="partida-ofertas">
          <div>
            <h2 id="partida-ofertas">
              {codigo} · {partida.actividad}
            </h2>
            <p>
              Compara cada oferta con el plan vigente. Se conservan el costo real de la partida
              ({pesos(partida.real)}) y los gastos generales, sin recargos por atraso.
            </p>
          </div>
          <div className="op-tabla">
            <table>
              <caption className="sr-only">Ofertas y plan vigente de {codigo}</caption>
              <thead>
                <tr>
                  <th scope="col">Referencia</th>
                  <th scope="col">Pendiente</th>
                  <th scope="col">Fin de partida</th>
                  <th scope="col">Entrega de obra</th>
                  <th scope="col">Utilidad</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Plan vigente</th>
                  <td data-titulo="Pendiente">{pesos(partida.pendiente)}</td>
                  <td data-titulo="Fin de partida">
                    {fecha(partida.fin, true)}
                    <small>{dias(partida.dias)}</small>
                  </td>
                  <td data-titulo="Entrega de obra">
                    {fecha(obra.entrega, true)}
                    <small>{retraso(obra.atraso)}</small>
                  </td>
                  <td data-titulo="Utilidad">{pesos(obra.utilidad)}</td>
                </tr>
                {datos.ofertas.map((o) => (
                  <tr key={o.id}>
                    <th scope="row">
                      {o.nombre}
                      <small>
                        {o.autor} · {fecha(o.fecha, true)} UTC
                      </small>
                      {datos.editable && (
                        <button
                          className="linkbtn"
                          disabled={desactualizada}
                          aria-label={'Retirar ' + o.nombre}
                          onClick={() => retirar(o)}
                        >
                          Retirar
                        </button>
                      )}
                    </th>
                    <td data-titulo="Pendiente">{pesos(o.pendiente)}</td>
                    <td data-titulo="Fin de partida">
                      {fecha(o.fin, true)}
                      <small>{dias(o.dias)}</small>
                    </td>
                    <td data-titulo="Entrega de obra">
                      {fecha(o.entrega, true)}
                      <small>
                        {cambioFecha(o.cambio.dias)} · {retraso(o.atraso)}
                      </small>
                    </td>
                    <td data-titulo="Utilidad">
                      {pesos(o.utilidad)}
                      <small className={o.cambio.utilidad < 0 ? 'ct-atraso' : ''}>
                        {o.cambio.utilidad ? pesosConSigno(o.cambio.utilidad) : 'Sin cambio'}
                      </small>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!datos.ofertas.length && !datos.editable && (
            <p>Sin ofertas activas para esta partida.</p>
          )}
          {datos.editable && (
            <form onSubmit={guardar} onChange={() => editar(true)} className="ct-pila">
              <fieldset disabled={desactualizada} className="op-form">
                <legend>Nueva oferta</legend>
                <label className="ct-campo">
                  Referencia
                  <input
                    name="nombre"
                    required
                    maxLength={80}
                    autoComplete="off"
                    pattern=".*\S.*"
                  />
                </label>
                <label className="ct-campo">
                  Costo pendiente total (CLP)
                  <input
                    name="pendiente"
                    type="number"
                    inputMode="numeric"
                    min={0}
                    max={1e12}
                    required
                  />
                </label>
                <label className="ct-campo">
                  Duración total (días)
                  <input
                    name="dias"
                    type="number"
                    inputMode="numeric"
                    min={datos.minimo_dias}
                    max={3650}
                    required
                  />
                  {datos.minimo_dias > 1 && (
                    <small>
                      Desde el inicio, mínimo {dias(datos.minimo_dias)} por el corte registrado.
                    </small>
                  )}
                </label>
                <button className="vbtn primary" type="submit">
                  Guardar oferta
                </button>
              </fieldset>
              <p>
                La oferta queda vinculada a esta revisión. Guardar otra ficha inicia una comparación
                nueva. Registrar una oferta no aprueba gastos ni cambia el programa.
              </p>
            </form>
          )}
        </section>
      )}
    </div>
  )
}
