import { Nombre } from './Nombres'
import React, { useState } from 'react'
import { codificar, previsualizar, type Impacto, type Incidencia, type Previa } from './carga'
import { fecha, numero, pesos, pesosConSigno } from './formato'
import { campos, solicitarApi, type Panel } from './motor'
import { I } from './ui'
import { RevisionActa } from './RevisionActa'
import {
  comprobarPropuesta,
  Referencias,
  cantidad,
  type Fragmentos,
  type Propuesta,
} from './EvidenciaDocumental'
import './adjunto-chat.css'

type Acta = {
  tipo: 'texto'
  version: number
  token: string
  fragmentos: Fragmentos
  propuesta: Propuesta
}
export type Lectura = {
  archivo: File
  fragmentos: Fragmentos
  propuesta: Propuesta
  llamadas?: { modelo: string; tokens: number | null; id: string | null }[]
  descartados?: number
}
type Lote = { previa: Previa; archivos: File[]; unidades: Record<string, string> }

// Solo en memoria. El historial del chat conserva el nombre, el impacto y las citas del resultado.
export type Adjunto = {
  tipo: 'texto' | 'planilla'
  nombre: string
  version: number
  vence: number
  token?: string
  impacto?: Impacto
  lectura?: Lectura
  lote?: Lote
  incidencias?: Incidencia[]
  avisos?: string[]
  error?: string
}

// Misma proyección que documentos.preparar. Solo se usa para contrastar las citas en memoria.
export function originalesAdjunto(a: Adjunto | null) {
  if (!a) return
  if (a.lectura) return { tipo: a.tipo, fragmentos: a.lectura.fragmentos }
  if (!a.lote) return
  const fragmentos: Fragmentos = {}
  const archivos = new Map<string, number>()
  const valor = (n: number | null) => n ?? 'automático'
  a.lote.previa.filas.forEach(({ archivo, fila, id, cambios }, i) => {
    if (!archivos.has(archivo)) archivos.set(archivo, archivos.size + 1)
    const detalle = cambios.map(({ campo, antes, despues }) =>
      `${campos[campo]} ${valor(antes)} → ${valor(despues)}`).join(', ')
    fragmentos['F' + (i + 1)] = {
      origen: `planilla ${archivos.get(archivo)}, fila ${fila}`,
      texto: `${id} · ${detalle}`,
    }
  })
  return { tipo: a.tipo, fragmentos }
}

export async function prepararAdjunto(
  p: Panel,
  archivos: File[],
  corte = p.calculo.corte,
): Promise<Adjunto> {
  const tabla = archivos.length > 0 && archivos.every((f) => /\.(csv|xlsx)$/i.test(f.name))
  const base: Adjunto = {
    tipo: tabla ? 'planilla' : 'texto',
    nombre: archivos.map((f) => f.name).join(', '),
    version: p.version,
    vence: Date.now() + 15 * 60_000,
  }
  try {
    if (tabla) {
      const previa = await previsualizar(p, archivos)
      const { errores, filas, impacto, token, vence, avisos } = previa
      if (errores.length) {
        const cantidad = errores.length === 1 ? '1 error' : errores.length + ' errores'
        return {
          ...base,
          vence,
          incidencias: errores,
          avisos,
          error: 'Corrige ' + cantidad + ' y vuelve a adjuntar el lote.',
        }
      }
      if (!filas.length) return { ...base, vence, avisos }
      if (!impacto || !token) throw new Error('Falta la vista previa. Vuelve a adjuntar el lote.')
      const unidades = Object.fromEntries(p.partidas.map((f) => [f.id, f.unidad]))
      return { ...base, vence, token, impacto, lote: { previa, archivos, unidades } }
    }

    const archivo = archivos[0]
    if (archivos.length !== 1 || !/\.(txt|docx|pdf)$/i.test(archivo.name))
      throw new Error('Adjunta una sola acta PDF, DOCX o TXT, o un lote de hasta cinco CSV y XLSX.')
    if (!archivo.size) throw new Error('El documento está vacío.')
    if (archivo.size > 2_000_000) throw new Error('Máximo 2 MB por documento.')
    const contenido = await codificar(archivo)
    const doc = await solicitarApi<Acta>('/api/chat/documentos', {
      archivo: contenido,
      corte,
      version: p.version,
    })
    if (doc.version !== p.version) throw new Error('409. El cierre cambió. Vuelve a adjuntar el archivo.')
    const citas = Object.entries(doc.fragmentos ?? {})
    if (
      doc.tipo !== 'texto' ||
      !doc.token ||
      !citas.length ||
      citas.some(
        ([id, f]) =>
          !/^F\d+$/.test(id) || typeof f?.origen !== 'string' || typeof f?.texto !== 'string',
      )
    )
      throw new Error('No se pudo extraer el texto. Revisa el documento y vuelve a adjuntarlo.')
    comprobarPropuesta(doc.propuesta, doc.fragmentos)
    if (doc.propuesta.corte !== corte || doc.propuesta.tipo !== 'acta')
      throw new Error('La lectura no corresponde a la fecha seleccionada.')
    return {
      ...base,
      token: doc.token,
      lectura: { archivo, fragmentos: doc.fragmentos, propuesta: doc.propuesta },
    }
  } catch (e) {
    return { ...base, error: e instanceof Error ? e.message : 'No se pudo leer el adjunto.' }
  }
}

