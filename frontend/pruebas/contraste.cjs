// Contrastes WCAG sRGB de las combinaciones de tokens usadas en el panel, en modo claro y oscuro.
const fs = require('node:fs')
const fuentes = ['styles', 'resumen', 'interfaz', 'curva', 'gemelos', 'investigacion']
  .map(n => fs.readFileSync('src/' + n + '.css', 'utf8')).join('\n')
const { relacion } = require('./legibilidad.cjs')
const postcss = require('postcss')
function leer(texto, selector) {
  const tokens = {}
  postcss.parse(texto).walkRules(regla => {
    if (!regla.selectors.includes(selector)) return
    regla.walkDecls(/^--/, d => { tokens[d.prop.slice(2)] = d.value })
  })
  return tokens
}
const claro = leer(fuentes, ':root')
const noche = fs.readFileSync('src/oscuro.css', 'utf8')
const oscuro = { ...claro, ...leer(noche, '&:root') }
const modos = { claro, oscuro, elevado: { ...oscuro, ...leer(noche, 'dialog') } }
const fondoPlano = oscuro['fondo-plano'].match(/#[a-f\d]{6}/gi).join(' ')
let modo = 'claro'
let tokens = claro
function color(token) {
  if (token.startsWith('#')) return token
  const v = tokens[token]
  if (!v) throw new Error(token)
  return v.startsWith('var') ? color(v.slice(6,-1)) : v
}
const fila = []
function medir(frentes, fondos, minimo = 4.5) {
  for (const f of frentes.split(' ')) for (const b of fondos.split(' ')) {
    const ratio = relacion(color(f), color(b))
    if (ratio < minimo) process.exitCode = 1
    fila.push([modo,f,color(f),b,color(b),ratio.toFixed(2),minimo,ratio >= minimo ? 'OK' : 'REVISAR'])
  }
}
for ([modo, tokens] of Object.entries(modos)) {
  medir('ink mid muted navy deep ok error warning','surface paper light wash')
  medir('muted','track')
  medir('ok','ok-bg')
  medir('error','error-bg')
  medir('warning','warning-bg')
  medir('warning-edge','warning-bg surface',3)
  medir('sobre-color','relleno-marino relleno-profundo cta cta-hover slate-dark slate-high toast')
  medir('borde-comparar', 'slate-high relleno-profundo', 3)
  medir('sobre-color texto-oscuro on-slate positivo-oscuro ok-on-dark warning-on-dark error-on-dark foco-oscuro',
    (modo === 'claro' ? '#203657 #2f507e' : fondoPlano) + ' #1c2d47 #223e63 #264a78')
  medir('control-edge focus','surface paper light wash warning-bg ok-bg error-bg',3)
  medir('plan earned actual','surface wash',3)
  medir('cta-border','#1c2d47 #223e63',3)
  medir('accent-text','surface paper light wash tint')
  medir('texto-chat','fondo-chat')
}
console.log(['modo','texto o trazo','color','fondo','color','relación','mínimo','resultado'].join('\t'))
for (const r of fila) console.log(r.join('\t'))
