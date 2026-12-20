import React, { useEffect, useRef, type ReactNode } from 'react'
import {
  Eye,
  EyeOff,
  Moon,
  Sun,
  Settings2,
  LogOut,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  ArrowUpRight,
  ArrowUp,
  FileText,
  MessageSquareText,
  Paperclip,
  PanelLeft,
  Trash2,
  FileChartColumn,
  ListChecks,
  Route,
  SquarePen,
  ShieldCheck,
  Bell,
  Box,
  Building2,
  CalendarDays,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleX,
  ClipboardCheck,
  Clock3,
  CloudUpload,
  Download,
  FileSpreadsheet,
  FileStack,
  FlaskConical,
  FolderOpen,
  GitFork,
  HardHat,
  History,
  Info,
  Layers,
  LayoutDashboard,
  LoaderCircle,
  LockKeyhole,
  MapPin,
  Maximize2,
  Minus,
  Ellipsis,
  MessageSquare,
  PencilLine,
  Plus,
  PlusCircle,
  RotateCcw,
  Scan,
  Search,
  Table2,
  Timer,
  TriangleAlert,
  Upload,
  X,
} from 'lucide'
const icons = {
  Eye,
  EyeOff,
  Moon,
  Sun,
  Settings2,
  LogOut,
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  ArrowUpRight,
  ArrowUp,
  FileText,
  MessageSquareText,
  Paperclip,
  PanelLeft,
  Trash2,
  FileChartColumn,
  ListChecks,
  Route,
  SquarePen,
  ShieldCheck,
  Bell,
  Box,
  Building2,
  CalendarDays,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleX,
  ClipboardCheck,
  Clock3,
  CloudUpload,
  Download,
  FileSpreadsheet,
  FileStack,
  FlaskConical,
  FolderOpen,
  GitFork,
  HardHat,
  History,
  Info,
  Layers,
  LayoutDashboard,
  LoaderCircle,
  LockKeyhole,
  MapPin,
  Maximize2,
  Minus,
  Ellipsis,
  MessageSquare,
  PencilLine,
  Plus,
  PlusCircle,
  RotateCcw,
  Scan,
  Search,
  Table2,
  Timer,
  TriangleAlert,
  Upload,
  X,
}
export type IconName = keyof typeof icons
export function I({
  name,
  size = 18,
  className = '',
}: {
  name: IconName
  size?: number
  className?: string
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={'ico ' + className}
    >
      {icons[name].map(([tag, attrs], key) => React.createElement(tag, { ...attrs, key }))}
    </svg>
  )
}
export const ErrorDeAccion = React.createContext('')
export function Modal({
  title,
  sub,
  close,
  children,
  kind = '',
}: {
  title: string
  sub?: string
  close: () => void
  children: ReactNode
  kind?: string
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const error = React.useContext(ErrorDeAccion)
  useEffect(() => {
    const d = ref.current!
    const previous = document.activeElement
    const propuesta = previous?.closest<HTMLElement>('#propuesta-actual')
    d.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      d.close()
      document.body.style.overflow = ''
      // Un salto de sección puede haber enviado el foco a su destino antes de este desmontaje.
      if (
        document.activeElement !== document.body &&
        document.activeElement !== previous &&
        document.activeElement?.isConnected
      )
        return
      if (
        previous instanceof HTMLElement &&
        previous.isConnected &&
        !previous.matches(':disabled') &&
        previous !== document.body
      )
        previous.focus({ preventScroll: true })
      else if (propuesta?.isConnected) propuesta.focus({ preventScroll: true })
      else (document.getElementById('reintentar-carga') ?? document.getElementById('principal'))?.focus()
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby="dlg-title"
      className={kind}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="dialog-inner">
        <header className="flex items-center justify-between gap-4">
          <div>
            {sub && <div className="eyebrow">{sub}</div>}
            <h2 id="dlg-title">{title}</h2>
          </div>
          <button aria-label="Cerrar" className="iconBtn" onClick={close}>
            <I name="X" size={21} />
          </button>
        </header>
        {error && (
          <p className="alerta" role="alert">
            {error}
          </p>
        )}
        {children}
      </div>
    </dialog>
  )
}
// Selección con indicador desplazable, inspirada en Smooth Tab de Kokonut UI.
export function Selector({
  dotacion = false,
  descripcion,
  disabled,
  busy,
  labels,
  values,
  current,
  select,
  aria,
}: {
  dotacion?: boolean
  descripcion?: string
  disabled?: boolean
  busy?: boolean
  labels: string[]
  values: number[]
  current: number
  select: (value: number) => void
  aria: string
}) {
  const grupo = React.useId()
  return (
    <div
      role={dotacion ? 'radiogroup' : 'group'}
      aria-label={aria}
      aria-describedby={descripcion}
      aria-busy={busy}
      className="selector"
      style={{ '--items': values.length, '--position': values.indexOf(current) } as React.CSSProperties}
    >
      <div aria-hidden="true" className="sled" />
      {labels.map((label, i) =>
        dotacion ? (
          <label key={label}>
            <input
              type="radio"
              name={grupo}
              disabled={disabled}
              aria-disabled={busy || undefined}
              checked={values[i] === current}
              value={values[i]}
              onChange={() => !busy && select(values[i])}
            />
            {label}
          </label>
        ) : (
          <button
            key={label}
            disabled={disabled}
            aria-disabled={busy || undefined}
            onClick={() => !busy && select(values[i])}
            aria-pressed={values[i] === current}
          >
            {label}
          </button>
        ),
      )}
    </div>
  )
}
