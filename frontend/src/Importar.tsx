import { Nombre, Frente } from './Nombres'
import React, { useState, useEffect, useLayoutEffect, useRef } from 'react'
import { campos, type Panel } from './motor'
import type { Partida } from './tipos'
import {
  ejemplo,
  muestras,
  problemaLote,
  type Incidencia,
  type Cambio,
  type Previa,
  type Impacto,
} from './carga'
import { I } from './ui'
import { pesos, pesosConSigno, fecha, numero } from './formato'
import { nombreDotacion } from './propuesta'

type Acciones = {
  p: Panel
  archivos: File[]
  ocupado: boolean
  pre: Previa | null
  subir: (f: File[]) => void
  revisar: (f: File[]) => void
  editar: () => void
  descartar: () => void
  confirmar: () => void
  descargar: (id: string) => void
  seleccion: string
}
export const guardarBlob = (file: Blob, nombre: string) => {
  const url = URL.createObjectURL(file)
  const link = document.createElement('a')
  link.href = url
  link.download = nombre
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}
const plural = (n: number, t: string) => n + ' ' + t + (n === 1 ? '' : 's')
function Carga({ p, archivos, ocupado, subir, revisar, descargar, seleccion }: Acciones) {
  const input = useRef<HTMLInputElement>(null)
  const zona = useRef<HTMLButtonElement>(null)
  const [drag, setDrag] = useState(false)
  const [error, aviso] = useState('')
  const [muestra, cargarMuestra] = useState('')
  const consulta = useRef<AbortController | null>(null)
  const total = archivos.reduce((n, f) => n + f.size, 0)
  const bloqueado = ocupado || !!muestra || p.decision !== 'pendiente'
  const formatos = <span id="formatos-carga">CSV o Excel de una hoja, hasta 2 MB por archivo</span>
  useEffect(() => () => consulta.current?.abort(), [])
  async function usarMuestra(m: (typeof muestras)[number]) {
    if (bloqueado || consulta.current) return
    aviso('')
    cargarMuestra(m.texto)
    const peticion = new AbortController()
    consulta.current = peticion
    try {
      const lote = await ejemplo(
        m.archivos,
        AbortSignal.any([peticion.signal, AbortSignal.timeout(20000)]),
      )
      if (!peticion.signal.aborted) revisar(lote)
    } catch {
      if (!peticion.signal.aborted)
        aviso('No se pudo abrir el ejemplo. Comprueba el servidor local y vuelve a intentar.')
    } finally {
      consulta.current = null
      if (!peticion.signal.aborted) cargarMuestra('')
    }
  }
  function agregar(files: File[]) {
    if (bloqueado || !files.length) return
    const lote = [...archivos, ...files]
    const problema = problemaLote(lote)
    aviso(problema)
    if (!problema) subir(lote)
  }
  return (
    <>
      <div className="cabecera">
        <h1>Importar cambios</h1>
        <button className="vbtn" onClick={() => descargar('todas')}>
          <I name="Download" />
          Descargar plantilla
        </button>
      </div>
      <div className="carga-layout">
        <section className="sheet paquete">
          <div className="juntos">
            <h2>Archivos</h2>
            <span className="total-archivos" role="status" aria-atomic="true">
              {archivos.length ? archivos.length + ' de 5 archivos' : 'Hasta 5 archivos'}
            </span>
          </div>
          <input
            disabled={bloqueado}
            className="hidden"
            ref={input}
            type="file"
            aria-label="Adjuntar archivos"
            multiple
            accept=".csv,.xlsx"
            onChange={(e) => {
              agregar(Array.from(e.target.files ?? []))
              e.target.value = ''
            }}
          />
          <button
            id="agregar-archivos"
            type="button"
            ref={zona}
            className={'dropzone' + (drag ? ' drag' : '') + (archivos.length ? ' con-archivos' : '')}
            aria-label={archivos.length ? 'Agregar archivos' : 'Seleccionar archivos'}
            aria-describedby="formatos-carga limites-carga"
            disabled={bloqueado}
            onDragOver={(e) => {
              e.preventDefault()
              if (bloqueado || !e.dataTransfer.types.includes('Files')) return
              e.dataTransfer.dropEffect = 'copy'
              setDrag(true)
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDrag(false)
              agregar(Array.from(e.dataTransfer.files))
            }}
            onClick={() => input.current?.click()}
          >
            <span className="carga-icono" aria-hidden="true">
              <I name="Upload" size={24} />
            </span>
            {archivos.length ? (
              drag ? (
                'Suelta aquí tus archivos'
              ) : (
                'Agregar archivos'
              )
            ) : (
              <>
                <strong>{drag ? 'Suelta aquí tus archivos' : 'Arrastra tus archivos aquí'}</strong>
                {formatos}
                <span className="vbtn primary">Seleccionar archivos</span>
              </>
            )}
          </button>
          {error && (
            <p className="alerta" role="alert">
              {error}
            </p>
          )}
          {archivos.map((f, i) => (
            <div key={i} className="archivo">
              <span className="fileicon">
                <I name="FileSpreadsheet" size={21} />
              </span>
              <div>
                <b>{f.name}</b>
                <p>{f.size > 1000 ? numero(Math.ceil(f.size / 1000)) + ' kB' : f.size + ' bytes'}</p>
              </div>
              <button
                className="iconBtn"
                aria-label={'Descargar ' + f.name}
                onClick={() => guardarBlob(f, f.name)}
              >
                <I name="Download" size={16} />
              </button>
              <button
                className="iconBtn"
                aria-label={'Quitar ' + f.name}
                disabled={ocupado || !!muestra}
                onClick={() => {
                  aviso('')
                  if (i === archivos.length - 1) zona.current?.focus()
                  subir(archivos.filter((_, j) => i !== j))
                }}
              >
                <I name="X" />
              </button>
            </div>
          ))}
          <div className="reglas">
            {archivos.length > 0 && formatos}
            <p id="limites-carga">Hasta 4 MB y 200 filas en total. Usa una fila por partida.</p>
          </div>
          <details className="guia">
            <summary>
              Ver columnas y formato <I name="ChevronDown" size={16} />
            </summary>
            <p>
              Usa CSV en UTF-8 con coma o punto y coma, o XLSX de una hoja. Mantén el corte y la
              unidad de la plantilla si incluyes esas columnas.
            </p>
            <p>
              Escribe el código en <b>partida_id</b>. Completa al menos una medida con un número
              entero, sin fórmulas. Las celdas vacías conservan el valor actual.
            </p>
            <dl className="costos">
              {[
                ['avance', 'Cantidad física, en la unidad de la partida'],
                ['ac_clp', 'Costo real en pesos'],
                ['etc_clp', 'Costo pendiente en pesos'],
                [
                  'dias_restantes',
                  'De 1 a 730 días. Usa 0 para el cálculo automático. En ' + p.calculo.frente + ' deja la celda vacía.',
                ],
                ['respaldo', 'Referencia opcional de hasta 160 caracteres'],
              ].map(([k, s]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd><Nombre>{s}</Nombre></dd>
                </div>
              ))}
            </dl>
            <button className="linkbtn" onClick={() => descargar(seleccion)}>
              <I name="FileSpreadsheet" size={17} />
              Descargar plantilla de <Nombre>{seleccion}</Nombre>
            </button>
          </details>
          {archivos.length > 0 && (
            <div className="juntos carga-pie">
              <span>{numero(Math.ceil(total / 1000))} kB de 4 MB</span>
              <button
                className="vbtn primary"
                disabled={bloqueado}
                onClick={() => revisar(archivos)}
              >
                Ver vista previa <I name="ArrowRight" />
              </button>
            </div>
          )}
        </section>
        <aside className="stack">
          <section className="sheet ejemplos">
            <h2>Probar un ejemplo</h2>
            <p>Datos simulados en vista previa</p>
            {muestras.map((m) => (
              <button key={m.texto} disabled={bloqueado} onClick={() => void usarMuestra(m)}>
                <span>{m.texto}</span>
                <div>
                  <b>{m.nombre}</b>
                  <small>{muestra === m.texto ? 'Abriendo archivos…' : <Nombre>{m.descripcion}</Nombre>}</small>
                </div>
                <I name="ChevronRight" />
              </button>
            ))}
          </section>
          <section className="sheet cierre-carga">
            <h2>Cierre del {fecha(p.calculo.corte, true)}</h2>
            <dl>
              <dt>Dotación de <Frente /></dt>
              <dd>{nombreDotacion(p, p.activo.id)}</dd>
              <dt>Utilidad prevista</dt>
              <dd className="importe-carga">{pesos(p.activo.utilidad)}</dd>
              <dt>Entrega</dt>
              <dd>{fecha(p.activo.entrega, true)}</dd>
            </dl>
          </section>
        </aside>
      </div>
    </>
  )
}
function Incidencias({ errores = [], avisos = [] }: { errores?: Incidencia[]; avisos?: string[] }) {
  const error = errores.length > 0
  if (!error && !avisos.length) return null
  return (
    <details className={'incidencias ' + (error ? 'fallos' : '')} open={error || undefined}>
      <summary>
        <I name={error ? 'CircleX' : 'TriangleAlert'} size={18} />
        {error
          ? errores.length + (errores.length === 1 ? ' error' : ' errores') + ' por corregir'
          : plural(avisos.length, 'aviso')}
        <I name="ChevronDown" size={16} />
      </summary>
      {errores.map((i, j) => (
        <div key={j}>
          <b>
            {i.archivo}
            {i.fila > 0 ? ', fila ' + i.fila : ''}
          </b>
          <p><Nombre>{i.detalle}</Nombre></p>
        </div>
      ))}
      {avisos.map((texto, j) => (
        <div key={j}>
          <p><Nombre>{texto}</Nombre></p>
        </div>
      ))}
    </details>
  )
}

