import { Nombre } from './Nombres'
import React, { useState } from 'react'
import { fecha, numero, pesos } from './formato'
import { I } from './ui'
import type { Panel, Accion } from './motor'
import type { Partida } from './tipos'
import './promesas.css'

const roles = ['Administración', 'Terreno', 'Dirección', 'Bodega'] as const
type Condiciones = {
  partida: string
  rol: (typeof roles)[number]
  responsable: string
  necesidad: string
  meta: string
  equipo_plan: number
  equipo_confirmado: number
  presupuesto_clp: number
  rendimiento_previo: number
  pedido_confirmado: boolean
  bloqueo: boolean
  evidencia: string
}
type Acta = { id: string; aceptacion: string; acta: string; verificador: string }
export type AccionPromesa =
  | ({ accion: 'prometer' } & Condiciones)
  | ({ accion: 'verificar_promesa' } & Acta)
export type Promesa = Condiciones & {
  id: string
  obra_id: string
  emision: string
  cantidad: number
  unidad: string
  version_base: number
  version_emision: number
  fin_motor: string
  indice: number | null
  modelo?: string
  aviso?: string
  version_cierre: number | null
  resultado: (Acta & { partida: string; meta: string; plazo: 0 | 1; atraso: number }) | null
}
type Props = { p: Panel; accion: (a: Accion) => Promise<boolean>; ocupado: boolean }
const unidad = (u: string) => ({ m2: 'm²', m3: 'm³' })[u] ?? u
const dato = (f: FormData, nombre: string) => String(f.get(nombre) ?? '').trim()
const referencia = { required: true, minLength: 2, maxLength: 120 }
const personas = { type: 'number', inputMode: 'numeric', min: 1, max: 500, required: true } as const

function Condicion({ nombre, texto }: { nombre: string; texto: string }) {
  return (
    <label>
      {texto}
      <select name={nombre} defaultValue="" required>
        <option value="" disabled>
          Seleccionar
        </option>
        <option value="si">Sí</option>
        <option value="no">No</option>
      </select>
    </label>
  )
}

function enfocar(id: string) {
  requestAnimationFrame(() => {
    const destino = document.getElementById(id)
    destino?.focus({ preventScroll: true })
    destino?.scrollIntoView({ block: 'start' })
  })
}

