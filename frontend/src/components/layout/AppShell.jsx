import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  BarChart3,
  FileText,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Moon,
  Network,
  Sun,
  X,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import useTheme from '@/hooks/useTheme.js'

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: LayoutDashboard, end: true },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/query', label: 'Ask', icon: MessageSquareText },
  { to: '/graph', label: 'Knowledge Graph', icon: Network },
  { to: '/benchmark', label: 'Benchmark', icon: BarChart3 },
]

function NavLinks({ onNavigate, className }) {
  return (
    <nav className={className}>
      {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
              isActive
                ? 'bg-sidebar-accent text-sidebar-accent-foreground'
                : 'text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground'
            )
          }
        >
          <Icon className="size-4" />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}

// Application chrome: fixed sidebar (desktop), slide-down nav (mobile), and a
// header with the live backend health badge. Pages render inside <main>.
export default function AppShell({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { theme, toggle } = useTheme()
  const location = useLocation()
  const current = NAV_ITEMS.find(
    (i) => (i.end && location.pathname === i.to) || (!i.end && location.pathname.startsWith(i.to))
  )

  return (
    <div className="flex min-h-screen">
      {/* Desktop sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-card/30 md:flex">
        <div className="flex h-14 items-center gap-2 border-b border-border px-4">
          <div className="flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground text-xs font-bold">
            GQ
          </div>
          <span className="text-sm font-semibold tracking-tight">GraphIQ</span>
        </div>
        <div className="flex-1 space-y-1 p-3">
          <NavLinks className="space-y-1" />
        </div>
        <div className="border-t border-border p-4 text-[11px] leading-relaxed text-muted-foreground">
          Graph-based retrieval &amp; intelligence
          <br />
          for research papers.
        </div>
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-border bg-background/90 px-4 backdrop-blur">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground md:hidden"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="size-4" /> : <Menu className="size-4" />}
            </button>
            <h1 className="truncate text-sm font-semibold">
              {current?.label ?? 'GraphIQ'}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              onClick={toggle}
              aria-label={
                theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'
              }
              title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
            >
              {theme === 'dark' ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
          </div>
        </header>

        {/* Mobile nav */}
        {mobileOpen && (
          <div className="border-b border-border bg-card/60 p-3 md:hidden">
            <NavLinks className="space-y-1" onNavigate={() => setMobileOpen(false)} />
          </div>
        )}

        <main className="flex-1 p-4 md:p-6">{children}</main>
      </div>
    </div>
  )
}
