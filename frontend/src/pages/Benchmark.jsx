import { useEffect, useRef, useState } from 'react'
import { BarChart3 } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, ErrorAlert, NotReadyAlert } from '@/components/common/EmptyState.jsx'
import BenchmarkSetup from '@/components/benchmark/BenchmarkSetup.jsx'
import BenchmarkReport from '@/components/benchmark/BenchmarkReport.jsx'
import {
  ApiNotReady,
  evaluationQuestions,
  evaluationResults,
  evaluationStatus,
  startEvaluation,
} from '@/services/api.js'

// Benchmark page: pick modes + gold questions, run the comparison live, and
// read the scored report (Hit@k, Recall, Precision@k, MRR, Faithfulness,
// latency) across traditional vector RAG, GraphRAG, and hybrid retrieval.
export default function Benchmark() {
  const [questions, setQuestions] = useState([])
  const [results, setResults] = useState(null)
  const [status, setStatus] = useState(null)
  const [modes, setModes] = useState(['vector', 'graph', 'hybrid'])
  const [selectedIds, setSelectedIds] = useState(new Set())
  const [topK, setTopK] = useState('5')
  const [generate, setGenerate] = useState(true)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [, setTick] = useState(0)
  const pollRef = useRef(null)

  const running = status?.state === 'running'

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  const startPolling = () => {
    if (pollRef.current) return
    pollRef.current = setInterval(async () => {
      try {
        const st = await evaluationStatus()
        setStatus(st)
        if (st.state !== 'running') {
          stopPolling()
          if (st.state === 'done') {
            const res = await evaluationResults()
            setResults(res.available ? res : null)
          } else if (st.state === 'error') {
            setError(new Error(st.error || 'Benchmark run failed'))
          }
        }
      } catch (err) {
        stopPolling()
        setError(err)
      }
    }, 1000)
  }

  // Initial load: gold questions, stored results, run status (resumes polling
  // if the backend is still running a benchmark from a previous page load).
  useEffect(() => {
    let alive = true
    ;(async () => {
      try {
        const [qs, res, st] = await Promise.all([
          evaluationQuestions(),
          evaluationResults(),
          evaluationStatus(),
        ])
        if (!alive) return
        setQuestions(qs.questions ?? [])
        setSelectedIds(new Set((qs.questions ?? []).map((q) => q.id)))
        setResults(res.available ? res : null)
        setStatus(st)
        if (st.state === 'running') startPolling()
      } catch (err) {
        if (alive) setError(err)
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
      stopPolling()
    }
  }, [])

  // 1 Hz tick while running so the elapsed timer in the setup card advances.
  useEffect(() => {
    if (!running) return undefined
    const t = setInterval(() => setTick((x) => x + 1), 1000)
    return () => clearInterval(t)
  }, [running])

  const handleRun = async () => {
    setError(null)
    try {
      const st = await startEvaluation({
        modes,
        questionIds: [...selectedIds],
        topK: Number(topK),
        generate,
      })
      setStatus(st)
      startPolling()
    } catch (err) {
      setError(err)
    }
  }

  const toggleMode = (mode) =>
    setModes((prev) => {
      if (prev.includes(mode)) {
        const next = prev.filter((m) => m !== mode)
        return next.length ? next : prev // keep at least one mode
      }
      return ['vector', 'graph', 'hybrid'].filter(
        (m) => m === mode || prev.includes(m)
      )
    })

  const toggleId = (id) =>
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const elapsedSec = status?.started_at
    ? Math.max(0, Math.floor((Date.now() - Date.parse(status.started_at)) / 1000))
    : 0

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Benchmark</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Compare traditional vector RAG against GraphRAG (and hybrid) on a
          curated gold question set — retrieval quality, ranking, grounding,
          and latency, scored side by side.
        </p>
      </div>

      {error instanceof ApiNotReady && (
        <NotReadyAlert error={error} feature="Benchmark" />
      )}
      <ErrorAlert error={error} title="Benchmark failed" />

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-72 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : (
        <BenchmarkSetup
          questions={questions}
          selectedIds={selectedIds}
          onToggleId={toggleId}
          onSelectAll={() => setSelectedIds(new Set(questions.map((q) => q.id)))}
          onSelectNone={() => setSelectedIds(new Set())}
          onSelectPreset={(ids) => setSelectedIds(new Set(ids))}
          modes={modes}
          onToggleMode={toggleMode}
          topK={topK}
          onTopKChange={setTopK}
          generate={generate}
          onGenerateChange={setGenerate}
          onRun={handleRun}
          running={running}
          status={status}
          elapsedSec={elapsedSec}
          disabled={loading}
        />
      )}

      {!loading && !running && !results && !error && (
        <EmptyState
          icon={BarChart3}
          title="No benchmark run yet"
          description="Select the retrieval modes and gold questions above, then hit Run benchmark. The scored comparison report appears here — ready to walk your invigilators through."
        />
      )}

      {!loading && results && !running && <BenchmarkReport results={results} />}
    </div>
  )
}
