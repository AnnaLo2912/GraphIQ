import { Check, ListChecks, Play, Timer, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { MODES } from '@/components/query/QueryForm.jsx'

export const MODE_COLORS = { vector: '#38bdf8', graph: '#34d399', hybrid: '#c084fc' }

function formatElapsed(totalSec) {
  const m = Math.floor(totalSec / 60)
  const s = totalSec % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

// Benchmark controls: which retrieval modes to compare, which gold questions
// to run them on, and the run options — plus live progress while running.
export default function BenchmarkSetup({
  questions,
  selectedIds,
  onToggleId,
  onSelectAll,
  onSelectNone,
  onSelectPreset,
  modes,
  onToggleMode,
  topK,
  onTopKChange,
  generate,
  onGenerateChange,
  onRun,
  running,
  status,
  elapsedSec,
  disabled,
}) {
  const selectedCount = selectedIds.size
  const total = status?.total || 0
  const done = status?.done || 0
  const pct = total > 0 ? Math.round((done / total) * 100) : 0
  const canRun = !running && !disabled && modes.length > 0 && selectedCount > 0

  const presets = [
    { label: 'All', run: onSelectAll },
    { label: 'Quick (q1–q6)', run: () => onSelectPreset(['q1', 'q2', 'q3', 'q4', 'q5', 'q6']) },
    { label: 'Extended (q7–q12)', run: () => onSelectPreset(['q7', 'q8', 'q9', 'q10', 'q11', 'q12']) },
    { label: 'None', run: onSelectNone },
  ]

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <Play className="size-4" /> Run a benchmark
        </CardTitle>
        <CardDescription>
          Pick the retrieval modes to compare and the gold questions to test them
          on, then run. Results are scored and compared automatically.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {/* 1 — mode toggle */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Label className="text-xs font-medium text-muted-foreground">
              1 · Retrieval modes to compare
            </Label>
            <span className="text-[11px] text-muted-foreground">
              {modes.length} selected
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {MODES.map((m) => {
              const active = modes.includes(m.value)
              return (
                <button
                  key={m.value}
                  type="button"
                  title={m.hint}
                  disabled={running}
                  onClick={() => onToggleMode(m.value)}
                  className={[
                    'flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium transition-colors',
                    active
                      ? 'border-primary/60 bg-primary/10 text-foreground'
                      : 'border-border bg-card text-muted-foreground hover:text-foreground',
                    running ? 'cursor-not-allowed opacity-70' : '',
                  ].join(' ')}
                >
                  <span
                    className="size-2.5 rounded-full"
                    style={{ backgroundColor: MODE_COLORS[m.value] }}
                  />
                  {m.label}
                  {active ? <Check className="size-3.5" /> : <X className="size-3.5 opacity-40" />}
                </button>
              )
            })}
          </div>
        </div>

        {/* 2 — question picker */}
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Label className="text-xs font-medium text-muted-foreground">
              2 · Gold questions ({selectedCount}/{questions.length || '…'})
            </Label>
            <div className="flex flex-wrap gap-1.5">
              {presets.map((p) => (
                <Button
                  key={p.label}
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-6 px-2 text-[11px] font-normal text-muted-foreground"
                  disabled={running}
                  onClick={p.run}
                >
                  {p.label}
                </Button>
              ))}
            </div>
          </div>

          <div className="max-h-64 space-y-1.5 overflow-y-auto rounded-md border border-border p-2">
            {questions.length === 0 && (
              <p className="px-1 py-2 text-sm text-muted-foreground">Loading questions…</p>
            )}
            {questions.map((q) => {
              const active = selectedIds.has(q.id)
              return (
                <button
                  key={q.id}
                  type="button"
                  disabled={running}
                  onClick={() => onToggleId(q.id)}
                  className={[
                    'flex w-full items-start gap-2.5 rounded-md border px-2.5 py-2 text-left transition-colors',
                    active
                      ? 'border-primary/50 bg-primary/5'
                      : 'border-transparent hover:bg-muted/60',
                    running ? 'cursor-not-allowed opacity-70' : '',
                  ].join(' ')}
                >
                  <span
                    className={[
                      'mt-0.5 flex size-4 shrink-0 items-center justify-center rounded border',
                      active
                        ? 'border-primary bg-primary text-primary-foreground'
                        : 'border-muted-foreground/40',
                    ].join(' ')}
                  >
                    {active && <Check className="size-3" />}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      <Badge variant="outline" className="h-4 px-1 text-[10px] font-mono">
                        {q.id}
                      </Badge>
                      <span className="truncate text-sm">{q.question}</span>
                    </span>
                    <span className="mt-0.5 block truncate text-[11px] text-muted-foreground">
                      gold: {[...q.gold_entities, ...q.gold_terms].slice(0, 4).join(', ')}
                    </span>
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        {/* 3 — options + run */}
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex flex-wrap items-end gap-4">
            <div className="space-y-1">
              <Label htmlFor="bench-topk" className="text-xs text-muted-foreground">
                top-k
              </Label>
              <Select value={topK} onValueChange={onTopKChange} disabled={running}>
                <SelectTrigger id="bench-topk" className="h-8 w-16">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {[3, 5, 8, 10].map((k) => (
                    <SelectItem key={k} value={String(k)}>
                      {k}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground">answers</Label>
              <button
                type="button"
                disabled={running}
                onClick={() => onGenerateChange(!generate)}
                className={[
                  'flex h-8 items-center gap-2 rounded-md border px-3 text-xs font-medium transition-colors',
                  generate
                    ? 'border-primary/60 bg-primary/10 text-foreground'
                    : 'border-border text-muted-foreground hover:text-foreground',
                  running ? 'cursor-not-allowed opacity-70' : '',
                ].join(' ')}
                title="Generate a grounded answer per question (needed for faithfulness)"
              >
                <span
                  className={[
                    'size-2 rounded-full',
                    generate ? 'bg-emerald-500' : 'bg-muted-foreground/50',
                  ].join(' ')}
                />
                {generate ? 'With answers' : 'Retrieval only'}
              </button>
            </div>
          </div>

          <Button onClick={onRun} disabled={!canRun}>
            {running ? 'Running…' : 'Run benchmark'}
            <Timer className="size-4" />
          </Button>
        </div>

        {/* live progress */}
        {running && status && (
          <div className="space-y-2 rounded-md border border-border bg-muted/40 p-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium">
                {status.current_mode
                  ? `${status.current_mode} · ${status.current_question ?? ''}`
                  : 'Preparing…'}
              </span>
              <span className="tabular-nums text-muted-foreground">
                {done}/{total} · {formatElapsed(elapsedSec)}
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-primary transition-all duration-500"
                style={{ width: `${pct}%` }}
              />
            </div>
            <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
              <ListChecks className="size-3.5" />
              Retrieval + scoring {generate ? '+ answer generation ' : ''}
              for {modes.join(', ')} over {selectedCount} question
              {selectedCount === 1 ? '' : 's'} (top-k {topK}).
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
