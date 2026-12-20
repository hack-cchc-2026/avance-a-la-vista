import type { Panel, Respaldo, Escenario } from './motor'
import { fecha, pesos, textoLocal } from './formato'

export const requisitos: { clave: Respaldo; titulo: string; origen: string }[] = [
  { clave: 'personal', titulo: 'Personal y frentes en paralelo', origen: 'Jefatura de terreno' },
  { clave: 'material', titulo: 'Disponibilidad de placas', origen: 'Bodega' },
  { clave: 'fabrica', titulo: 'Plazo de fabricación', origen: 'Administración' },
  { clave: 'facultad', titulo: 'Presupuesto y atribuciones', origen: 'Dirección de obra' },
]

export function sinRefuerzo({ investigacion }: Panel) {
  return investigacion.fase === 'Cambio de ruta' || investigacion.fase === 'Sin refuerzo'
}

export function revision(p: Panel) {
  const faltantes = requisitos.filter((r) => !p.respaldos[r.clave])
  const cantidad = requisitos.length - faltantes.length
  const siguiente = faltantes[0]
  const pendiente = p.decision === 'pendiente'
  const simulable = p.activo.dias > 0
  const habilitada = pendiente && !p.vencida && simulable && !sinRefuerzo(p)
  const proyectada = p.activo.utilidad !== null && p.activo.entrega !== null
  const sugerida = p.optima === p.activo.id
  const completa = habilitada && proyectada && sugerida && !siguiente
  const motivoBloqueo = !pendiente
    ? 'Propuesta cerrada'
    : p.vencida
      ? 'La oferta venció'
      : sinRefuerzo(p)
        ? 'El refuerzo de P165 no adelanta la entrega.'
        : !simulable
          ? 'P165 terminada. No corresponde reforzar.'
          : ''
  return { cantidad, siguiente, completa, habilitada, pendiente, proyectada, sugerida, motivoBloqueo }
}
export function nombreDotacion(p: Panel, id: string) {
  const escenario = p.escenarios.find((e) => e.id === id)
  return escenario ? escenario.personas + ' personas' : id
}
export function resultado(e: Escenario) {
  return [
    e.personas + ' personas',
    e.utilidad === null ? 'Utilidad pendiente' : pesos(e.utilidad),
    e.entrega ? fecha(e.entrega, true) : 'Fecha pendiente',
  ].join(' · ')
}
export function mensajeController(p: Panel) {
  const r = revision(p)
  const medida = p.activo.personas
  const caso = p.investigacion
  if (p.estado.control)
    return {
      titulo: 'Acta registrada · ' + p.estado.control.avance + ' m²',
      detalle: textoLocal(caso.recomendacion),
      accion: 'Revisar seguimiento',
    }
  if (caso.fase === 'Cambio de ruta' || caso.fase === 'Sin refuerzo')
    return {
      titulo: caso.partida ? caso.partida + ' fija la entrega' : 'Sin mejora de plazo',
      detalle: textoLocal(caso.recomendacion),
      accion: 'Revisar la ruta con el Controller',
    }
  if (caso.fase === 'Bloqueada')
    return {
      titulo: 'Refuerzo bloqueado',
      detalle: textoLocal(caso.recomendacion),
      accion: 'Revisar el bloqueo',
    }
  if (caso.fase === 'Investigar capacidad' && caso.tareas[0])
    return {
      titulo: 'Evaluar el refuerzo de P165',
      detalle: caso.tareas[0].pregunta,
      accion: 'Consultar a Terreno',
    }
  if (p.sinActa)
    return {
      titulo: 'Falta el acta de revisión',
      detalle: 'Ahorro por conciliar. Solicita la medición de terreno a ADM-01.',
      accion: 'Ver alerta de seguimiento',
    }
  if (!r.pendiente)
    return {
      titulo: p.decision === 'aprobada' ? 'Acción aprobada · ADM-01' : 'Propuesta rechazada',
      detalle: p.motivo,
      accion: p.decision === 'aprobada' ? 'Revisar seguimiento' : 'Ver motivo del rechazo',
    }
  if (p.vencida)
    return {
      titulo: 'Oferta vencida',
      detalle: 'Se requiere una oferta vigente para autorizar el refuerzo.',
      accion: 'Revisar propuesta',
    }
  if (!p.activo.dias)
    return {
      titulo: 'P165 terminada',
      detalle: 'Revisa las partidas críticas del cierre actual.',
      accion: 'Revisar ruta crítica',
    }
  if (!r.sugerida) {
    const sugerida = p.escenarios.find((e) => e.id === p.optima)!
    return {
      titulo: 'Evaluar una cuadrilla de ' + sugerida.personas + ' personas',
      detalle:
        sugerida.entrega === p.activo.entrega
          ? 'Con ' +
            sugerida.personas +
            ' personas se mantiene el plazo. Revisa ' +
            (p.criticas.join(' y ') || 'la ruta crítica') +
            '.'
          : 'Compara el costo y la fecha de entrega antes de cambiar la dotación.',
      accion: 'Comparar escenarios',
    }
  }
  const atraso = p.activo.atraso
  const situacion = atraso
    ? 'La entrega sigue fuera de plazo. La meta es el ' + fecha(p.calculo.objetivo) + '.'
    : 'La proyección cumple la fecha contractual.'
  if (r.completa)
    return { titulo: 'Pendiente de jefatura', detalle: situacion, accion: 'Revisar para decidir' }
  if (r.cantidad && r.siguiente)
    return {
      titulo: r.cantidad === 3 ? 'Falta un respaldo' : 'Faltan ' + (4 - r.cantidad) + ' respaldos',
      detalle: r.siguiente.origen + ' · ' + r.siguiente.titulo,
      accion: 'Revisar con el Controller',
    }
  if (medida === 12)
    return {
      titulo: atraso ? 'La meta sigue en riesgo' : 'Validar la propuesta de 12 personas',
      detalle: atraso
        ? 'Entrega el ' +
          fecha(p.activo.entrega) +
          ' frente al ' +
          fecha(p.calculo.objetivo) +
          ' comprometido.'
        : 'Comprueba los cuatro respaldos antes de decidir.',
      accion: 'Revisar respaldos',
    }
  if (p.impacto?.antes.id === p.impacto?.despues.id && p.impacto) {
    return {
      titulo: 'Cierre actualizado · ' + p.activo.id,
      detalle:
        'Partidas críticas · ' +
        (p.criticas.join(' y ') || 'Ninguna') +
        '. ' +
        (atraso ? 'Revisa la nueva fecha de entrega.' : 'En fecha.'),
      accion: medida === 8 ? 'Comparar 8 y 12 personas' : 'Comparar escenarios',
    }
  }
  return {
    titulo: atraso ? 'Evaluar el refuerzo de P165' : 'Revisar la dotación disponible',
    detalle: 'Partidas críticas · ' + (p.criticas.join(' y ') || 'Ninguna') + '.',
    accion: caso.tareas.length ? 'Revisar con el Controller' : 'Comparar escenarios',
  }
}