type Props = {
  adjunto: Adjunto
  permiso: boolean
  autorizar: (valor: boolean) => void
  quitar: () => void
  aplicar: (previa: Previa, archivos: File[]) => void
  bloqueado: boolean
  vencido: boolean
  analizado?: boolean
  p: Panel
  flash: boolean
  reemplazar: (a: Adjunto) => void
  invalidar: () => void
  archivada: () => void
}

function Cambios({ previa, unidades }: Lote) {
  const { impacto: d, filas, leidas, avisos } = previa
  if (!d) return null
  const { antes, despues, dias } = d
  const indicadores = [
    ['Utilidad', pesos(antes.utilidad), pesos(despues.utilidad)],
    ['Costo final', pesos(antes.costo), pesos(despues.costo)],
    ['Entrega', fecha(antes.entrega, true), fecha(despues.entrega, true)],
    ['Partidas críticas', antes.criticas.join(', ') || '—', despues.criticas.join(', ') || '—'],
    ['Alternativa activa', antes.id, despues.id],
    ['Alternativa sugerida', antes.optima, despues.optima],
    ['Valor ganado', pesos(antes.ev), pesos(despues.ev)],
    ['Costo real', pesos(antes.ac), pesos(despues.ac)],
    ['Costo pendiente', pesos(antes.etc), pesos(despues.etc)],
  ]
  return (
    <details>
      <summary>
        <span>
          Revisar cambios<br />Utilidad <b>{pesosConSigno(d.utilidad)} CLP</b>, plazo{' '}
          <b>
            {dias > 0 ? '+' : ''}
            {numero(dias)} {Math.abs(dias) === 1 ? 'día' : 'días'}
          </b>
          {avisos.length > 0 && (
            <span className="adjunto-aviso">
              {' '}
              ({avisos.length} {avisos.length === 1 ? 'aviso' : 'avisos'})
            </span>
          )}
        </span>
        <I name="ChevronDown" size={16} />
      </summary>
      <div className="adjunto-fila">
        {leidas} {leidas === 1 ? 'fila leída' : 'filas leídas'}, {filas.length}{' '}
        {filas.length === 1 ? 'partida modificada' : 'partidas modificadas'}
        {avisos.map((x, i) => (
          <div key={i} className="adjunto-aviso">
            {x}
          </div>
        ))}
      </div>
      <div className="adjunto-fila">
        <b>Antes y después (CLP sin IVA)</b>
        {indicadores.map(([nombre, a, b]) => (
          <div className="adjunto-par" key={nombre}>
            <span>{nombre}</span>
            <span>
              <Nombre>{a}</Nombre> → <strong><Nombre>{b}</Nombre></strong>
            </span>
          </div>
        ))}
        <div>
          Costos directos {pesosConSigno(d.directo)}, refuerzo {pesosConSigno(d.refuerzo)} y extensión{' '}
          {pesosConSigno(d.extension)}
        </div>
      </div>
      {filas.map((f, i) => (
        <div className="adjunto-fila" key={f.id}>
          <b>
            [F{i + 1}] <Nombre>{f.id}</Nombre>
          </b>{' '}
          en {f.archivo}, fila {f.fila}
          {f.cambios.map(({ campo, antes, despues }) => {
            const unidad = campo === 'avance' ? unidades[f.id] : 'd'
            const valor = (v: number | null) =>
              v === null
                ? 'Automático'
                : campo.endsWith('_clp')
                  ? pesos(v)
                  : numero(v) + ' ' + unidad
            return (
              <div className="adjunto-par" key={campo}>
                <span>{campos[campo]}</span>
                <span>
                  {valor(antes)} → <strong>{valor(despues)}</strong>
                </span>
              </div>
            )
          })}
          <div><strong>Respaldo</strong> {f.respaldo}</div>
        </div>
      ))}
    </details>
  )
}

