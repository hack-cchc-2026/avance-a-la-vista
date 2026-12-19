import React from 'react'
import { I } from './ui'

const opciones = [
  ['si', 'Sí', 'Check'],
  ['no', 'No', 'X'],
  ['desconocido', 'Por verificar', 'Clock3'],
] as const
type Opcion = (typeof opciones)[number][0]

export function OpcionesRespuesta({
  valor, elegir, descripcion,
}: {
  valor: Opcion | ''
  elegir: (v: Opcion) => void
  descripcion?: string
}) {
  return (
    <div className="opciones-respuesta">
      {opciones.map(([codigo, texto, icono]) => (
        <label key={codigo} data-respuesta={codigo}>
          <input
            type="radio"
            name="respuesta"
            value={codigo}
            required
            checked={valor === codigo}
            onChange={() => elegir(codigo)}
            aria-describedby={descripcion}
          />
          <I name={icono} size={18} />
          {texto}
        </label>
      ))}
    </div>
  )
}
