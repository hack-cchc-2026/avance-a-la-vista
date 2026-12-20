import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { problemaFicha, siguienteCodigo } from './validarFicha'
import { I } from './ui'
import { fecha, numero, pesos } from './formato'
import { cuentaId, fetchPanel } from './sesion'
import './corte-obra.css'
import { LineaBase } from './ImportarCChC'
import {
  gestionar,
  type Calculada,
  type Ejecutar,
  type Ficha,
  type Obra,
  type PartidaObra,
} from './carteraDatos'

const cambios = { guardar: 'Guardado', archivar: 'Archivo', restaurar: 'Restauración' }

function useUltimoCorte(id?: number, revision?: number) {
  const [ultimo, actualizar] = useState<{ dia?: string; aviso?: string }>({})
  useEffect(() => {
    if (!id) return
    const controlador = new AbortController()
    const cuenta = cuentaId()
    const vigente = () => !controlador.signal.aborted && cuenta === cuentaId()
    actualizar({ aviso: 'Consultando el último corte…' })
    async function consultar() {
      try {
        const respuesta = await fetchPanel('/api/gestion/evolucion', {
          signal: controlador.signal,
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id, revision }),
        })
        if (!vigente()) return
        if (respuesta.status === 409) window.dispatchEvent(new Event('odinia-sesion'))
        if (!respuesta.ok) throw new Error('Cortes no disponibles')
        const serie: { id: number; cortes: { fecha: string }[] } = await respuesta.json()
        if (serie.id !== id) throw new Error('La obra consultada cambió')
        if (vigente()) actualizar({ dia: serie.cortes.at(-1)?.fecha })
      } catch {
        if (vigente()) {
          actualizar({
            aviso: 'No se pudo consultar el último corte. La fecha se validará al guardar.',
          })
        }
      }
    }
    void consultar()
    return () => controlador.abort()
  }, [id, revision])
  return ultimo
}

function FechaCorte({
  obra,
  inicio,
  hayPartidas,
  modificar,
}: {
  obra?: Obra
  inicio: string
  hayPartidas: boolean
  modificar: () => void
}) {
  const { dia, aviso } = useUltimoCorte(obra?.id, obra?.revision)
  const campo = useRef<HTMLInputElement>(null)
  const [corte, elegir] = useState('')
  let minimo = inicio || '1900-01-01'
  if (dia && dia >= minimo && dia !== '9999-12-31') {
    const siguiente = new Date(dia + 'T00:00:00Z')
    siguiente.setUTCDate(siguiente.getUTCDate() + 1)
    minimo = siguiente.toISOString().slice(0, 10)
  }
  let error = ''
  if (corte) {
    if (!hayPartidas) error = 'Agrega una partida o quita la fecha de corte.'
    else if (dia && corte <= dia)
      error = 'Elige una fecha posterior al último corte del ' + fecha(dia, true) + '.'
    else if (corte < minimo) error = 'El corte debe ser igual o posterior al inicio de la obra.'
  }
  useEffect(() => {
    campo.current?.setCustomValidity(error)
  }, [error])
  const ayuda = corte
    ? 'Al guardar se registrará el corte del ' + fecha(corte, true) + '.'
    : dia
      ? 'Último corte del ' +
        fecha(dia, true) +
        '. Elige una fecha posterior para comparar los resultados.'
      : 'Elige una fecha si quieres comparar este avance con otros cortes.'
  return (
    <div className="ct-corte">
      <div>
        <div className="ct-corte-titulo">
          <I name="CalendarDays" size={20} />
          <label htmlFor="fecha-corte-obra">Fecha de corte</label>
          <span>Opcional</span>
        </div>
        <p
          id="ayuda-corte-obra"
          aria-live="polite"
          className={error ? 'ct-corte-error' : undefined}
        >
          {error || aviso || ayuda}
        </p>
      </div>
      <div className="ct-campo ct-corte-control">
        <input
          ref={campo}
          id="fecha-corte-obra"
          name="corte"
          type="date"
          min={minimo}
          max="9999-12-31"
          value={corte}
          onChange={(e) => elegir(e.target.value)}
          aria-describedby="ayuda-corte-obra"
          aria-invalid={!!error}
        />
        {corte && (
          <button
            type="button"
            className="vbtn"
            aria-label="Quitar fecha de corte"
            title="Quitar fecha de corte"
            onClick={() => {
              elegir('')
              modificar()
              campo.current?.focus()
            }}
          >
            <I name="X" />
          </button>
        )}
      </div>
    </div>
  )
}

