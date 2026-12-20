import { mensajePublico } from './formato'
import { fetchPanel } from './sesion'
import type { Partida } from './tipos'
import type { Impacto, Previa, Fila } from './carga'
import type { Promesa, AccionPromesa } from './Promesas'
import { pesos, fecha } from './formato'
import referencia from './serie.json'

import type { Caso } from './Investigacion'
export type Rol = 'direccion' | 'terreno' | 'bodega' | 'administracion'
export const rolPorClave: Record<Respaldo, Rol> = {
  personal: 'terreno',
  material: 'bodega',
  fabrica: 'administracion',
  facultad: 'direccion',
}
type RespuestaRol = 'si' | 'no' | 'desconocido'
type Tarea = { gemelo: Rol; partida: string; referencia: string } & (
  | { accion: 'investigar'; clave: 'acta'; avance: number }
  | { accion: 'investigar'; clave: 'capacidad' | 'ruta'; respuesta: RespuestaRol }
  | { accion: 'responder_gemelo'; clave: Respaldo; respuesta: RespuestaRol }
)
// Las dotaciones admitidas son las que tienen oferta en los datos de la obra.
export type Dotacion = number
export type Respaldo = 'personal' | 'material' | 'fabrica' | 'facultad'
export type Accion =
  | { accion: 'dotacion'; personas: Dotacion }
  | Tarea
  | { accion: 'aprobar' | 'rechazar'; motivo: string; rol: 'jefatura' | 'lectura' }
  | { accion: 'sin_acta' | 'vencer' | 'reiniciar' }
  | AccionPromesa

type Tramo = { id: string; desde: string; hasta: string; dias: number }
export type Escenario = {
  id: string
  personas: Dotacion
  criticas?: string[]
  frentes?: (Tramo & { critica: boolean })[]
  impacto?: { utilidad: number; dias: number; extension: number; refuerzo: number }
  dias: number
  entrega: string
  atraso: number
  costo: number
  utilidad: number
  margen: number
  meta: number
  previsto: number
  disponible: boolean
  ruta: Tramo[]
  fin: string
  conservada: number
  refuerzo: number
  extension: number
  extra: number
}
type Medicion = { fecha: string; pv_clp: number; ev_clp: number | null; ac_clp: number | null }
type Frente = {
  id: string
  nombre: string
  zona: string
  unidad: string
  avance: number
  total: number
  ac: number
  etc: number
  holgura: number
  dias: number | null
  duracion: number
  critica: boolean
  cierre: string
  evidencia: string
  plan: number
  modificado: boolean
  fuentes?: Record<string, { archivo: string; fila: number; respaldo: string }>
}
type Calculo = Escenario & {
  nombres: NombresObra
  frente: string
  dotaciones: Dotacion[]
  control: string
  escenarios: Escenario[]
  venta: number
  presupuesto: number
  utilidad_inicial: number
  objetivo: string
  obra: string
  corte: string
  partidas: Frente[]
  optima: string
  curva: Medicion[]
  criticas: string[]
  cv: number
  sv: number
  spi: number | null
  cpi: number | null
  obs: number | null
  revision: number | null
  placa: number
  promesa: string
  ev: number
  ac: number
  pv: number
}
type Declaracion = { autor: number | null; tipo: string; hora: string }
export function autoria(d: Declaracion) {
  return [d.autor == null ? 'Jefatura de terreno' : 'Cuenta ' + d.autor,
    fecha(d.hora, true), d.hora.slice(11, 19) + ' UTC', d.tipo].join(' · ')
}

export function cierreVigente(p: Panel) {
  const base = p.investigacion.comparacion?.base
  if (!base || Object.values(p.respaldos).every(Boolean)) return
  return p.escenarios.find(e => e.id === base)
}

