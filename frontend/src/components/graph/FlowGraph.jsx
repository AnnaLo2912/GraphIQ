import { Handle, Position } from '@xyflow/react'
import { Background, Controls, MiniMap, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'

const TYPE_STYLES = {
  Document: 'border-sky-500/60 bg-sky-500/10 text-sky-200',
  Chunk: 'border-amber-500/60 bg-amber-500/10 text-amber-200',
  Entity: 'border-emerald-500/60 bg-emerald-500/10 text-emerald-200',
}
const MINIMAP_COLORS = {
  Document: '#38bdf8',
  Chunk: '#fbbf24',
  Entity: '#34d399',
}
const FALLBACK = 'border-violet-500/60 bg-violet-500/10 text-violet-200'

function GraphNode({ data }) {
  const type = data.type ?? 'Entity'
  return (
    <div
      className={`rounded-lg border px-3 py-2 shadow-sm backdrop-blur-sm ${TYPE_STYLES[type] ?? FALLBACK}`}
      title={`${type}: ${data.label}`}
    >
      <Handle type="target" position={Position.Left} className="!size-1.5 !bg-border" />
      <p className="max-w-40 truncate text-xs font-semibold">{data.label}</p>
      <p className="text-[10px] uppercase tracking-wider opacity-60">{type}</p>
      <Handle type="source" position={Position.Right} className="!size-1.5 !bg-border" />
    </div>
  )
}

const NODE_TYPES = { graphNode: GraphNode }

// Converts the /api/graph payload into React Flow nodes/edges.
// Nodes are laid out in columns by type: Document | Chunk | Entity.
export function toFlowData(graph) {
  const rawNodes = graph?.nodes ?? []
  const rawEdges = graph?.edges ?? []

  const nodes = rawNodes.map((n) => ({ ...n, ref: n.label ?? n.id }))
  const lookup = new Map()
  for (const n of nodes) {
    lookup.set(String(n.id), n)
    if (n.label) lookup.set(String(n.label), n)
  }

  const columns = {}
  const COLUMN_ORDER = ['Document', 'Chunk', 'Entity']
  const flowNodes = nodes.map((n) => {
    const colIdx = Math.max(0, COLUMN_ORDER.indexOf(n.type ?? 'Entity'))
    columns[colIdx] = columns[colIdx] ?? []
    columns[colIdx].push(n.id)
    return {
      id: String(n.id),
      type: 'graphNode',
      position: { x: colIdx * 340, y: (columns[colIdx].length - 1) * 76 },
      data: { label: n.label ?? String(n.id), type: n.type },
    }
  })

  const flowEdges = []
  rawEdges.forEach((e, i) => {
    const src = lookup.get(String(e.source))
    const tgt = lookup.get(String(e.target))
    if (!src || !tgt) return
    flowEdges.push({
      id: `e-${src.id}-${tgt.id}-${i}`,
      source: String(src.id),
      target: String(tgt.id),
      label: e.relation ?? e.type ?? '',
      labelStyle: { fill: '#a1a1aa', fontSize: 10 },
      labelBgStyle: { fill: '#09090b', fillOpacity: 0.85 },
      animated: true,
      type: 'smoothstep',
    })
  })

  return { nodes: flowNodes, edges: flowEdges }
}

export default function FlowGraph({ graph }) {
  const { nodes, edges } = toFlowData(graph)

  return (
    <div className="h-[60vh] min-h-96 w-full rounded-lg border border-border bg-card/30">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.2}
        maxZoom={2}
        proOptions={{ hideAttribution: true }}
        defaultEdgeOptions={{ animated: true, type: 'smoothstep' }}
        nodesDraggable
        nodesConnectable={false}
        elementsSelectable
      >
        <Background gap={18} color="#27272a" />
        <Controls showInteractive={false} />
        <MiniMap
          pannable
          zoomable
          maskColor="rgba(9,9,11,0.7)"
          nodeColor={(n) => MINIMAP_COLORS[n.data?.type] ?? '#8b5cf6'}
        />
      </ReactFlow>
    </div>
  )
}
