// La luz sigue al puntero sobre las superficies oscuras y el menú. Solo cambia dos variables CSS.
const superficies = '.siguiente51, .inv-informe, .rail51'
if (matchMedia('(hover: hover) and (pointer: fine)').matches)
  document.addEventListener(
    'pointermove',
    (e) => {
      const s = (e.target as Element).closest?.<HTMLElement>(superficies)
      if (!s || matchMedia('(prefers-reduced-motion: reduce)').matches) return
      const r = s.getBoundingClientRect()
      s.style.setProperty('--luz-x', e.clientX - r.left + 'px')
      s.style.setProperty('--luz-y', e.clientY - r.top + 'px')
    },
    { passive: true },
  )

export {}
