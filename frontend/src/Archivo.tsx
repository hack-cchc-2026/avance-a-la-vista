import React, { useEffect, useRef, useState } from 'react'
import { type Panel, solicitarApi } from './motor'
import { cuentaId } from './sesion'
import { fecha } from './formato'
import { Explorador, type Inventario } from './Grail'
import { Plano } from './Modelo'
import { I } from './ui'
import {
  cantidad,
  comprobarPropuesta,
  Diferencias,
  Hechos,
  Referencias,
  type Original,
} from './EvidenciaDocumental'

type Props = {
  p: Panel
  irChat: (pregunta: string) => void
  actualizar: () => Promise<void>
  lector?: boolean
}
type ArchivoEnsayo = {
  version: number
  ensayo: number
  grail: Inventario
  documentos: Original[]
}

export function Archivo(props: Props) {
  const { p } = props
  return <ArchivoActual key={[cuentaId(), p.estado.ronda, p.version].join('.')} {...props} />
}

function ArchivoActual({ p, irChat, actualizar, lector }: Props) {
  const [inventario, guardar] = useState<Inventario>()
  const [documentos, mostrar] = useState<Original[] | null>(null)
  const [error, fallar] = useState('')
  const [intento, recargar] = useState(0)
  const [leyendo, leer] = useState(true)
  const sincronizar = useRef(actualizar)
  useEffect(() => {
    sincronizar.current = actualizar
  }, [actualizar])
  const ensayo = p.estado.ronda
  useEffect(() => {
    let vigente = true
    let timer: number | undefined
    async function consultar(vez: number) {
      try {
        const r = await solicitarApi<ArchivoEnsayo>('/api/archivo')
        if (!vigente) return
        if (r.ensayo !== ensayo || r.version !== p.version) {
          mostrar(null)
          fallar('El cierre cambió. Vuelve a consultar el archivo.')
          await sincronizar.current()
          return
        }
        for (const d of r.documentos) comprobarPropuesta(d, d.fragmentos)
        guardar(r.grail)
        mostrar(r.documentos)
        fallar('')
        // Un minuto de sincronización automática. Después se puede volver a consultar con Actualizar.
        if (vez < 15 && (r.grail.pendientes || r.grail.fuentes.some(f => !f.verificado)))
          timer = window.setTimeout(() => void consultar(vez + 1), 4000)
      } catch (e) {
        if (vigente) {
          mostrar(null)
          fallar(e instanceof Error ? e.message : 'No se pudo consultar el archivo.')
        }
      } finally {
        if (vigente) leer(false)
      }
    }
    leer(true)
    void consultar(0)
    return () => {
      vigente = false
      clearTimeout(timer)
    }
  }, [p.version, ensayo, intento])
  const docs = documentos ?? []
  const pendientes = inventario?.pendientes ?? 0
  const diferencias = docs.reduce((suma, d) => suma + d.contrastes.length, 0)
  const originales = new Map(docs.map((d) => [d.version, d]))
  function investigar(partida: string) {
    if (lector || !/^P\d{3}$/.test(partida)) return
    irChat(
      'Consulta GRAIL. ¿Qué contradicciones documentales hay en ' +
        partida +
        ' y qué debe verificar jefatura?',
    )
  }
  return (
    <section className="ad-archivo stack" aria-label="Archivo del ensayo">
      <header className="ad-linea">
        <div>
          <div className="eyebrow">
            Archivo del ensayo {ensayo} · v{p.version}
          </div>
          <h1>Memoria documental</h1>
        </div>
        <div className="ad-acciones">
          <button className="vbtn" onClick={() => recargar((i) => i + 1)} disabled={leyendo}>
            <I name="RotateCcw" size={16} /> Actualizar
          </button>
          {!lector && (
            <button className="vbtn primary" onClick={() => irChat('')}>
              <I name="Paperclip" size={17} /> Adjuntar en el chat
            </button>
          )}
        </div>
      </header>
      {error && (
        <p role="alert" className="ad-error">
          {error}
        </p>
      )}
      {!documentos && leyendo && <p role="status">Consultando el archivo del ensayo…</p>}
      {documentos && (
        <>
          <div className="ad-resumen plano-azul">
            <Plano />
            <div>
              <h2>
                {cantidad(inventario?.fuentes.length ?? 0, 'fuente de origen', 'fuentes de origen')} · {cantidad(docs.length, 'documento archivado', 'documentos archivados')}
              </h2>
              <p>
                {cantidad(diferencias, 'diferencia')} entre actas y planillas de la misma partida y fecha.
              </p>
            </div>
            <span role="status">
              <I name={pendientes ? 'Clock3' : 'ShieldCheck'} />
              GRAIL ·{' '}
              {pendientes ? cantidad(pendientes, 'evento pendiente', 'eventos pendientes') : 'Eventos verificados'}
            </span>
          </div>
          {inventario && <Explorador key={intento} inventario={inventario} version={p.version} ensayo={ensayo} />}
          <div className="ad-columnas" data-diferencias={!!diferencias}>
            {!!diferencias && (
              <section className="ad-discrepancias" aria-label="Posibles contradicciones">
                <h2>
                  <I name="TriangleAlert" size={20} /> Posibles contradicciones
                </h2>
                {docs.map((doc) => (
                  <Diferencias
                    key={doc.version}
                    p={p}
                    doc={doc}
                    originales={originales}
                    investigar={lector ? undefined : investigar}
                  />
                ))}
              </section>
            )}
            <section className="ad-lista" aria-label="Documentos archivados">
              <h2>
                <I name="FolderOpen" size={20} /> Actas y planillas
              </h2>
              {!docs.length && (
                <div className="ad-vacio">
                  <h3>Aún no hay actas ni planillas archivadas</h3>
                  <p>
                    El archivo reúne las actas guardadas desde el chat y las planillas aplicadas al
                    cierre.
                  </p>
                </div>
              )}
              {docs.map((d) => (
                <details className="ad-doc" key={d.version}>
                  <summary>
                    <I name={d.tipo === 'acta' ? 'FileText' : 'FileSpreadsheet'} size={21} />
                    <span>
                      <b>
                        v{d.version} · {d.nombre}
                      </b>
                      <small>
                        {fecha(d.corte, true)} · {cantidad(d.hechos.length, 'hecho')}
                      </small>
                      <small className="ad-estado" data-verificado={d.verificado}>
                        GRAIL · {d.verificado ? 'Verificada' : 'Pendiente'}
                      </small>
                    </span>
                    <I name="ChevronDown" size={18} />
                  </summary>
                  <Hechos p={p} doc={d} fragmentos={d.fragmentos} />
                  <Referencias fragmentos={d.fragmentos} />
                </details>
              ))}
              <details className="ad-guia">
                <summary>
                  Cómo redactar un acta comparable <I name="ChevronDown" size={17} />
                </summary>
                <p>
                  Indica el código de partida y la medida en cada línea. Por ejemplo, «P165 ·
                  Terreno confirma 8 personas».
                </p>
                <p>
                  Para texto libre, revisa el acta en el chat y autoriza la lectura con asistencia externa solo
                  si deseas usarla.
                </p>
              </details>
            </section>
          </div>
        </>
      )}
    </section>
  )
}
