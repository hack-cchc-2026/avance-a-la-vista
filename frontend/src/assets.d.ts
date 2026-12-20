declare module '*.svg' {
  const path: string
  export default path
}
declare module '*.csv?raw' {
  const texto: string
  export default texto
}

declare module '*.xlsx?url' {
  const url: string
  export default url
}
