import React from 'react'
import { fecha, numero, pesos, textoLocal } from './formato'
import { campos, type Panel } from './motor'
import { I } from './ui'
import { nombreAgente } from './secciones'
import './archivo.css'

export type Fragmentos = Record<string, { origen: string; texto: string }>
const magnitudes = {
  ...campos,
  avance: 'Avance aceptado',
  personal: 'Dotación confirmada',
  placa: 'Reposición de placa',
}
type Dato = { partida: string; campo: keyof typeof magnitudes }
type Hecho = Dato & { ref: string; valor: string | number; metodo?: 'deepseek-flash' | 'ia' }
type Contraste = Dato & {
  anterior: number
  ref_anterior: string
  ref: string
  antes: string | number
  despues: string | number
}
type Investigacion = Dato & {
  version: number
  corte: string
  memoria: string
  prioritario?: boolean
  siguiente: string
  evidencias: {
    rol: string
    nombre: string
    indicador: string
    valor: string
    estado: string
    fuente: string
  }[]
}
export type Propuesta = {
  tipo: 'acta' | 'planilla'
  corte: string
  hechos: Hecho[]
  contrastes: Contraste[]
  investigaciones?: Investigacion[]
}
export type Original = Propuesta & {
  version: number
  verificado: boolean
  nombre: string
  fragmentos: Fragmentos
}

export const cantidad = (n: number, uno: string, varios = uno + 's') =>
  numero(n) + ' ' + (n === 1 ? uno : varios)

export function comprobarPropuesta(doc: Propuesta, fragmentos: Fragmentos) {
  if (
    !doc?.corte ||
    !fragmentos ||
    !Array.isArray(doc.hechos) ||
    !Array.isArray(doc.contrastes) ||
    !Object.values(fragmentos).every(
      (f) => typeof f?.texto === 'string' && typeof f.origen === 'string',
    ) ||
    !doc.contrastes.every(
      (x) =>
        Object.hasOwn(magnitudes, x.campo) &&
        typeof x.partida === 'string' &&
        Number.isSafeInteger(x.anterior) &&
        typeof x.ref_anterior === 'string' &&
        typeof x.ref === 'string' &&
        [x.antes, x.despues].every((v) => typeof v === 'string' || Number.isSafeInteger(v)),
    ) ||
    (doc.investigaciones != null &&
      (!Array.isArray(doc.investigaciones) ||
        !doc.investigaciones.every(
          (i) =>
            Array.isArray(i.evidencias) &&
            typeof i.corte === 'string' &&
            typeof i.siguiente === 'string' &&
            i.evidencias.every((e) => typeof e?.nombre === 'string'),
        ))) ||
    !doc.hechos.every(
      (h) =>
        Object.hasOwn(magnitudes, h.campo) &&
        /^P\d{3}$/.test(h.partida) &&
        typeof fragmentos[h.ref]?.texto === 'string' &&
        (h.metodo == null || h.metodo === 'deepseek-flash' || h.metodo === 'ia') &&
        (typeof h.valor === 'string' || Number.isSafeInteger(h.valor)),
    )
  ) {
    throw new Error('La lectura de la evidencia está incompleta. Vuelve a revisar el documento.')
  }
}

function medida(p: Panel, h: Dato, valor: string | number) {
  if (typeof valor === 'string') return valor
  if (h.campo.endsWith('_clp')) return pesos(valor) + ' CLP'
  if (h.campo === 'personal') return cantidad(valor, 'persona')
  if (h.campo === 'dias_restantes') return cantidad(valor, 'día')
  const unidad = p.partidas.find((f) => f.id === h.partida)?.unidad
  return numero(valor) + (unidad ? ' ' + unidad : '')
}

export function Referencias({
  fragmentos,
  titulo = 'Ver referencias originales',
}: {
  fragmentos: Fragmentos
  titulo?: string
}) {
  const citas = Object.entries(fragmentos)
  return (
    <details className="ad-referencias">
      <summary>
        {titulo}, {cantidad(citas.length, 'referencia')}
        <I name="ChevronDown" size={16} />
      </summary>
      {citas.map(([id, f]) => (
        <div key={id} className="adjunto-fila">
          <b>
            {id}, {f.origen}
          </b>
          <div dir="auto">{f.texto}</div>
        </div>
      ))}
    </details>
  )
}