function ResumenObra({ datos, previa }: { datos: Calculada; previa: boolean }) {
  return (
    <section className="ct-tarjeta ct-resumen">
      <h2>{previa ? 'Vista previa' : 'Resumen de obra'}</h2>
      <dl>
        <div>
          <dt>Presupuesto</dt>
          <dd>{pesos(datos.presupuesto)}</dd>
        </div>
        <div>
          <dt>Costo proyectado</dt>
          <dd>{pesos(datos.costo)}</dd>
        </div>
        <div>
          <dt>Utilidad estimada</dt>
          <dd className={datos.utilidad < 0 ? 'ct-atraso' : ''}>{pesos(datos.utilidad)}</dd>
        </div>
        <div>
          <dt>Avance valorizado</dt>
          <dd>{datos.avance_pct === null ? '—' : numero(datos.avance_pct) + ' %'}</dd>
        </div>
        <div>
          <dt>Término programado</dt>
          <dd>{datos.entrega ? fecha(datos.entrega, true) : 'Sin partidas'}</dd>
        </div>
        <div>
          <dt>Atraso</dt>
          <dd className={datos.atraso ? 'ct-atraso' : ''}>
            {datos.atraso} {datos.atraso === 1 ? 'día' : 'días'}
          </dd>
        </div>
      </dl>
    </section>
  )
}

function Entero({
  nombre,
  titulo,
  moneda = false,
  valor = 0,
  min = 0,
  max = 10 ** 12,
}: {
  nombre: string
  titulo: string
  moneda?: boolean
  valor?: number
  min?: number
  max?: number
}) {
  const [importe, mostrarImporte] = useState(valor)
  return (
    <label className="ct-campo">
      {titulo}
      <input
        type="number"
        inputMode="numeric"
        required
        name={nombre}
        min={min}
        max={max}
        step="1"
        defaultValue={valor}
        onChange={moneda ? (e) => mostrarImporte(e.currentTarget.valueAsNumber) : undefined}
      />
      {nombre === 'precio' && importe === 0 && (
        <small className="ct-aviso-precio">Precio $0. Esta partida no suma al presupuesto.</small>
      )}
      {moneda && importe >= 1000 && importe <= max && Number.isInteger(importe) && (
        <small className="ct-importe" aria-hidden="true">{pesos(importe)}</small>
      )}
    </label>
  )
}

