import { Link } from 'react-router-dom'
import { Network, Quote, Sparkles, Table2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

function Section({ icon: Icon, title, description, children }) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-sm font-semibold">
          {Icon && <Icon className="size-4 text-muted-foreground" />} {title}
        </CardTitle>
        {description && <CardDescription className="text-xs">{description}</CardDescription>}
      </CardHeader>
      <CardContent className="pt-0">{children}</CardContent>
    </Card>
  )
}

// Renders the /api/query response: answer, sources, evidence, graph context.
export default function ResultView({ result }) {
  const answer = result.answer ?? ''
  const sources = result.sources ?? []
  const evidence = result.evidence ?? []
  const graph = result.graph ?? {}
  const entities = graph.entities ?? []
  const edges = graph.edges ?? []

  return (
    <div className="grid gap-6 xl:grid-cols-3">
      {/* Answer column */}
      <div className="space-y-4 xl:col-span-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-sm font-semibold">
              <Sparkles className="size-4 text-primary" /> Answer
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="whitespace-pre-wrap text-sm leading-relaxed">{answer}</p>
          </CardContent>
        </Card>

        {/* Evidence */}
        {evidence.length > 0 && (
          <Section icon={Quote} title="Evidence" description="Exact chunk text the answer rests on.">
            <div className="space-y-3">
              {evidence.map((ev, i) => (
                <div key={ev.chunk_id ?? i} className="rounded-lg border border-border bg-card/50 p-4">
                  <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <Badge variant="outline" className="text-[10px]">
                      {ev.filename ?? 'chunk'}
                      {ev.page_number != null ? ` · p.${ev.page_number}` : ''}
                    </Badge>
                    <span className="font-mono">{ev.chunk_id}</span>
                  </div>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground/90">
                    “{ev.text}”
                  </p>
                </div>
              ))}
            </div>
          </Section>
        )}
      </div>

      {/* Right column: sources + graph context */}
      <div className="space-y-4">
        <Section icon={Table2} title="Sources" description="Chunks used, ranked by retrieval score.">
          {sources.length === 0 ? (
            <p className="text-sm text-muted-foreground">No sources returned.</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Source</TableHead>
                  <TableHead className="text-right">Score</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {sources.map((src, i) => (
                  <TableRow key={src.chunk_id ?? i}>
                    <TableCell className="text-xs">
                      <span className="font-medium">{src.filename ?? '—'}</span>
                      {src.page_number != null && (
                        <span className="text-muted-foreground"> · p.{src.page_number}</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">
                      {typeof src.score === 'number' ? src.score.toFixed(3) : '—'}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </Section>

        <Section
          icon={Network}
          title="Graph context"
          description="Neighborhood that grounded the answer."
        >
          {entities.length === 0 && edges.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No graph context (vector mode returns none).
            </p>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {entities.map((e) => (
                  <Badge key={e.name ?? e} variant="outline" className="font-normal">
                    {e.name ?? e}
                    {e.type ? <span className="ml-1 text-muted-foreground">{e.type}</span> : null}
                  </Badge>
                ))}
              </div>
              {edges.length > 0 && (
                <ul className="space-y-1 text-xs text-muted-foreground">
                  {edges.slice(0, 12).map((e, i) => (
                    <li key={i} className="truncate">
                      <span className="text-foreground/80">{e.source}</span>{' '}
                      <span className="text-primary/80">—[{e.relation}]→</span>{' '}
                      <span className="text-foreground/80">{e.target}</span>
                    </li>
                  ))}
                  {edges.length > 12 && (
                    <li className="text-[11px] italic">+ {edges.length - 12} more…</li>
                  )}
                </ul>
              )}
              <Button variant="ghost" size="sm" className="w-full" asChild>
                <Link to={`/graph?q=${encodeURIComponent(result.question || '')}`}>
                  View Subgraph in Knowledge Graph →
                </Link>
              </Button>
            </div>
          )}
        </Section>
      </div>
    </div>
  )
}
