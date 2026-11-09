import { BarChart3, FlaskConical, Timer } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { EmptyState, ErrorAlert, NotReadyAlert } from '@/components/common/EmptyState.jsx'
import BarChart from '@/components/evaluation/BarChart.jsx'
import useAsync from '@/hooks/useAsync.js'
import { evaluationResults } from '@/services/api.js'

const METRICS = [
  { key: 'hit_at_k', label: 'Hit@k', hint: 'Did a gold chunk appear in top-k?' },
  { key: 'recall', label: 'Recall', hint: 'Fraction of gold chunks retrieved' },
  { key: 'faithfulness', label: 'Faithfulness', hint: 'Answer supported by retrieved context' },
  { key: 'avg_latency_ms', label: 'Avg latency', hint: 'ms per question', ms: true },
]

const MODE_COLORS = { vector: '#38bdf8', graph: '#34d399', hybrid: '#c084fc' }

export default function Evaluation() {
  const evalQuery = useAsync(evaluationResults, [])
  const runs = evalQuery.data?.runs ?? []

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Evaluation</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Retrieval and answer quality across vector, graph, and hybrid modes.
        </p>
      </div>

      <ErrorAlert error={evalQuery.error} title="Couldn’t load evaluation results" />
      <NotReadyAlert error={evalQuery.error} feature="Evaluation results" phase={13} />

      {/* Metric cards */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        {METRICS.map(({ key, label, hint, ms }) => {
          const values = runs.map((r) => r[key]).filter((v) => typeof v === 'number')
          const avg = values.length
            ? values.reduce((a, b) => a + b, 0) / values.length
            : null
          return (
            <Card key={key}>
              <CardHeader className="pb-2">
                <CardDescription className="text-xs" title={hint}>
                  {label}
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-0">
                <p className="text-xl font-semibold tabular-nums">
                  {avg === null
                    ? '—'
                    : ms
                      ? `${Math.round(avg)} ms`
                      : avg.toFixed(3)}
                </p>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {/* Comparison */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FlaskConical className="size-4" /> Mode comparison
          </CardTitle>
          <CardDescription>
            Per-mode results from <span className="font-mono">GET /api/evaluation/results</span>{' '}
            (Phase 13)
          </CardDescription>
        </CardHeader>
        <CardContent>
          {evalQuery.loading ? (
            <p className="text-sm text-muted-foreground">Loading results…</p>
          ) : runs.length === 0 ? (
            <EmptyState
              icon={FlaskConical}
              title="No benchmark runs yet"
              description="Phase 13 ships the benchmark suite: a gold question set, per-mode retrieval scoring, faithfulness checks, and this comparison view fills in automatically."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Mode</TableHead>
                  <TableHead className="text-right">Hit@k</TableHead>
                  <TableHead className="text-right">Recall</TableHead>
                  <TableHead className="text-right">Faithfulness</TableHead>
                  <TableHead className="text-right">Avg latency</TableHead>
                  <TableHead className="text-right">Questions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {runs.map((r) => (
                  <TableRow key={r.mode}>
                    <TableCell>
                      <Badge
                        variant="outline"
                        style={{ borderColor: `${MODE_COLORS[r.mode]}66`, color: MODE_COLORS[r.mode] }}
                      >
                        {r.mode}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {r.hit_at_k?.toFixed?.(3) ?? '—'}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {r.recall?.toFixed?.(3) ?? '—'}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {r.faithfulness?.toFixed?.(3) ?? '—'}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {r.avg_latency_ms != null ? `${Math.round(r.avg_latency_ms)} ms` : '—'}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {r.n_questions ?? '—'}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Chart + explainer */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BarChart3 className="size-4" /> Recall by mode
            </CardTitle>
          </CardHeader>
          <CardContent>
            {runs.length === 0 ? (
              <p className="text-sm text-muted-foreground">Chart appears after the first run.</p>
            ) : (
              <BarChart
                title="recall"
                items={runs.map((r) => ({
                  label: r.mode,
                  value: r.recall ?? 0,
                  color: MODE_COLORS[r.mode],
                }))}
                valueFormat={(v) => v.toFixed(3)}
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Timer className="size-4" /> What gets measured
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            <p>
              <span className="font-medium text-foreground">Retrieval quality.</span> Hit@k and
              recall of gold chunks per mode over a fixed question set.
            </p>
            <p>
              <span className="font-medium text-foreground">Answer quality.</span> Faithfulness
              (claims supported by context) and correctness vs. reference answers.
            </p>
            <p>
              <span className="font-medium text-foreground">Latency.</span> End-to-end ms per
              question, split retrieval vs. generation.
            </p>
            <Alert>
              <AlertTitle>Run it</AlertTitle>
              <AlertDescription className="font-mono text-xs leading-relaxed">
                cd backend &amp;&amp; pytest tests -m evaluation
              </AlertDescription>
            </Alert>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
