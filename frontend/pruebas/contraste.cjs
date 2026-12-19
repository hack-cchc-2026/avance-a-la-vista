// Contrastes WCAG sRGB de las combinaciones de tokens usadas en el panel.
const fs = require('node:fs')
const fuentes = ['styles', 'resumen', 'interfaz', 'curva', 'gemelos', 'investigacion']
  .map(n => fs.readFileSync('src/' + n + '.css', 'utf8')).join('\n')
const tokens = Object.fromEntries([...fuentes.matchAll(/--([\w-]+):\s*(#[a-f\d]{3,6}|var\(--[\w-]+\));/ig)]
  .map(([,k,v]) => [k,v]))
function color(token) {
  if (token.startsWith('#')) return token
  const v = tokens[token]
  if (!v) throw new Error(token)
  return v.startsWith('var') ? color(v.slice(6,-1)) : v
}
function luminancia(hex) {
  const v = hex.slice(1)
  const pares = v.length === 3 ? [...v].map(c => c+c) : v.match(/../g)
  const [r,g,b] = pares.map(c => {
    const n = parseInt(c,16) / 255
    return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4
  })
  return 0.2126*r + 0.7152*g + 0.0722*b
}
const fila = []
function medir(frentes, fondos, minimo = 4.5) {
  for (const f of frentes.split(' ')) for (const b of fondos.split(' ')) {
    const [x,y] = [color(f),color(b)].map(luminancia).sort((a,b) => b-a)
    const ratio = (x+0.05)/(y+0.05)
    if (ratio < minimo) process.exitCode = 1
    fila.push([f,color(f),b,color(b),ratio.toFixed(2),minimo,ratio >= minimo ? 'OK' : 'REVISAR'])
  }
}
medir('ink mid muted navy deep ok error warning','surface paper light wash')
medir('muted','track')
medir('ok','ok-bg')
medir('error','error-bg')
medir('warning','warning-bg')
medir('warning-edge','warning-bg surface',3)
medir('surface','navy cta cta-hover deep slate-dark')
medir('surface texto-oscuro on-slate positivo-oscuro ok-on-dark warning-on-dark error-on-dark foco-oscuro',
  '#203657 #2f507e #1c2d47 #223e63')
medir('control-edge focus','surface paper light wash warning-bg ok-bg error-bg',3)
medir('plan earned actual','surface wash',3)
medir('cta-border','#1c2d47 #223e63',3)
console.log(['texto o trazo','color','fondo','color','relación','mínimo','resultado'].join('\t'))
for (const r of fila) console.log(r.join('\t'))
