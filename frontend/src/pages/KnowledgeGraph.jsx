import { useState } from 'react'
import { Network, RefreshCw, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { EmptyState, ErrorAlert } from '@/components/common/EmptyState.jsx'
import FlowGraph from '@/components/graph/FlowGraph.jsx'
import useAsync from '@/hooks/useAsync.js'
import { fetchGraph } from '@/services/api.js'

const LEGEND = [
  { label: 'Document', cls: 'border-sky-500/60 bg-sky-500/10' },
  { label: 'Chunk', cls: 'border-amber-500/60 bg-amber-500/10' },
  { label: 'Entity', cls: 'border-emerald-500/60 bg-emerald-500/10' },
]

export default function KnowledgeGraph() {
  const [question, setQuestion] = useState('')
  const [activeQ, setActiveQ] = useState(undefined)
  const graphQuery = useAsync(() => fetchGraph(activeQ), [activeQ])

  const graph = graphQuery.data
  const nodeCount = graph?.nodes?.length ?? 0
  const edgeCount = graph?.edges?.length ?? 0

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Knowledge Graph</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Neo4j subgraph of your corpus — documents → chunks → entities.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              setActiveQ(question.trim() || undefined)
            }}
          >
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Focus on a question…"
              className="h-9 w-56 text-sm"
            />
            <Button type="submit" variant="outline" size="sm" className="h-9">
              <Search className="size-4" /> Focus
            </Button>
          </form>
          <Button
            variant="outline"
            size="sm"
            className="h-9"
            onClick={() => {
              setQuestion('')
              setActiveQ(undefined)
              graphQuery.run()
            }}
          >
            <RefreshCw className={graphQuery.loading ? 'size-4 animate-spin' : 'size-4'} />
            Full graph
          </Button>
        </div>
      </div>

      {/* Legend + counts */}
      <div className="flex flex-wrap items-center gap-3">
        {LEGEND.map((l) => (
          <span
            key={l.label}
            className={`flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs text-foreground/80 ${l.cls}`}
          >
            <span className="size-1.5 rounded-full bg-current" />
            {l.label}
          </span>
        ))}
        {graph && (
          <>
            <Badge variant="secondary" className="tabular-nums">
              {nodeCount} nodes
            </Badge>
            <Badge variant="secondary" className="tabular-nums">
              {edgeCount} edges
            </Badge>
          </>
        )}
        {activeQ && (
          <Badge variant="outline" className="max-w-md truncate">
            focused: {activeQ}
          </Badge>
        )}
      </div>

      <ErrorAlert error={graphQuery.error} title="Couldn’t load the graph" />

      {graphQuery.loading && (
        <Skeleton className="h-[60vh] min-h-96 w-full" />
      )}

      {!graphQuery.loading && !graphQuery.error && graph && nodeCount === 0 && (
        <EmptyState
          icon={Network}
          title="The graph is empty"
          description="Upload documents and run ingestion so entities and relationships land in the graph."
        />
      )}

      {!graphQuery.loading && !graphQuery.error && graph && nodeCount > 0 && (
        <FlowGraph graph={graph} />
      )}

      <Alert>
        <Network className="size-4" />
        <AlertTitle>Tip</AlertTitle>
        <AlertDescription>
          A full corpus graph (hundreds of chunk nodes) gets crowded — use Focus to pull the
          neighborhood around one question, or click nodes to drag them apart.
        </AlertDescription>
      </Alert>
    </div>
  )
}