function Partida({
  indice,
  sugerencia,
  original,
  calculo,
  solo,
  eliminar,
}: {
  indice: number
  sugerencia?: string
  original?: PartidaObra
  calculo?: Calculada['partidas'][number]
  solo: boolean
  eliminar: () => void
}) {
  const [abierta, abrir] = useState(!original)
  const [codigo, cambiarCodigo] = useState(original?.codigo ?? sugerencia ?? '')
  const [actividad, cambiarActividad] = useState(original?.actividad || '')
  return (
    <details className="ct-partida" open={abierta} onToggle={(e) => abrir(e.currentTarget.open)}>
      <summary>
        <strong>
          {codigo || 'Partida ' + (indice + 1)}
          {actividad && <span className="ct-actividad">{actividad}</span>}
        </strong>
        <span>
          {calculo ? (
            <>
              {fecha(calculo.inicio, true)} al {fecha(calculo.fin, true)}
              <span className="ct-holgura">
                {calculo.holgura
                  ? 'Holgura de ' + calculo.holgura + (calculo.holgura === 1 ? ' día' : ' días')
                  : 'Crítica'}
              </span>
            </>
          ) : 'Por calcular'}
        </span>
        <I name="ChevronDown" />
      </summary>
      <div className="ct-campos">
        <label className="ct-campo">
          Código
          <input
            name="codigo"
            required
            pattern="[A-Za-z0-9_\-]+"
            maxLength={20}
            defaultValue={original?.codigo ?? sugerencia}
            onChange={(e) => cambiarCodigo(e.target.value)}
          />
        </label>
        <label className="ct-campo ct-doble">
          Actividad
          <input
            name="actividad"
            required
            maxLength={100}
            defaultValue={original?.actividad}
            onChange={(e) => cambiarActividad(e.target.value)}
          />
        </label>
        <label className="ct-campo">
          Unidad
          <input name="unidad" required maxLength={12} defaultValue={original?.unidad ?? 'un'} />
        </label>
        <Entero nombre="cantidad" titulo="Cantidad" min={1} valor={original?.cantidad ?? 1} />
        <Entero moneda nombre="precio" titulo="Costo unitario presupuestado (CLP)" valor={original?.precio} />
        <Entero nombre="avance" titulo="Avance validado en unidades" valor={original?.avance} />
        <Entero
          nombre="dias"
          titulo="Duración en días"
          valor={original?.dias ?? 1}
          min={1}
          max={3650}
        />
        {original?.desfase != null && (
          <Entero
            nombre="desfase"
            titulo="Desfase en días corridos"
            min={-36500}
            max={36500}
            valor={original.desfase}
          />
        )}
        <Entero moneda nombre="real" titulo="Costo real acumulado (CLP)" valor={original?.real} />
        <Entero moneda nombre="pendiente" titulo="Costo estimado por completar (CLP)" valor={original?.pendiente} />
        <label className="ct-campo ct-doble">
          Predecesoras separadas por coma
          <input name="pre" placeholder="P01, P02" defaultValue={original?.pre.join(', ')} />
        </label>
      </div>
      {!solo && (
        <button type="button" className="linkbtn" onClick={eliminar}>
          <I name="Trash2" size={16} />
          Eliminar partida
        </button>
      )}
    </details>
  )
}

function leerObra(form: HTMLFormElement): Ficha {
  const campos = new FormData(form)
  const texto = (k: string) => String(campos.get(k) ?? '')
  const filas = [...form.querySelectorAll('details.ct-partida')]
  return {
    nombre: texto('nombre'),
    ubicacion: texto('ubicacion'),
    responsable: texto('responsable'),
    inicio: texto('inicio'),
    termino: texto('termino'),
    contrato: Number(texto('contrato')),
    generales: Number(texto('generales')),
    partidas: filas.map((fila) => {
      const campo = (k: keyof PartidaObra) =>
        fila.querySelector<HTMLInputElement>('input[name="' + k + '"]')!
      return {
        codigo: campo('codigo').value,
        actividad: campo('actividad').value,
        unidad: campo('unidad').value,
        cantidad: campo('cantidad').valueAsNumber,
        precio: campo('precio').valueAsNumber,
        avance: campo('avance').valueAsNumber,
        dias: campo('dias').valueAsNumber,
        ...(campo('desfase') && { desfase: campo('desfase').valueAsNumber }),
        real: campo('real').valueAsNumber,
        pendiente: campo('pendiente').valueAsNumber,
        pre: campo('pre')
          .value.split(',')
          .map((v) => v.trim())
          .filter(Boolean),
      }
    }),
  }
}