export function Hechos({
  p,
  doc,
  fragmentos,
  seleccion,
  elegir,
}: {
  p: Panel
  doc: Propuesta
  fragmentos: Fragmentos
  seleccion?: number[]
  elegir?: (indices: number[]) => void
}) {
  const propuestas = doc.hechos.filter((h) => h.metodo === 'deepseek-flash' || h.metodo === 'ia')
  if (!doc.hechos.length)
    return (
      <p className="ad-nota">
        Sin datos comparables. Incluye la partida y la medida en cada línea del acta.
      </p>
    )
  return (
    <div className="ad-hechos">
      {doc.hechos.map((h, i) => {
        const indice = propuestas.indexOf(h)
        const cita = fragmentos[h.ref]
        const dato = (
          <span>
            <span className="ad-linea">
              <span>
                {magnitudes[h.campo]} en {h.partida}
              </span>
              <strong>{medida(p, h, h.valor)}</strong>
            </span>
            <small>
              {indice >= 0
                ? seleccion
                  ? 'Propuesta del servicio externo'
                  : 'Lectura externa aceptada'
                : 'Lectura local'}
              {', '}
              {h.ref}, {cita.origen}
            </small>
            <span className="ad-cita" dir="auto">
              «{cita.texto}»
            </span>
          </span>
        )
        if (indice < 0 || !seleccion) return <div key={i}>{dato}</div>
        return (
          <label key={i}>
            <input
              type="checkbox"
              data-hecho={indice}
              disabled={!elegir}
              checked={seleccion.includes(indice)}
              onChange={(e) =>
                elegir?.(
                  e.currentTarget.checked
                    ? [...seleccion, indice]
                    : seleccion.filter((n) => n !== indice),
                )
              }
            />
            {dato}
          </label>
        )
      })}
    </div>
  )
}

function Informe({ informe: i }: { informe: Investigacion }) {
  return (
    <details className="ad-informe">
      <summary>
        <I name="GitFork" size={17} /> Investigación de gemelos
        <I name="ChevronDown" size={16} />
      </summary>
      <small>
        Cierre v{i.version}, {fecha(i.corte, true)}. Estado de la memoria al investigar, {i.memoria}
      </small>
      {i.evidencias.map((e) => (
        <div key={e.rol}>
          <b>{e.nombre}</b>, {e.indicador}, {textoLocal(String(e.valor))}
          <small>
            {e.fuente}, {e.estado}
          </small>
        </div>
      ))}
    </details>
  )
}

function Fuente({
  doc,
  refId,
  valor,
  version,
}: {
  doc?: Original
  refId: string
  valor: string
  version: number
}) {
  const cita = doc?.fragmentos[refId]
  return (
    <div>
      <small>
        v{version}, {refId}, {doc?.nombre ?? 'Documento anterior'}
      </small>
      <strong>{valor}</strong>
      {cita && <p dir="auto">«{cita.texto}»</p>}
      {cita && <small>{cita.origen}</small>}
    </div>
  )
}

export function Diferencias({
  p,
  doc,
  originales,
  investigar,
}: {
  p: Panel
  doc: Propuesta
  originales?: Map<number, Original>
  investigar?: (partida: string) => void
}) {
  const actual = 'version' in doc ? (doc as Original) : undefined
  const pares = doc.contrastes
    .map((x) => ({
      x,
      verificada: actual?.verificado && originales?.get(x.anterior)?.verificado,
      informe: doc.investigaciones?.find((i) => i.partida === x.partida && i.campo === x.campo),
    }))
    .sort((a, b) => Number(!!b.informe?.prioritario) - Number(!!a.informe?.prioritario))
  return (
    <>
      {pares.map(({ x, informe, verificada }, indice) => (
        <article className="ad-diferencia" key={indice}>
          <div className="ad-linea">
            <h3>
              {magnitudes[x.campo]} en {x.partida}
            </h3>
            <small>
              {informe?.prioritario && <b>Prioridad sugerida por la IA. </b>}
              {fecha(doc.corte, true)}
            </small>
          </div>
          {actual ? (
            <div className="ad-fuentes">
              <Fuente
                doc={originales?.get(x.anterior)}
                version={x.anterior}
                refId={x.ref_anterior}
                valor={medida(p, x, x.antes)}
              />
              <Fuente
                doc={actual}
                version={actual.version}
                refId={x.ref}
                valor={medida(p, x, x.despues)}
              />
            </div>
          ) : (
            <p>
              v{x.anterior} {x.ref_anterior} <b>{medida(p, x, x.antes)}</b> frente a {x.ref} del
              adjunto <b>{medida(p, x, x.despues)}</b>
            </p>
          )}
          {informe && (
            <>
              <p>
                <b>Para jefatura</b> {informe.siguiente}
              </p>
              <Informe informe={informe} />
            </>
          )}
          {investigar && (
            <button
              className="linkbtn"
              data-contraste={x.partida}
              disabled={!verificada}
              aria-describedby={verificada ? undefined : 'ad-verificacion'}
              aria-label={`Investigar con ${nombreAgente} ${magnitudes[x.campo].toLowerCase()} en ${x.partida}`}
              onClick={() => investigar(x.partida)}
            >
              Investigar con {nombreAgente} <I name="MessageSquareText" size={16} />
            </button>
          )}
        </article>
      ))}
    </>
  )
}
