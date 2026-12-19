let actual = 0
export function identificar(id: number) {
  actual = id
}
export function cuentaId() {
  return actual
}

export async function fetchPanel(ruta: string, opciones: RequestInit = {}) {
  const respuesta = await fetch(ruta, { ...opciones, mode: 'same-origin' })
  if (respuesta.status === 401 || respuesta.status === 403)
    window.dispatchEvent(new Event('odinia-sesion'))
  return respuesta
}
