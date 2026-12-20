import React from 'react'

export function Plano() {
  return (
    <svg
      className="plano"
      aria-hidden="true"
      viewBox="0 0 300 290"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.1"
      strokeLinejoin="round"
    >
      <path d="M18 81v130M150 15v130M282 81v130M150 147v130" strokeDasharray="3 5" />
      {[130, 91].map((offset) => (
        <g key={offset} transform={'translate(0 ' + offset + ')'}>
          <path
            d="M18 81 150 15 282 81 150 147Z M18 81v10l132 66 132-66V81 M150 147v10"
            fill="currentColor"
            fillOpacity=".09"
          />
          {Array.from({ length: 7 }, (_, i) => (
            <path
              key={i}
              d={
                'M' +
                (34.5 + i * 16.5) +
                ' ' +
                (72.75 - i * 8.25) +
                'l132 66 M' +
                (34.5 + i * 16.5) +
                ' ' +
                (89.25 + i * 8.25) +
                'l132 -66'
              }
              opacity=".52"
              strokeWidth=".8"
            />
          ))}
        </g>
      ))}
      <path d="M18 81 150 15 282 81 150 147Z" stroke="var(--glow)" strokeWidth="2.6" />
      <path d="M0 90 300 -60 M0 72 300 222 M0 222 300 72 M0 -60 300 90" opacity=".62" />
      {[
        [18, 81],
        [150, 15],
        [282, 81],
        [150, 147],
      ].map(([x, y]) => (
        <circle key={y + '-' + x} cx={x} cy={y} r="3" fill="var(--glow)" stroke="none" />
      ))}
    </svg>
  )
}
