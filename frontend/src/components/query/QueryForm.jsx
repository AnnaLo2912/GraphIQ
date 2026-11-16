import { useState } from 'react'
import { CornerDownLeft, Lightbulb } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'

export const MODES = [
  { value: 'vector', label: 'Vector RAG', hint: 'Embedding similarity over your papers' },
  { value: 'graph', label: 'GraphRAG', hint: 'Knowledge-graph traversal + grounded answer' },
  { value: 'hybrid', label: 'Hybrid', hint: 'Vector search merged with graph context' },
]

const EXAMPLES = [
  'How do knowledge graphs improve RAG systems?',
  'What are the limitations of vector-only retrieval?',
  'How does GraphRAG handle multi-hop questions?',
]

export default function QueryForm({ loading, onSubmit }) {
  const [question, setQuestion] = useState('')
  const [mode, setMode] = useState('graph')
  const [topK, setTopK] = useState('5')

  const submit = () => {
    const q = question.trim()
    if (!q || loading) return
    onSubmit(q, mode, Number(topK))
  }

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Tabs value={mode} onValueChange={setMode}>
            <TabsList>
              {MODES.map((m) => (
                <TabsTrigger key={m.value} value={m.value} title={m.hint}>
                  {m.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          <div className="flex items-center gap-2">
            <Label htmlFor="topk" className="text-xs text-muted-foreground">
              top-k
            </Label>
            <Select value={topK} onValueChange={setTopK}>
              <SelectTrigger id="topk" className="h-8 w-16">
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
        </div>

        <Textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submit()
          }}
          placeholder="Ask a question about the corpus…  (Ctrl/Cmd + Enter to run)"
          className="min-h-24 resize-y text-sm"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <Lightbulb className="size-3.5 text-muted-foreground" />
            {EXAMPLES.map((ex) => (
              <Badge
                key={ex}
                variant="outline"
                className="cursor-pointer font-normal text-muted-foreground hover:border-primary/50 hover:text-foreground"
                onClick={() => setQuestion(ex)}
              >
                {ex}
              </Badge>
            ))}
          </div>
          <Button onClick={submit} disabled={loading || !question.trim()}>
            {loading ? 'Asking…' : 'Ask'}
            <CornerDownLeft className="size-4" />
          </Button>
        </div>

        <p className="text-xs text-muted-foreground">
          Mode:{' '}
          <span className="text-foreground/80">
            {MODES.find((m) => m.value === mode)?.hint}
          </span>
        </p>
      </CardContent>
    </Card>
  )
}
