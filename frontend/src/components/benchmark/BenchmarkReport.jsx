import { useMemo, useState } from 'react'
import {
  BarChart3,
  FlaskConical,
  Lightbulb,
  ListChecks,
  Timer,
  Trophy,
} from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import BarChart from '@/components/evaluation/BarChart.jsx'
import { MODE_COLORS } from '@/components/benchmark/BenchmarkSetup.jsx'

// higher-is-better except latency; faithfulness may be null (retrieval-only run)
const METRICS = [
  { key: 'hit_at_k', label: 'Hit@k', hint: 'Any gold target in top-k?' },
  { key: 'recall', label: 'Recall', hint: 'Fraction of gold targets found' },
  { key: 'precision', label: 'Precision@k', hint: 'Share of returned items that hit gold' },
  { key: 'mrr', label: 'MRR', hint: 'Gold ranked first (1/rank of first hit)' },
  { key: 'faithfulness', label: 'Faithfulness', hint: 'Answer words grounded in context' },
  { key: 'avg_latency_ms', label: 'Avg latency', hint: 'ms per question (lower is better)', ms: true, lower: true },
]

function fmt(key, value) {
  if (value === null || value === undefined) return '—'
  const metric = METRICS.find((m) => m.key === key)
  return metric?.ms ? `${Math.round(value)} ms` : Number(value).toFixed(3)
}

function modeBadge(mode) {
  const color = MODE_COLORS[mode] ?? '#94a3b8'
  return (
    <Badge
      variant="outline"
      style={{ borderColor: `${color}66`, color }}
      className="font-mono lowercase"
    >
      {mode}
    </Badge>
  )
}

// Best value per metric across the runs (ties all count as best).
function bestValues(runs) {
  const best = {}
  for (const { key, lower } of METRICS) {
    const values = runs.map((r) => r[key]).filter((v) => typeof v === 'number')
    if (!values.length) continue
    best[key] = lower ? Math.min(...values) : Math.max(...values)
  }
  return best
}

function isBest(value, best, key) {
  if (value == null || best[key] === undefined) return false
  return Math.abs(value - best[key]) < 1e-9
}

function autoFindings(runs) {
  if (!runs.length) return []
  const lines = []
  const pick = (key, lower) => {
    const candidates = runs.filter((r) => typeof r[key] === 'number')
    if (!candidates.length) return null
    return candidates.reduce((a, b) =>
      (lower ? b[key] < a[key] : b[key] > a[key]) ? b : a
    )
  }
  const recall = pick('recall')
  if (recall) {
    const others = runs
      .filter((r) => r.mode !== recall.mode && typeof r.recall === 'number')
      .map((r) => `${r.mode} ${r.recall.toFixed(3)}`)
      .join(', ')
    lines.push(
      `Retrieval quality: ${recall.mode} leads with recall ${recall.recall.toFixed(3)}${others ? ` vs ${others}` : ''}.`
    )
  }
  const mrr = pick('mrr')
  if (mrr) {
    lines.push(
      `Ranking: ${mrr.mode} ranks gold evidence first most often (MRR ${mrr.mrr.toFixed(3)}).`
    )
  }
  const faith = pick('faithfulness')
  if (faith) {
    lines.push(
      `Grounding: ${faith.mode} answers are most faithful to retrieved context (${faith.faithfulness.toFixed(3)}).`
    )
  }
  const latency = pick('avg_latency_ms', true)
  if (latency) {
    lines.push(
      `Speed: ${latency.mode} is fastest end-to-end (${Math.round(latency.avg_latency_ms)} ms/question avg).`
    )
  }
  return lines
}

