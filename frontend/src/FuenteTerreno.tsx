import { fecha, numero, textoLocal } from './formato'
import { I } from './ui'
import './FuenteTerreno.css'

type Campo = { indicador: string; unidad: string; corte: string | null }
type Medicion = Campo & {
  valor: number
  partida: string
  fuente: { tipo: 'programa' | 'acta'; evento: number; folio?: string; ref?: string; firma?: string; estado?: string }
}
type Terreno = {
  partida: string
  datos?: string
  mediciones: Medicion[]
  conflictos_medicion?: Campo[]
  sin_respaldo?: string[]
  alertas?: string[]
}

const corte = (dia: string | null) => dia ? fecha(dia, true) : 'Sin fecha de corte'

function campoValido(m: Campo) {
  return typeof m?.indicador === 'string' && typeof m.unidad === 'string' &&
    (m.corte === null || (typeof m.corte === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(m.corte)))
}

function legible(t: Terreno) {
  return typeof t.partida === 'string' && (t.datos == null || typeof t.datos === 'string') &&
    [t.sin_respaldo, t.alertas].every(a => a == null || (Array.isArray(a) && a.every(s => typeof s === 'string'))) &&
    (t.conflictos_medicion == null || (Array.isArray(t.conflictos_medicion) && t.conflictos_medicion.every(campoValido))) &&
    Array.isArray(t.mediciones) && t.mediciones.every(m =>
      campoValido(m) && Number.isSafeInteger(m.valor) && m.partida === t.partida &&
      (m.fuente?.tipo === 'programa' || (m.fuente?.tipo === 'acta' && (m.fuente.folio || m.fuente.evento)))
    )
}

function origen(f: Medicion['fuente']) {
  if (f.tipo === 'programa') return 'Programa'
  return [
    'Acta ' + (f.folio || '#' + f.evento), f.ref,
    f.firma === 'sin_firma' && 'sin firma', f.estado === 'incierto' && 'por verificar',
  ].filter(Boolean).join(', ')
}

type Parte = {
  tipo?: string; partida?: string; equipo?: string; corte?: string; vigencia?: string
  horas_turno?: number; unidad?: string; estado?: string; falta?: string
  fuentes?: { parte?: { folio: string; ref: string } }
}

function Registro({ nombre, dato }: { nombre: string; dato: string }) {
  return (
    <details>
      <summary>{nombre}<I name="ChevronDown" size={16} /></summary>
      <p>{dato}</p>
    </details>
  )
}

// Equipo y horas pertenecen a un único parte. Nunca completar una semana con otra.
export function ParteSemanal({ dato }: { dato: string }) {
  let parte: Parte | undefined
  try {
    parte = JSON.parse(dato)?.PP
  } catch {
    return <p>{textoLocal(dato)}</p>
  }
  const { partida, equipo, corte: fechaCorte, horas_turno: horas, vigencia } = parte ?? {}
  const origen = parte?.fuentes?.parte
  const disponible = parte?.tipo === 'parte_personal' && !parte.estado && !parte.falta &&
    typeof partida === 'string' && typeof equipo === 'string' &&
    typeof fechaCorte === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(fechaCorte) &&
    typeof horas === 'number' && Number.isSafeInteger(horas) && parte.unidad === 'horas' &&
    typeof origen?.folio === 'string' && typeof origen.ref === 'string'
  const motivo = parte?.estado === 'contradiccion' ? 'Hay más de un registro semanal. Revisa las horas antes de usarlas.'
    : typeof parte?.falta === 'string' ? textoLocal(parte.falta) : 'Parte semanal sin confirmar.'
  return (
    <div className="ao-terreno">
      {disponible ? (
        <dl>
          <div>
            <dt>Equipo {equipo}<small>{partida}, folio {origen.folio}, {origen.ref}</small></dt>
            <dd>{numero(horas)} horas<small>{corte(fechaCorte)}{vigencia === 'historica' && ' (histórico)'}</small></dd>
          </div>
        </dl>
      ) : <p>{motivo}</p>}
      <Registro nombre="Registro original del parte" dato={dato} />
    </div>
  )
}

// Es el registro del turno. Las citas usadas en la respuesta vienen aparte en citas_actas.
export function FuenteTerreno({ dato }: { dato: string }) {
  let t: Terreno | undefined
  try {
    t = JSON.parse(dato)?.R04
  } catch {
    return <p>{textoLocal(dato)}</p>
  }
  const original = <Registro nombre="Registro original de Terreno" dato={dato} />
  if (!t || !legible(t)) return original

  return (
    <div className="ao-terreno">
      <strong>Mediciones consultadas de {t.partida}</strong>
      {t.datos && <p>{textoLocal(t.datos)}</p>}
      {t.mediciones.length > 0 && (
        <dl>
          {t.mediciones.map(m => (
            <div key={m.indicador + '-' + m.unidad}>
              <dt>Avance {m.indicador}<small>{origen(m.fuente)}</small></dt>
              <dd>{numero(m.valor)} {textoLocal(m.unidad)}<small>{corte(m.corte)}</small></dd>
            </div>
          ))}
        </dl>
      )}
      {!!t.conflictos_medicion?.length && (
        <div>
          <strong>Mediciones en conflicto</strong>
          {t.conflictos_medicion.map(m => (
            <p key={m.indicador + '-' + m.unidad}>Avance {m.indicador} ({textoLocal(m.unidad)}), {corte(m.corte)}</p>
          ))}
        </div>
      )}
      {!!t.sin_respaldo?.length && <small>Sin respaldo para el avance {t.sin_respaldo.join(', ')}</small>}
      {t.alertas?.map((alerta, i) => <p key={i}>{textoLocal(alerta)}</p>)}
      {original}
    </div>
  )
}
