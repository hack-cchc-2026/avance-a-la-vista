import { useRef, useState } from 'react'
import { gestionar, ErrorGestion, type Obra } from './carteraDatos'
import { type Escenario, type Serie } from './cortes'
import { fecha } from './formato'
import { ejemplos } from './ejemplosSemanales'
import { I, Modal, type IconName } from './ui'

const opciones: { id: Escenario; nombre: string; ayuda: string; icono: IconName }[] = [
  {
    id: 'ruta',
    nombre: 'Cambio de ruta crítica',
    ayuda: 'Identifica qué frente fija la entrega.',
    icono: 'GitFork',
  },
  {
    id: 'margen',
    nombre: 'Pérdida de margen',
    ayuda: 'Rastrea el origen de un sobrecosto.',
    icono: 'ChartNoAxesCombined',
  },
  {
    id: 'recuperacion',
    nombre: 'Recuperación de plazo',
    ayuda: 'Comprueba cuándo se recupera la fecha.',
    icono: 'CalendarDays',
  },
]

type Confirmar = { cerrar: () => void; actualizar: (id: number) => Promise<void> }

function useEnvio({ cerrar, actualizar }: Confirmar) {
  const bloqueo = useRef(false)
  const [ocupado, espera] = useState(false)
  const [error, avisar] = useState('')
  const [incierto, comprobar] = useState(false)
  async function enviar(datos: object) {
    if (bloqueo.current) return
    bloqueo.current = true
    espera(true)
    avisar('')
    try {
      const { id } = await gestionar<{ id: number }>('semanal', datos)
      await actualizar(id)
    } catch (e) {
      const dudoso = !(e instanceof ErrorGestion) || e.codigo !== 422
      comprobar(dudoso)
      avisar(
        dudoso
          ? 'Comprueba el estado de la obra antes de volver a intentarlo. ' +
              (e instanceof ErrorGestion
                ? e.message
                : 'No se recibió la confirmación del servidor.')
          : e.message
      )
    } finally {
      bloqueo.current = false
      espera(false)
    }
  }
  return {
    ocupado,
    error,
    enviar,
    incierto,
    avisar,
    salir: () => {
      if (!bloqueo.current) cerrar()
    },
  }
}

export function CrearSemanas(props: Confirmar) {
  const [caso, elegir] = useState<Escenario>('ruta')
  const { ocupado, error, enviar, incierto, salir } = useEnvio(props)
  return (
    <Modal
      sub="Datos simulados · Rancagua"
      title="Nuevo ensayo semanal"
      close={salir}
      kind="ev-modal"
    >
      <p>
        Crea una obra de prueba con cuatro cortes. Podrás importar cada semana por separado, sin
        alterar DEMO-01.
      </p>
      <fieldset className="ev-opciones" disabled={ocupado || incierto}>
        <legend className="sr-only">Caso del ensayo</legend>
        {opciones.map((op) => (
          <label key={op.id}>
            <I name={op.icono} size={22} />
            <span>
              <b>{op.nombre}</b>
              <small>{op.ayuda}</small>
            </span>
            <input
              type="radio"
              name="tipo-ensayo"
              checked={op.id === caso}
              onChange={() => elegir(op.id)}
            />
          </label>
        ))}
      </fieldset>
      {error && (
        <p className="ev-error" role="alert">
          {error}
        </p>
      )}
      <div className="ev-fin">
        <button className="vbtn" disabled={ocupado} onClick={salir}>
          {incierto ? 'Cerrar y actualizar' : 'Cancelar'}
        </button>
        <button
          className="vbtn primary"
          disabled={ocupado || incierto}
          onClick={() => enviar({ accion: 'crear', escenario: caso })}
        >
          {ocupado ? 'Creando…' : 'Crear ensayo'} <I name="ArrowRight" />
        </button>
      </div>
    </Modal>
  )
}

export function CargarSemana({
  obra,
  serie,
  obsoleta,
  ...props
}: Confirmar & { obra: Obra; serie: Serie; obsoleta: boolean }) {
  const semana = serie.cortes.length + 1
  const escenario = serie.escenario!
  const nombre = escenario + '-0' + semana + '.example.csv'
  const [archivo, preparar] = useState<{ nombre: string; csv: string }>()
  const [leyendo, leer] = useState(false)
  const { ocupado, error, enviar, incierto, salir, avisar } = useEnvio(props)
  async function seleccionar(f: File) {
    avisar('')
    if (f.size > 32000 || !f.name.toLowerCase().endsWith('.csv')) {
      avisar('Elige un CSV de hasta 32 kB.')
      return
    }
    leer(true)
    try {
      preparar({ nombre: f.name, csv: await f.text() })
    } catch {
      avisar('No se pudo leer el archivo. Vuelve a seleccionarlo.')
    } finally {
      leer(false)
    }
  }
  const bloqueado = ocupado || leyendo || incierto || obsoleta
  return (
    <Modal
      title={'Cargar semana ' + semana + ' de 4'}
      sub={'Corte del ' + fecha(serie.siguiente!, true)}
      close={salir}
      kind="ev-modal"
    >
      <p>{obra.nombre} · Datos simulados</p>
      {obsoleta && !ocupado && (
        <p className="ev-error" role="alert">
          El corte cambió en otra sesión. Puedes revisar este archivo antes de cerrar y actualizar
          la obra.
        </p>
      )}
      {archivo ? (
        <div className="ev-previa">
          <div>
            <I name="FileSpreadsheet" />
            <b>{archivo.nombre}</b>
            <button
              className="iconBtn"
              aria-label="Quitar archivo"
              disabled={bloqueado}
              onClick={() => {
                preparar(undefined)
                avisar('')
              }}
            >
              <I name="X" />
            </button>
          </div>
          <details>
            <summary>Ver filas del archivo</summary>
            <pre tabIndex={0}>{archivo.csv}</pre>
          </details>
          <p>
            Al confirmar, el motor validará las tres partidas y guardará el corte con sus actas. Si
            una fila falla, no se aplicará ninguna.
          </p>
        </div>
      ) : (
        <div className="ev-elegir">
          <label>
            <I name="CloudUpload" size={26} />
            <b>{leyendo ? 'Leyendo…' : 'Seleccionar CSV'}</b>
            <small>Archivo esperado · {nombre}</small>
            <input
              aria-label="Seleccionar CSV"
              type="file"
              accept=".csv,text/csv"
              disabled={bloqueado}
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = ''
                if (f) void seleccionar(f)
              }}
            />
          </label>
          <button
            className="linkbtn"
            disabled={bloqueado}
            onClick={() => {
              avisar('')
              preparar({ nombre, csv: ejemplos[escenario][semana - 1] })
            }}
          >
            Usar ejemplo de esta semana <I name="ArrowRight" size={16} />
          </button>
        </div>
      )}
      {error && (
        <p className="ev-error" role="alert">
          {error}
        </p>
      )}
      <div className="ev-fin">
        <button className="vbtn" disabled={ocupado} onClick={salir}>
          {incierto || obsoleta ? 'Cerrar y actualizar' : 'Cancelar'}
        </button>
        <button
          className="vbtn primary"
          disabled={bloqueado || !archivo}
          onClick={() =>
            archivo &&
            enviar({
              id: obra.id,
              revision: obra.revision,
              accion: 'cargar',
              semana,
              csv: archivo.csv,
            })
          }
        >
          {ocupado ? 'Validando…' : 'Confirmar corte'}
        </button>
      </div>
    </Modal>
  )
}
