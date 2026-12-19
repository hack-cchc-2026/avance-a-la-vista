import { useEffect, useRef, useState, type FormEvent } from 'react'
import { I } from './ui'
import { fecha, numero, pesos } from './formato'
import {
  gestionar,
  type Calculada,
  type Ejecutar,
  type Ficha,
  type Obra,
  type PartidaObra,
} from './carteraDatos'

const cambios = { guardar: 'Guardado', archivar: 'Archivo', restaurar: 'Restauración' }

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
  valor = 0,
  min = 0,
  max = 10 ** 12,
}: {
  nombre: string
  titulo: string
  valor?: number
  min?: number
  max?: number
}) {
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
      />
    </label>
  )
}

function Partida({
  indice,
  original,
  calculo,
  solo,
  eliminar,
}: {
  indice: number
  original?: PartidaObra
  calculo?: Calculada['partidas'][number]
  solo: boolean
  eliminar: () => void
}) {
  const [abierta, abrir] = useState(!original)
  const [codigo, cambiarCodigo] = useState(original?.codigo || '')
  const [actividad, cambiarActividad] = useState(original?.actividad || '')
  return (
    <details className="ct-partida" open={abierta} onToggle={(e) => abrir(e.currentTarget.open)}>
      <summary>
        <strong>
          {codigo || 'Partida ' + (indice + 1)}
          {actividad && ' · ' + actividad}
        </strong>
        <span>
          {calculo
            ? fecha(calculo.inicio, true) +
              ' → ' +
              fecha(calculo.fin, true) +
              (calculo.holgura ? ' · Holgura de ' + calculo.holgura + ' d' : ' · Crítica')
            : 'Por calcular'}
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
            defaultValue={original?.codigo}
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
        <Entero nombre="precio" titulo="Precio unitario · CLP" valor={original?.precio} />
        <Entero nombre="avance" titulo="Avance en unidades" valor={original?.avance} />
        <Entero nombre="dias" titulo="Duración en días" valor={original?.dias ?? 1} min={1} max={3650} />
        <Entero nombre="real" titulo="Costo real · CLP" valor={original?.real} />
        <Entero nombre="pendiente" titulo="Costo pendiente · CLP" valor={original?.pendiente} />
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
  desactualizado,
  original,
  solo,
  sucio,
  modificar,
  volver,
  ejecutar,
  guardar,
}: {
  desactualizado: boolean
  original?: Obra
  solo: boolean
  sucio: boolean
  modificar: () => void
  volver: () => void
  ejecutar: Ejecutar
  guardar: (f: Ficha) => Promise<void>
}) {
  const [filas, listar] = useState(() => original?.partidas.map((_, i) => i) ?? [])
  const proxima = useRef(filas.length)
  const [previa, calcular] = useState<Calculada>()
  const datos = previa || (!sucio ? original : undefined)
  const resumen = useRef<HTMLDivElement>(null)
  const formulario = useRef<HTMLFormElement>(null)
  const agregada = useRef(false)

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
    calcular(undefined)
    modificar()
  }
  function agregar() {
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
      const detalle = invalido.closest('details')
      if (detalle) detalle.open = true
      invalido.reportValidity()
      return
    }
    const obra = leerObra(form)
    ejecutar(async () => {
      if (previsualizar) calcular(await gestionar<Calculada>('calcular', { obra }))
      else await guardar(obra)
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
            <p>
              Obra {original.id} · Revisión {original.revision}
              {original.archivada ? ' · Archivada' : solo ? ' · Solo lectura' : ''}
            </p>
          )}
          <h1>{original?.nombre ?? 'Nueva obra'}</h1>
        </div>
        <button className="vbtn" onClick={volver}>
          <I name="ArrowLeft" />
          Volver a mis obras
        </button>
      </div>
      <form
        ref={formulario}
        className="ct-pila"
        method="post"
        noValidate
        onChange={cambiar}
        onSubmit={enviar}
      >
        <fieldset disabled={solo} className="ct-tarjeta ct-pila">
          <h2>Ficha y contrato</h2>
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
            <Entero nombre="contrato" titulo="Venta neta · CLP" valor={original?.contrato} />
            <Entero nombre="generales" titulo="Gastos generales · CLP" valor={original?.generales} />
          </div>
          {!solo && (
            <p>
              Usa cantidades enteras y montos sin IVA. El presupuesto incluye las partidas y los gastos
              generales.
            </p>
          )}
        </fieldset>
        <fieldset disabled={solo} className="ct-tarjeta">
          <div className="ct-juntos">
            <h2>Partidas y programación</h2>
            {!solo && (
              <button type="button" disabled={filas.length >= 1000} className="vbtn" onClick={agregar}>
                <I name="Plus" />
                Agregar partida
              </button>
            )}
          </div>
          <p>
            Se cuentan días corridos. Cada partida empieza al inicio de la obra o al día siguiente de su
            última predecesora.
          </p>
          {filas.map((id, i) => (
            <Partida
              key={id}
              indice={i}
              solo={solo}
              original={original?.partidas[id]}
              calculo={datos?.partidas[i]}
              eliminar={() => eliminar(id)}
            />
          ))}
          {!filas.length && <p className="ct-vacio">Sin partidas registradas.</p>}
        </fieldset>
        {datos && (
          <div ref={resumen} role="status">
            <ResumenObra datos={datos} previa={!!previa} />
          </div>
        )}
        {!solo && (
          <div className="ct-juntos ct-guardar">
            <p>
              {sucio ? 'Cambios sin guardar' : original ? 'Revisión ' + original.revision : 'Sin guardar'}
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
      {!!original?.historial.length && (
        <section className="ct-tarjeta ct-grupo">
          <h2>Últimos cambios</h2>
          {original.historial.map((h) => (
            <div key={h.revision} className="ct-cambio">
              <b>Revisión {h.revision}</b>
              <span>{cambios[h.accion]}</span>
              <span>{h.autor}</span>
              <span>
                {fecha(h.fecha, true)} · {h.fecha.slice(11)} UTC
              </span>
            </div>
          ))}
        </section>
      )}
    </>
  )
}