type Estado = {
  personas: Dotacion
  ronda: number
  horas: number
  reloj: 'inicio' | 'sin_acta' | 'vencida'
  control?: { avance: number; fecha: string }
  restriccion?: RespuestaRol | null
  reportes?: Partial<Record<Rol, { respuesta: RespuestaRol; version: number; clave: string; declaracion?: Declaracion }>>
  checks: Partial<Record<Respaldo, string>>
  decision: {
    resultado: 'aprobar' | 'rechazar'
    propuesta_id?: string
    id_decision?: string
    tarea_id?: string
    responsable?: string
    revision?: string
    meta?: number
    motivo: string
    escenario: string
    rol: string
  } | null
}
type Registro = {
  version: number
  fecha: string
  tipo: string
  detalle: {
    documento?: {
      tipo: 'acta' | 'planilla'
      corte: string
      hechos: { partida: string }[]
      contrastes?: unknown[]
    }
    referencia?: string
    gemelo?: { declaracion?: Declaracion; partida: string; respuesta: RespuestaRol }
    control?: { avance: number; fecha: string }
    impacto?: Impacto
    filas?: Fila[]
    motivo?: string
    responsable?: string
    propuesta_id?: string
    tarea_id?: string
    promesa?: {
      partida: string
      meta: string
      aceptacion?: string
      acta?: string
      plazo?: number
      indice?: number | null
    }
  }
}
type Respuesta = {
  sugerencias: string[]
  propuesta_id: string
  recibo?: NonNullable<Estado['decision']>
  repetida?: boolean
  investigacion: Caso
  version: number
  estado: Estado
  calculo: Calculo
  historial: Registro[]
  promesas: Promesa[]
  condiciones: Record<Respaldo, string>
}
export type Panel = Omit<Respuesta, 'historial'> & {
  activo: Escenario
  escenarios: Escenario[]
  partidas: Partida[]
  impacto: Impacto | null
  ruta: string[]
  criticas: string[]
  optima: string
  respaldos: Record<Respaldo, boolean>
  vencida: boolean
  decision: 'pendiente' | 'aprobada' | 'rechazada'
  motivo: string
  sinActa: boolean
  historial: ReturnType<typeof evento>[]
}
export const campos = {
  avance: 'Avance',
  ac_clp: 'Costo real',
  etc_clp: 'Costo pendiente',
  dias_restantes: 'Días restantes',
}
export const csv = (nombre: string, contenido: string) =>
  new File([contenido], nombre, { type: 'text/csv' })
