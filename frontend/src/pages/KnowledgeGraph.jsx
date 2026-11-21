import { useState, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Terminal,
  Play,
  RotateCcw,
  Sparkles,
  HelpCircle,
  Database,
  Layers,
  CircleDot,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, ErrorAlert } from '@/components/common/EmptyState.jsx'
import FlowGraph from '@/components/graph/FlowGraph.jsx'
import Neo4jInspector from '@/components/graph/Neo4jInspector.jsx'
import useAsync from '@/hooks/useAsync.js'
import { fetchGraph } from '@/services/api.js'

const NODE_LEGEND = [
  { label: 'Entity', color: '#F5A384', text: '#2D1810' },
  { label: 'Chunk', color: '#E066A6', text: '#FFFFFF' },
  { label: 'Document', color: '#4DD0E1', text: '#004D40' },
]

export default function KnowledgeGraph() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialQ = searchParams.get('q') || ''

  // Cypher terminal input command
  const [cypherInput, setCypherInput] = useState(
    initialQ ? `FOCUS "${initialQ}"` : 'MATCH p=()-[]->() RETURN p LIMIT 25'
  )
  const [activeQ, setActiveQ] = useState(initialQ || undefined)
  const [selectedElement, setSelectedElement] = useState(null)

  // Fetch graph: if activeQ is set, fetch subgraph; otherwise fetch clean 25-relation sample
  const graphQuery = useAsync(
    () => fetchGraph(activeQ, !activeQ),
    [activeQ]
  )

  // Sync if URL query param changes
  useEffect(() => {
    const q = searchParams.get('q')
    if (q) {
      setActiveQ(q)
      setCypherInput(`FOCUS "${q}"`)
    }
  }, [searchParams])

  const graph = graphQuery.data
  const nodeCount = graph?.nodes?.length ?? 0
  const edgeCount = graph?.edges?.length ?? 0

  const handleRunCommand = (e) => {
    if (e) e.preventDefault()
    const trimmed = cypherInput.trim()
    if (!trimmed) return

    // If user types FOCUS "...", or question, or search
    const focusMatch = trimmed.match(/^focus\s+["']?([^"']+)["']?/i)
    if (focusMatch) {
      const q = focusMatch[1].trim()
      setActiveQ(q)
      setSearchParams({ q })
    } else if (trimmed.toLowerCase().includes('limit 25') || trimmed.toLowerCase().includes('sample')) {
      setActiveQ(undefined)
      setSearchParams({})
      graphQuery.run()
    } else {
      // Treat custom text as focus query
      setActiveQ(trimmed)
      setSearchParams({ q: trimmed })
    }
  }

  const handleResetSample = () => {
    setCypherInput('MATCH p=()-[]->() RETURN p LIMIT 25')
    setActiveQ(undefined)
    setSearchParams({})
    setSelectedElement(null)
  }

  return (
    <div className="space-y-4">
      {/* Neo4j Aura Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Database className="size-5 text-emerald-400" />
            <h2 className="text-xl font-bold tracking-tight text-foreground">
              Neo4j AuraDB Knowledge Graph
            </h2>
            <Badge variant="outline" className="border-emerald-500/40 text-emerald-400 bg-emerald-500/10 text-[11px]">
              Connected (13961cf7)
            </Badge>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Interactive graph browser and subgraph visualizer for GraphIQ corpus.
          </p>
        </div>

        {/* Legend pills matching Neo4j style */}
        <div className="flex items-center gap-2">
          {NODE_LEGEND.map((l) => (
            <span
              key={l.label}
              style={{ backgroundColor: l.color, color: l.text }}
              className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold shadow-sm"
            >
              <CircleDot className="size-3 opacity-80" />
              {l.label}
            </span>
          ))}
        </div>
      </div>

      {/* Neo4j Cypher / Query Terminal */}
      <form
        onSubmit={handleRunCommand}
        className="rounded-xl border border-slate-800 bg-[#161b22] p-2.5 shadow-md flex items-center gap-2"
      >
        <span className="flex items-center justify-center size-8 rounded-lg bg-emerald-500/10 text-emerald-400 font-mono font-bold text-sm select-none">
          $
        </span>
        <input
          type="text"
          value={cypherInput}
          onChange={(e) => setCypherInput(e.target.value)}
          placeholder="e.g. MATCH p=()-[]->() RETURN p LIMIT 25 or FOCUS 'What is LightRAG?'"
          className="flex-1 bg-transparent font-mono text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
        <div className="flex items-center gap-1.5">
          <Button
            type="submit"
            size="sm"
            className="h-8 bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-xs gap-1"
          >
            <Play className="size-3.5 fill-current" /> Run
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleResetSample}
            className="h-8 text-slate-400 hover:text-white hover:bg-slate-800 font-mono text-xs gap-1"
            title="Reset to default 25-node sample"
          >
            <RotateCcw className="size-3.5" /> Sample 25
          </Button>
        </div>
      </form>

      {/* Status Bar */}
      <div className="flex flex-wrap items-center justify-between text-xs text-slate-400 px-1">
        <div className="flex items-center gap-3">
          <span>
            Showing <strong className="text-white font-semibold">{nodeCount}</strong> nodes and{' '}
            <strong className="text-white font-semibold">{edgeCount}</strong> relationships
          </span>
          {activeQ && (
            <Badge variant="outline" className="border-sky-500/40 text-sky-400 bg-sky-500/10">
              Focused on Query Subgraph: "{activeQ}"
            </Badge>
          )}
        </div>
        <span className="italic text-[11px] text-slate-500">
          Click any node or relationship line to inspect properties
        </span>
      </div>

      <ErrorAlert error={graphQuery.error} title="Couldn’t load the Neo4j graph" />

      {/* Main Graph Canvas with Neo4j Inspector */}
      <div className="relative">
        {graphQuery.loading ? (
          <Skeleton className="h-[65vh] min-h-[500px] w-full rounded-xl bg-slate-900/60" />
        ) : nodeCount === 0 ? (
          <EmptyState
            icon={Database}
            title="No connected graph data found"
            description="Run 'MATCH p=()-[]->() RETURN p LIMIT 25' or focus on a valid concept to inspect subgraphs."
          />
        ) : (
          <>
            <FlowGraph graph={graph} onSelectElement={setSelectedElement} />
            <Neo4jInspector
              selected={selectedElement}
              onClose={() => setSelectedElement(null)}
            />
          </>
        )}
      </div>
    </div>
  )
}