export function EditorObra({
  irAPartidas,
  desactualizado,
  original,
  solo,
  sucio,
  modificar,
  volver,
  ejecutar,
  guardar,
}: {
  irAPartidas?: boolean
  desactualizado: boolean
  original?: Obra
  solo: boolean
  sucio: boolean
  modificar: () => void
  volver: () => void
  ejecutar: Ejecutar
  guardar: (f: Ficha, corte?: string, sintetico?: boolean) => Promise<void>
}) {
  const [filas, listar] = useState(() => original?.partidas.map((_, i) => i) ?? [])
  const [inicio, cambiarInicio] = useState(original?.inicio ?? '')
  const proxima = useRef(filas.length)
  const [previa, calcular] = useState<Calculada>()
  const datos = previa || (!sucio ? original : undefined)
  const resumen = useRef<HTMLDivElement>(null)
  const formulario = useRef<HTMLFormElement>(null)
  const tituloPartidas = useRef<HTMLHeadingElement>(null)
  const agregada = useRef(false)
  const sugerencias = useRef(new Map<number, string>())
  const [error, indicar] = useState<{ campo: HTMLInputElement; mensaje: string }>()
  useEffect(() => {
    if (!error) return
    const { campo } = error
    const detalle = campo.closest('details')
    if (detalle) detalle.open = true
    campo.setAttribute('aria-invalid', 'true')
    campo.setAttribute('aria-describedby', 'error-ficha')
    campo.focus()
    campo.scrollIntoView({ block: 'center' })
    return () => {
      campo.removeAttribute('aria-invalid')
      campo.removeAttribute('aria-describedby')
    }
  }, [error])

  useEffect(() => {
    if (irAPartidas) {
      tituloPartidas.current?.focus({ preventScroll: true })
      tituloPartidas.current?.scrollIntoView({ block: 'start' })
    }
  }, [irAPartidas])

  useEffect(() => {
    if (previa) resumen.current?.scrollIntoView({ block: 'center' })
  }, [previa])
  useEffect(() => {
    if (agregada.current) {
      formulario.current?.querySelector<HTMLInputElement>('.ct-partida:last-of-type input')?.focus()
      agregada.current = false
    }
  }, [filas])

  function cambiar() {
    indicar(undefined)
    calcular(undefined)
    modificar()
  }
  function agregar() {
    sugerencias.current.set(proxima.current, siguienteCodigo(formulario.current!))
    agregada.current = true
    listar([...filas, proxima.current++])
    cambiar()
  }
  function eliminar(id: number) {
    if (!window.confirm('¿Quitar esta partida? El cambio se aplicará al guardar la obra.')) return
    listar(filas.filter((k) => k !== id))
    cambiar()
  }
  function procesar(previsualizar: boolean) {
    const form = formulario.current
    if (!form || solo || (desactualizado && !previsualizar)) return
    const invalido = form.querySelector<HTMLInputElement>('input:invalid')
    if (invalido) {
      if (invalido.name === 'corte') invalido.reportValidity()
      else indicar({ campo: invalido, mensaje: invalido.validationMessage })
      return
    }
    const obra = leerObra(form)
    const problema = problemaFicha(obra)
    if (problema) {
      const grupo = problema.fila === undefined ? form : form.querySelectorAll('.ct-partida')[problema.fila]
      const campo = grupo.querySelector<HTMLInputElement>('input[name="' + problema.campo + '"]')!
      indicar({ campo, mensaje: problema.mensaje })
      return
    }
    indicar(undefined)
    const sintetico = original ? undefined : new FormData(form).has('sintetico')
    const corte = form.querySelector<HTMLInputElement>('input[name="corte"]')?.value || undefined
    const cuenta = cuentaId()
    ejecutar(async () => {
      if (previsualizar) {
        const resultado = await gestionar<Calculada>('calcular', { obra })
        if (cuentaId() === cuenta && formulario.current === form) calcular(resultado)
      } else await guardar(obra, corte, sintetico)
    })
  }
  function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    procesar(false)
  }

  return (
    <>
      <div className="ct-titulo">
        <div>
          {original && (
            <p className="ct-meta">
              <span>Obra {original.id}</span>
              {original.sintetico && <span>Datos sintéticos</span>}
              {solo && <span>{original.archivada ? 'Archivada' : 'Solo lectura'}</span>}
            </p>
          )}
          <h1>{original?.nombre ?? 'Nueva obra'}</h1>
        </div>
        <button className="vbtn" onClick={volver}>
          <I name="ArrowLeft" />
          Volver a mis obras
        </button>
      </div>
      {original?.cchc && (
        <details className="b54-origen">
          <summary>Línea base CChC</summary>
          <LineaBase datos={original.cchc} />
        </details>
      )}
      <form
        ref={formulario}
        className="ct-pila"
        method="post"
        noValidate
        onChange={(e) => {
          // La fecha identifica la revisión y no interviene en el cálculo de la obra.
          if (e.target instanceof HTMLInputElement && e.target.name === 'corte') modificar()
          else cambiar()
        }}
        onSubmit={enviar}
      >
        {error && createPortal(
          <small role="alert" id="error-ficha" className="ct-atraso">{error.mensaje}</small>,
          error.campo.parentElement!
        )}
        <fieldset disabled={solo} className="ct-tarjeta ct-pila">
          <h2>Ficha y contrato</h2>
          {!original && (
            <label className="ct-check">
              <input type="checkbox" name="sintetico" />
              Obra de prueba con datos sintéticos. Quedará separada de las métricas reales de forma permanente.
            </label>
          )}
          <div className="ct-campos">
            <label className="ct-campo ct-doble">
              Nombre de obra
              <input
                name="nombre"
                required
                minLength={2}
                maxLength={100}
                defaultValue={original?.nombre}
              />
            </label>
            <label className="ct-campo">
              Ubicación
              <input name="ubicacion" maxLength={100} defaultValue={original?.ubicacion} />
            </label>
            <label className="ct-campo">
              Responsable
              <input name="responsable" maxLength={100} defaultValue={original?.responsable} />
            </label>
            <label className="ct-campo">
              Inicio
              <input
                type="date"
                name="inicio"
                required
                min="1900-01-01"
                max="2200-12-31"
                defaultValue={original?.inicio}
                onChange={(e) => cambiarInicio(e.target.value)}
              />
            </label>
            <label className="ct-campo">
              Término contractual
              <input
                type="date"
                name="termino"
                required
                min="1900-01-01"
                max="2200-12-31"
                defaultValue={original?.termino}
              />
            </label>
            <Entero moneda nombre="contrato" titulo="Venta neta (CLP)" valor={original?.contrato} />
            <Entero
              moneda
              nombre="generales"
              titulo="Gastos generales (CLP)"
              valor={original?.generales}
            />
          </div>
          {!solo && (
            <p>
              Usa cantidades enteras y montos sin IVA. El presupuesto incluye las partidas y los
              gastos generales.
            </p>
          )}
        </fieldset>
        <fieldset disabled={solo} className="ct-tarjeta">
          <div className="ct-juntos">
            <h2 ref={tituloPartidas} tabIndex={-1}>Partidas y programación</h2>
            {!solo && (
              <button
                type="button"
                disabled={filas.length >= 1000}
                className="vbtn"
                onClick={agregar}
              >
                <I name="Plus" />
                Agregar partida
              </button>
            )}
          </div>
          <p>
            Se cuentan días corridos. Cada partida empieza al inicio de la obra o al día siguiente
            de su última predecesora.
          </p>
          {filas.map((id, i) => (
            <Partida
              key={id}
              indice={i}
              sugerencia={sugerencias.current.get(id)}
              solo={solo}
              original={original?.partidas[id]}
              calculo={datos?.partidas[i]}
              eliminar={() => eliminar(id)}
            />
          ))}
          {!filas.length && <p className="ct-vacio">Sin partidas</p>}
          {!solo && (
            <FechaCorte
              obra={original}
              inicio={inicio}
              hayPartidas={filas.length > 0}
              modificar={modificar}
            />
          )}
        </fieldset>
        {datos && (
          <div ref={resumen} role="status">
            <ResumenObra datos={datos} previa={!!previa} />
          </div>
        )}
        {!solo && (
          <div className="ct-juntos ct-guardar">
            <p>
              {sucio
                ? 'Cambios sin guardar'
                : original
                  ? 'Revisión ' + original.revision
                  : 'Sin guardar'}
            </p>
            <div className="ct-acciones">
              <button type="button" className="vbtn" onClick={() => procesar(true)}>
                Calcular impacto
              </button>
              <button className="vbtn primary" disabled={desactualizado}>
                Guardar obra
              </button>
            </div>
          </div>
        )}
      </form>
      {original && <HistorialFicha obra={original} />}
    </>
  )
}

export function HistorialFicha({ obra }: { obra: Obra }) {
  if (!obra.historial.length) return null
  return (
    <section className="ct-tarjeta ct-grupo">
      <h2>Últimos cambios</h2>
      {obra.historial.map((h) => (
        <div key={h.revision} className="ct-cambio">
          <b>Revisión {h.revision}</b>
          <span>{cambios[h.accion]}</span>
          <span>{h.autor}</span>
          <span>
            {fecha(h.fecha, true)}, {h.fecha.slice(11)} UTC
          </span>
        </div>
      ))}
    </section>
  )
}