function Registro({
  p,
  ocupada,
  partida,
  accion,
}: {
  p: Panel
  ocupada: boolean
  partida: Partida
  accion: Props['accion']
}) {
  const [version, revisar] = useState(p.version)
  const [inicio, elegirInicio] = useState('')
  const [meta, elegirMeta] = useState('')
  const [plan, fijarPlan] = useState(partida.id === 'P165' ? String(p.activo.personas) : '')
  const idTope = React.useId()
  const [importe, mostrarImporte] = useState<string>()
  const valorTope = importe ?? String(partida.etc || '')
  const tope = Number(valorTope)
  const fechasInvalidas = (!!inicio && inicio <= p.calculo.corte) || (!!meta && meta <= inicio)
  async function guardar(evento: React.FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (ocupada || p.version !== version || fechasInvalidas) return
    const f = new FormData(evento.currentTarget)
    const registrado = await accion({
      accion: 'prometer',
      partida: partida.id,
      responsable: dato(f, 'responsable'),
      rol: dato(f, 'rol') as Condiciones['rol'],
      necesidad: inicio,
      meta,
      equipo_plan: Number(plan),
      equipo_confirmado: Number(dato(f, 'equipo_confirmado')),
      rendimiento_previo: Number(dato(f, 'rendimiento_previo').replace(',', '.')),
      presupuesto_clp: tope,
      pedido_confirmado: dato(f, 'pedido_confirmado') === 'si',
      bloqueo: dato(f, 'bloqueo') === 'si',
      evidencia: dato(f, 'evidencia'),
    })
    if (registrado) enfocar('pm-seguimiento')
  }
  return (
    <form className="pm-form" onSubmit={guardar} autoComplete="off">
      <p className="pm-contexto">
        <span>{partida.zona}</span>
        <span>
          Avance{' '}
          <b>
            {numero(partida.avance)} de {numero(partida.total)} {unidad(partida.unidad)}
          </b>
        </span>
      </p>
      <fieldset className="pm-campos" disabled={ocupada}>
        <label>
          Código del responsable
          <input name="responsable" {...referencia} />
        </label>
        <label>
          Rol
          <select name="rol">
            {roles.map((rol) => (
              <option key={rol}>{rol}</option>
            ))}
          </select>
        </label>
        <label>
          Inicio previsto
          <input
            type="date"
            name="necesidad"
            min={p.calculo.corte}
            required
            value={inicio}
            onChange={(e) => elegirInicio(e.target.value)}
          />
        </label>
        <label>
          Fecha comprometida
          <input
            type="date"
            name="meta"
            min={inicio || p.calculo.corte}
            required
            value={meta}
            onChange={(e) => elegirMeta(e.target.value)}
          />
        </label>
        {fechasInvalidas && (
          <p className="pm-ancho pm-alerta" role="alert">
            {inicio <= p.calculo.corte
              ? 'Elige un inicio posterior al ' + fecha(p.calculo.corte, true) + '.'
              : 'La fecha comprometida debe ser posterior al inicio.'}
          </p>
        )}
        <label>
          Personas previstas
          <input
            {...personas}
            name="equipo_plan"
            value={plan}
            onChange={(e) => fijarPlan(e.target.value)}
          />
        </label>
        <label>
          Personas confirmadas
          <input {...personas} name="equipo_confirmado" max={Number(plan) || 500} />
        </label>
        <label>
          Rendimiento previo ({unidad(partida.unidad)}/HH)
          <input
            name="rendimiento_previo"
            inputMode="decimal"
            required
            pattern="[0-9]+([.,][0-9]+)?"
            title="Ingresa unidades por hora-persona, con coma o punto decimal."
          />
        </label>
        <label>
          Tope de costo (CLP)
          <input
            type="number"
            name="presupuesto_clp"
            aria-describedby={idTope}
            inputMode="numeric"
            min={1}
            max={1e12}
            value={valorTope}
            onChange={(e) => mostrarImporte(e.currentTarget.value)}
            required
          />
        </label>
        <small id={idTope} className="pm-importe">
          {Number.isInteger(tope) && tope >= 1 && tope <= 1e12 && pesos(tope)}
        </small>
        <Condicion nombre="pedido_confirmado" texto="¿Pedido confirmado?" />
        <Condicion nombre="bloqueo" texto="¿Hay restricciones?" />
        <label className="pm-ancho">
          Código del respaldo
          <input name="evidencia" {...referencia} />
        </label>
      </fieldset>
      {version !== p.version && (
        <div className="pm-cambio" role="alert">
          <p>
            El cierre cambió. Revisa el avance, la dotación y el tope de costo
            antes de guardar.
          </p>
          <button type="button" className="vbtn" disabled={ocupada} onClick={() => revisar(p.version)}>
            Usar cierre actual
          </button>
        </div>
      )}
      <div className="pm-fin">
        <p>Una vez registrada, la promesa no se puede editar.</p>
        <button className="vbtn primary" disabled={ocupada || version !== p.version || fechasInvalidas}>
          Registrar y evaluar
          <I name="ArrowRight" size={16} />
        </button>
      </div>
    </form>
  )
}

