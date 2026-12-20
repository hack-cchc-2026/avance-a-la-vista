import { fecha, numero, pesos } from './formato'

type Pago = {
  estado: string
  solicitud: string
  subcontrato: string
  corte: string
  decision: string
  unidad: string
  fuentes: Record<string, { folio: string }>
  contrato_clp: number
  cantidad_contratada: number
  precio_unitario_clp: number
  cantidad_aceptada: number
  aceptado_clp: number
  pagado_clp: number
  sin_transferencia?: boolean | null
  saldo_clp: number
  cobro_clp: number
  respaldado_clp: number
  expuesto_clp: number
}

// Mostrar el cálculo citado del turno, sin recalcular con el estado actual de la obra.
export function ConciliacionPago({ dato, referencia }: { dato: string; referencia: string }) {
  let p: Pago | undefined
  try {
    p = JSON.parse(dato).EP
  } catch {
    return null
  }
  if (p?.estado !== 'conciliado') return null
  const f = p.fuentes
  return (
    <details open className="ao-pago">
      <summary>[{referencia}] {p.solicitud}, {p.subcontrato} al {fecha(p.corte, true)}</summary>
      <dl>
        <div>
          <dt>Precio por {p.unidad} ({f.contrato.folio})</dt>
          <dd>{pesos(p.contrato_clp)} ÷ {numero(p.cantidad_contratada)} = {pesos(p.precio_unitario_clp)}</dd>
        </div>
        <div>
          <dt>Aceptación ITO ({f.aceptacion_ito_firmada.folio})</dt>
          <dd>{numero(p.cantidad_aceptada)} × {pesos(p.precio_unitario_clp)} = {pesos(p.aceptado_clp)}</dd>
        </div>
        <div>
          <dt>Saldo tras abonos ({f.abono.folio}, {f.criterio.folio})</dt>
          <dd>{pesos(p.aceptado_clp)} − {pesos(p.pagado_clp)} = {pesos(p.saldo_clp)}</dd>
        </div>
        <div>
          <dt>Cobro con respaldo ({f.solicitud.folio})</dt>
          <dd><b>{pesos(p.respaldado_clp)}</b> de {pesos(p.cobro_clp)}</dd>
        </div>
        <div>
          <dt>Exposición al pagar todo</dt>
          <dd>{pesos(p.cobro_clp)} − {pesos(p.respaldado_clp)} = <b>{pesos(p.expuesto_clp)}</b></dd>
        </div>
      </dl>
      {p.sin_transferencia === true && f.sin_transferencia?.folio && (
        <p>Tesorería confirma que el nuevo importe aún no se ha transferido ({f.sin_transferencia.folio}).</p>
      )}
      <small>Montos en CLP. El respaldo se limita al saldo positivo y al cobro solicitado.
        {f.jefatura_financiera ? ' Decide ' + p.decision + ' (' + f.jefatura_financiera.folio + ').' :
          ' El desembolso requiere autorización humana.'}</small>
    </details>
  )
}
