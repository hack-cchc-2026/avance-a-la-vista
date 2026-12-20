import React, { useEffect, useId, useMemo, useRef, useState } from 'react'
import type { Panel, Respaldo } from './motor'
import { requisitos, revision } from './propuesta'
import { nombreAgente } from './secciones'
import { I, Modal, type IconName } from './ui'

type Vista =
  | 'Análisis'
  | 'Chat'
  | 'Resumen'
  | 'Controller'
  | 'Gemelos'
  | 'Partidas'
  | 'Importar'
  | 'Decisión'
  | 'Promesas'
  | 'Archivo'
  | 'Bitácora'
export type Destino =
  | { tipo: 'partida'; id: string }
  | { tipo: 'zona'; zona: string }
  | { tipo: 'respaldo'; clave: Respaldo }
  | { tipo: 'vista'; vista: Vista }

type Opcion = {
  destino: Destino
  titulo: string
  detalle: string
  icono: IconName
  palabras: string[]
}

const vistas: [Vista, IconName, string, string][] = [
  [
    'Análisis',
    'ChartNoAxesCombined',
    'Curva S de la obra',
    'plan ganado real costos SPI CPI SV CV',
  ],
  [
    'Archivo',
    'FolderOpen',
    'Memoria documental',
    'actas documentos evidencia contradicciones diferencias',
  ],
  [
    'Resumen',
    'LayoutDashboard',
    'Utilidad, entrega y decisión',
    'hoy inicio cierre ejecutivo margen escenario',
  ],
  [
    'Controller',
    'Scan',
    'Seguimiento de la entrega',
    'investigacion h05 alertas preguntas consultas acta',
  ],
  [
    'Chat',
    'MessageSquareText',
    'Consultas sobre la obra y sus documentos',
    'preguntar adjuntar inteligencia artificial conversar chat en vivo ia odinia',
  ],
  ['Gemelos', 'Box', 'Condiciones por rol', 'terreno direccion administracion bodega evidencia'],
  ['Partidas', 'Layers', 'Catálogo de la obra', 'avance ficha costos plantilla'],
  ['Importar', 'CloudUpload', 'Archivos y vista previa', 'carga multiple excel csv xlsx'],
  [
    'Decisión',
    'GitFork',
    'Dotación y ruta crítica',
    'personas trabajadores comparar escenarios propuesta aprobacion jefatura',
  ],
  [
    'Promesas',
    'ClipboardCheck',
    'Compromisos de obra',
    'acta verificar indice confiabilidad prometer',
  ],
  ['Bitácora', 'History', 'Historial de cambios', 'registro versiones seguimiento'],
]
const sinonimos: Record<Respaldo, string> = {
  personal: 'cuadrilla trabajadores',
  material: 'materiales stock reposicion',
  fabrica: 'administracion proveedor fab123',
  facultad: 'direccion presupuesto permisos',
}
function normalizar(s: string) {
  return s
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
}
function opciones(panel: Panel) {
  const lista: Opcion[] = []
  function agregar(
    destino: Destino,
    titulo: string,
    detalle: string,
    icono: IconName,
    alias: string,
  ) {
    const texto = [destino.tipo + 's', titulo, detalle, alias].join(' ')
    lista.push({ destino, titulo, detalle, icono, palabras: normalizar(texto).split(' ') })
  }
  for (const [vista, icono, detalle, alias] of vistas) {
    const titulo = vista === 'Chat' ? nombreAgente : vista
    agregar({ tipo: 'vista', vista }, titulo, detalle, icono, alias)
  }
  const zonas = new Map<string, number>()
  for (const p of panel.partidas) zonas.set(p.zona, (zonas.get(p.zona) ?? 0) + 1)
  for (const [zona, cantidad] of [...zonas].sort(([a], [b]) => a.localeCompare(b))) {
    agregar(
      { tipo: 'zona', zona },
      zona,
      cantidad === 1 ? '1 partida' : cantidad + ' partidas',
      'MapPin',
      'sector frente ' + (zona.match(/\d+/)?.[0] ?? ''),
    )
  }
  if (revision(panel).habilitada) {
    for (const r of requisitos) {
      const estado = panel.respaldos[r.clave] ? 'Confirmado' : 'Pendiente'
      agregar(
        { tipo: 'respaldo', clave: r.clave },
        'Respaldo de ' + r.origen,
        r.titulo + ' (' + estado + ')',
        'ClipboardCheck',
        ['controller', 'validaciones', r.clave, sinonimos[r.clave]].join(' '),
      )
    }
  }
  for (const p of panel.partidas) {
    const critica = panel.criticas.includes(p.id) ? ', crítica' : ''
    const alias = [
      p.id,
      p.id.slice(1),
      'frente',
      p.id === 'P165' ? 'estructura metalica' : '',
    ].join(' ')
    agregar(
      { tipo: 'partida', id: p.id },
      p.actividad,
      p.zona + ', ' + p.estado + critica,
      'Layers',
      alias,
    )
  }
  return lista
}
function sugeridas(lista: Opcion[], panel: Panel) {
  // El frente que investiga el Controller tiene prioridad sobre el refuerzo de P165.
  const frentes = new Set([panel.investigacion.partida, 'P165', ...panel.criticas])
  const prioridades: (Opcion | undefined)[] = []
  for (const id of frentes) {
    const opcion = lista.find((o) => o.destino.tipo === 'partida' && o.destino.id === id)
    if (opcion) prioridades.push(opcion)
    if (prioridades.length === 2) break
  }
  prioridades.push(
    lista.find((o) => o.destino.tipo === 'vista' && o.destino.vista === 'Decisión'),
    lista.find((o) => o.destino.tipo === 'respaldo' && !panel.respaldos[o.destino.clave]),
    lista.find((o) => o.destino.tipo === 'vista' && o.destino.vista === 'Importar'),
  )
  return prioridades.filter((o): o is Opcion => o !== undefined)
}
function buscar(lista: Opcion[], texto: string, panel: Panel) {
  const consulta = normalizar(texto).replace(/\b([pz]) (\d+)\b/g, '$1$2')
  if (!texto.trim()) return sugeridas(lista, panel)
  if (!consulta) return []
  const partes = consulta
    .split(' ')
    .filter((t) => !['de', 'del', 'la', 'el', 'en', 'y'].includes(t))
  if (!partes.length) partes.push(consulta)
  const bloque = partes.includes('bloque') || partes.includes('frente')
  return lista.filter((o) =>
    partes.every((t) =>
      (bloque && t.length === 1) || (partes.length > 1 && /^\d+$/.test(t))
        ? o.palabras.includes(t)
        : o.palabras.some((p) => p.startsWith(t)),
    ),
  )
}

