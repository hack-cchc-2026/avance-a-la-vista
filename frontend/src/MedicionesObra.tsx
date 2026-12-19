import { useState, type FormEvent } from 'react'
import type { Vista } from './AgentesObraDatos'

export function Metas({ v }: { v: Vista }) {
  const [tipo, seleccionar] = useState('')
  const g = v.indice.productividad
  return <>
    {g.unidad && <>
      <label className="ct-campo">Productividad · especialidad opcional
        <select name="especialidad" value={tipo} onChange={e => seleccionar(e.target.value)}>
          <option value="">Sin meta de rendimiento</option>
          {g.tipos.map(t => <option key={t}>{t}</option>)}
        </select>
      </label>
      {tipo && <div className="ao-linea">
        <label className="ct-campo">Rendimiento previo ({g.unidad}/HH)
          <input name="previo" type="number" min="0.0001" step="0.0001" required />
        </label>
        <label className="ct-campo">Meta ({g.unidad}/HH)
          <input name="objetivo" type="number" min="0.0001" step="0.0001" required />
        </label>
      </div>}
    </>}
    <label className="ct-campo">Material crítico y cantidad · opcional
      <input name="material" minLength={2} maxLength={120} />
    </label>
    <label className="ct-campo">Fecha necesaria en obra<input name="necesidad" type="date" /></label>
    <label className="ct-check"><input name="pedido_confirmado" type="checkbox" />Pedido confirmado al emitir</label>
  </>
}

type Props = {
  v: Vista
  lector: boolean
  enviar: (e: FormEvent<HTMLFormElement>) => void
  editar: () => void
}
type Material = Vista['indice']['abastecimiento'][number]
const nombres = { despacho: 'Despacho', recepcion_parcial: 'Recepción parcial', disponible: 'Disponible para uso' }

function Suministro({ f, v, lector, enviar, editar }: Props & { f: Material }) {
  const [hito, elegir] = useState('')
  return <section className="b54 b54-tarea">
    <h3>Abastecimiento · Promesa #{f.promesa}</h3>
    <p>{f.material} · Necesario el {f.necesidad} · Pedido {f.pedido_confirmado ? 'confirmado' : 'sin confirmar'} al emitir</p>
    {f.hitos.map(h => <small key={h.hito}>{h.fecha} · {nombres[h.hito]}</small>)}
    <b>{f.cumple === null ? 'Disponibilidad total pendiente' : f.estado}</b>
    <small>Índice pendiente de validación independiente en terreno.</small>
    {!lector && f.cumple === null && (v.corte && v.corte > f.emision ?
      <form data-accion="suministro" onSubmit={enviar} onChange={editar}>
        <input type="hidden" name="promesa" value={f.promesa} />
        <label className="ct-campo">Hito
          <select name="hito" required value={hito} onChange={e => elegir(e.target.value)}>
            <option value="">Selecciona un hito</option>
            {f.siguientes.map(k => <option key={k} value={k}>{nombres[k]}</option>)}
          </select>
        </label>
        <label className="ct-campo">Fecha del hito<input name="fecha_hito" type="date" required max={v.corte} min={f.hitos.at(-1)?.fecha} /></label>
        <label className="ct-campo">Respaldo del hito<input name="folio" required minLength={3} maxLength={300} /></label>
        {hito === 'disponible' && <label className="ct-check"><input type="checkbox" name="total" required />Confirmo la disponibilidad total para uso.</label>}
        <button className="vbtn primary">Registrar hito</button>
      </form> : <small>Requiere un corte posterior a la emisión.</small>)}
  </section>
}

export function Mediciones(props: Props) {
  const { v, lector, enviar, editar } = props
  const r = v.indice.productividad.pendiente
  const d = r?.datos.productividad
  return <>
    {r && d && <section className="b54 b54-tarea">
      <h3>Productividad · Promesa #{r.id}</h3>
      <p>{d.tipo} · Meta {d.meta} {d.unidad}/HH · Previo {d.previo} {d.unidad}/HH</p>
      <small>{d.indice == null ? d.aviso : 'Probabilidad experimental al emitir · ' + d.indice + ' %'}</small>
      {!lector && (v.corte && r.datos.corte && v.corte > r.datos.corte ?
        <form data-accion="productividad" onSubmit={enviar} onChange={editar}>
          <input type="hidden" name="promesa" value={r.id} />
          <label className="ct-campo">Producción entre {r.datos.corte} y {v.corte} ({d.unidad})
            <input name="produccion" type="number" required min="0" />
          </label>
          <label className="ct-campo">Horas-persona productivas<input type="number" name="horas" required min="0.0001" step="0.0001" /></label>
          <label className="ct-campo">Folio del parte<input name="evidencia" required minLength={3} maxLength={300} /></label>
          <button className="vbtn primary">Verificar rendimiento</button>
        </form> : <small>La medición requiere un corte posterior a la emisión.</small>)}
    </section>}
    {v.indice.abastecimiento.map(f => <Suministro key={f.promesa + ':' + f.hitos.length} {...props} f={f} />)}
  </>
}