// The report: summary cards, mode comparison, charts, per-question
// breakdown, side-by-side answers, and the metric methodology.
export default function BenchmarkReport({ results }) {
  const runs = results.runs ?? []
  const perQuestion = results.per_question ?? []
  const modes = results.modes?.length
    ? results.modes
    : runs.map((r) => r.mode)
  const best = useMemo(() => bestValues(runs), [runs])
  const findings = useMemo(() => autoFindings(runs), [runs])

  const questionsById = useMemo(() => {
    const map = new Map()
    for (const row of perQuestion) {
      if (!map.has(row.question_id)) {
        map.set(row.question_id, { id: row.question_id, question: row.question, byMode: {} })
      }
      map.get(row.question_id).byMode[row.mode] = row
    }
    return [...map.values()]
  }, [perQuestion])

  const [answerQid, setAnswerQid] = useState(null)
  const activeQid = answerQid ?? questionsById[0]?.id ?? null
  const answerRows = activeQid
    ? modes
        .map((m) => questionsById.find((q) => q.id === activeQid)?.byMode[m])
        .filter(Boolean)
    : []

  return (
    <div className="space-y-6">
      {/* run meta */}
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <Badge variant="secondary" className="font-mono">
          {results.generated_at ?? '—'}
        </Badge>
        <Badge variant="outline">top-k {results.top_k}</Badge>
        <Badge variant="outline">
          {results.n_questions} question{results.n_questions === 1 ? '' : 's'}
        </Badge>
        <Badge variant="outline">{modes.join(' · ')}</Badge>
        <Badge variant="outline">
          {results.generate ? 'answers + retrieval' : 'retrieval only'}
        </Badge>
      </div>

      {/* auto findings */}
      {findings.length > 0 && (
        <Card className="border-primary/30 bg-primary/5">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <Lightbulb className="size-4" /> Key findings
            </CardTitle>
            <CardDescription>Computed from this run — no hand-written claims.</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            <ul className="space-y-1.5 text-sm text-muted-foreground">
              {findings.map((line) => (
                <li key={line} className="flex gap-2">
                  <span className="text-primary">▸</span>
                  {line}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* metric cards */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-3 2xl:grid-cols-6">
        {METRICS.map(({ key, label, hint }) => (
          <Card key={key} title={hint}>
            <CardHeader className="pb-1">
              <CardDescription className="text-xs">{label}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1.5 pt-0">
              {runs.length === 0 && <p className="text-sm text-muted-foreground">—</p>}
              {runs.map((r) => (
                <div key={r.mode} className="flex items-center justify-between gap-2 text-xs">
                  <span className="flex items-center gap-1.5 text-muted-foreground">
                    <span
                      className="size-2 rounded-full"
                      style={{ backgroundColor: MODE_COLORS[r.mode] ?? '#94a3b8' }}
                    />
                    {r.mode}
                  </span>
                  <span
                    className={[
                      'tabular-nums',
                      isBest(r[key], best, key) ? 'font-semibold text-foreground' : 'text-muted-foreground',
                    ].join(' ')}
                  >
                    {fmt(key, r[key])}
                  </span>
                </div>
              ))}
            </CardContent>
          </Card>
        ))}
      </div>

      {/* comparison table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FlaskConical className="size-4" /> Mode comparison
          </CardTitle>
          <CardDescription>
            Run-level means over the selected gold questions. Best value per
            column is <span className="font-medium text-foreground">bold</span>.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Mode</TableHead>
                {METRICS.map((m) => (
                  <TableHead key={m.key} className="text-right" title={m.hint}>
                    {m.label}
                  </TableHead>
                ))}
                <TableHead className="text-right">Questions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {runs.map((r) => (
                <TableRow key={r.mode}>
                  <TableCell>{modeBadge(r.mode)}</TableCell>
                  {METRICS.map(({ key }) => (
                    <TableCell
                      key={key}
                      className={[
                        'text-right font-mono text-xs',
                        isBest(r[key], best, key) ? 'font-semibold text-foreground' : '',
                      ].join(' ')}
                    >
                      {fmt(key, r[key])}
                    </TableCell>
                  ))}
                  <TableCell className="text-right tabular-nums">{r.n_questions}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        {[
          { key: 'recall', title: 'Recall by mode', fmt: (v) => v.toFixed(3) },
          { key: 'mrr', title: 'MRR by mode', fmt: (v) => v.toFixed(3) },
          { key: 'avg_latency_ms', title: 'Latency by mode (ms)', fmt: (v) => `${Math.round(v)}` },
        ].map(({ key, title, fmt: f }) => (
          <Card key={key}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <BarChart3 className="size-4" /> {title}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <BarChart
                title={title}
                items={runs
                  .filter((r) => typeof r[key] === 'number')
                  .map((r) => ({
                    label: r.mode,
                    value: r[key],
                    color: MODE_COLORS[r.mode] ?? '#94a3b8',
                  }))}
                valueFormat={f}
              />
            </CardContent>
          </Card>
        ))}
      </div>

      {/* per-question breakdown */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <ListChecks className="size-4" /> Per-question breakdown
          </CardTitle>
          <CardDescription>
            Recall (main) and MRR (subordinate) per mode for each gold
            question — the winner column shows who retrieved the gold targets
            best.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Question</TableHead>
                {modes.map((m) => (
                  <TableHead key={m} className="text-right">
                    {m}
                  </TableHead>
                ))}
                <TableHead className="text-right">Winner</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {questionsById.map((q) => {
                const recalls = modes
                  .map((m) => q.byMode[m]?.recall)
                  .filter((v) => typeof v === 'number')
                const top = recalls.length ? Math.max(...recalls) : 0
                const winners = modes.filter((m) => q.byMode[m]?.recall === top && top > 0)
                return (
                  <TableRow key={q.id}>
                    <TableCell>
                      <span className="flex items-center gap-2">
                        <Badge variant="outline" className="h-4 px-1 font-mono text-[10px]">
                          {q.id}
                        </Badge>
                        <span className="text-sm">{q.question}</span>
                      </span>
                    </TableCell>
                    {modes.map((m) => {
                      const row = q.byMode[m]
                      return (
                        <TableCell key={m} className="text-right font-mono text-xs">
                          {row ? (
                            <span className="block">
                              <span
                                className={
                                  row.recall === 1
                                    ? 'text-emerald-500'
                                    : row.recall > 0
                                      ? 'text-amber-500'
                                      : 'text-red-500'
                                }
                              >
                                {row.recall.toFixed(2)}
                              </span>
                              <span className="block text-[10px] text-muted-foreground">
                                mrr {row.mrr?.toFixed?.(2) ?? '—'}
                              </span>
                            </span>
                          ) : (
                            '—'
                          )}
                        </TableCell>
                      )
                    })}
                    <TableCell className="text-right">
                      {winners.length ? (
                        <Badge variant="secondary" className="gap-1 font-mono text-[10px]">
                          <Trophy className="size-3" />
                          {winners.join(', ')}
                        </Badge>
                      ) : (
                        <span className="text-xs text-muted-foreground">—</span>
                      )}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* answer comparison */}
      {questionsById.length > 0 && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  Answer comparison
                </CardTitle>
                <CardDescription>
                  Side-by-side grounded answers for one question across modes.
                </CardDescription>
              </div>
              <Select value={activeQid ?? ''} onValueChange={setAnswerQid}>
                <SelectTrigger className="w-full max-w-md">
                  <SelectValue placeholder="Choose a question" />
                </SelectTrigger>
                <SelectContent>
                  {questionsById.map((q) => (
                    <SelectItem key={q.id} value={q.id}>
                      {q.id} · {q.question}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {answerRows.map((row) => (
                <div
                  key={row.mode}
                  className="flex flex-col rounded-lg border border-border bg-card/50 p-4"
                >
                  <div className="mb-2 flex items-center justify-between">
                    {modeBadge(row.mode)}
                    <span className="text-[11px] tabular-nums text-muted-foreground">
                      {Math.round(row.latency_ms)} ms
                    </span>
                  </div>
                  <p className="flex-1 whitespace-pre-wrap text-sm leading-relaxed text-muted-foreground">
                    {row.answer ?? '— (retrieval-only run)'}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border pt-2.5">
                    <Badge variant="outline" className="text-[10px]">
                      recall {row.recall?.toFixed?.(2) ?? '—'}
                    </Badge>
                    <Badge variant="outline" className="text-[10px]">
                      precision {row.precision?.toFixed?.(2) ?? '—'}
                    </Badge>
                    <Badge variant="outline" className="text-[10px]">
                      mrr {row.mrr?.toFixed?.(2) ?? '—'}
                    </Badge>
                    {row.faithfulness != null && (
                      <Badge variant="outline" className="text-[10px]">
                        faith {row.faithfulness.toFixed(2)}
                      </Badge>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* methodology */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Timer className="size-4" /> What gets measured (methodology)
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 text-sm text-muted-foreground md:grid-cols-2">
          <div className="space-y-2.5">
            <p>
              <span className="font-medium text-foreground">Gold set.</span> Each
              question lists gold entities (for graph modes) and gold terms (for
              vector modes) curated from the 6-paper corpus. A gold item counts
              as found when it equals — or is contained in — a retrieved item.
            </p>
            <p>
              <span className="font-medium text-foreground">Hit@k / Recall.</span>{' '}
              Hit@k is 1 when any gold item appears in the top-k retrieval.
              Recall is the fraction of gold items found.
            </p>
            <p>
              <span className="font-medium text-foreground">Precision@k.</span>{' '}
              Share of the returned top-k items that hit a gold target
              (denominator = items actually returned, capped at k).
            </p>
          </div>
          <div className="space-y-2.5">
            <p>
              <span className="font-medium text-foreground">MRR.</span>{' '}
              Reciprocal rank of the first relevant returned item (1/rank) —
              rewards modes that put gold evidence first.
            </p>
            <p>
              <span className="font-medium text-foreground">Faithfulness.</span>{' '}
              Fraction of the answer's content words also present in the
              retrieved context — lexical grounding, no external LLM judge.
            </p>
            <p>
              <span className="font-medium text-foreground">Latency.</span>{' '}
              End-to-end milliseconds per question (retrieval + generation),
              averaged per mode.
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