function Contenido(props: Props) {
  const { adjunto: a, permiso, autorizar, aplicar, bloqueado, vencido, analizado, flash } = props
  const { lote, lectura } = a
  const [revisar, abrir] = useState(false)
  if (a.error)
    return (
      <div role="alert" className="adjunto-error">
        <b>{a.error.replace(/^409[. ]+/, '')}</b>
        {a.incidencias?.map((e, i) => (
          <div key={i}>
            {e.archivo}
            {e.fila > 0 && ', fila ' + e.fila}<br />{e.detalle}
          </div>
        ))}
        {a.avisos?.map((x, i) => (
          <div key={i} className="adjunto-aviso">
            {x}
          </div>
        ))}
      </div>
    )
  if (vencido || Date.now() >= a.vence)
    return (
      <div role="alert" className="adjunto-error">
        Vista previa vencida. Vuelve a adjuntar el documento.
      </div>
    )
  if (!a.token)
    return (
      <div role="status" className="adjunto-fila">
        {a.avisos?.join(' ') || 'Sin cambios en el cierre.'}
      </div>
    )
  if (lectura)
    return (
      <>
        <div className="adjunto-revisar">
          <button
            type="button"
            className="linkbtn"
            disabled={bloqueado}
            onClick={() => {
              autorizar(false)
              abrir(true)
            }}
          >
            <I name="ClipboardCheck" size={17} /> Revisar acta <I name="ArrowRight" size={16} />
          </button>
          <span>
            {cantidad(lectura.propuesta.hechos.length, 'hecho')} y{' '}
            {cantidad(lectura.propuesta.contrastes.length, 'diferencia')}
          </span>
        </div>
        <Referencias fragmentos={lectura.fragmentos} titulo="Revisar texto extraído" />
        <label>
          <input
            type="checkbox"
            checked={permiso}
            disabled={bloqueado || !flash}
            onChange={(e) => autorizar(e.currentTarget.checked)}
          />
          <span>
            Enviar el texto al servicio externo en esta consulta. Las citas quedarán en este navegador.
          </span>
        </label>
        {revisar && (
          <RevisionActa
            p={props.p}
            adjunto={a}
            lectura={lectura}
            releer={(corte) => prepararAdjunto(props.p, [lectura.archivo], corte)}
            flash={flash}
            cerrar={() => abrir(false)}
            reemplazar={props.reemplazar}
            invalidar={props.invalidar}
            archivada={props.archivada}
          />
        )}
      </>
    )
  if (!lote) return null
  return (
    <>
      <Cambios {...lote} />
      <button
        type="button"
        className="linkbtn"
        disabled={bloqueado}
        onClick={() => {
          if (Date.now() < a.vence) aplicar(lote.previa, lote.archivos)
        }}
      >
        Revisar en Importar <I name="ArrowRight" size={16} />
      </button>
      {!analizado && flash && (
        <div className="adjunto-nota">
          El servicio externo recibe medidas y cambios. Los respaldos libres permanecen en el servidor.
        </div>
      )}
    </>
  )
}

export function VistaAdjunto(props: Props) {
  const { adjunto: a, bloqueado, quitar } = props
  const texto = a.tipo === 'texto'
  return (
    <section className="adjunto-chat" aria-label="Adjunto de la consulta">
      <div className="adjunto-cab">
        <I name={texto ? 'FileStack' : 'FileSpreadsheet'} size={20} />
        <div>
          <b title={a.nombre}>{a.nombre}</b>
          {texto ? (
            a.lectura ? (
              'Acta del ' + fecha(a.lectura.propuesta.corte, true)
            ) : (
              'Vista previa del acta'
            )
          ) : (
            <strong className="adjunto-aviso">Sin aplicar</strong>
          )}
        </div>
        <button type="button" className="linkbtn" disabled={bloqueado} onClick={quitar}>
          <I name="X" size={16} /> Quitar
        </button>
      </div>
      <Contenido {...props} />
    </section>
  )
}
