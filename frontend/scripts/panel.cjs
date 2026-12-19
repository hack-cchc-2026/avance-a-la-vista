const fs = require('node:fs')
const path = require('node:path')
const build = require('esbuild')
const postcss = require('postcss')
const tailwind = require('tailwindcss')
async function preparar() {
  const salida = process.env.SALIDA || 'dist'
  const principal = await postcss([tailwind(require('../tailwind.config.cjs'))]).process(
    fs.readFileSync('src/styles.css', 'utf8'),
    { from: 'src/styles.css' },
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
    loader: { '.webp': 'file', '.svg': 'file', '.woff2': 'file' },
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
}
preparar().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
