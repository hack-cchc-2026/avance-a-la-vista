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

export function TextoRespuesta({ texto, contenido = parte => <ConMontos texto={textoDeObra(parte)} /> }: { texto: string; contenido?: (parte: string) => React.ReactNode }) {
  return (
    <p className="ch-texto" style={{ overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>
      {texto.split(/(\*\*[^*\n]+\*\*)/g).map((parte, i) => i % 2
        ? <strong key={i}>{contenido(parte.slice(2, -2))}</strong>
        : <React.Fragment key={i}>{contenido(parte)}</React.Fragment>
      )}
    </p>
  )
}
