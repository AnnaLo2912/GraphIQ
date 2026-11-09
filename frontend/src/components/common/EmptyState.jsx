import { Construction, Inbox, TriangleAlert } from 'lucide-react'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { ApiNotReady } from '@/services/api.js'

// Friendly full-block empty state.
export function EmptyState({ icon: Icon = Inbox, title, description, children }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/30 px-6 py-14 text-center">
      <div className="flex size-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
        <Icon className="size-5" />
      </div>
      <h3 className="mt-4 text-sm font-semibold">{title}</h3>
      {description && (
        <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{description}</p>
      )}
      {children && <div className="mt-4">{children}</div>}
    </div>
  )
}

// Shown when a backend endpoint has not been implemented yet (Phase 11/13).
export function NotReadyAlert({ error, feature, phase = 11 }) {
  if (!(error instanceof ApiNotReady)) return null
  return (
    <Alert>
      <Construction className="size-4" />
      <AlertTitle>{feature} isn’t wired up yet</AlertTitle>
      <AlertDescription>
        This endpoint lands in Phase {phase} (FastAPI routes / evaluation). The
        UI is ready and will light up as soon as the backend ships it.
      </AlertDescription>
    </Alert>
  )
}

// Generic error alert for real failures (network, backend 500, …).
export function ErrorAlert({ error, title = 'Something went wrong' }) {
  if (!error || error instanceof ApiNotReady) return null
  return (
    <Alert variant="destructive">
      <TriangleAlert className="size-4" />
      <AlertTitle>{title}</AlertTitle>
      <AlertDescription>{error.message}</AlertDescription>
    </Alert>
  )
}
