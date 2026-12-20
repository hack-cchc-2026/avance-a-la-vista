import { fecha, numero, pesos } from './formato'

type Inventario = {
  estado: string
  partida: string
  corte: string
  unidad: string
  fuentes: Record<string, { folio: string }>
  guias: Record<string, { cantidad: number; estado: 'sin_acuse' | 'recibida' }>
  saldo_inicial: number
  recibido: number
  patio: number
  incorporado: number
  merma_admisible: number
  previsto: number
  salida_patio: number
  exceso_inicial: number
  adicional: number
  segregado: number
  nc: string
  reserva?: number
  pendiente_antes_traslados: number
  traslado_conciliado: number
  pendiente: number
  precio_unitario_clp?: number
  exceso_inicial_clp?: number
  pendiente_clp?: number
  alertas: string[]
}

// Abrir siempre el balance del turno citado, aun si después se recibió otra guía.
export function ConciliacionInventario({ dato, referencia }: { dato: string; referencia: string }) {
  let b: Inventario | undefined
  try {
    b = JSON.parse(dato).INV
  } catch {
    return null
  }
  if (b?.estado !== 'conciliado') return null
  const { fuentes: f, unidad } = b
  const cantidad = (n: number) => numero(n) + ' ' + unidad
  return (
    <details open className="ao-inventario">
      <summary>[{referencia}] Inventario de {b.partida} · {fecha(b.corte, true)}</summary>
      <dl>
        <div>
          <dt>Saldo inicial + recepciones − patio · {f.inicio && f.inicio.folio + ' · '}{f.recepcion.folio} · {f.patio.folio}</dt>
          <dd>{numero(b.saldo_inicial)} + {numero(b.recibido)} − {numero(b.patio)} = {cantidad(b.salida_patio)}</dd>
        </div>
        <div>
          <dt>Cubicación + merma admisible · {f.cubicacion.folio}</dt>
          <dd>{numero(b.incorporado)} + {numero(b.merma_admisible)} = {cantidad(b.previsto)}</dd>
        </div>
        <div>
          <dt>Exceso inicial {f.precio && '· ' + f.precio.folio}</dt>
          <dd>{numero(b.salida_patio)} − {numero(b.previsto)} = <b>{cantidad(b.exceso_inicial)}</b>
            {b.exceso_inicial_clp !== undefined && ' · ' + pesos(b.exceso_inicial_clp)}</dd>
        </div>
        <div>
          <dt>Tras adicional y segregación en {b.nc} · {f.adicional.folio} · {f.segregacion.folio}</dt>
          <dd>{numero(b.exceso_inicial)} − {numero(b.adicional)} − {numero(b.segregado)} = {cantidad(b.pendiente_antes_traslados)}</dd>
        </div>
        {b.reserva !== undefined && (
          <div>
            <dt>Reserva de transporte · {f.reserva.folio}</dt><dd>Hasta {cantidad(b.reserva)}</dd>
          </div>
        )}
        {Object.entries(b.guias).map(([codigo, guia]) => (
          <div key={codigo}>
            <dt>{codigo} · Salida {f['salida_' + codigo].folio}
              {guia.estado === 'recibida' && ' · Acuse ' + f['acuse_' + codigo].folio}</dt>
            <dd>{cantidad(guia.cantidad)} · {guia.estado === 'recibida' ? 'Recibido en destino' : 'Sin acuse'}</dd>
          </div>
        ))}
        {f.recuento && (
          <div>
            <dt>Recuento · {f.recuento.folio}</dt>
            <dd>Patio {cantidad(b.patio)} · Segregación {cantidad(b.segregado)}</dd>
          </div>
        )}
        <div>
          <dt>Saldo tras traslados con acuse · {f.criterio.folio}</dt>
          <dd>{numero(b.pendiente_antes_traslados)} − {numero(b.traslado_conciliado)} = <b>{cantidad(b.pendiente)}</b></dd>
        </div>
        {b.precio_unitario_clp !== undefined && b.pendiente_clp !== undefined && (
          <div>
            <dt>Valor del saldo en CLP · {f.precio.folio}</dt>
            <dd>{numero(b.pendiente)} × {pesos(b.precio_unitario_clp)} = <b>{pesos(b.pendiente_clp)}</b></dd>
          </div>
        )}
      </dl>
      {b.alertas.map((aviso, i) => <p key={i}>{aviso}</p>)}
      <small>El cálculo usa la merma admisible. No determina la causa de la diferencia ni autoriza una baja.</small>
    </details>
  )
}
