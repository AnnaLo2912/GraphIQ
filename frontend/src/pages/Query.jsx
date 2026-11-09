import { useState } from 'react'
import { MessageSquareText } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'
import { EmptyState, ErrorAlert, NotReadyAlert } from '@/components/common/EmptyState.jsx'
import QueryForm from '@/components/query/QueryForm.jsx'
import ResultView from '@/components/query/ResultView.jsx'
import { ApiNotReady, query as runQuery } from '@/services/api.js'
import { addRecentQuestion } from '@/lib/recent.js'

export default function Query() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [asked, setAsked] = useState(null)

  const submit = async (question, mode, topK) => {
    setLoading(true)
    setError(null)
    setAsked({ question, mode })
    addRecentQuestion(question, mode)
    try {
      setResult(await runQuery(question, mode, topK))
    } catch (err) {
      setResult(null)
      setError(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Ask the corpus</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Grounded answers over your papers — vector, graph, or hybrid retrieval.
        </p>
      </div>

      <QueryForm loading={loading} onSubmit={submit} />

      {asked && (
        <p className="text-xs text-muted-foreground">
          Asked: <span className="text-foreground/80">“{asked.question}”</span> · mode{' '}
          {asked.mode}
        </p>
      )}

      {error instanceof ApiNotReady && (
        <NotReadyAlert error={error} feature="Query answering (POST /api/query)" />
      )}
      <ErrorAlert error={error} title="Query failed" />

      {loading && (
        <div className="grid gap-6 xl:grid-cols-3">
          <div className="space-y-4 xl:col-span-2">
            <Skeleton className="h-48 w-full" />
            <Skeleton className="h-36 w-full" />
          </div>
          <div className="space-y-4">
            <Skeleton className="h-48 w-full" />
            <Skeleton className="h-40 w-full" />
          </div>
        </div>
      )}

      {!loading && !error && !result && (
        <EmptyState
          icon={MessageSquareText}
          title="No question asked yet"
          description="Type a question above, pick a retrieval mode, and hit Ask. Every answer shows its sources, evidence, and graph context."
        />
      )}

      {!loading && result && <ResultView result={result} />}
    </div>
  )
}
