// Una base efímera por suite. Solo el servidor lanzado aquí puede habilitar su prueba.
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const readline = require('node:readline')

const frontend = path.resolve(__dirname, '..')
const raiz = path.dirname(frontend)
const puertos = {
  obras226: 18908,
  chatPropio: 18907,
  resumenObra: 18905,
  consistencia: 18904,
  chat55: 18903,
  intervencion53: 18899,
  integracion54: 18902,
  decision53: 18901,
  evolucion52: 18896,
  espacio51: 18895,
  agentes18: 18898,
  v5: 18892,
  recorrido: 18893,
  chat: 18894,
  interfaz: 18885,
  vida: 18906,
}
const opciones = process.argv.slice(2)
const grail = opciones.includes('--grail')
const indice = opciones.includes('--indice')
const tema = opciones.includes('--oscuro') ? 'dark' : 'light'
const evidencia = path.join(raiz, '.local', 'pruebas', tema === 'dark' ? 'oscuro' : '')
const seleccion = opciones.filter((n) => !['--grail', '--indice', '--oscuro'].includes(n))
const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3')

async function probar(nombre) {
  const puerto = puertos[nombre]
  const url = 'http://127.0.0.1:' + puerto
  const carpeta = fs.mkdtempSync(path.join(os.tmpdir(), 'odinia-' + nombre + '-'))
  const args = [
    '-B',
    'iniciar.py',
    '--puerto',
    String(puerto),
    '--bd-prueba',
    path.join(carpeta, 'ensayo.sqlite3'),
    '--sin-navegador',
    '--solo-local',
  ]
  if (grail) args.push('--grail')
  const env = {
    ...process.env,
    PANEL_TEST: url,
    PANEL_TEMA: tema,
    EVIDENCIA_PANEL: evidencia,
    ENSAYO_TEMPORAL: 'SI',
    GRAIL: grail ? 'SI' : 'NO',
    INDICE: indice ? 'SI' : 'NO',
    EJEMPLOS: path.join(raiz, 'mvp', 'demo', 'ejemplos'),
    CAPTURA_18: path.join(evidencia, 'contraste.png'),
    VISTAS: path.join(evidencia, 'vistas'),
    GUIA: path.join(evidencia, 'guia'),
    PYTHONIOENCODING: 'utf-8',
  }
  for (const clave of ['DEEPSEEK_KEY', 'OPENAI_API_KEY']) delete env[clave]
  console.log('\nPrueba ' + nombre + ' (' + tema + ') en ' + url)
  const servidor = spawn(python, args, { cwd: raiz, env, stdio: ['ignore', 'pipe', 'inherit'] })
  const salida = readline.createInterface({ input: servidor.stdout })
  let prueba
  function detener() {
    prueba?.kill()
    servidor.kill()
  }
  process.once('SIGINT', detener)
  process.once('SIGTERM', detener)
  try {
    // Nunca usar un servidor ajeno cuando el puerto ya está ocupado.
    await new Promise((resolve, reject) => {
      const espera = setTimeout(() => reject(new Error('El servidor no arrancó en 30 s')), 30000)
      servidor.once('error', (error) => {
        clearTimeout(espera)
        reject(error)
      })
      servidor.once('exit', () => {
        clearTimeout(espera)
        reject(new Error('El servidor terminó antes de iniciar ' + nombre))
      })
      salida.on('line', (linea) => {
        if (linea.trim() === url + '/') {
          clearTimeout(espera)
          resolve()
        }
      })
    })
    const argumentos = ['pruebas/' + nombre + '.cjs']
    if (nombre === 'agentes18') argumentos.push(carpeta)
    prueba = spawn(process.execPath, argumentos, {
      cwd: frontend,
      env,
      stdio: 'inherit',
      timeout: 240000,
    })
    const [codigo, senal] = await once(prueba, 'exit')
    if (codigo !== 0) throw new Error('Falló ' + nombre + ' (' + (senal || codigo) + ')')
  } finally {
    process.removeListener('SIGINT', detener)
    process.removeListener('SIGTERM', detener)
    salida.close()
    if (servidor.pid && servidor.exitCode === null && servidor.signalCode === null) {
      const fin = once(servidor, 'exit')
      servidor.kill()
      await fin
    }
    fs.rmSync(carpeta, { recursive: true, force: true, maxRetries: 3 })
  }
}

async function ejecutar() {
  const nombres = seleccion.length ? seleccion : Object.keys(puertos)
  for (const nombre of nombres) {
    if (!Object.hasOwn(puertos, nombre)) throw new Error('Prueba desconocida: ' + nombre)
  }
  const compilado = ['index.html', 'p165.js', 'p165.css']
  if (compilado.some((archivo) => !fs.existsSync(path.join(frontend, 'dist', archivo))))
    throw new Error('Compila el panel antes con npm run build.')
  if (indice && !fs.existsSync(path.join(raiz, 'mvp', '.local', 'modelo_plazo.json')))
    throw new Error('Instala el modelo de plazo según mvp/README.md antes de usar --indice.')
  for (const carpeta of ['vistas', 'guia', 'interacciones'])
    fs.mkdirSync(path.join(evidencia, carpeta), { recursive: true })
  for (const nombre of nombres) await probar(nombre)
  console.log('\nPruebas correctas: ' + nombres.length + '. Capturas en ' + evidencia)
}

ejecutar().catch((e) => {
  console.error(e.message)
  process.exitCode = 1
})
