import { memo } from 'react'
import { Handle, Position } from '@xyflow/react'

// Neo4j Bloom & AuraDB color palettes
const COLOR_CONFIG = {
  Entity: {
    bg: '#F5A384',      // Warm terracotta / peach
    border: '#E27D60',
    text: '#2D1810',
    badge: '#E27D60',
    size: 72,
  },
  Chunk: {
    bg: '#E066A6',      // Vibrant pink / magenta
    border: '#C04584',
    text: '#FFFFFF',
    badge: '#C04584',
    size: 64,
  },
  Document: {
    bg: '#4DD0E1',      // Soft cyan / teal
    border: '#00ACC1',
    text: '#004D40',
    badge: '#00ACC1',
    size: 80,
  },
  Fallback: {
    bg: '#9FA8DA',
    border: '#5C6BC0',
    text: '#1A237E',
    badge: '#5C6BC0',
    size: 68,
  },
}

function Neo4jCircleNode({ data, selected }) {
  const type = data.type ?? 'Entity'
  const conf = COLOR_CONFIG[type] ?? COLOR_CONFIG.Fallback
  const label = data.label ?? data.name ?? 'Node'
  const size = conf.size

  return (
    <div
      style={{
        width: `${size}px`,
        height: `${size}px`,
        backgroundColor: conf.bg,
        borderColor: selected ? '#FFFFFF' : conf.border,
        boxShadow: selected
          ? '0 0 0 3px rgba(255,255,255,0.8), 0 8px 24px rgba(0,0,0,0.5)'
          : '0 4px 12px rgba(0,0,0,0.25)',
      }}
      className={`relative flex flex-col items-center justify-center rounded-full border-2 p-1.5 text-center cursor-pointer select-none transition-all duration-150 hover:scale-105 active:scale-95 group`}
      title={`${type}: ${label}`}
    >
      {/* Hidden connection handles around the perimeter */}
      <Handle type="target" position={Position.Top} className="!opacity-0 !size-1" />
      <Handle type="source" position={Position.Bottom} className="!opacity-0 !size-1" />
      <Handle type="target" position={Position.Left} className="!opacity-0 !size-1" />
      <Handle type="source" position={Position.Right} className="!opacity-0 !size-1" />

      {/* Node label inside bubble */}
      <span
        style={{ color: conf.text }}
        className="block w-full max-w-[90%] truncate text-[11px] font-bold leading-tight tracking-tight pointer-events-none"
      >
        {label}
      </span>

      {/* Type badge on hover */}
      <span
        style={{ backgroundColor: conf.badge }}
        className="absolute -bottom-2 opacity-0 group-hover:opacity-100 transition-opacity rounded-full px-1.5 py-0.2 text-[8px] font-semibold text-white uppercase tracking-wider shadow-sm pointer-events-none whitespace-nowrap z-10"
      >
        {type}
      </span>
    </div>
  )
}

export default memo(Neo4jCircleNode)
