// Comparar colores sRGB opacos, tanto en los tokens como en la cascada del navegador.
const assert = require('node:assert/strict')

function luminancia(color) {
  const hex = color.slice(1)
  const rgb = color.startsWith('#')
    ? (hex.length === 3 ? [...hex].map(c => c+c) : hex.match(/../g)).map(c => parseInt(c, 16))
    : color.match(/^rgb\((\d+), (\d+), (\d+)\)$/)?.slice(1).map(Number)
  assert.equal(rgb?.length, 3, 'Se requiere un color opaco: ' + color)
  const [r,g,b] = rgb.map(c => {
    const n = c / 255
    return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4
  })
  return 0.2126*r + 0.7152*g + 0.0722*b
}

function relacion(frente, fondo) {
  const [x,y] = [frente, fondo].map(luminancia).sort((a,b) => b-a)
  return (x+0.05)/(y+0.05)
}

async function legible(elemento) {
  await elemento.waitFor()
  const [texto, fondo] = await elemento.evaluate(n => {
    const color = getComputedStyle(n).color
    while (n && getComputedStyle(n).backgroundColor === 'rgba(0, 0, 0, 0)') n = n.parentElement
    return [color, n && getComputedStyle(n).backgroundColor]
  })
  assert(fondo, 'Falta el fondo de ' + elemento)
  const ratio = relacion(texto, fondo)
  assert(ratio >= 4.5, elemento + ' ' + texto + ' sobre ' + fondo + ' tiene contraste ' + ratio.toFixed(2))
}
module.exports = { relacion, legible }
