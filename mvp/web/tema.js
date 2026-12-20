// Se carga antes del CSS, tanto en el panel como en la cartera de respaldo.
window.temaOdinia = (() => {
  'use strict'
  const clave = 'odinia-tema'
  const sistema = matchMedia('(prefers-color-scheme: dark)')
  const barra = document.querySelector('meta[name="theme-color"]')
  const oyentes = new Set()
  let preferencia = 'system'
  let actual

  function aplicar(valor) {
    preferencia = valor === 'dark' || valor === 'light' ? valor : 'system'
    actual = preferencia === 'system' ? (sistema.matches ? 'dark' : 'light') : preferencia
    document.documentElement.dataset.tema = actual
    if (barra) barra.content = actual === 'dark' ? '#0b1322' : '#16233a'
    for (const actualizar of oyentes) actualizar()
  }

  function cargar() {
    let guardado
    try {
      guardado = localStorage.getItem(clave)
    } catch {
      // La navegación privada puede impedir la lectura de preferencias.
      guardado = preferencia
    }
    aplicar(guardado)
  }

  function elegir(valor) {
    aplicar(valor)
    try {
      if (preferencia === 'system') localStorage.removeItem(clave)
      else localStorage.setItem(clave, preferencia)
    } catch {
      // Sin almacenamiento, el cambio sigue vigente en esta página.
    }
  }

  cargar()
  sistema.addEventListener('change', () => {
    if (preferencia === 'system') aplicar('system')
  })
  window.addEventListener('storage', e => {
    if (e.key === clave || e.key === null) cargar()
  })
  window.addEventListener('pageshow', e => {
    if (e.persisted) cargar()
  })

  return {
    actual: () => actual,
    preferencia: () => preferencia,
    elegir,
    alternar: () => elegir(actual === 'dark' ? 'light' : 'dark'),
    suscribir(actualizar) {
      oyentes.add(actualizar)
      return () => oyentes.delete(actualizar)
    },
  }
})()
