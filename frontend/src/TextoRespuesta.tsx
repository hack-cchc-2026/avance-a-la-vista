import { useNombres } from './Nombres'
import React from 'react'
import { pesos, pesosConSigno, textoLocal } from './formato'
import { ConMontos } from './Cifras'

// Solo en la presentación. El registro, las citas documentales y las fuentes quedan intactos.
export function textoDeObra(texto: string) {
  const enteroCLP = /(?<![\w.,$+−-])(?:CLP[ \u00a0]+([+−-]?\d{1,15})|([+−-]?\d{1,15})[ \u00a0]+CLP|([+−-]?\$\d{1,15}))(?!\w|[.,]\d)/g
  const local = texto.replace(/\balza_materiales(?:_pct)?\s*=\s*/g, 'alza de materiales del ').replace(enteroCLP, (_, prefijo, sufijo, pesosBrutos) => {
    const valor = prefijo ?? sufijo ?? pesosBrutos
    const monto = Number(valor.replace('$', '').replace('−', '-'))
    return valor.startsWith('+') ? pesosConSigno(monto) : pesos(monto)
  })
  return textoLocal(local)
}

export function TextoRespuesta({ texto, contenido }: { texto: string; contenido?: (parte: string) => React.ReactNode }) {
  // En el Controller la moneda puede quedar fuera del énfasis. No alterar documentos del chat.
  const nombres = useNombres()
  const visible = nombres(texto)
  const lectura = contenido ? visible : visible
    .replace(/\bCLP[ \u00a0]+\*\*([+−-]?\d{1,15})\*\*/g, '**CLP $1**')
    .replace(/\*\*([+−-]?\d{1,15})\*\*[ \u00a0]+CLP\b/g, '**$1 CLP**')
  const render = contenido ?? ((parte: string) => <ConMontos texto={textoDeObra(parte)} />)
  return (
    <p className="ch-texto" style={{ overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>
      {lectura.split(/(\*\*[^*\n]+\*\*)/g).map((parte, i) => i % 2
        ? <strong key={i}>{render(parte.slice(2, -2))}</strong>
        : <React.Fragment key={i}>{render(parte)}</React.Fragment>
      )}
    </p>
  )
}
