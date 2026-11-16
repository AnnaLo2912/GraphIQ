import { Link } from 'react-router-dom'
import { ArrowRight, FileText, MessageSquareText, Network } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { getRecentQuestions } from '@/lib/recent.js'

const ACTIONS = [
  {
    to: '/query',
    icon: MessageSquareText,
    title: 'Ask a question',
    description: 'Get a grounded, cited answer from your papers.',
    primary: true,
  },
  {
    to: '/documents',
    icon: FileText,
    title: 'Manage documents',
    description: 'Upload PDFs and process them into the corpus.',
  },
  {
    to: '/graph',
    icon: Network,
    title: 'Explore the graph',
    description: 'Browse entities and relationships visually.',
  },
]

export default function Dashboard() {
  const recent = getRecentQuestions()

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">Welcome to GraphIQ</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Ask questions across your research papers and get answers with sources.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {ACTIONS.map(({ to, icon: Icon, title, description, primary }) => (
          <Card key={to} className="transition-colors hover:border-primary/40">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <Icon className="size-4 text-primary" /> {title}
              </CardTitle>
              <CardDescription className="text-xs">{description}</CardDescription>
            </CardHeader>
            <CardContent className="pt-0">
              <Button size="sm" variant={primary ? 'default' : 'outline'} asChild>
                <Link to={to}>
                  Open <ArrowRight className="size-3.5" />
                </Link>
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>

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
  )
}