export function Buscador({
  panel,
  cerrar,
  saltar,
}: {
  panel: Panel
  cerrar: () => void
  saltar: (destino: Destino) => void
}) {
  const campo = useRef<HTMLInputElement>(null)
  const lista = useRef<HTMLDivElement>(null)
  const id = useId()
  const [texto, escribir] = useState('')
  const [indice, activar] = useState(0)
  const indiceObra = useMemo(() => opciones(panel), [panel])
  const resultados = useMemo(() => buscar(indiceObra, texto, panel), [indiceObra, texto, panel])
  const total = resultados.length
  const actual = indice < total ? indice : 0
  const estado = texto.trim()
    ? total + (total === 1 ? ' resultado' : ' resultados')
    : 'Accesos rápidos'

  useEffect(() => {
    campo.current?.focus({ preventScroll: true })
  }, [])
  function editar(valor: string) {
    escribir(valor)
    activar(0)
    if (lista.current) lista.current.scrollTop = 0
    campo.current?.focus({ preventScroll: true })
  }
  function teclas(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.nativeEvent.isComposing || !total) return
    if (e.key === 'Enter') {
      e.preventDefault()
      if (!e.repeat) saltar(resultados[actual].destino)
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      const siguiente = (actual + (e.key === 'ArrowDown' ? 1 : -1) + total) % total
      activar(siguiente)
      lista.current?.children[siguiente]?.scrollIntoView({ block: 'nearest' })
    }
  }
  return (
    <Modal
      title="Buscar en la obra"
      close={cerrar}
      kind="bo-dialog"
    >
      <div className="bo-campo">
        <I name="Search" size={20} />
        <input
          ref={campo}
          role="combobox"
          aria-label="Buscar en la obra"
          aria-autocomplete="list"
          aria-expanded="true"
          aria-controls={id}
          aria-activedescendant={total ? id + '-' + actual : undefined}
          placeholder="Partida, zona o responsable"
          autoComplete="off"
          spellCheck={false}
          enterKeyHint="go"
          maxLength={90}
          value={texto}
          onChange={(e) => editar(e.target.value)}
          onKeyDown={teclas}
        />
        {texto && (
          <button type="button" onClick={() => editar('')}>
            Limpiar
          </button>
        )}
      </div>
      <div className="bo-estado" role="status">
        {estado}
      </div>
      <div role="listbox" id={id} aria-label="Destinos" className="bo-lista" ref={lista}>
        {resultados.map(({ destino, titulo, detalle, icono }, i) => (
          <div
            key={destino.tipo === 'partida' ? destino.id : titulo}
            role="option"
            id={id + '-' + i}
            aria-selected={i === actual}
            onMouseDown={(e) => e.preventDefault()}
            onPointerMove={(e) => {
              if (e.pointerType === 'mouse' && actual !== i) activar(i)
            }}
            onClick={() => saltar(destino)}
          >
            <span className="bo-id">
              {destino.tipo === 'partida' ? destino.id : <I name={icono} size={19} />}
            </span>
            <span className="bo-texto">
              <strong>{titulo}</strong>
              <small>{detalle}</small>
            </span>
            <I name="ArrowRight" size={17} />
          </div>
        ))}
      </div>
      {!total && (
        <div className="bo-vacio">
          <I name="Search" size={25} />
          <h3>Sin coincidencias</h3>
          <p>Prueba otro código, actividad, zona o respaldo.</p>
        </div>
      )}
      <div className="bo-ayuda" aria-hidden="true">
        <span>
          <kbd>↑</kbd>
          <kbd>↓</kbd>Recorrer
        </span>
        <span>
          <kbd>Enter</kbd>Abrir
        </span>
        <span>
          <kbd>Esc</kbd>Cerrar
        </span>
      </div>
    </Modal>
  )
}