export type NombresObra = Record<string, { tipo: 'sector' | 'hito'; nombre: string; en_frase: string }>
function ficha(r: Frente, nombres: NombresObra): Partida {
  const fuentes = ['Partida ' + r.id, 'Cierre ' + r.cierre]
  if (r.evidencia) fuentes.push('Medición original ' + r.evidencia)
  for (const [k, v] of Object.entries(r.fuentes || {})) {
    const nombre =
      (
        { ac: 'Costo real', etc: 'Pendiente', dias: 'Duración', avance: 'Avance' } as Record<
          string,
          string
        >
      )[k] ?? k
    fuentes.push(nombre + ' en ' + v.archivo + ', fila ' + v.fila + '. ' + v.respaldo)
  }
  return {
    id: r.id,
    actividad: r.nombre,
    zona: nombres[r.zona] ? r.zona + ' (' + nombres[r.zona].nombre + ')' : r.zona,
    ubicacion: nombres[r.zona]?.en_frase,
    unidad: r.unidad.replace('m2', 'm²').replace('m3', 'm³'),
    avance: r.avance,
    total: r.total,
    ac: r.ac,
    etc: r.etc,
    holgura: r.holgura,
    dias_restantes: r.duracion,
    manual: r.dias,
    critica: r.critica,
    fuentes,
    estado: r.avance === r.total ? 'Terminada' : r.avance ? 'En ejecución' : 'Por iniciar',
  }
}
function evento(h: Registro) {
  const { impacto: d, filas, promesa, motivo, responsable } = h.detalle
  let detalle = [
    motivo,
    responsable,
    h.detalle.propuesta_id && 'Propuesta ' + h.detalle.propuesta_id,
    h.detalle.tarea_id && 'Tarea ' + h.detalle.tarea_id,
  ].filter(Boolean).join(', ')
  if (d)
    detalle =
      d.antes.id +
      ', ' +
      pesos(d.antes.utilidad) +
      ', ' +
      fecha(d.antes.entrega) +
      ' → ' +
      d.despues.id +
      ', ' +
      pesos(d.despues.utilidad) +
      ', ' +
      fecha(d.despues.entrega)
  const { referencia: respaldo, gemelo, control } = h.detalle
  if (gemelo)
    detalle = [
      detalle,
      gemelo.partida,
      gemelo.declaracion && autoria(gemelo.declaracion),
      control ? fecha(control.fecha, true) + ', ' + control.avance + ' m²' : '',
      respaldo,
    ]
      .filter(Boolean)
      .join(', ')
  if (promesa)
    detalle =
      'Meta ' +
      fecha(promesa.meta, true) +
      (promesa.aceptacion
        ? ', ' +
          promesa.acta +
          ', ' +
          fecha(promesa.aceptacion) +
          ', ' +
          (promesa.plazo ? 'En plazo' : 'Fuera de plazo')
        : promesa.indice != null
          ? ', Índice simulado ' + String(promesa.indice).replace('.', ',') + '/100'
          : '')
  const doc = h.detalle.documento
  if (doc) {
    const partidas = [...new Set(doc.hechos.map((x) => x.partida))]
    const total = doc.hechos.length
    const n = doc.contrastes?.length ?? 0
    detalle = [
      detalle,
      'Referencia ' + fecha(doc.corte, true),
      partidas.length > 4 ? partidas.length + ' partidas' : partidas.join(', '),
      total + (total === 1 ? ' hecho' : ' hechos'),
      n + (n === 1 ? ' diferencia' : ' diferencias'),
    ]
      .filter(Boolean)
      .join(', ')
  }
  return {
    operacion: h.tipo,
    version: h.version,
    fecha: h.fecha,
    detalle,
    filas: (filas || []).map((f) => {
      const cambios = f.cambios.map((c) => {
        const fmt = (n: number | null) =>
          n === null ? 'Automático' : c.campo.endsWith('_clp') ? pesos(n) : String(n)
        return campos[c.campo] + ' ' + fmt(c.antes) + ' → ' + fmt(c.despues)
      })
      return (
        f.id +
        ', ' +
        f.archivo +
        ', fila ' +
        f.fila +
        ', ' +
        cambios.join(', ') +
        ', ' +
        f.respaldo
      )
    }),
  }
}
function adaptar(r: Respuesta): Panel {
  const { calculo: c, estado: s, historial } = r
  if (
    !Number.isSafeInteger(r.version) ||
    c?.obra !== 'DEMO-01' ||
    c?.partidas?.length !== 200 ||
    !c.partidas.some((x) => x.id === c.frente) ||
    !c.dotaciones?.length ||
    !c.nombres?.H05 ||
    !Array.isArray(c.curva) ||
    !c.curva.some((x) => x.fecha === c.corte) ||
    !Array.isArray(historial) ||
    historial[0]?.version !== r.version ||
    !s?.ronda ||
    !Array.isArray(r.promesas) ||
    r.investigacion?.version !== r.version ||
    r.investigacion.ensayo !== s.ronda ||
    !Array.isArray(r.investigacion.tareas) ||
    !Array.isArray(r.investigacion.alertas) ||
    !c.dotaciones.every((n) =>
      c.escenarios?.some(
        (e) => e.personas === n && Number.isSafeInteger(e.utilidad) && !!e.entrega,
      ),
    )
  ) {
    throw new Error('El servidor no entregó el panel completo de OdinIA 0.2.')
  }
  const activo = c.escenarios.find((e) => e.id === c.id && e.personas === s.personas)
  if (!activo || activo.entrega !== c.entrega || activo.utilidad !== c.utilidad)
    throw new Error('El escenario no coincide con el cierre.')
  // Un nuevo ensayo corta el vínculo con cualquier comparación anterior.
  const origen = historial.find((h) => h.tipo === 'Nuevo ensayo' || h.detalle.impacto)
  const impacto = origen?.detalle.impacto ?? null
  return {
    ...r,
    activo,
    escenarios: c.escenarios,
    impacto,
    partidas: c.partidas.map(f => ficha(f, c.nombres)),
    optima: c.optima,
    criticas: c.criticas,
    ruta: c.ruta.map((t) => t.id),
    vencida: s.reloj === 'vencida',
    sinActa: s.reloj === 'sin_acta' && !s.control,
    respaldos: {
      personal: !!s.checks.personal,
      material: !!s.checks.material,
      fabrica: !!s.checks.fabrica,
      facultad: !!s.checks.facultad,
    },
    decision: !s.decision
      ? 'pendiente'
      : s.decision.resultado === 'aprobar'
        ? 'aprobada'
        : 'rechazada',
    motivo: s.decision?.motivo || '',
    historial: historial.map(evento),
  }
}
export function costos({ calculo: c }: Panel) {
  const curva_s = c.curva.map((p) => {
    // Los CSV históricos solo completan las brechas de mediciones idénticas. El corte es del motor.
    const ref = referencia.find(
      (d) =>
        d.fecha === p.fecha &&
        d.pv_clp === p.pv_clp &&
        d.ev_clp === p.ev_clp &&
        d.ac_clp === p.ac_clp,
    )
    return {
      ...p,
      cv_clp: p.fecha === c.corte ? c.cv : (ref?.cv_clp ?? null),
      sv_clp: p.fecha === c.corte ? c.sv : (ref?.sv_clp ?? null),
    }
  })
  return {
    corte: c.corte,
    datos: {
      partidas_conciliadas: c.partidas.length,
      curva_s,
      spi: c.spi,
      cpi: c.cpi,
      obra: { cv_clp: c.cv, sv_clp: c.sv },
    },
  }
}
export type Costos = ReturnType<typeof costos>