function efectoPlazo(n: number) {
  if (n === 0) return 'Sin cambio'
  return (n > 0 ? '+' : '−') + plural(Math.abs(n), 'día')
}

function ImpactoCierre({ p, impacto }: { p: Panel; impacto: Impacto }) {
  const { antes: a, despues: b } = impacto
  const comparacion: [string, string, string, boolean?][] = [
    ['Utilidad prevista', pesos(a.utilidad), pesos(b.utilidad), impacto.utilidad > 0],
    ['Costo final', pesos(a.costo), pesos(b.costo)],
    ['Entrega de obra', fecha(a.entrega, true), fecha(b.entrega, true), impacto.dias < 0],
    ['Valor ganado', pesos(a.ev), pesos(b.ev)],
    ['Costo real', pesos(a.ac), pesos(b.ac)],
    ['Costo pendiente', pesos(a.etc), pesos(b.etc)],
    ['Partidas críticas', a.criticas.join(', ') || '—', b.criticas.join(', ') || '—'],
    ['Dotación activa', nombreDotacion(p, a.id), nombreDotacion(p, b.id)],
    ['Dotación sugerida', nombreDotacion(p, a.optima), nombreDotacion(p, b.optima)],
  ]
  const costos = [
    { nombre: 'Costos directos', valor: impacto.directo },
    { nombre: 'Refuerzo', valor: impacto.refuerzo },
    { nombre: 'Extensión', valor: impacto.extension },
  ]
  const incrementos = costos.every((c) => c.valor >= 0) && costos.some((c) => c.valor > 0)
  const celda = (valor: string) =>
    valor.includes('$') ? <span className="importe-carga">{valor}</span> : <Nombre>{valor}</Nombre>
  return (
    <div className="sheet impacto">
      <div className="juntos">
        <h2>Impacto en el cierre</h2>
        <span className="etiqueta">CLP sin IVA</span>
      </div>
      <div className="duo">
        <div>
          <span>Variación de utilidad</span>
          <strong
            className={
              'importe-carga' +
              (impacto.utilidad > 0 ? ' ganancia' : impacto.utilidad === 0 ? ' neutra' : '')
            }
          >
            {pesosConSigno(impacto.utilidad)}
          </strong>
        </div>
        <div>
          <span>Cambio de plazo</span>
          <strong>{efectoPlazo(impacto.dias)}</strong>
        </div>
      </div>
      <div className="desglose">
        <div aria-hidden="true" className="barra-costos" hidden={!incrementos}>
          {costos.map(({ nombre, valor }) => (
            <i
              key={nombre}
              style={{ flex: Math.max(0, valor), display: valor === 0 ? 'none' : undefined }}
            />
          ))}
        </div>
        {costos.map(({ nombre, valor }) => (
          <div key={nombre}>
            {nombre}
            <b>{pesosConSigno(valor)}</b>
          </div>
        ))}
      </div>
      {b.id !== b.optima && (
        <p className="alerta">
          Se mantiene la dotación de {nombreDotacion(p, b.id)}. Antes de aprobar, revisa la opción
          de {nombreDotacion(p, b.optima)}.
        </p>
      )}
      <table className="comparar">
        <thead>
          <tr>
            <th>Indicador</th>
            <th>Antes</th>
            <th>Después</th>
          </tr>
        </thead>
        <tbody>
          {comparacion.map(([k, x, y, mejora]) => (
            <tr key={k} className={mejora !== undefined ? 'fuerte' : ''}>
              <th scope="row">{k}</th>
              <td>{celda(x)}</td>
              <td className={x === y ? '' : mejora ? 'cambio-real mejora' : 'cambio-real'}>
                {celda(y)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function FilaCambio({
  cambio,
  partida,
  vigente,
}: {
  cambio: Cambio
  partida?: Partida
  vigente: boolean
}) {
  const { campo, antes, despues } = cambio
  const moneda = campo.endsWith('_clp')
  function mostrar(n: number | null, origen = false) {
    if (n === null) {
      if (origen && vigente && partida?.dias_restantes != null)
        return partida.dias_restantes + ' d (automático)'
      return 'Automática'
    }
    if (moneda) return pesos(n)
    return numero(n) + ' ' + (campo === 'avance' ? (partida?.unidad ?? '') : 'd')
  }
  return (
    <div className="cambio">
      <small>{campos[campo]}</small>
      <span className={moneda ? 'importe-carga' : undefined}>
        {mostrar(antes, true)} <I name="ArrowRight" size={14} />
        <span className="sr-only">a</span> <b>{mostrar(despues)}</b>
      </span>
    </div>
  )
}

type PropsRevision = { a: Acciones; v: Previa }

function Confirmacion({ a, v }: PropsRevision) {
  const [ahora, reloj] = useState(Date.now)
  const teniaFoco = useRef(false)
  const reintento = useRef<HTMLButtonElement>(null)
  const descartar = useRef<HTMLButtonElement>(null)
  const tiempo = Math.max(0, Math.ceil((v.vence - ahora) / 1000))
  const vieja = a.p.version !== v.version
  const cerrado = a.p.decision !== 'pendiente'
  const ok =
    !!v.token &&
    !!v.impacto &&
    v.filas.length > 0 &&
    !v.errores.length &&
    tiempo > 0 &&
    !vieja &&
    !cerrado
  const respaldos = Object.values(a.p.respaldos).filter(Boolean).length

  useEffect(() => {
    if (!ok) return
    const actualizar = () => reloj(Date.now())
    actualizar()
    const id = setInterval(actualizar, 1000)
    document.addEventListener('visibilitychange', actualizar)
    return () => {
      clearInterval(id)
      document.removeEventListener('visibilitychange', actualizar)
    }
  }, [ok, v.vence])

  useLayoutEffect(() => {
    if (!ok && teniaFoco.current && !a.ocupado) {
      teniaFoco.current = false
      const destino = reintento.current ?? descartar.current
      destino?.focus()
    }
  }, [ok, a.ocupado])

  function confirmar() {
    if (!ok || a.ocupado) return
    if (Date.now() >= v.vence) {
      reloj(Date.now())
      return
    }
    a.confirmar()
  }

  return (
    <section className="sheet confirmar" aria-label="Confirmación de la carga">
      {cerrado ? (
        <p role="alert" className="alerta">
          Ya hay una decisión. Inicia otro ensayo.
        </p>
      ) : vieja || (!!v.token && !tiempo) ? (
        <>
          <p role="alert" className="alerta">
            {vieja ? 'El cierre cambió en otra pestaña o vista.' : 'Venció la vista previa.'} Conservamos
            los archivos. Vuelve a revisar el cierre vigente.
          </p>
          <button
            id="reintentar-carga"
            ref={reintento}
            disabled={a.ocupado}
            className="vbtn dark"
            onClick={() => a.revisar(a.archivos)}
          >
            Volver a revisar
          </button>
        </>
      ) : ok && v.impacto ? (
        <>
          <div className="juntos">
            <b id="vence-carga">Vence en</b>
            <span role="timer" aria-labelledby="vence-carga" aria-live="off" className="renglon">
              <I name="Timer" size={16} />
              {Math.floor(tiempo / 60)}:{String(tiempo % 60).padStart(2, '0')} min
            </span>
          </div>
          <dl className="resultado-carga">
            <div>
              <dt>Utilidad prevista</dt>
              <dd className="importe-carga">{pesos(v.impacto.despues.utilidad)}</dd>
            </div>
            <div>
              <dt>Entrega de obra</dt>
              <dd>{fecha(v.impacto.despues.entrega, true)}</dd>
            </div>
          </dl>
          <Incidencias avisos={v.avisos} />
          <p>
            {respaldos > 0 &&
              (respaldos === 1
                ? 'Se reiniciará 1 respaldo. '
                : 'Se reiniciarán ' + respaldos + ' respaldos. ')}
            Al aplicar los cambios se actualiza el cierre. La aprobación de jefatura queda pendiente.
          </p>
        </>
      ) : null}
      <div className="confirma-row">
        <button ref={descartar} className="vbtn" disabled={a.ocupado} onClick={a.descartar}>
          Descartar
        </button>
        <button
          className="vbtn primary"
          disabled={!ok || a.ocupado}
          onFocus={() => {
            teniaFoco.current = true
          }}
          onBlur={(e) => {
            // Al deshabilitar el botón, algunos navegadores envían el foco al documento.
            if (!e.currentTarget.disabled) teniaFoco.current = false
          }}
          onClick={confirmar}
        >
          Aplicar al cierre <I name="Check" size={17} />
        </button>
      </div>
    </section>
  )
}

function Revision({ a, v }: PropsRevision) {
  const hayErrores = v.errores.length > 0
  const cambios = v.filas.length > 0
  const partidas = new Map(a.p.partidas.map((p) => [p.id, p]))
  return (
    <>
      <div className="cabecera">
        <div>
          <div className="renglon">
            <h1>Vista previa</h1>
            <span className="etiqueta naranja">Sin aplicar</span>
          </div>
          <p>
            {plural(v.leidas, 'fila')} {v.leidas === 1 ? 'leída' : 'leídas'} en{' '}
            {plural(a.archivos.length, 'archivo')}
          </p>
        </div>
        <button className="vbtn" disabled={a.ocupado} onClick={a.editar}>
          <I name="ArrowLeft" size={16} />
          Editar archivos
        </button>
      </div>
      <div className="carga-layout">
        <div className="stack">
          {hayErrores ? (
            <section className="sheet paquete">
              <h2>La carga está bloqueada</h2>
              <p>
                Corrige las filas indicadas y vuelve a cargar los archivos. El cierre permanece intacto.
              </p>
              <Incidencias errores={v.errores} />
            </section>
          ) : !cambios || !v.impacto ? (
            <section className="sheet empty">
              <I name="CircleCheck" size={34} />
              <h2>Sin cambios</h2>
              <p>Los archivos coinciden con el cierre revisado.</p>
            </section>
          ) : (
            <ImpactoCierre p={a.p} impacto={v.impacto} />
          )}
        </div>
        <aside className="stack lado-revision">
          <section className="sheet detalle-lote">
            <div className="juntos">
              <h2>{cambios ? 'Cambios por partida' : 'Archivos revisados'}</h2>
              {cambios && <span className="etiqueta">{plural(v.filas.length, 'partida')}</span>}
            </div>
            <div className="filas-cambio" data-corto={v.filas.length <= 3 && v.filas.length > 0}>
              {v.filas.map((r) => (
                <details key={r.id} open={v.filas.length <= 3}>
                  <summary>
                    <b><Nombre>{r.id}</Nombre></b>
                    <span>
                      {r.archivo}, fila {r.fila}
                    </span>
                    <I name="ChevronDown" size={16} />
                  </summary>
                  {r.cambios.map((cambio) => (
                    <FilaCambio
                      key={cambio.campo}
                      cambio={cambio}
                      vigente={v.version === a.p.version}
                      partida={partidas.get(r.id)}
                    />
                  ))}
                  <p className="respaldo-carga">
                    <I name="FileStack" size={14} />
                    {r.respaldo}
                  </p>
                </details>
              ))}
              {!cambios &&
                a.archivos.map((x, i) => (
                  <div className="renglon nom-archivo" key={i}>
                    <I name="FileSpreadsheet" />
                    {x.name}
                  </div>
                ))}
            </div>
            {hayErrores && <Incidencias avisos={v.avisos} />}
          </section>
          <Confirmacion a={a} v={v} />
        </aside>
      </div>
    </>
  )
}
export function Importar(a: Acciones) {
  return a.pre ? <Revision a={a} v={a.pre} key={a.pre.vence} /> : <Carga {...a} />
}