function Verificacion({ promesa, accion, ocupado }: Omit<Props, 'p'> & { promesa: Promesa }) {
  const r = promesa.resultado
  async function cerrar(evento: React.FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (ocupado || r) return
    const f = new FormData(evento.currentTarget)
    const ok = await accion({
      accion: 'verificar_promesa',
      id: promesa.id,
      aceptacion: dato(f, 'aceptacion'),
      acta: dato(f, 'acta'),
      verificador: dato(f, 'verificador'),
    })
    if (ok) enfocar('pm-resultado-' + promesa.id)
  }
  if (r)
    return (
      <div
        id={'pm-resultado-' + promesa.id}
        role="status"
        tabIndex={-1}
        className={'pm-resultado ' + (r.plazo ? 'pm-cumple' : 'pm-tarde')}
      >
        <strong>Aceptación el {fecha(r.aceptacion, true)}</strong>
        <span>
          {r.atraso === 0
            ? 'En la fecha comprometida'
            : r.atraso < 0
              ? 'Antes de la fecha comprometida'
              : r.atraso === 1
                ? '1 día de atraso'
                : r.atraso + ' días de atraso'}
        </span>
        <span>
          Acta {r.acta} verificada por {r.verificador}
        </span>
      </div>
    )
  return (
    <details>
      <summary>
        <I name="ClipboardCheck" size={17} />
        Verificar con acta
        <I name="ChevronDown" size={17} />
      </summary>
      <form onSubmit={cerrar} autoComplete="off">
        <fieldset className="pm-campos" disabled={ocupado}>
          <label className="pm-ancho">
            Fecha de aceptación del saldo completo
            <input type="date" name="aceptacion" required min={promesa.necesidad} />
          </label>
          <label>
            Referencia del acta
            <input name="acta" {...referencia} />
          </label>
          <label>
            Verificado por
            <input name="verificador" {...referencia} />
          </label>
          <p className="pm-ancho">
            Se guardará la referencia del acta. El resultado no se podrá cambiar.
          </p>
          <button className="pm-ancho vbtn dark">Confirmar resultado definitivo</button>
        </fieldset>
      </form>
    </details>
  )
}

function Ficha({ promesa: t, accion, ocupado }: Omit<Props, 'p'> & { promesa: Promesa }) {
  const r = t.resultado
  return (
    <article className="pm-ficha" id={'pm-ficha-' + t.id} tabIndex={-1}>
      <div className="pm-fila">
        <h3>
          {numero(t.cantidad)} {unidad(t.unidad)} en <Nombre>{t.partida}</Nombre>
        </h3>
        <span className={'etiqueta ' + (!r ? '' : r.plazo ? 'verde' : 'naranja')}>
          {!r ? 'Pendiente de acta' : r.plazo ? 'En plazo' : 'Fuera de plazo'}
        </span>
      </div>
      <p>
        {t.responsable} ({t.rol})
      </p>
      <dl className="pm-fechas">
        <div>
          <dt>Fecha comprometida</dt>
          <dd>{fecha(t.meta, true)}</dd>
        </div>
        <div>
          <dt>Fin previsto al registrar</dt>
          <dd>{fecha(t.fin_motor, true)}</dd>
        </div>
      </dl>
      {t.indice != null ? (
        <div className="pm-indice">
          <div className="pm-fila">
            <b>Índice experimental de plazo</b>
            <strong className="numero">{t.indice.toFixed(1).replace('.', ',')} / 100</strong>
          </div>
          <p>
            Estimación con datos simulados. Los valores bajos pueden sobreestimar el
            cumplimiento. No autoriza acciones.
          </p>
        </div>
      ) : (
        t.aviso && <p className="pm-indice">Sin estimación de plazo. {t.aviso}</p>
      )}
      <details>
        <summary>
          <I name="LockKeyhole" size={16} />
          Condiciones originales
          <I name="ChevronDown" size={17} />
        </summary>
        <dl className="pm-datos">
          <div>
            <dt>Emisión</dt>
            <dd>{fecha(t.emision, true)}</dd>
          </div>
          <div>
            <dt>Revisiones</dt>
            <dd>
              Base {t.version_base}, emisión {t.version_emision}
              {t.version_cierre != null && ', cierre ' + t.version_cierre}
            </dd>
          </div>
          {t.indice != null && t.modelo && (
            <div>
              <dt>Modelo de plazo</dt>
              <dd>{t.modelo}</dd>
            </div>
          )}
          <div>
            <dt>Inicio previsto</dt>
            <dd>{fecha(t.necesidad, true)}</dd>
          </div>
          <div>
            <dt>Personas confirmadas</dt>
            <dd>
              {t.equipo_confirmado} de {t.equipo_plan}
            </dd>
          </div>
          <div>
            <dt>Rendimiento previo</dt>
            <dd>
              {String(t.rendimiento_previo).replace('.', ',')} {unidad(t.unidad)}/HH
            </dd>
          </div>
          <div>
            <dt>Tope de costo</dt>
            <dd className="numero">{pesos(t.presupuesto_clp)}</dd>
          </div>
          <div>
            <dt>Pedido confirmado</dt>
            <dd>{t.pedido_confirmado ? 'Sí' : 'No'}</dd>
          </div>
          <div>
            <dt>Restricciones</dt>
            <dd>{t.bloqueo ? 'Sí' : 'No'}</dd>
          </div>
          <div>
            <dt>Evidencia</dt>
            <dd>{t.evidencia}</dd>
          </div>
        </dl>
      </details>
      <Verificacion promesa={t} accion={accion} ocupado={ocupado} />
    </article>
  )
}

