import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { Acta, Correccion, FuenteCorreccion, Vista } from './AgentesObraDatos'
import { fecha, numero, pesos } from './formato'
import { I } from './ui'

type Acciones = {
  v: Vista
  enviar: (evento: FormEvent<HTMLFormElement>) => void
}
type Props = Acciones & {
  turno?: number
  unidad: string
  editar: () => void
  volver: () => void
  actas: () => void
}

// SQLite registra instantes UTC. Las fechas de corte, en cambio, son días civiles.
function fechaRegistro(instante: string) {
  return new Date(instante.replace(' ', 'T') + 'Z').toLocaleDateString('es-CL', {
    day: 'numeric', month: 'short', year: 'numeric',
  })
}

export function FormatoRespuesta({ v, enviar }: Acciones) {
  const formato = v.preferencia?.formato
  return (
    <details className="ao-formato">
      <summary>
        <I name="Settings2" size={16} /> Formato de respuesta ({formato || 'predeterminado'})
      </summary>
      <small>
        Solo se aplica a tus consultas de {v.partida} en esta obra.
        {v.preferencia && ' Vence el ' + fechaRegistro(v.preferencia.vence) + '.'}
      </small>
      <form data-accion="preferencia" className="ao-acciones" onSubmit={enviar}>
        <button className="vbtn" name="formato" value="breve" aria-pressed={formato === 'breve'}>
          Breve
        </button>
        <button className="vbtn" name="formato" value="detallado" aria-pressed={formato === 'detallado'}>
          Detallado
        </button>
        {formato && <button className="linkbtn" name="formato" value="">Borrar preferencia</button>}
      </form>
    </details>
  )
}

const motivos = { fuente_omitida: 'Fuente omitida', interpretacion: 'Interpretación incorrecta' }
const estados = {
  privada: 'Privada',
  en_revision: 'En revisión',
  validada: 'Validada',
  rechazada: 'Rechazada',
  revocada: 'Validación revocada',
  obsoleta: 'Sin vigencia',
  conflicto: 'Fuentes en conflicto',
}
const campos: Record<string, string> = {
  personal: 'Dotación confirmada',
  avance: 'Avance registrado',
  declarado: 'Avance declarado',
  instalado: 'Avance instalado',
  validado: 'Avance validado',
  aceptado: 'Avance aceptado',
  facturado: 'Avance facturado',
  pagado: 'Avance pagado',
  dias_restantes: 'Días restantes',
  ac_clp: 'Costo real',
  etc_clp: 'Costo pendiente',
  placa: 'Reposición de placa',
  suministro: 'Suministro',
}
function dato(f: FuenteCorreccion, unidad: string) {
  const unidades: Record<string, string> = {
    avance: unidad, declarado: unidad, instalado: unidad, validado: unidad,
    aceptado: unidad, facturado: unidad, pagado: unidad, personal: 'personas',
  }
  const valor = typeof f.valor === 'string'
    ? f.valor
    : f.campo.endsWith('_clp') ? pesos(f.valor) : numero(f.valor)
  return [campos[f.campo] || f.campo, valor, unidades[f.campo]].filter(Boolean).join(' ')
}

function Respaldo({ v, fuente, unidad }: { v: Vista; fuente: FuenteCorreccion; unidad: string }) {
  const acta = v.registros.find((r): r is Acta => r.tipo === 'acta' && r.id === fuente.acta)
  const fragmento = acta?.fragmentos[fuente.ref]
  return (
    <blockquote>
      <small>Acta #{fuente.acta}, {fuente.ref} del {fecha(fuente.corte, true)}</small>
      <p><b>{dato(fuente, unidad)}</b></p>
      {fragmento && <p>{fragmento.texto}</p>}
    </blockquote>
  )
}

