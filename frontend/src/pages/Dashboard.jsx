import { Link } from 'react-router-dom'
import { Activity, ArrowRight, Boxes, Database, FileStack, MessageSquareText, Network } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { NotReadyAlert, ErrorAlert } from '@/components/common/EmptyState.jsx'
import useHealth from '@/hooks/useHealth.js'
import useAsync from '@/hooks/useAsync.js'
import { stats } from '@/services/api.js'
import { PHASES, doneCount } from '@/lib/phases.js'
import { getRecentQuestions } from '@/lib/recent.js'

function StatCard({ icon: Icon, label, value, loading }) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4 p-5">
        <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
          <Icon className="size-5" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs text-muted-foreground">{label}</p>
          {loading ? (
            <Skeleton className="mt-1 h-6 w-16" />
          ) : (
            <p className="text-xl font-semibold tabular-nums">{value ?? '—'}</p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

function HealthRow({ label, value, ok }) {
  return (
    <div className="flex items-center justify-between gap-3 py-1.5 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <span className="flex items-center gap-2 font-medium">
        {typeof ok === 'boolean' && (
          <span
            className={
              ok ? 'size-1.5 rounded-full bg-emerald-400' : 'size-1.5 rounded-full bg-amber-400'
            }
          />
        )}
        <span className="max-w-[16rem] truncate">{value}</span>
      </span>
    </div>
  )
}

export default function Dashboard() {
  const health = useHealth()
  const statsQuery = useAsync(stats, [])
  const recent = getRecentQuestions()

  const s = statsQuery.data
  const pct = Math.round((doneCount / PHASES.length) * 100)

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Dashboard</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          System overview: pipeline status, graph size, and backend health.
        </p>
      </div>

      <ErrorAlert error={statsQuery.error} title="Couldn’t load stats" />
      <NotReadyAlert error={statsQuery.error} feature="Graph statistics" />

      {/* Stat cards */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <StatCard icon={Database} label="Documents" value={s?.documents} loading={statsQuery.loading} />
        <StatCard icon={FileStack} label="Chunks" value={s?.chunks} loading={statsQuery.loading} />
        <StatCard icon={Boxes} label="Entities" value={s?.entities} loading={statsQuery.loading} />
        <StatCard icon={Network} label="Relationships" value={s?.relationships} loading={statsQuery.loading} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Health */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Activity className="size-4" /> Backend health
            </CardTitle>
            <CardDescription>Live from GET /api/health, refreshed every 20s.</CardDescription>
          </CardHeader>
          <CardContent className="divide-y divide-border/60">
            {health.loading && (
              <div className="space-y-2 py-1">
                <Skeleton className="h-5 w-full" />
                <Skeleton className="h-5 w-5/6" />
                <Skeleton className="h-5 w-2/3" />
              </div>
            )}
            {health.error && (
              <p className="py-2 text-sm text-destructive">
                Backend unreachable — start it with{' '}
                <code className="rounded bg-muted px-1 py-0.5 text-xs">
                  uvicorn app.main:app --reload
                </code>{' '}
                from <span className="font-mono">backend/</span>.
              </p>
            )}
            {health.data && (
              <>
                <HealthRow label="API" value={`v${health.data.version}`} ok />
                <HealthRow label="Ollama model" value={health.data.ollama_model} ok />
                <HealthRow
                  label="Neo4j"
                  value={health.data.neo4j_connected ? 'connected' : 'unreachable'}
                  ok={health.data.neo4j_connected}
                />
                <HealthRow label="Embedding model" value={health.data.embedding_model} />
              </>
            )}
          </CardContent>
        </Card>

        {/* Pipeline progress */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Build progress</CardTitle>
            <CardDescription>
              {doneCount} of {PHASES.length} phases complete
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Progress value={pct} className="h-2" />
            <ul className="space-y-1.5 text-sm">
              {PHASES.map((p) => (
                <li key={p.id} className="flex items-center gap-2">
                  <span
                    className={
                      p.status === 'done'
                        ? 'text-emerald-400'
                        : p.status === 'wip'
                          ? 'text-amber-400'
                          : 'text-muted-foreground/60'
                    }
                  >
                    {p.status === 'done' ? '✓' : p.status === 'wip' ? '◐' : '○'}
                  </span>
                  <span
                    className={
                      p.status === 'todo' ? 'text-muted-foreground' : 'text-foreground/90'
                    }
                  >
                    Phase {p.id} · {p.title}
                  </span>
                  {p.status === 'wip' && (
                    <Badge variant="outline" className="ml-auto border-amber-500/40 text-amber-400">
                      in progress
                    </Badge>
                  )}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Quick actions + recent questions */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Quick actions</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button asChild>
              <Link to="/query">
                <MessageSquareText className="size-4" /> Ask a question
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/documents">Manage documents</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/graph">
                Explore graph <ArrowRight className="size-4" />
              </Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent questions</CardTitle>
            <CardDescription>Stored locally in this browser.</CardDescription>
          </CardHeader>
          <CardContent>
            {recent.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Nothing yet — ask your first question on the{' '}
                <Link to="/query" className="underline underline-offset-4 hover:text-foreground">
                  Ask
                </Link>{' '}
                page.
              </p>
            ) : (
              <ul className="space-y-2">
                {recent.slice(0, 5).map((q) => (
                  <li key={q.at} className="flex items-center gap-2 text-sm">
                    <Badge variant="secondary" className="shrink-0 text-[10px] uppercase">
                      {q.mode}
                    </Badge>
                    <Link
                      to="/query"
                      className="truncate text-muted-foreground hover:text-foreground"
                      title={q.question}
                    >
                      {q.question}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
