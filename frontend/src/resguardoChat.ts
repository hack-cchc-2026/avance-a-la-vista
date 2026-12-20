// Aplicar también a datos de hilos anteriores y a la descarga, independientemente del servidor.
const campoPrivado = /^(?:authorization|proxy-authorization|bearer|cookie|set-cookie|password|contrase[ñn]a|secret|token|(?:access|refresh)[_-]?token|api[ _-]?key|deepseek_key|openai_api_key|base64|texto_adjunto|contenido_adjunto|session_id|sid|reasoning|reasoning_content|thinking|chain_of_thought)$/i
const contenidoPrivado = /\b(?:bearer|basic)\s+\S|\bsk-[\w-]{8,}|\bgh[pousr]_[\w-]{10,}|\beyJ[\w-]+\.[\w-]+\.[\w-]+|-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:api[ _-]?key|openai_api_key|deepseek_key|password|contrase[ñn]a|secret|authorization|token|cookie|(?:access|refresh)[_-]?token|session_id|base64|reasoning(?:_content)?|chain_of_thought|thinking|texto_adjunto|contenido_adjunto)\b["']?\s*[:=]|(?:https?|javascript|file|data|vbscript)\s*:(?:\/\/|[^\s])|<\s*\/?\s*(?:script|style|img|iframe|svg|object|form|a|link|think|thinking|analysis|reasoning|adjunto)\b|\]\s*\(\s*\/\/|[\u202a-\u202e\u2066-\u2069]/i

export function filtroChat(clave: string, valor: unknown) {
  if (campoPrivado.test(clave) || contenidoPrivado.test(clave.normalize('NFKC'))) return undefined
  if (clave === 'fragmentos' && typeof valor === 'object') return undefined
  if (typeof valor === 'string' && contenidoPrivado.test(valor.normalize('NFKC')))
    return '[Contenido reservado]'
  return valor
}
