// Hand-rolled SVG bar chart (no chart library needed for one comparison view).
export default function BarChart({ items, valueFormat = (v) => String(v), title }) {
  const width = 560
  const barH = 26
  const gap = 14
  const labelW = 90
  const height = items.length * (barH + gap) + 10
  const max = Math.max(...items.map((i) => i.value || 0), 0.0001)
  const plotW = width - labelW - 70

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full"
      role="img"
      aria-label={title ?? 'Metric comparison'}
    >
      {title && (
        <text x="0" y="12" className="fill-muted-foreground text-[11px]">
          {title}
        </text>
      )}
      <g transform={`translate(0, ${title ? 24 : 0})`}>
        {items.map((item, i) => {
          const y = i * (barH + gap)
          const w = Math.max(2, ((item.value || 0) / max) * plotW)
          const color = item.color ?? '#34d399'
          return (
            <g key={item.label}>
              <text
                x={labelW - 8}
                y={y + barH / 2}
                textAnchor="end"
                dominantBaseline="central"
                className="fill-foreground text-[11px]"
              >
                {item.label}
              </text>
              <rect x={labelW} y={y} width={plotW} height={barH} rx="4" className="fill-muted/60" />
              <rect x={labelW} y={y} width={w} height={barH} rx="4" fill={color} opacity="0.85" />
              <text
                x={labelW + w + 8}
                y={y + barH / 2}
                dominantBaseline="central"
                className="fill-muted-foreground text-[11px] tabular-nums"
              >
                {valueFormat(item.value)}
              </text>
            </g>
          )
        })}
      </g>
    </svg>
  )
}
