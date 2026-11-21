import { useMemo, useState, useCallback } from 'react'
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  MarkerType,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import Neo4jCircleNode from './Neo4jCircleNode.jsx'

const NODE_TYPES = { neo4jNode: Neo4jCircleNode }

const MINIMAP_COLORS = {
  Document: '#4DD0E1',
  Chunk: '#E066A6',
  Entity: '#F5A384',
}

// Compute organic radial/force layout around central hubs (like Neo4j Bloom)
export function toNeo4jLayout(graph) {
  const rawNodes = graph?.nodes ?? []
  const rawEdges = graph?.edges ?? []

  if (rawNodes.length === 0) return { nodes: [], edges: [] }

  const nodeMap = new Map()
  rawNodes.forEach((n) => nodeMap.set(String(n.id), n))

  // Determine adjacency / degree to identify hubs
  const degree = new Map()
  rawNodes.forEach((n) => degree.set(String(n.id), 0))
  rawEdges.forEach((e) => {
    const s = String(e.source)
    const t = String(e.target)
    if (degree.has(s)) degree.set(s, degree.get(s) + 1)
    if (degree.has(t)) degree.set(t, degree.get(t) + 1)
  })

  // Identify hubs (nodes with highest degree, e.g. chunks or central entities)
  const sortedByDegree = [...rawNodes].sort(
    (a, b) => (degree.get(String(b.id)) || 0) - (degree.get(String(a.id)) || 0)
  )

  const placed = new Map()
  const flowNodes = []

  // If small graph (<= 35 nodes, default 25 sample), place central hubs and orbit satellites
  const hubCount = Math.min(3, Math.max(1, Math.floor(rawNodes.length / 8)))
  const hubs = sortedByDegree.slice(0, hubCount)
  const hubIds = new Set(hubs.map((h) => String(h.id)))

  // Place hubs in a gentle horizontal or triangular arrangement
  hubs.forEach((hub, idx) => {
    const hubX = (idx - (hubCount - 1) / 2) * 550
    const hubY = 0
    placed.set(String(hub.id), { x: hubX, y: hubY })
  })

  // Place satellites orbiting around their nearest connected hub
  const satellites = rawNodes.filter((n) => !hubIds.has(String(n.id)))
  
  // Group satellites by their connected hub
  const hubClusters = new Map()
  hubs.forEach((h) => hubClusters.set(String(h.id), []))

  satellites.forEach((sat) => {
    const satId = String(sat.id)
    // Find connected hub
    let bestHub = hubs[0]
    for (const e of rawEdges) {
      if (String(e.source) === satId && hubIds.has(String(e.target))) {
        bestHub = nodeMap.get(String(e.target))
        break
      }
      if (String(e.target) === satId && hubIds.has(String(e.source))) {
        bestHub = nodeMap.get(String(e.source))
        break
      }
    }
    const cluster = hubClusters.get(String(bestHub.id)) || hubClusters.get(String(hubs[0].id))
    cluster.push(sat)
  })

  // Orbit satellites around their hub
  hubClusters.forEach((cluster, hId) => {
    const hubPos = placed.get(hId) || { x: 0, y: 0 }
    const n = cluster.length
    const radius = Math.max(160, Math.min(320, 50 + n * 18))

    cluster.forEach((sat, i) => {
      // Golden ratio angle distribution for organic look
      const angle = (i * (2 * Math.PI / n)) + (i % 2 === 0 ? 0.2 : -0.2)
      // Slight radius jitter for realistic physics cluster
      const r = radius + (i % 3) * 28
      const x = hubPos.x + r * Math.cos(angle)
      const y = hubPos.y + r * Math.sin(angle)
      placed.set(String(sat.id), { x, y })
    })
  })

  // Build React Flow nodes
  rawNodes.forEach((n) => {
    const id = String(n.id)
    const pos = placed.get(id) || {
      x: (Math.random() - 0.5) * 400,
      y: (Math.random() - 0.5) * 400,
    }

    flowNodes.push({
      id,
      type: 'neo4jNode',
      position: pos,
      data: {
        id,
        label: n.label ?? n.name ?? id,
        type: n.type ?? 'Entity',
        properties: n.properties ?? {},
      },
    })
  })

  // Build React Flow edges with Neo4j-style pills & directional arrows
  const flowEdges = []
  rawEdges.forEach((e, i) => {
    const sId = String(e.source)
    const tId = String(e.target)
    if (!nodeMap.has(sId) || !nodeMap.has(tId)) return

    flowEdges.push({
      id: `edge-${sId}-${tId}-${i}`,
      source: sId,
      target: tId,
      label: e.relation ?? e.type ?? '',
      type: 'default', // curved bezier
      animated: false,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        width: 14,
        height: 14,
        color: '#64748b',
      },
      style: {
        stroke: '#475569',
        strokeWidth: 1.5,
      },
      labelStyle: {
        fill: '#cbd5e1',
        fontSize: 10,
        fontWeight: 600,
        fontFamily: 'monospace',
      },
      labelBgStyle: {
        fill: '#0f172a',
        fillOpacity: 0.9,
        rx: 4,
        ry: 4,
      },
      labelBgPadding: [6, 3],
      data: {
        relation: e.relation ?? e.type,
        sourceLabel: nodeMap.get(sId)?.label,
        targetLabel: nodeMap.get(tId)?.label,
      },
    })
  })

  return { nodes: flowNodes, edges: flowEdges }
}

export default function FlowGraph({ graph, onSelectElement }) {
  const { nodes, edges } = useMemo(() => toNeo4jLayout(graph), [graph])

  const onNodeClick = useCallback(
    (_, node) => {
      if (onSelectElement) onSelectElement({ type: 'node', data: node.data })
    },
    [onSelectElement]
  )

  const onEdgeClick = useCallback(
    (_, edge) => {
      if (onSelectElement) onSelectElement({ type: 'edge', data: edge.data })
    },
    [onSelectElement]
  )

  const onPaneClick = useCallback(() => {
    if (onSelectElement) onSelectElement(null)
  }, [onSelectElement])

  return (
    <div className="relative h-[65vh] min-h-[500px] w-full rounded-xl border border-slate-800 bg-[#0d1117] overflow-hidden shadow-2xl">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        onNodeClick={onNodeClick}
        onEdgeClick={onEdgeClick}
        onPaneClick={onPaneClick}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.1}
        maxZoom={2.5}
        proOptions={{ hideAttribution: true }}
        nodesDraggable
        nodesConnectable={false}
        elementsSelectable
      >
        <Background gap={24} size={1.2} color="#21262d" />
        <Controls
          className="!bg-[#161b22] !border-slate-800 !text-slate-300 [&>button]:!border-slate-800"
          showInteractive={false}
        />
        <MiniMap
          nodeColor={(n) => MINIMAP_COLORS[n.data?.type] || '#818cf8'}
          maskColor="rgba(13, 17, 23, 0.75)"
          className="!bg-[#161b22] !border !border-slate-800 !rounded-lg"
        />
      </ReactFlow>
    </div>
  )
}