export function Promesas({ p, accion, ocupado }: Props) {
  const abiertas = p.promesas.filter((t) => !t.resultado)
  const pendientes = new Set(abiertas.map((t) => t.partida))
  const opciones = p.partidas.filter((r) => r.avance < r.total && !pendientes.has(r.id))
  const [codigo, elegir] = useState('P165')
  const partida = opciones.find((r) => r.id === codigo)
  const exportable = p.promesas.some((t) => t.resultado && t.unidad === 'm2')
  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Promesas de obra</h1>
        </div>
      </div>
      <div className={'pm-page' + (partida ? '' : ' pm-sin-alta')}>
        <section className="sheet pm-formulario">
          <div className="pm-fila">
            <h2>Registrar promesa</h2>
            {!!p.promesas.length && partida && (
              <button className="linkbtn pm-ir" onClick={() => enfocar('pm-seguimiento')}>
                Ver seguimiento <I name="ArrowDown" size={16} />
              </button>
            )}
          </div>
          {opciones.length ? (
            <>
              <p>Incluye todo el trabajo pendiente de la partida.</p>
              <label>
                Partida
                <select
                  name="partida"
                  value={partida?.id ?? ''}
                  onChange={(e) => elegir(e.target.value)}
                  disabled={ocupado}
                >
                  <option value="" disabled>
                    Selecciona una partida abierta
                  </option>
                  {opciones.map((r) => (
                    <option value={r.id} key={r.id}>
                      <Nombre>{r.id}</Nombre>
                    </option>
                  ))}
                </select>
              </label>
              {partida && (
                <Registro key={partida.id} partida={partida} p={p} ocupada={ocupado} accion={accion} />
              )}
            </>
          ) : (
            <p>Todas las partidas están terminadas o tienen una promesa pendiente.</p>
          )}
          {!partida && abiertas.length > 0 && (
            <div className="pm-pendientes">
              <h3>Pendientes de acta</h3>
              {abiertas.map((t) => (
                <button key={t.id} onClick={() => enfocar('pm-ficha-' + t.id)}>
                  <span>
                    {numero(t.cantidad)} {unidad(t.unidad)} en <Nombre>{t.partida}</Nombre>
                  </span>
                  <span>Meta {fecha(t.meta, true)}</span>
                  <I name="ChevronRight" size={16} />
                </button>
              ))}
            </div>
          )}
        </section>
        <section className="sheet pm-historia">
          <div className="pm-titulo">
            <h2 tabIndex={-1} id="pm-seguimiento">
              Cumplimiento de plazos
            </h2>
            {!p.promesas.length && (
              <p>Sin promesas registradas</p>
            )}
          </div>
          {p.promesas.map((t) => <Ficha key={t.id} promesa={t} accion={accion} ocupado={ocupado} />)}
          {exportable && (
            <div className="pm-exportar">
              <a className="linkbtn" href="/api/promesas/ejemplos" download="promesas-verificadas.json">
                <I name="Download" size={17} />
                Descargar casos verificados en m²
              </a>
            </div>
          )}
        </section>
      </div>
    </>
  )
}
