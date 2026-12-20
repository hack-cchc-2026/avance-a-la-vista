import simbolo from './assets/simbolo.svg'

// Sin preguntas sugeridas. La consulta la escribe siempre la persona.
export function Inicio() {
  return (
    <div className="ch-inicio">
      <div className="ch-saludo">
        <img src={simbolo} alt="" width="44" height="44" />
        <h2>¿Qué quieres revisar?</h2>
      </div>
    </div>
  )
}