function Propuesta({ v, turno, unidad, editar, enviar, volver, actas }: Props) {
  const titulo = useRef<HTMLHeadingElement>(null)
  useEffect(() => titulo.current?.focus(), [])
  const respuesta = v.chat.find((t) => t.id === turno)
  const original = respuesta?.conclusion || ''
  const [texto, cambiar] = useState(original)
  const [seleccion, marcar] = useState('')
  const [elegida, seleccionar] = useState('')
  const fuente = elegida ? v.fuentesCorreccion[Number(elegida)] : undefined
  const literal = texto.trim()
  const largo = Array.from(literal).length
  const valida = largo >= 2 && largo <= 600 && original.includes(literal)
  function recortar(fragmento: string) {
    cambiar(fragmento)
    marcar('')
    editar()
  }
  return (
    <form className="ao-propuesta" data-accion="corregir" onSubmit={enviar} onChange={editar}>
      <h3 ref={titulo} tabIndex={-1}>{respuesta?.pregunta}</h3>
      {v.fuentesCorreccion.length === 0 ? (
        <>
          <p>Falta un hecho de acta vigente que respalde la corrección de esta partida.</p>
          <button type="button" className="vbtn" onClick={actas}>Revisar actas</button>
        </>
      ) : (
        <>
          <input type="hidden" name="turno" value={turno} />
          <label className="ct-campo">
            Afirmación que quieres corregir
            <textarea
              name="afirmacion"
              rows={4}
              value={texto}
              onChange={(e) => cambiar(e.target.value)}
              onSelect={({ currentTarget: campo }) => {
                marcar(campo.value.slice(campo.selectionStart, campo.selectionEnd).trim())
              }}
              required
              aria-invalid={!valida}
              aria-describedby="ao-literal"
            />
          </label>
          <div className="ao-linea">
            <small id="ao-literal" role="status">
              {valida ? 'Selecciona la parte que quieres corregir o elimina el resto del texto.'
                : 'Usa un fragmento literal de la respuesta de 2 a 600 caracteres.'}
            </small>
            {seleccion && seleccion !== literal && (
              <button type="button" className="linkbtn" onClick={() => recortar(seleccion)}>
                Usar selección
              </button>
            )}
            {texto !== original && (
              <button type="button" className="linkbtn" onClick={() => recortar(original)}>
                Restaurar texto
              </button>
            )}
          </div>
          <label className="ct-campo">
            Motivo
            <select name="motivo" required defaultValue="">
              <option value="" disabled>Elige el motivo</option>
              {Object.entries(motivos).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
            </select>
          </label>
          <label className="ct-campo">
            Fuente de la corrección
            <select required value={elegida} onChange={(e) => seleccionar(e.target.value)}>
              <option value="" disabled>Elige un hecho de acta</option>
              {v.fuentesCorreccion.map((f, i) => (
                <option key={i} value={i}>
                  Acta #{f.acta}, {f.ref}, {elegida === String(i)
                    ? campos[f.campo] || f.campo
                    : dato(f, unidad) + ' al ' + fecha(f.corte, true)}
                </option>
              ))}
            </select>
          </label>
          {fuente && (
            <>
              <input type="hidden" name="acta" value={fuente.acta} />
              <input type="hidden" name="ref" value={fuente.ref} />
              <input type="hidden" name="campo" value={fuente.campo} />
              <Respaldo v={v} fuente={fuente} unidad={unidad} />
            </>
          )}
          <small>Solo tú verás la propuesta hasta que la envíes a revisión. El acta queda intacta.</small>
          <button className="vbtn primary" disabled={!valida || !fuente}>Guardar corrección privada</button>
        </>
      )}
      <button className="linkbtn" type="button" onClick={volver}>Volver a la consulta</button>
    </form>
  )
}

function AccionesRevision({ c, v, enviar }: Acciones & { c: Correccion }) {
  const revisar = v.validarCorrecciones && c.estado === 'en_revision'
  const revocar = v.validarCorrecciones && c.estado === 'validada'
  if (!c.propia && !revisar && !revocar) return null
  return (
    <form className="ao-acciones" onSubmit={enviar}>
      <input type="hidden" name="correccion" value={c.id} />
      {c.propia && c.estado === 'privada' && (
        <button
          className="vbtn dark"
          data-accion="enviar_correccion"
          onClick={(e) => {
            if (!window.confirm(
              '¿Compartir este fragmento, motivo y fuente con administración? ' +
              'La validación permite generar un caso de prueba anónimo.'
            )) e.preventDefault()
          }}
        >
          Enviar a revisión
        </button>
      )}
      {revisar && (
        <>
          <button className="vbtn dark" data-accion="validar_correccion">Validar corrección</button>
          <button className="vbtn" data-accion="rechazar_correccion">Rechazar corrección</button>
        </>
      )}
      {revocar && <button className="vbtn" data-accion="revocar_correccion">Revocar validación</button>}
      {c.propia && (
        <button
          className="linkbtn"
          data-accion="borrar_correccion"
          onClick={(e) => {
            if (!window.confirm('¿Borrar esta corrección? La respuesta y el acta se conservan.'))
              e.preventDefault()
          }}
        >
          Borrar corrección
        </button>
      )}
    </form>
  )
}

export function CorreccionesObra(props: Props) {
  const { v, turno, unidad, enviar, volver, actas } = props
  if (turno !== undefined) return <Propuesta {...props} />
  if (!v.correcciones.length) return (
    <div className="ao-nota">
      <p>Para proponer una corrección, elige «Corregir respuesta» en una consulta de esta revisión.</p>
      <button className="linkbtn" onClick={volver}>Ir a mis consultas</button>
    </div>
  )
  return (
    <>
      <small className="ao-aviso">
        Las correcciones validadas permiten crear pruebas anónimas. Las actas y el programa se conservan.
      </small>
      {v.correcciones.map((c) => (
        <article className="ao-revision" key={c.id}>
          <div className="ao-linea">
            <small>{c.propia ? 'Tu propuesta' : 'Propuesta'} #{c.id} del {fechaRegistro(c.fecha)} para la revisión {c.revision}</small>
            <strong role="status">{estados[c.estado]}</strong>
          </div>
          <h3>{motivos[c.motivo]}</h3>
          <p>«{c.afirmacion}»</p>
          <Respaldo v={v} fuente={c} unidad={unidad} />
          {c.estado === 'conflicto' && (
            <div className="ao-contraste">
              <p>Hay datos incompatibles en la misma fecha. Revisa las actas antes de continuar.</p>
              <button className="linkbtn" onClick={actas}>Revisar actas</button>
            </div>
          )}
          <AccionesRevision v={v} c={c} enviar={enviar} />
        </article>
      ))}
    </>
  )
}
