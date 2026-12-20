// Aplicar también a datos de hilos anteriores y a la descarga, independientemente del servidor.
const nombresPrivados = /(?:authorization|proxy-authorization|bearer|cookie|set-cookie|password|contrase[ñn]a|secret|token|(?:access|refresh)[_-]?token|api[ _-]?key|deepseek_key|openai_api_key|base64|texto_adjunto|contenido_adjunto|session_id|sid|reasoning|reasoning_content|thinking|chain_of_thought)/.source
const campoPrivado = new RegExp('^' + nombresPrivados + '$', 'i')
const asignacionPrivada = new RegExp(String.raw`\b${nombresPrivados}\b["']?\s*[:=]`, 'i')
const contenidoPrivado = /[?&](?:code|key|token)=|\b(?:bearer|basic)\s+\S|\bsk-[\w-]{8,}|\bgh[pousr]_[\w-]{10,}|\beyJ[\w-]+\.[\w-]+\.[\w-]+|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:https?|javascript|file|data|vbscript)\s*:(?:\/\/|[^\s])|<\s*\/?\s*(?:script|style|img|iframe|svg|object|form|a|link|think|thinking|analysis|reasoning|adjunto)\b|\]\s*\(\s*\/\/|[\u202a-\u202e\u2066-\u2069\x00]/i

function reservado(texto: string) {
  const normal = texto.normalize('NFKC')
  return asignacionPrivada.test(normal) || contenidoPrivado.test(normal)
}

export function filtroChat(clave: string, valor: unknown) {
  if (campoPrivado.test(clave.normalize('NFKC')) || reservado(clave)) return undefined
  // Solo se publica el recuento. Las páginas de lectura nunca forman parte de la traza.
  if (clave === 'fragmentos' && (!Number.isSafeInteger(valor) || Number(valor) < 0)) return undefined
  if (typeof valor === 'string' && reservado(valor))
    return '[Contenido reservado]'
  return valor
}
