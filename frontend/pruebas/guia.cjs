// Capturas complementarias del recorrido, siempre sobre la misma versión y el mismo ensayo.
const path = require('node:path')
const fs = require('node:fs')
const paginas = {
  '01-Base': '01-resumen',
  '17-Capacidad': '02-capacidad',
  '18-Doce': '03-evidencia',
  '19-Bodega': '04-bodega',
  '20-Listo': '05-jefatura',
  '22-Acta': '06-control',
  '07-Lote-12': '07-lote',
  '24-Ruta-P040': '08-ruta',
}

module.exports = async function guia(p, estado, carpeta) {
  if (!paginas[estado] || !carpeta) return
  const anchoOriginal = p.viewportSize()
  const desplazamiento = await p.evaluate(() => window.scrollY)
  await p.evaluate(() => window.scrollTo(0, 0))
  const prefijo = path.join(carpeta, paginas[estado])
  const mediciones = {}
  for (const [width, height] of [[1366,768],[768,1024],[320,640],[390,844]]) {
    await p.setViewportSize({ width, height })
    await p.evaluate(async () => {
      await document.fonts.ready
      await Promise.all([...document.images].map(img => img.decode()))
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))
    })
    const opciones = { animations: 'disabled', style: '.flotante:not(.error){display:none!important}' }
    await p.screenshot({ ...opciones, path: prefijo + '-' + width + '.png' })
    if (width === 390 || width === 1366)
      await p.screenshot({
        ...opciones, fullPage: true, path: prefijo + '-' + width + '-completa.png',
        // En la lámina extendida, el pie ocupa su reserva al final. La captura visible no se altera.
        style: opciones.style + '#root{position:relative}.pie-movil{position:absolute!important}',
      })
    mediciones[width] = await p.evaluate(() => {
      const chicos = []
      for (const control of document.querySelectorAll('button, a, input, select, summary, [role=option]')) {
        const objetivo = control.closest('input[type=radio]')?.closest('label') || control
        const {width, height} = objetivo.getBoundingClientRect()
        if (!width || !height || !control.checkVisibility()) continue
        if (width < 43.99 || height < 43.99)
          chicos.push([objetivo.getAttribute('aria-label') || objetivo.innerText || objetivo.className, width, height])
      }
      return { ancho: document.documentElement.scrollWidth, alto: document.documentElement.scrollHeight, chicos }
    })
  }
  fs.writeFileSync(prefijo + '.json', JSON.stringify(mediciones,null,2))
  await p.setViewportSize(anchoOriginal)
  await p.evaluate(y => window.scrollTo(0, y), desplazamiento)
}
