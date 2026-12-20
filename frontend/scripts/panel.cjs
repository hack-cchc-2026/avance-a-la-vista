const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const build = require('esbuild')
const postcss = require('postcss')
const tailwind = require('tailwindcss')

// Rutas relativas y bytes sin transformar para que el mismo paquete funcione en otra máquina.
// El lanzador Python comprueba las mismas entradas sin requerir Node en la distribución.
function huellas(directorio, incluir = () => true) {
  const archivos = {}
  function recorrer(relativa) {
    for (const entrada of fs.readdirSync(path.join(directorio, relativa), {
      withFileTypes: true,
    })) {
      if (entrada.name.startsWith('.')) continue
      const ruta = path.posix.join(relativa, entrada.name)
      if (!incluir(ruta)) continue
      if (entrada.isDirectory()) recorrer(ruta)
      if (entrada.isFile()) {
        const bytes = fs.readFileSync(path.join(directorio, ruta))
        archivos[ruta] = createHash('sha256').update(bytes).digest('hex')
      }
    }
  }
  recorrer('')
  return archivos
}

function fuentes() {
  const entradas = huellas(
    '.',
    (ruta) =>
      /^(src|scripts|public)(\/|$)/.test(ruta) ||
      /^(index\.html|LICENCIAS\.txt|package(-lock)?\.json|tsconfig\.json|[\w.-]+\.config\.\w+)$/.test(
        ruta
      )
  )
  const carpeta = '../pruebas/cortes-semanales'
  const ejemplos = huellas(carpeta, (ruta) => ruta.endsWith('.example.csv'))
  for (const [nombre, hash] of Object.entries(ejemplos)) entradas[carpeta + '/' + nombre] = hash
  return entradas
}

async function preparar() {
  const entradas = fuentes()
  const salida = process.env.SALIDA || 'dist'
  const principal = await postcss([tailwind(require('../tailwind.config.cjs'))]).process(
    fs.readFileSync('src/styles.css', 'utf8'),
    { from: 'src/styles.css' }
  )
  await build.build({
    entryPoints: ['src/main.tsx'],
    outdir: salida,
    entryNames: 'p165',
    assetNames: 'p165-[name]-[hash]',
    bundle: true,
    minify: true,
    target: 'es2021',
    define: { 'process.env.NODE_ENV': '"production"' },
    nodePaths: (process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean),
    loader: { '.xlsx': 'dataurl', '.csv': 'text', '.svg': 'file', '.woff2': 'file' },
    plugins: [
      {
        name: 'estilos',
        setup(b) {
          b.onLoad({ filter: /styles\.css$/ }, () => ({
            loader: 'css',
            contents: principal.css,
            resolveDir: path.resolve('src'),
          }))
        },
      },
    ],
  })
  const html = fs
    .readFileSync('index.html', 'utf8')
    .replaceAll('%BASE_URL%', './')
    .replace('./src/assets/logo.svg', './favicon.svg')
    .replace('</head>', '<link rel="stylesheet" href="./p165.css"></head>')
    .replace('./src/main.tsx', './p165.js')
  fs.cpSync('public', salida, { recursive: true })
  fs.writeFileSync(path.join(salida, 'index.html'), html)
  fs.copyFileSync('LICENCIAS.txt', path.join(salida, 'licencias.txt'))
  if (JSON.stringify(fuentes()) !== JSON.stringify(entradas)) {
    throw Error('Las fuentes cambiaron mientras se compilaba el panel. Vuelve a compilar.')
  }
  const recursos = huellas(salida, (ruta) => ruta !== 'huella.json')
  fs.writeFileSync(path.join(salida, 'huella.json'), JSON.stringify({ entradas, recursos }))
}
preparar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