async function peticion(ruta: string, contenido?: object) {
  let r: Response
  try {
    r = await fetchPanel(ruta, {
      cache: 'no-store',
      redirect: 'error',
      mode: 'same-origin',
      signal: AbortSignal.timeout(
        ['/api/controller', '/api/chat/extraer'].includes(ruta) ? 150000 : 20000,
      ),
      ...(contenido
        ? {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(contenido),
          }
        : {}),
    })
  } catch {
    throw new Error(
      'Sin conexión con OdinIA. Comprueba el servidor local y revisa el cierre antes de repetir la operación.',
    )
  }
  if (!r.ok) {
    const fallo = await r.json().catch(() => null)
    const mensaje =
      fallo?.error ||
      (r.status === 403
        ? 'No tienes permiso para esta operación.'
        : 'El motor no pudo completar la operación.')
    throw new Error((r.status === 409 ? '409 ' : '') + mensajePublico(mensaje))
  }
  return r
}
export async function solicitarApi<T>(ruta: string, contenido?: object): Promise<T> {
  const r = await peticion(ruta, contenido)
  if (!r.headers.get('content-type')?.includes('application/json'))
    throw new Error('Se recibió una respuesta inesperada. Vuelve a cargar la obra.')
  return r.json()
}
export async function leer() {
  return adaptar(await solicitarApi<Respuesta>('/api/estado'))
}
export async function operar(p: Panel, a: Accion) {
  if (a.accion === 'aprobar' || a.accion === 'rechazar') {
    if (!p.propuesta_id) throw new Error('Falta la referencia de la propuesta. Actualiza el cierre.')
    // La misma propuesta conserva su clave al reintentar. El motor rechaza cambios con 409.
    const id = 'react-' + p.propuesta_id
    const respuesta = await solicitarApi<Respuesta>('/api/accion', {
      ...a,
      version: p.version,
      propuesta_id: p.propuesta_id,
      id_decision: id,
    })
    const { recibo } = respuesta
    if (
      recibo?.id_decision !== id ||
      recibo.propuesta_id !== p.propuesta_id ||
      recibo.resultado !== a.accion ||
      recibo.motivo !== a.motivo ||
      Boolean(recibo.tarea_id) !== (a.accion === 'aprobar')
    )
      throw new Error('No pudimos verificar el recibo. Consulta la bitácora de la obra.')
    return adaptar(respuesta)
  }
  const body = a.accion === 'reiniciar' ? { ...a, confirmar: 'NUEVO_ENSAYO' } : a
  return adaptar(await solicitarApi<Respuesta>('/api/accion', { version: p.version, ...body }))
}
export async function aplicar(p: Panel, v: Previa) {
  if (!v.token || v.errores.length || v.version !== p.version || Date.now() >= v.vence)
    throw new Error('409 Vuelve a revisar el lote antes de aplicarlo.')
  return adaptar(
    await solicitarApi<Respuesta>('/api/aplicar', { version: v.version, token: v.token }),
  )
}
export async function plantilla(id: string, formato: 'csv' | 'xlsx', version: number) {
  const r = await peticion('/api/plantilla?' + new URLSearchParams({ partida: id, formato }))
  const nombre = r.headers.get('content-disposition')?.match(/filename="([^"]+)"/)?.[1]
  if (!nombre?.endsWith('_v' + version + '.' + formato))
    throw new Error('409 Cambió el cierre. Revisa la versión antes de descargar.')
  return { archivo: await r.blob(), nombre }
}
