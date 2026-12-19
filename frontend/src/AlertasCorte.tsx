import { useEffect, useRef, useState } from 'react'
import { fecha, numero, textoLocal } from './formato'
import { type Obra, type Cuenta } from './carteraDatos'
import { type Alerta, type Corte } from './cortes'
import { InformeCorte } from './InformeCorte'
import { I, type IconName } from './ui'

const iconos: Record<Alerta['tipo'], IconName> = {
  ruta: 'GitFork',
  contrato: 'FileText',
  margen: 'ChartNoAxesCombined',
  plazo: 'CalendarDays',
}
function mostrar(a: Alerta, v: Alerta['antes']) {
  if (Array.isArray(v)) return v.join(', ') || 'Ninguna'
  if (typeof v === 'string') return fecha(v, true)
  return numero(v) + (a.tipo === 'margen' ? ' %' : v === 1 ? ' día' : ' días')
}
type Props = {
  corte: Corte
  obra: Obra
  cuenta: Cuenta
  conflicto: () => void
  actualizarFuentes: () => void
}

function Expediente({
  obra,
  cuenta,
  corte,
  alerta,
  cerrar,
  conflicto,
}: Props & { alerta: Alerta; cerrar: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current!
    const anterior = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    d.showModal()
    return () => {
      d.close()
      document.body.style.overflow = anterior
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby="titulo-informe-corte"
      className="ev-informe"
      onCancel={(e) => {
        e.preventDefault()
        cerrar()
      }}
      onClick={(e) => {
        if (e.target === ref.current) cerrar()
      }}
    >
      <InformeCorte
        obra={obra}
        cuenta={cuenta}
        tipo={alerta.tipo}
        analisis={corte.analisis!.id}
        onCerrar={cerrar}
        onConflicto={conflicto}
      />
    </dialog>
  )
}

export function AlertasCorte(props: Props) {
  const { corte } = props
  const analisis = corte.analisis
  const alertas = analisis?.alertas ?? []
  const [tipo, ver] = useState<Alerta['tipo']>()
  const [abierto, abrir] = useState(false)
  const activa =
    alertas.find((a) => a.tipo === tipo) ??
    alertas.find((a) => a.estado === 'deterioro') ??
    alertas[0]
  return (
    <section id="alertas-corte" tabIndex={-1} className="ev-alertas" aria-label="Señales del corte">
      <div className="ev-encabezado">
        <h2>Alertas del corte</h2>
        <span>{alertas.length}</span>
      </div>
      {analisis?.desde && (
        <p className="ev-desde">
          {fecha(analisis.desde)} <I name="ArrowRight" size={14} /> {fecha(corte.fecha, true)}
        </p>
      )}
      {!activa ? (
        <div className="ev-sin-alertas">
          <I name={!analisis?.desde ? 'Layers' : 'CircleCheck'} size={27} />
          <h3>{!analisis?.desde ? 'Punto de partida' : 'Sin variaciones detectadas'}</h3>
          <p>
            {!analisis?.desde
              ? 'Se necesita un segundo corte para evaluar cambios de margen, ruta y plazo.'
              : 'Los indicadores comparables no generaron alertas.'}
          </p>
        </div>
      ) : (
        <>
          <div className="ev-senales" role="group" aria-label="Selecciona una alerta">
            {alertas.map((a) => (
              <button
                key={a.tipo}
                className={'ev-senal ev-' + a.estado}
                aria-pressed={activa === a}
                onClick={() => ver(a.tipo)}
              >
                <span className="ev-sim">
                  <I name={iconos[a.tipo]} size={18} />
                </span>
                <span>
                  <strong>{a.titulo}</strong>
                  <small>
                    {mostrar(a, a.antes)} <I name="ArrowRight" size={13} /> {mostrar(a, a.despues)}
                  </small>
                </span>
                <I name={activa === a ? 'CircleCheck' : 'ChevronRight'} size={16} />
              </button>
            ))}
          </div>
          <p className="ev-motivo" aria-live="polite">
            {textoLocal(activa.motivo)}
            {activa.seguidos > 1 && (
              <small>
                {activa.seguidos} cambios consecutivos desde el {fecha(activa.inicio)}.
              </small>
            )}
          </p>
        </>
      )}
      {analisis?.desde && analisis.faltantes.map((m) => <small key={m}>{m}</small>)}
      {activa && (
        <button className="vbtn primary ev-investigar" onClick={() => abrir(true)}>
          <I name="Search" />
          Investigar alerta
          <I name="ArrowRight" />
        </button>
      )}
      {abierto && activa && (
        <Expediente
          {...props}
          alerta={activa}
          cerrar={() => {
            abrir(false)
            props.actualizarFuentes()
          }}
        />
      )}
    </section>
  )
}
