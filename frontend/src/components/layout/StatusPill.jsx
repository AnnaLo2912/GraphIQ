import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import useHealth from '@/hooks/useHealth.js'

// Small live badge showing backend/Neo4j state in the header.
export default function StatusPill() {
  const { loading, data, error } = useHealth()

  let tone = 'bg-muted text-muted-foreground'
  let label = 'Checking…'
  if (error) {
    tone = 'bg-destructive/15 text-destructive'
    label = 'Backend offline'
  } else if (data) {
    if (data.neo4j_connected) {
      tone = 'bg-emerald-500/15 text-emerald-400'
      label = 'Connected'
    } else {
      tone = 'bg-amber-500/15 text-amber-400'
      label = 'Neo4j unreachable'
    }
  }

  return (
    <Badge variant="outline" className={cn('gap-1.5 border-transparent font-normal', tone)}>
      <span
        className={cn(
          'size-1.5 rounded-full',
          loading ? 'animate-pulse bg-current' : 'bg-current'
        )}
      />
      {label}
    </Badge>
  )
}
